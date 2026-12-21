#!/usr/bin/env python3
"""Local bridge so agy (which ignores HTTPS_PROXY for some calls) can reach
Google APIs from this VM, whose only egress is an authenticated HTTP proxy.

outside: unix-socket server; each connection sends "CONNECT host:port\\n",
         we chain through the upstream proxy from HTTPS_PROXY and splice.
inside:  runs in a user+net namespace. Fake DNS answers 127.0.0.1 for every
         name; transparent listeners on 443/3128/80 sniff SNI/Host and relay
         through the unix socket to the outside process.
No credentials are logged. Upstream proxy auth is read from the environment
of the outside process only.
"""
import base64
import os
import select
import socket
import struct
import sys
import threading
import urllib.parse

SOCK = os.environ.get("AGY_BRIDGE_SOCK") or os.path.join(os.path.dirname(os.path.abspath(__file__)), "bridge.sock")


def splice(a, b):
    try:
        while True:
            r, _, _ = select.select([a, b], [], [], 300)
            if not r:
                break
            for s in r:
                data = s.recv(65536)
                if not data:
                    return
                (b if s is a else a).sendall(data)
    except OSError:
        pass
    finally:
        for s in (a, b):
            try:
                s.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            s.close()


# ---------------- outside ----------------

def upstream_connect(host, port):
    proxy = urllib.parse.urlparse(os.environ["HTTPS_PROXY"])
    s = socket.create_connection((proxy.hostname, proxy.port), timeout=20)
    req = f"CONNECT {host}:{port} HTTP/1.1\r\nHost: {host}:{port}\r\n"
    if proxy.username:
        cred = base64.b64encode(
            f"{urllib.parse.unquote(proxy.username)}:{urllib.parse.unquote(proxy.password or '')}".encode()
        ).decode()
        req += f"Proxy-Authorization: Basic {cred}\r\n"
    req += "\r\n"
    s.sendall(req.encode())
    buf = b""
    while b"\r\n\r\n" not in buf:
        chunk = s.recv(4096)
        if not chunk:
            raise OSError("upstream proxy closed")
        buf += chunk
    status = buf.split(b"\r\n", 1)[0]
    if b" 200" not in status:
        raise OSError(f"upstream CONNECT failed: {status!r}")
    return s


def outside_conn(c):
    try:
        line = b""
        while not line.endswith(b"\n"):
            chunk = c.recv(1024)
            if not chunk:
                return
            line += chunk
        target = line.decode().strip().split(" ", 1)[1]
        host, _, port = target.rpartition(":")
        up = upstream_connect(host, int(port))
        c.sendall(b"OK\n")
        splice(c, up)
    except Exception as e:  # noqa: BLE001 - report to inside, keep serving
        try:
            c.sendall(f"ERR {e}\n".encode())
        except OSError:
            pass
        c.close()


def run_outside():
    try:
        os.unlink(SOCK)
    except FileNotFoundError:
        pass
    srv = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    srv.bind(SOCK)
    os.chmod(SOCK, 0o600)
    srv.listen(64)
    print("bridge outside ready", flush=True)
    while True:
        c, _ = srv.accept()
        threading.Thread(target=outside_conn, args=(c,), daemon=True).start()


# ---------------- inside ----------------

def dial_via_bridge(host, port):
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.connect(SOCK)
    s.sendall(f"CONNECT {host}:{port}\n".encode())
    line = b""
    while not line.endswith(b"\n"):
        chunk = s.recv(1024)
        if not chunk:
            raise OSError("bridge closed")
        line += chunk
    if not line.startswith(b"OK"):
        raise OSError(line.decode(errors="replace").strip())
    return s


def parse_sni(data):
    # Minimal TLS ClientHello SNI extraction.
    try:
        if len(data) < 5 or data[0] != 0x16:
            return None
        pos = 5  # record header
        if data[pos] != 0x01:
            return None
        pos += 4  # handshake type + length
        pos += 2 + 32  # version + random
        pos += 1 + data[pos]  # session id
        pos += 2 + struct.unpack(">H", data[pos:pos + 2])[0]  # cipher suites
        pos += 1 + data[pos]  # compression methods
        ext_end = pos + 2 + struct.unpack(">H", data[pos:pos + 2])[0]
        pos += 2
        while pos + 4 <= ext_end:
            etype, elen = struct.unpack(">HH", data[pos:pos + 4])
            pos += 4
            if etype == 0:  # server_name
                p = pos + 2  # list length
                if data[p] == 0:
                    nlen = struct.unpack(">H", data[p + 1:p + 3])[0]
                    return data[p + 3:p + 3 + nlen].decode()
                return None
            pos += elen
    except Exception:  # noqa: BLE001
        return None
    return None


def inside_conn(c, listen_port):
    try:
        c.settimeout(20)
        first = c.recv(65536, socket.MSG_PEEK)
        if not first:
            c.close()
            return
        if first.startswith(b"CONNECT "):
            # explicit proxy mode
            data = c.recv(65536)
            target = data.split(b" ", 2)[1].decode()
            host, _, port = target.rpartition(":")
            up = dial_via_bridge(host, int(port))
            c.sendall(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            splice(c, up)
            return
        if first[0] == 0x16:  # TLS
            host = parse_sni(first)
            if not host:
                c.close()
                return
            up = dial_via_bridge(host, 443)
            splice(c, up)
            return
        # plain HTTP: read headers, find Host, replay
        data = b""
        while b"\r\n\r\n" not in data and len(data) < 65536:
            chunk = c.recv(4096)
            if not chunk:
                break
            data += chunk
        host = None
        for line in data.split(b"\r\n"):
            if line.lower().startswith(b"host:"):
                host = line.split(b":", 1)[1].strip().decode().split(":")[0]
        if not host:
            c.close()
            return
        up = dial_via_bridge(host, 80)
        up.sendall(data)
        splice(c, up)
    except Exception:  # noqa: BLE001
        try:
            c.close()
        except OSError:
            pass


def dns_server():
    srv = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    srv.bind(("127.0.0.1", 53))
    while True:
        data, addr = srv.recvfrom(2048)
        try:
            if len(data) < 12:
                continue
            qdcount = struct.unpack(">H", data[4:6])[0]
            pos = 12
            for _ in range(qdcount):
                while data[pos] != 0:
                    pos += data[pos] + 1
                pos += 1 + 4
            question = data[12:pos]
            qtype = struct.unpack(">H", data[pos - 4:pos - 2])[0]
            answers = b""
            ancount = 0
            if qtype == 1:  # A -> 127.0.0.1
                answers = b"\xc0\x0c" + struct.pack(">HHIH", 1, 1, 60, 4) + socket.inet_aton("127.0.0.1")
                ancount = 1
            header = data[:2] + struct.pack(">HHHHH", 0x8180, qdcount, ancount, 0, 0)
            srv.sendto(header + question + answers, addr)
        except Exception:  # noqa: BLE001
            continue


def run_inside():
    threading.Thread(target=dns_server, daemon=True).start()
    for port in (443, 3128, 80, 18080):
        srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        srv.bind(("127.0.0.1", port))
        srv.listen(64)
        threading.Thread(target=accept_loop, args=(srv, port), daemon=True).start()
    print("bridge inside ready", flush=True)
    threading.Event().wait()


def accept_loop(srv, port):
    while True:
        c, _ = srv.accept()
        threading.Thread(target=inside_conn, args=(c, port), daemon=True).start()


if __name__ == "__main__":
    if sys.argv[1] == "outside":
        run_outside()
    else:
        run_inside()
