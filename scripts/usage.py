"""Aggregate a single local Codex JSONL session. Never print prompts or log records."""
import argparse
from datetime import datetime
import json
from pathlib import Path
import sys

import yaml


FIELDS = ("input_tokens", "cached_input_tokens", "output_tokens", "total_tokens")


def timestamp(value):
    dt = datetime.fromisoformat(value)
    if not dt.tzinfo:
        raise ValueError
    return dt


def counts(record):
    i, c, o, total = [record[k] for k in FIELDS]
    if any(type(x) is not int or x < 0 for x in (i, c, o, total)) or c > i or i + o != total:
        raise ValueError
    return i, c, o


def aggregate(stream, start, end, rate):
    previous = None
    events = fresh = cached = output = 0
    for line in stream:
        message = json.loads(line)
        if message.get("type") != "event_msg":
            continue
        payload = message.get("payload", {})
        if payload.get("type") != "token_count" or not payload.get("info"):
            continue
        when = timestamp(message["timestamp"])
        if end and when >= end:
            continue
        info = payload["info"]
        current = counts(info["total_token_usage"])
        if current == previous:
            continue
        before, previous = previous, current
        if start and when < start:
            continue
        i, c, o = counts(info["last_token_usage"])
        if before and tuple(a - b for a, b in zip(current, before)) != (i, c, o):
            raise ValueError
        events += 1
        fresh += i - c
        cached += c
        output += o
    if not events:
        raise ValueError
    credits = sum(q * rate[k] for k, q in zip(("input", "cache", "output"), (fresh, cached, output)))
    return dict(events=events, fresh_input=fresh, cached_input=cached, output=output,
                total=fresh + cached + output, standard_credits=credits / 1_000_000, billed_usd=None)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--start", help="Inclusive ISO timestamp with time zone")
    parser.add_argument("--end", help="Exclusive ISO timestamp with time zone")
    policy = yaml.safe_load(Path(__file__).resolve().parents[1].joinpath("workflow/usage.yaml").read_text())
    rates = policy["standard_credits_per_million"]
    parser.add_argument("--model", default="gpt-6.3-astra", choices=rates, help="Pricing scenario only")
    args = parser.parse_args()
    try:
        report = aggregate(sys.stdin, args.start and timestamp(args.start),
                           args.end and timestamp(args.end), rates[args.model])
    except (ValueError, KeyError, TypeError, AttributeError):
        sys.exit("No usable events, malformed input or inconsistent counters. Check the window and session.")
    print(json.dumps(dict(report, pricing_model=args.model)))
