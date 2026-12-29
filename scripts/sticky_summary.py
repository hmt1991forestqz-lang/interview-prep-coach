#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""sticky_summary.py —— 给「展开内容超过一屏」的 details 标题行加悬浮固定。

交互效果：
  <details open> 的内容高度超过一屏可用高度时，该 details 的 <summary> 标题行
  固定在页面顶部（自动避让已 sticky 的 .tabs / .toolbar），滚动时可直接点击折叠；
  内容未超过一屏、或 details 折叠时，自动取消悬浮，不干扰短内容。

适用：面试准备主单页（embed_pack.py 内嵌「资料全文」之后运行一次；独立资料包仅作内嵌输入，不交付）。
幂等：重复运行只会替换 <!--STICKY:SUMMARY:START/END--> 区块，不会叠加。

用法：
  python scripts/sticky_summary.py --html 面试准备-xxx.html
"""
import argparse
import re
import sys

STICKY_CSS = """<style id="sticky-summary-css">
  details.sticky-head{overflow:visible!important}
  details.sticky-head>summary{position:sticky;top:var(--sticky-top,0px);z-index:8;border-bottom:1px solid var(--line,#e6e6e6);box-shadow:0 2px 10px rgba(0,0,0,.07)}
  @media print{details.sticky-head>summary{position:static;box-shadow:none}}
</style>"""

STICKY_JS = """<script id="sticky-summary-js">
(function(){
  var root=document.documentElement, raf=0;
  function measure(){
    raf=0;
    var bars=[], acc=0;
    document.querySelectorAll('.tabs,.toolbar').forEach(function(el){
      if(getComputedStyle(el).position!=='sticky') return;
      if(!el.getClientRects().length) return;
      var p=el.closest('.panel');
      if(p&&!p.classList.contains('active')) return;
      bars.push(el);
    });
    bars.forEach(function(b){
      var want=acc+'px';
      if(b.style.top!==want) b.style.top=want;
      acc+=Math.round(b.getBoundingClientRect().height);
    });
    root.style.setProperty('--sticky-top',acc+'px');
    var avail=window.innerHeight-acc-24;
    document.querySelectorAll('details').forEach(function(d){
      var on=false;
      if(d.open && d.querySelector(':scope > summary')){
        on=d.getBoundingClientRect().height>avail;
      }
      if(d.classList.contains('sticky-head')!==on) d.classList.toggle('sticky-head',on);
    });
  }
  function schedule(){ if(!raf) raf=requestAnimationFrame(measure); }
  document.addEventListener('toggle',schedule,true);
  document.addEventListener('click',schedule,true);
  document.addEventListener('input',schedule,true);
  window.addEventListener('resize',schedule);
  window.addEventListener('scroll',schedule,{passive:true});
  if(window.MutationObserver){
    var mo=new MutationObserver(schedule);
    mo.observe(document.body,{subtree:true,childList:true,attributes:true,attributeFilter:['open','class','style','id']});
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',schedule);
  else schedule();
  window.addEventListener('load',schedule);
})();
</script>"""


def main():
    ap = argparse.ArgumentParser(description="给展开内容超过一屏的 details 标题行加悬浮固定")
    ap.add_argument("--html", required=True, help="目标 HTML 文件路径")
    args = ap.parse_args()

    try:
        with open(args.html, encoding="utf-8") as f:
            html = f.read()
    except OSError as e:
        print("ERROR: 读取失败: %s" % e, file=sys.stderr)
        sys.exit(2)

    # 幂等清理（吸收前后换行，确保重复运行字节级一致）
    html = re.sub(r'\n*<style id="sticky-summary-css">.*?</style>\n*', "\n", html, flags=re.S)
    html = re.sub(r'\n*<!--STICKY:SUMMARY:START-->.*?<!--STICKY:SUMMARY:END-->\n*', "\n", html, flags=re.S)

    if "</head>" in html:
        html = html.replace("</head>", "\n" + STICKY_CSS + "\n</head>", 1)
    else:
        html = STICKY_CSS + html

    block = "\n<!--STICKY:SUMMARY:START-->\n" + STICKY_JS + "\n<!--STICKY:SUMMARY:END-->\n"
    if "</body>" in html:
        html = html.replace("</body>", block + "</body>", 1)
    else:
        html += block

    with open(args.html, "w", encoding="utf-8", newline="\n") as f:
        f.write(html)
    print("OK: sticky summary injected -> %s (%d chars)" % (args.html, len(html)))


if __name__ == "__main__":
    main()
