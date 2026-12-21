#!/usr/bin/env python3
"""Call the Gemini API with a key from the GEMINI_API_KEY environment variable.

Usage (read the key without echo so it stays out of shell history):
    read -r -s -p "GEMINI_API_KEY: " GEMINI_API_KEY && export GEMINI_API_KEY && echo
    python3 scripts/gemini_api.py --prompt 'Reply OK only'
    python3 scripts/gemini_api.py --prompt-file prompt.txt --model gemini-3.5-flash-lite
Prints JSON: {"model", "text", "usage", "finish_reason"}.
"""
import argparse
import json
import os
import sys
import urllib.error
import urllib.request

HOST = "generativelanguage.googleapis.com"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="gemini-3.5-flash-lite")
    ap.add_argument("--prompt-file")
    ap.add_argument("--prompt")
    ap.add_argument("--system-file")
    ap.add_argument("--temperature", type=float)
    ap.add_argument("--max-output-tokens", type=int)
    args = ap.parse_args()

    key = os.environ.get("GEMINI_API_KEY")
    if not key:
        sys.exit("set GEMINI_API_KEY first")

    if args.prompt_file:
        with open(args.prompt_file) as f:
            prompt = f.read()
    elif args.prompt:
        prompt = args.prompt
    else:
        ap.error("need --prompt-file or --prompt")

    body = {"contents": [{"parts": [{"text": prompt}]}]}
    if args.system_file:
        with open(args.system_file) as f:
            body["systemInstruction"] = {"parts": [{"text": f.read()}]}
    gen = {}
    if args.temperature is not None:
        gen["temperature"] = args.temperature
    if args.max_output_tokens:
        gen["maxOutputTokens"] = args.max_output_tokens
    if gen:
        body["generationConfig"] = gen

    request = urllib.request.Request(
        f"https://{HOST}/v1beta/models/{args.model}:generateContent",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": key},
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            data = json.load(response)
    except urllib.error.HTTPError as e:
        print(json.dumps({"error": e.code,
                          "detail": e.read().decode(errors="replace")[:1000]}))
        sys.exit(1)

    candidate = (data.get("candidates") or [{}])[0]
    parts = candidate.get("content", {}).get("parts", [])
    print(json.dumps({
        "model": args.model,
        "text": "".join(p.get("text", "") for p in parts),
        "usage": data.get("usageMetadata"),
        "finish_reason": candidate.get("finishReason"),
    }, ensure_ascii=False))


if __name__ == "__main__":
    main()
