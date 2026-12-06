#!/usr/bin/env python3
"""
grok-runtime-triager: Deduplicate noisy runtime logs and run root-cause triage
locally or via the xAI Grok OpenAI-compatible API.
"""

import argparse
import collections
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

TIMESTAMP_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:[.,]\d+)?Z?\b")
HEX_RE = re.compile(r"\b0x[0-9a-fA-F]+\b")
UUID_RE = re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b")
SEVERITY_RE = re.compile(r"\b(FATAL|CRITICAL|ERROR|EXCEPTION|TRACEBACK|WARN|WARNING)\b", re.IGNORECASE)


def normalize_line(line: str) -> str:
    cleaned = TIMESTAMP_RE.sub("<TS>", line.strip())
    cleaned = UUID_RE.sub("<UUID>", cleaned)
    cleaned = HEX_RE.sub("<HEX>", cleaned)
    return cleaned


def triage_file(path: Path, top_n: int = 25) -> dict:
    total_lines = 0
    severity_counts = collections.Counter()
    signatures = collections.Counter()
    samples = {}

    with path.open("r", encoding="utf-8", errors="replace") as fh:
        for raw in fh:
            total_lines += 1
            match = SEVERITY_RE.search(raw)
            if not match:
                continue
            level = match.group(1).upper()
            severity_counts[level] += 1
            sig = normalize_line(raw)
            signatures[sig] += 1
            samples.setdefault(sig, raw.strip()[:240])

    top_issues = [
        {"count": count, "signature": sig, "sample": samples[sig]}
        for sig, count in signatures.most_common(top_n)
    ]

    return {
        "file": str(path),
        "total_lines": total_lines,
        "flagged_lines": sum(severity_counts.values()),
        "unique_signatures": len(signatures),
        "severity_breakdown": dict(severity_counts),
        "top_issues": top_issues,
    }


def analyze_with_grok(report: dict, model: str, api_key: str, base_url: str) -> str:
    payload = {
        "model": model,
        "temperature": 0.2,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You are a senior reliability engineer. Analyze the deduplicated "
                    "runtime log triage summary and output: (1) Likely root causes, "
                    "(2) Highest-priority fixes, and (3) Verification steps."
                ),
            },
            {
                "role": "user",
                "content": json.dumps(report, indent=2),
            },
        ],
    }

    req = urllib.request.Request(
        f"{base_url.rstrip('/')}/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "grok-runtime-triager/0.1",
        },
        method="POST",
    )

    with urllib.request.urlopen(req, timeout=90) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return data["choices"][0]["message"]["content"]


def main() -> int:
    parser = argparse.ArgumentParser(description="Deduplicate runtime logs and audit with xAI Grok API.")
    parser.add_argument("logfile", type=Path, help="Path to a .log, .txt, or .jsonl file")
    parser.add_argument("--top", type=int, default=20, help="Number of top deduplicated error signatures")
    parser.add_argument("--grok", action="store_true", help="Send compressed summary to xAI Grok API")
    parser.add_argument("--model", default="grok-4", help="Model name (default: grok-4)")
    parser.add_argument("--base-url", default=os.getenv("XAI_BASE_URL", "https://api.x.ai/v1"))
    args = parser.parse_args()

    if not args.logfile.exists():
        print(f"Error: file not found: {args.logfile}", file=sys.stderr)
        return 1

    report = triage_file(args.logfile, top_n=args.top)
    print(json.dumps(report, indent=2))

    if args.grok:
        api_key = os.getenv("XAI_API_KEY")
        if not api_key:
            print("Error: set XAI_API_KEY environment variable to use --grok.", file=sys.stderr)
            return 2
        try:
            print("\n=== Grok Root-Cause Analysis ===\n")
            print(analyze_with_grok(report, args.model, api_key, args.base_url))
        except urllib.error.HTTPError as exc:
            print(f"API error ({exc.code}): {exc.read().decode('utf-8', errors='replace')}", file=sys.stderr)
            return 3

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
