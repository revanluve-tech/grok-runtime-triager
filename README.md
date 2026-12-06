# grok-runtime-triager

Zero-dependency Python CLI built at [RevanLabs AI](https://revanlabs.dpdns.org) for high-volume runtime log deduplication and automated root-cause auditing using the **xAI Grok API**.

## Why?
Long-running agent and service sessions generate massive, repetitive runtime logs that bloat LLM context windows (often 150K-200K+ tokens per session). This tool normalizes timestamps, UUIDs, and hex addresses to collapse repeated stack traces into compact JSON signatures before sending them to Grok for root-cause analysis.

## Features
- **Zero third-party dependencies** (Python 3.9+ standard library only)
- **80-95% context reduction** via signature normalization and frequency ranking
- **Native xAI Grok API support** (https://api.x.ai/v1/chat/completions)
- **Offline mode** for fast local log auditing

## Quick Start

### 1. Local Offline Triage
~~~bash
python triager.py app.log --top 20
~~~

### 2. Automated Root-Cause Audit with Grok
~~~bash
export XAI_API_KEY="xai-..."
python triager.py app.log --grok --model grok-4
~~~

## Example Output
~~~json
{
  "file": "app.log",
  "total_lines": 14820,
  "flagged_lines": 412,
  "unique_signatures": 9,
  "severity_breakdown": {
    "ERROR": 340,
    "WARN": 72
  }
}
~~~

## License
MIT
