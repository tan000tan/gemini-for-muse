#!/bin/bash
# Run a command in a user+net namespace where known Google hosts resolve to
# 127.0.0.1 and bridge.py relays TLS/HTTP through the VM egress proxy.
set -e
DIR="$(cd "$(dirname "$0")" && pwd)"
if [ ! -S "$DIR/bridge.sock" ] || ! kill -0 "$(cat "$DIR/bridge.pid" 2>/dev/null)" 2>/dev/null; then
  setsid nohup python3 "$DIR/bridge.py" outside >"$DIR/bridge.log" 2>&1 &
  echo $! > "$DIR/bridge.pid"
  for i in $(seq 1 50); do [ -S "$DIR/bridge.sock" ] && break; sleep 0.1; done
fi
exec unshare --user --map-root-user --net --mount bash -c '
  ip link set lo up
  mount --bind "$1/resolv.conf" /etc/resolv.conf
  mount --bind "$1/hosts" /etc/hosts
  python3 "$1/bridge.py" inside >/tmp/agy-bridge-inside.log 2>&1 &
  BPID=$!
  for i in $(seq 1 50); do
    (exec 3<>/dev/tcp/127.0.0.1/443) 2>/dev/null && { exec 3>&-; break; }
    sleep 0.1
  done
  shift
  env -u HTTPS_PROXY -u https_proxy -u HTTP_PROXY -u http_proxy -u ALL_PROXY -u all_proxy "$@"
  rc=$?
  kill $BPID 2>/dev/null
  exit $rc
' _ "$DIR" "$@"
