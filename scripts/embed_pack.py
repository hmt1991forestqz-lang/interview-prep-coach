#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""embed_pack.py —— 把独立「学习资料包」整篇内嵌进主单页，成为第 N 个页签（默认「资料全文」）。

为什么必须内嵌（2026-12-27 实测结论）：
  WorkBuddy 预览面板把每个 HTML 以 iframe srcdoc 渲染（location.pathname==='srcdoc'），
  没有 URL / hash；localStorage 被按「预览页签」分文件垫片（~/.workbuddy/html-preview-storage/<hex>.json）；
  点击跨文件 <a href="学习资料-xxx.html#T6"> 时面板新开预览页签并丢掉 #hash。
  => 任何跨文件锚点（hash / localStorage 桥 / sessionStorage / window.name）在预览里都必然失效。
  唯一可靠做法：资料全文与主单页同文档，链接改页内 #T6，点击=切页签+展开+定位。

用法：
  python embed_pack.py --main 面试准备-xxx.html --pack 学习资料-xxx.html
可选：
  --tab-title "资料全文"   --pack-id pack   --force(覆盖已存在，默认就是覆盖)

注意：独立资料包仅是内嵌输入，不作为交付物；内嵌成功后移到会话目录 _src/ 或删除，
      交付与 present_files 只给主单页，session.json 内链接同步写页内 #锚点。

做的事：
  1. 主单页里 href="学习资料-xxx.html#T6" 改写成 href="#T6"，并移除该 <a> 上的 target/rel
  2. 资料包 <style> 全部加 `#pack ` 前缀（body→#pack, *→#pack *）, 写成 <style id="pack-css">
  3. 资料包 <body> 内容包进 <section class="panel" id="pack">，内部 id="foot-date" 改名 pack-foot-date，
     指向主单页的链接（...面试准备-xxx.html#cheat）改页内 #cheat
  4. 注入 window.__packJump(id)：展开 details→清空搜索/筛选→扣 .tabs sticky 高度滚动→flash 高亮
  5. 注入全局点击分发器：页内 # 锚点 → 自动切到所属 .panel 的页签 → 跳到目标
  6. 标记 <!--PACK:START--> ... <!--PACK:END--> 与 <style id="pack-css"> 幂等，可重复运行
"""
import argparse
import re
import sys


def read(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def write(p, s):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(s)


# ---------- CSS ----------
def _blocks(css):
    out, i, n = [], 0, len(css)
    while i < n:
        while i < n and css[i] in " \t\r\n;":
            i += 1
        if i >= n:
            break
        j = i
        while j < n and css[j] not in "{;":
            j += 1
        if j >= n:
            break
        head = css[i:j].strip()
        if css[j] == ";":
            out.append((head, None))
            i = j + 1
            continue
        depth, k = 1, j + 1
        while k < n and depth > 0:
            if css[k] == "{":
                depth += 1
            elif css[k] == "}":
                depth -= 1
            k += 1
        out.append((head, css[j + 1:k - 1]))
        i = k
    return out


def prefix_css(css, scope="#pack"):
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    chunks = []
    for head, body in _blocks(css):
        if body is None:
            chunks.append(head + ";")
            continue
        if head.startswith("@media") or head.startswith("@supports"):
            chunks.append(head + "{" + prefix_css(body, scope) + "}")
            continue
        if head.startswith("@keyframes") or head.startswith("@-webkit-keyframes") or head.startswith("@font-face"):
            chunks.append(head + "{" + body + "}")
            continue
        sels = []
        for s in head.split(","):
            s = s.strip()
            if not s:
                continue
            if s == ":root" or s == "html":
                sels.append(s)
            elif s == "body":
                sels.append(scope)
            elif s == "*":
                sels.append(scope + " *")
            elif s.startswith(scope):
                sels.append(s)
            else:
                sels.append(scope + " " + s)
        chunks.append(",".join(sels) + "{" + body + "}")
    return "\n".join(chunks)


# ---------- 链接改写 ----------
def rewrite_links(html, pack_name, any_html=False):
    def fix(m):
        tag = m.group(0)
        mm = re.search(r'href=([\'"])(.*?)\1', tag)
        if not mm:
            return tag
        href = mm.group(2)
        base = href.split("#")[0].split("/")[-1]
        if "#" not in href:
            return tag
        ok = (base == pack_name) if not any_html else base.lower().endswith(".html")
        if not ok:
            return tag
        new = "#" + href.split("#", 1)[1]
        tag = tag.replace(mm.group(0), 'href="%s"' % new)
        tag = re.sub(r"\s+target=([\'\"])_blank\1", "", tag)
        tag = re.sub(r"\s+rel=([\'\"])noopener\1", "", tag)
        return tag
    return re.sub(r"<a\b[^>]*>", fix, html, flags=re.I)


PACK_SCRIPT = r"""<script id="pack-script">
(function(){
  var root=document.getElementById('pack');
  if(!root) return;
  function all(sel){return Array.prototype.slice.call(root.querySelectorAll(sel));}
  var q=root.querySelector('#q');
  var phase='all';
  function applyFilter(){
    var kw=q?q.value.trim().toLowerCase():'';
    all('.task[data-phase]').forEach(function(t){
      var okPhase=(phase==='all'||t.dataset.phase===phase);
      var okKw=!kw||t.textContent.toLowerCase().indexOf(kw)>-1;
      t.style.display=(okPhase&&okKw)?'':'none';
    });
  }
  if(q){q.addEventListener('input',applyFilter);}
  all('.filter[data-phase]').forEach(function(b){
    b.addEventListener('click',function(){
      phase=b.dataset.phase;
      all('.filter[data-phase]').forEach(function(x){x.classList.toggle('on',x.dataset.phase===phase);});
      applyFilter();
    });
  });
  var ex=root.querySelector('#expand-all');
  if(ex){
    ex.addEventListener('click',function(){
      var tasks=all('.task');
      var allClosed=tasks.every(function(t){return !t.open;});
      tasks.forEach(function(t){t.open=allClosed;});
      ex.textContent=allClosed?'全部收起':'全部展开';
    });
  }
  var fd=root.querySelector('#pack-foot-date');
  if(fd){fd.textContent=new Date().toLocaleDateString('zh-CN');}
  window.__packJump=function(id){
    var el=document.getElementById(id);
    if(!el||!root.contains(el)) return false;
    if(el.tagName==='DETAILS') el.open=true;
    var p=el.parentElement;
    while(p){ if(p.tagName==='DETAILS') p.open=true; p=p.parentElement; }
    if(el.style.display==='none'||el.getClientRects().length===0){
      if(q){q.value='';}
      phase='all';
      all('.filter[data-phase]').forEach(function(x){x.classList.toggle('on',x.dataset.phase==='all');});
      applyFilter();
    }
    function go(){
      var tabs=document.querySelector('.tabs');
      var off=(tabs?tabs.getBoundingClientRect().height:0)+16;
      var y=el.getBoundingClientRect().top+window.scrollY-off;
      window.scrollTo({top:Math.max(0,y),behavior:'smooth'});
      el.classList.add('flash-line');
      var box=el.closest('.task');
      if(box) box.classList.add('flash');
      setTimeout(function(){el.classList.remove('flash-line'); if(box) box.classList.remove('flash');},2400);
    }
    setTimeout(go,70);
    return true;
  };
})();
</script>"""

BRIDGE_SCRIPT = r"""<script id="pack-bridge">
(function(){
  function jump(raw){
    var id;
    try{id=decodeURIComponent(raw);}catch(err){id=raw;}
    var el=document.getElementById(id);
    if(!el) return false;
    var panel=el.closest?el.closest('.panel'):null;
    if(panel&&!panel.classList.contains('active')){
      var tab=document.querySelector('.tab[data-panel="'+panel.id+'"]');
      if(tab) tab.click();
    }
    if(panel&&panel.id==='pack'&&window.__packJump){ window.__packJump(id); return true; }
    if(el.tagName==='DETAILS') el.open=true;
    var p=el.parentElement;
    while(p){ if(p.tagName==='DETAILS') p.open=true; p=p.parentElement; }
    setTimeout(function(){
      var tabs=document.querySelector('.tabs');
      var off=(tabs?tabs.getBoundingClientRect().height:0)+16;
      var y=el.getBoundingClientRect().top+window.scrollY-off;
      window.scrollTo({top:Math.max(0,y),behavior:'smooth'});
      el.classList.add('flash-line');
      setTimeout(function(){el.classList.remove('flash-line');},2400);
    },80);
    return true;
  }
  window.__ipcJump=jump;
  document.addEventListener('click',function(e){
    var t=e.target;
    var a=(t&&t.closest)?t.closest('a[href^="#"]'):null;
    if(!a) return;
    var href=a.getAttribute('href')||'';
    if(href.length<2) return;
    if(jump(href.slice(1))) e.preventDefault();
  });
  var h=decodeURIComponent((location.hash||'').replace(/^#/,''));
  if(h) jump(h);
})();
</script>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--main", required=True)
    ap.add_argument("--pack", required=True)
    ap.add_argument("--tab-title", default="资料全文")
    ap.add_argument("--pack-id", default="pack")
    args = ap.parse_args()

    main_html = read(args.main)
    pack_html = read(args.pack)
    pack_name = args.pack.replace("\\", "/").split("/")[-1]
    main_name = args.main.replace("\\", "/").split("/")[-1]
    pid = args.pack_id
    scope = "#" + pid

    # 1) pack css
    m = re.search(r"<style[^>]*>(.*?)</style>", pack_html, re.S)
    if not m:
        print("ERROR: 资料包里没有 <style>", file=sys.stderr)
        sys.exit(2)
    pack_css = prefix_css(m.group(1), scope)
    pack_css += "\n%s .wrap{padding:6px 2px 44px}\n%s .flash-line{outline:2px solid var(--fg);outline-offset:4px;border-radius:2px}\n" % (scope, scope)

    # 2) pack body
    b0 = pack_html.find("<body")
    b0 = pack_html.find(">", b0) + 1
    s_last = pack_html.rfind("<script")
    if s_last == -1:
        s_last = pack_html.rfind("</body>")
    body = pack_html[b0:s_last]
    body = body.rstrip()
    if body.endswith("</body>"):
        body = body[: -len("</body>")].rstrip()
    body = rewrite_links(body, pack_name, any_html=True)
    body = re.sub(r'id=([\'"])foot-date\1', 'id="pack-foot-date"', body)

    # 3) strip old injections from main
    main_html = re.sub(r"\n?<!--PACK:START-->.*?<!--PACK:END-->\n?", "\n", main_html, flags=re.S)
    main_html = re.sub(r"\n?<!--PACK:PANEL:START-->.*?<!--PACK:PANEL:END-->\n?", "\n", main_html, flags=re.S)
    main_html = re.sub(r"\n?<!--PACK:SCRIPT:START-->.*?<!--PACK:SCRIPT:END-->\n?", "\n", main_html, flags=re.S)
    main_html = re.sub(r"\n?<style id=\"pack-css\">.*?</style>\n?", "\n", main_html, flags=re.S)
    main_html = re.sub(r"\s*<button class=\"tab\"[^>]*data-panel=\"%s\"[^>]*>[^<]*</button>" % re.escape(pid), "", main_html)

    # 4) rewrite main links -> in-page anchors
    main_html = rewrite_links(main_html, pack_name)

    # 5) inject tab button after last tab button
    tabs = list(re.finditer(r"<button class=\"tab\"[^>]*>[^<]*</button>", main_html))
    if not tabs:
        print("ERROR: 主单页里找不到 .tab 按钮", file=sys.stderr)
        sys.exit(3)
    pos = tabs[-1].end()
    main_html = main_html[:pos] + '\n    <button class="tab" data-panel="%s">%s</button>' % (pid, args.tab_title) + main_html[pos:]

    # 6) inject style + panel block
    style_tag = '\n<style id="pack-css">\n%s\n</style>\n' % pack_css
    if "</head>" in main_html:
        main_html = main_html.replace("</head>", style_tag + "</head>", 1)
    else:
        main_html = style_tag + main_html

    panel_block = (
        "\n<!--PACK:PANEL:START-->\n"
        '<section class="panel" id="%s">\n%s\n</section>\n'
        '<!--PACK:PANEL:END-->\n' % (pid, body)
    )
    fi = main_html.find("<footer")
    if fi != -1:
        main_html = main_html[:fi] + panel_block + "\n  " + main_html[fi:]
    else:
        main_html = main_html.replace("</body>", panel_block + "</body>", 1)

    script_block = (
        "\n<!--PACK:SCRIPT:START-->\n" + PACK_SCRIPT + "\n" + BRIDGE_SCRIPT
        + "\n<!--PACK:SCRIPT:END-->\n"
    )
    main_html = main_html.replace("</body>", script_block + "</body>", 1)

    write(args.main, main_html)
    print("OK: embedded %s into %s as #%s (tab: %s)" % (pack_name, main_name, pid, args.tab_title))
    print("   main size: %d chars" % len(main_html))


if __name__ == "__main__":
    main()
