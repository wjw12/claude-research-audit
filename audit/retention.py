"""Report text retention, or measure one submission from two decoded JSONL files.

Without arguments, read the six pooled counts in results.csv. For a new study,
pass SOURCE REQUESTS. Use {"text":"...", "role":"result"} for each source
event and {"text":"..."} for each request's log section. Exclude instructions
and headers. Pool every part of ONE submission and ONE task in the second file.
The optional role can be result, narrative, call, user or other.
"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

WIDTH = 32


def text(record):
    return "".join(record["text"].split()).encode("utf-8", errors="replace")


def measure(events, requests):
    """Count unique source blocks, including matches at unaligned positions.

    This small-input version uses bytes.find in place of the original indexed
    matcher. A zero byte separates adjacent events and adjacent request bodies.
    """
    source = [(e.get("role", "other"), text(e)) for e in events]
    original = b"\0".join(body for _, body in source)
    supplied = b"\0".join(text(r) for r in requests)
    counts = defaultdict(Counter)
    for role, body in source:
        for offset in range(0, len(body) - WIDTH + 1, WIDTH):
            block = body[offset:offset + WIDTH]
            start = original.find(block)
            if original.find(block, start + 1) != -1:
                continue
            # Count UTF-8 character starts, including a character split across blocks.
            chars = sum((byte & 0xC0) != 0x80 for byte in block)
            counts[role]["source"] += chars
            if block in supplied:
                counts[role]["retained"] += chars
    return counts


def summary():
    with Path(__file__).with_name("results.csv").open(encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    groups = defaultdict(list)
    rates = []
    print("Run  Condition       All text   Tool results   Narration")
    for row in rows:
        rate = 100 * int(row["retained_chars"]) / int(row["source_chars"])
        results = 100 * int(row["retained_tool_result_chars"]) / int(row["tool_result_chars"])
        prose = 100 * int(row["retained_narration_chars"]) / int(row["narration_chars"])
        print(f"{row['run']:>3}  {row['condition']:<13} {rate:8.1f}% {results:13.1f}% {prose:10.1f}%")
        groups[row["condition"]].append(rate)
        rates.append(rate)
    print(f"Mean missing across runs: {100 - mean(rates):.3f}%")
    for group, values in sorted(groups.items()):
        print(f"{group} mean retained: {mean(values):.2f}%")
    same = sum(int(r["identical_spot_checks"]) for r in rows)
    checks = sum(int(r["spot_checks"]) for r in rows)
    print(f"Spot checks with identical user messages: {same}/{checks}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("files", nargs="*", type=Path, metavar="JSONL")
    args = parser.parse_args()
    if not args.files:
        return summary()
    if len(args.files) != 2:
        parser.error("Provide both SOURCE and REQUESTS for one submission.")
    with args.files[0].open(encoding="utf-8") as a, args.files[1].open(encoding="utf-8") as b:
        counts = measure(map(json.loads, a), map(json.loads, b))
    if not counts:
        parser.error("No distinctive full blocks in the source.")
    total = sum(counts.values(), Counter())
    for name, values in [("all roles", total), *sorted(counts.items())]:
        kept, full = values["retained"], values["source"]
        print(f"{name}: {kept}/{full} distinctive characters retained ({100 * kept / full:.2f}%)")


if __name__ == "__main__":
    main()
