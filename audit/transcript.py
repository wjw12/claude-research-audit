"""Read specific lines of a Claude Code stream, or search it for a phrase.

Examples:
    python3 audit/transcript.py 3 1819 2132 2148
    python3 audit/transcript.py 6 --find 'cut although there is room'
"""
import argparse
import json
from pathlib import Path

TRANSCRIPTS = Path(__file__).resolve().parents[1] / "transcripts"


def show(row):
    if row["type"] != "assistant":
        return json.dumps(row, ensure_ascii=False, indent=2)
    actor = "Subagent" if row.get("parent_tool_use_id") else "Main agent"
    message = row["message"]
    parts = [f"{actor} · {message['model']}"]
    for block in message["content"]:
        if block["type"] == "text":
            parts.append(block["text"])
        elif block["type"] == "tool_use":
            parts.append(block["name"])
            for key, value in block["input"].items():
                parts.append(f"{key}: {value}")
        else:
            parts.append(json.dumps(block, ensure_ascii=False))
    return "\n".join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=int, choices=range(1, 7))
    parser.add_argument("lines", nargs="*", type=int)
    parser.add_argument("--find", help="List matching line numbers and short excerpts")
    args = parser.parse_args()
    if bool(args.lines) == bool(args.find):
        parser.error("Specify one or more line numbers or a search phrase.")
    path, = TRANSCRIPTS.glob(f"{args.run:02d}-*.jsonl")
    pending = set(args.lines)
    found = 0
    with path.open(encoding="utf-8") as stream:
        for number, raw in enumerate(stream, 1):
            if number not in pending and not args.find:
                continue
            row = json.loads(raw)
            body = show(row)
            if args.find:
                pos = body.lower().find(args.find.lower())
                if pos < 0:
                    continue
                body = body[max(0, pos-75):pos+len(args.find)+100].replace("\n", " ")
            print(f"\n{path.name} · line {number} · {row.get('timestamp') or row.get('written_at', '')}")
            print(body)
            pending.discard(number)
            found += 1
    if pending:
        parser.error(f"Lines outside the transcript: {sorted(pending)}")
    if not found:
        parser.error("No match.")


if __name__ == "__main__":
    main()
