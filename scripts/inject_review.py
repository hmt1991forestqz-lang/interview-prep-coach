#!/usr/bin/env python3
"""把面试复盘 HTML 片段注入主单页的「面试复盘」面板（#review）。

用法：
    python inject_review.py --main 面试准备-{岗位}-{日期}.html --fragment review-fragment.html

规则：复盘内容只在主单页里展示，不生成独立复盘文件。
脚本幂等：定位 <section class="panel" id="review"> 内第一个 <div class="review-block">，
按 div 嵌套配平找到它的闭合标签，把内部内容整体替换为 <h2>面试复盘</h2> + 片段。
不动主单页其它区块（含 embed_pack.py 注入的 <!--PACK:...--> 资料全文）。
"""
import argparse
import re
import sys


def find_review_inner(html: str):
    """返回 (start, end) —— #review 面板内 .review-block 的内容区间。"""
    m = re.search(r'<section[^>]*\bid="review"[^>]*>', html)
    if not m:
        raise SystemExit("找不到 <section ... id=\"review\">，请先按模板补回复盘页签与面板")
    sec_start = m.end()
    sec_end = html.find("</section>", sec_start)
    if sec_end == -1:
        raise SystemExit("#review 面板未闭合（找不到 </section>）")
    block = re.search(r'<div[^>]*\bclass="[^"]*\breview-block\b[^"]*"[^>]*>', html[sec_start:sec_end])
    if not block:
        raise SystemExit("#review 面板里找不到 .review-block 容器")
    inner_start = sec_start + block.end()
    # 按 div 嵌套配平找闭合
    depth = 1
    pos = inner_start
    tag_re = re.compile(r"<div\b[^>]*>|</div\s*>", re.I)
    while depth > 0:
        tm = tag_re.search(html, pos, sec_end)
        if not tm:
            raise SystemExit(".review-block 未闭合，请检查 HTML")
        if tm.group(0).lower().startswith("</"):
            depth -= 1
            if depth == 0:
                return inner_start, tm.start()
        else:
            # 自闭合不太可能在 div 上，但防御一下
            if not tm.group(0).rstrip().endswith("/>"):
                depth += 1
        pos = tm.end()
    raise SystemExit("unreachable")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--main", required=True, help="主单页 HTML 路径")
    ap.add_argument("--fragment", required=True, help="复盘片段 HTML（正文，不含外层 .review-block）")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    with open(args.main, "r", encoding="utf-8") as f:
        html = f.read()
    with open(args.fragment, "r", encoding="utf-8") as f:
        frag = f.read().strip()

    if frag.lstrip("<").lower().startswith("</div") or "review-block" in frag[:80]:
        raise SystemExit("片段不要带外层 .review-block 容器，只给 <h2>复盘…</h2> 之后的正文")

    start, end = find_review_inner(html)
    new_inner = "\n<h2>面试复盘</h2>\n" + frag + "\n    "
    out = html[:start] + new_inner + html[end:]

    # 校验：section / div 数量不变，pack 标记不变
    if html.count("<section") != out.count("<section") or html.count("</section>") != out.count("</section>"):
        raise SystemExit("替换后 section 数量变化，已中止（未写盘）")
    if html.count("<!--PACK:") != out.count("<!--PACK:"):
        raise SystemExit("替换影响到了内嵌资料全文区块，已中止（未写盘）")

    if args.dry_run:
        print("dry-run ok: review inner %d -> %d chars" % (end - start, len(new_inner)))
        return
    with open(args.main, "w", encoding="utf-8", newline="\n") as f:
        f.write(out)
    print("ok: injected review (%d chars) into %s" % (len(frag), args.main))


if __name__ == "__main__":
    main()
