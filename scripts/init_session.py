#!/usr/bin/env python3
"""Create the session directory and session.json skeleton for interview-prep-coach.

Usage:
    python init_session.py --outdir <dir> --job "<job title>" --company "<company>" \
        --date YYYY-MM-DD [--template <path-to-report-template.html>]

Creates:
    <outdir>/                        session directory
    <outdir>/session.json            session state skeleton (UTF-8)
    <outdir>/面试准备-<job>-<date>.html   copy of the template with header placeholders filled

Safe: refuses to overwrite an existing session.json unless --force is passed.
Uses only the Python standard library.
"""
import argparse
import json
import os
import re
import shutil
import sys
from datetime import date, datetime

ILLEGAL = re.compile(r'[\\/:*?"<>|\r\n\t]')


def safe_name(s):
    return ILLEGAL.sub("_", (s or "").strip()).strip("._") or "未命名"


def today_str():
    return date.today().isoformat()


def days_left(interview_date):
    try:
        d = datetime.strptime(interview_date, "%Y-%m-%d").date()
        return max(0, (d - date.today()).days)
    except (ValueError, TypeError):
        return None


def build_session(job, company, interview_date, generated_date):
    return {
        "schema": "interview-prep-coach/session/v1",
        "job": {"title": job, "company": company},
        "dates": {
            "interview_date": interview_date,
            "generated_date": generated_date,
            "days_left": days_left(interview_date),
        },
        "profile": {},
        "job_brief": {},
        "gaps": [],
        "plan": [],
        "plan_meta": {},
        "training": [],
        "progress": {},
        "cheatsheet": {},
        "reviews": [],
        "integrity": {"injection_count": 0, "note": ""},
        "config": {"output_dir": "", "sync_to_ima": False, "language": "zh-CN"},
    }


def fill_template(template_path, out_path, job, company, interview_date, generated_date):
    with open(template_path, "r", encoding="utf-8") as f:
        html = f.read()
    left = days_left(interview_date)
    countdown = "剩余 %d 天" % left if left is not None else "日期待确认"
    repl = {
        "{{JOB_TITLE}}": job,
        "{{COMPANY}}": company,
        "{{INTERVIEW_DATE}}": interview_date,
        "{{DAYS_LEFT}}": countdown,
        "{{GENERATED_DATE}}": generated_date,
        "{{PROFILE_SUMMARY}}": "（待填充）",
        "{{JOB_SUMMARY}}": "（待填充）",
        "{{GAP_TABLE_ROWS}}": "<tr><td colspan='6'>（待填充）</td></tr>",
        "{{PLAN_TABLE_ROWS}}": "<tr><td colspan='6'>（待填充）</td></tr>",
        "{{INTEGRITY_NOTE}}": "无",
        "{{TRAINING_MODULES}}": "<p class='lead'>（待填充）</p>",
        "{{CHEATSHEET_GROUPS}}": "<p class='lead'>（待填充）</p>",
        "{{REVIEW_SECTION}}": "<p class='lead'>面试后触发复盘生成。</p>",
    }
    for k, v in repl.items():
        html = html.replace(k, v)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)


def main():
    ap = argparse.ArgumentParser(description="Initialize interview-prep-coach session.")
    ap.add_argument("--outdir", required=True, help="session output directory")
    ap.add_argument("--job", required=True, help="target job title")
    ap.add_argument("--company", default="", help="target company")
    ap.add_argument("--date", required=True, help="interview date YYYY-MM-DD")
    ap.add_argument("--template", default="", help="path to report-template.html")
    ap.add_argument("--force", action="store_true", help="overwrite existing session.json")
    args = ap.parse_args()

    try:
        datetime.strptime(args.date, "%Y-%m-%d")
    except ValueError:
        print("ERROR: --date must be YYYY-MM-DD", file=sys.stderr)
        sys.exit(2)

    outdir = os.path.abspath(args.outdir)
    os.makedirs(outdir, exist_ok=True)

    session_path = os.path.join(outdir, "session.json")
    if os.path.exists(session_path) and not args.force:
        print("ERROR: session.json already exists: %s (use --force to overwrite)" % session_path, file=sys.stderr)
        sys.exit(3)

    generated = today_str()
    session = build_session(args.job, args.company, args.date, generated)
    with open(session_path, "w", encoding="utf-8") as f:
        json.dump(session, f, ensure_ascii=False, indent=2)
    print("OK session.json ->", session_path)

    if args.template:
        if not os.path.isfile(args.template):
            print("WARNING: template not found, skip HTML: %s" % args.template, file=sys.stderr)
            return
        fname = "面试准备-%s-%s.html" % (safe_name(args.job), args.date.replace("-", ""))
        html_path = os.path.join(outdir, fname)
        fill_template(args.template, html_path, args.job, args.company, args.date, generated)
        print("OK html ->", html_path)


if __name__ == "__main__":
    main()
