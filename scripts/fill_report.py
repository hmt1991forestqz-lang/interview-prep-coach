#!/usr/bin/env python3
"""Fill report-template.html placeholders from a content JSON file.

This is the standardized replacement for ad-hoc one-off fill scripts.
It reads a content JSON whose keys are placeholder names (without braces)
and values are HTML fragments or strings, then writes the filled HTML.

Usage:
    python fill_report.py --template <template.html> \
        --content <content.json> --output <output.html> [--force]

content.json example:
{
  "JOB_TITLE": "高级产品经理",
  "COMPANY": "示例科技有限公司",
  "INTERVIEW_DATE": "2027-01-10",
  "DAYS_LEFT": "D-7",
  "GENERATED_DATE": "2027-01-03",
  "PROFILE_SUMMARY": "<ul><li>...</li></ul>",
  "JOB_SUMMARY": "<ul><li>...</li></ul>",
  "GAP_TABLE_ROWS": "<tr>...</tr>",
  "PLAN_TABLE_ROWS": "<tr>...</tr>",
  "INTEGRITY_NOTE": "无",
  "TRAINING_MODULES": "<details>...</details>",
  "CHEATSHEET_GROUPS": "<details>...</details>",
  "REVIEW_SECTION": "<p>...</p>"
}

Keys may optionally include the braces, e.g. "{{JOB_TITLE}}" — both forms work.
Missing keys are left as placeholders and reported on stderr (non-fatal).
Extra keys in the JSON are ignored.

Uses only the Python standard library.
"""
import argparse
import json
import os
import re
import sys

PLACEHOLDER = re.compile(r'\{\{([A-Z_]+)\}\}')


def normalize_key(k):
    return k.strip().strip('{}').strip()


def main():
    ap = argparse.ArgumentParser(description="Fill report-template.html placeholders.")
    ap.add_argument("--template", required=True, help="path to report-template.html")
    ap.add_argument("--content", required=True, help="path to content JSON")
    ap.add_argument("--output", required=True, help="output HTML path")
    ap.add_argument("--force", action="store_true", help="overwrite existing output")
    args = ap.parse_args()

    if not os.path.isfile(args.template):
        print("ERROR: template not found: %s" % args.template, file=sys.stderr)
        sys.exit(2)
    if not os.path.isfile(args.content):
        print("ERROR: content JSON not found: %s" % args.content, file=sys.stderr)
        sys.exit(2)
    if os.path.exists(args.output) and not args.force:
        print("ERROR: output exists: %s (use --force)" % args.output, file=sys.stderr)
        sys.exit(3)

    with open(args.content, "r", encoding="utf-8") as f:
        try:
            raw = json.load(f)
        except json.JSONDecodeError as e:
            print("ERROR: invalid JSON: %s" % e, file=sys.stderr)
            sys.exit(4)
    content = {normalize_key(k): str(v) for k, v in raw.items()}

    with open(args.template, "r", encoding="utf-8") as f:
        html = f.read()

    seen = set()
    def repl(m):
        key = m.group(1)
        seen.add(key)
        return content.get(key, m.group(0))

    filled = PLACEHOLDER.sub(repl, html)

    missing = [k for k in sorted(seen) if k not in content]
    if missing:
        print("WARNING: unfilled placeholders: %s" % ", ".join(missing), file=sys.stderr)

    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(filled)

    left = PLACEHOLDER.findall(filled)
    print("OK ->", args.output)
    print("filled %d/%d placeholder kinds; %d remaining" % (len(seen) - len(missing), len(seen), len(left)))
    if left:
        sys.exit(5)


if __name__ == "__main__":
    main()
