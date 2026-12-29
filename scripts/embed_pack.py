#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""embed_pack.py —— 把独立「学习资料包」整篇内嵌进主单页，成为第 N 个页签（默认「资料全文」）。

为什么必须内嵌（2026-12-27 实测结论）：
  部分预览面板（如 WorkBuddy）把每个 HTML 以 iframe srcdoc 渲染（location.pathname==='srcdoc'），
  没有 URL / hash；localStorage 可能被按「预览页签」隔离垫片；
  点击跨文件 <a href="学习资料-xxx.html#T6"> 时面板新开预览页签并丢掉 #hash。
  => 任何跨文件锚点（hash / localStorage 桥 / sessionStorage / window.name）在预览里都必然失效。
  唯一可靠做法：资料全文与主单页同文档，链接改页内 #T6，点击=切页签+展开+定位。

用法：
  python embed_pack.py --main 面试准备-xxx.html --pack 学习资料-xxx.html
可选：
  --tab-title "资料全文"   --pack-id pack   --force(覆盖已存在，默认就是覆盖)

注意：独立资料包仅是内嵌输入，不作为交付物；内嵌成功后移到会话目录 _src/ 或删除，
      交付只给主单页（支持预览面板时打开预览），session.json 内链接同步写页内 #锚点。

做的事：
  0. 「资料全文」tab 与 panel 均插在「学习资料」（#learn）之后、「阶段训练」（#train）之前
  1. 主单页里 href="学习资料-xxx.html#T6" 改写成 href="#T6"，并移除该 <a> 上的 target/rel
  2. 资料包 <style> 全部加 `#pack ` 前缀（body→#pack, *→#pack *）, 写成 <style id="pack-css">
  3. 资料包 <body> 内容包进 <section class="panel" id="pack">，内部 id="foot-date" 改名 pack-foot-date，
     指向主单页的链接（...面试准备-xxx.html#cheat）改页内 #cheat
  4. 注入 window.__packJump(id)：展开 details→清空搜索/筛选/高亮→扣 .tabs sticky 高度滚动→flash 高亮
  4b. 去掉资料包自带 <header>（岗位/公司/日期与主单页顶部 header 重复），
      搜索参照考前小抄：全文匹配、关键词高亮、命中项自动展开、命中数/无结果提示、阶段筛选不隐藏附录
  4c. 裸 URL 自动链接化：正文/附录/摘录里的纯文本 https?:// 一律转成可点外链；
      仅 --check-urls 预检判为不可达的 URL 保留明文并提示「复制到浏览器访问」
  5. 注入全局点击分发器：页内 # 锚点 → 自动切到所属 .panel 的页签 → 跳到目标
  6. 标记 <!--PACK:START--> ... <!--PACK:END--> 与 <style id="pack-css"> 幂等，可重复运行
"""
import argparse
import html
import re
import ssl
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor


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


URL_RE = re.compile(r"https?://[^\s<>\"'）)]+")
TRAILING = ".,;:，。；：、）)》」』"


def check_urls(urls, timeout=10, workers=10):
    """并发预检 URL 可达性；只把明确 2xx/3xx 的判为可达，异常/超时/非 2xx 判为不可达。"""
    ctx = ssl._create_unverified_context()
    ua = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
          "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36")

    def one(u):
        for method in ("HEAD", "GET"):
            try:
                req = urllib.request.Request(u, method=method, headers={
                    "User-Agent": ua, "Accept": "text/html,application/xhtml+xml,application/pdf,*/*"})
                with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                    if 200 <= r.status < 400:
                        return u, True
            except Exception:
                pass
        return u, False

    with ThreadPoolExecutor(max_workers=workers) as ex:
        return dict(ex.map(one, sorted(set(urls))))


def linkify_urls(fragment, dead_urls=None):
    """只处理 HTML 文本节点里的裸 URL，不碰 <a>/<script>/<style> 内部，不破坏 id/href。

    可达（或不做预检）→ <a target="_blank" rel="noopener noreferrer">；
    预检判为不可达 → 保留明文 URL + 「复制到浏览器访问」提示。
    """
    dead_urls = dead_urls or set()
    in_a = 0
    in_raw = False
    in_fallback = False

    def repl_text(t):
        if in_a or in_raw or in_fallback:
            return t
        t = t.replace("手动打开链接（可复制）：", "原文链接：")
        out, pos = [], 0
        for m in URL_RE.finditer(t):
            raw = m.group(0)
            clean = raw.rstrip(TRAILING)
            if not clean:
                continue
            tail = raw[len(clean):]
            dec = html.unescape(clean)
            out.append(t[pos:m.start()])
            if dec in dead_urls:
                out.append('<span class="pk-url-raw">%s</span>'
                           '<span class="pk-url-note">（当前无法直接打开，请复制到浏览器访问）</span>' % clean)
            else:
                out.append('<a href="%s" target="_blank" rel="noopener noreferrer">%s</a>'
                           % (html.escape(dec, quote=True), clean))
            out.append(tail)
            pos = m.end()
        out.append(t[pos:])
        return "".join(out)

    parts = re.split(r"(<[^>]+>)", fragment)
    res = []
    for p in parts:
        if p.startswith("<"):
            low = p.lower()
            if re.match(r"<script\b|<style\b", low):
                in_raw = True
            elif re.match(r"</script\b|</style\b", low):
                in_raw = False
            elif re.match(r"<a\b", low):
                in_a += 1
            elif re.match(r"</a\b", low):
                in_a = max(0, in_a - 1)
            if 'class="pk-url-raw"' in low:
                in_fallback = True
            elif in_fallback and low.startswith("</span"):
                in_fallback = False
            res.append(p)
        else:
            res.append(repl_text(p))
    return "".join(res)


PACK_SCRIPT = r"""<script id="pack-script">
(function(){
  var root=document.getElementById('pack');
  if(!root) return;
  function all(sel){return Array.prototype.slice.call(root.querySelectorAll(sel));}
  var q=root.querySelector('#q');
  if(q) q.placeholder='搜索全文：任务、术语、链接、附录…';
  var phase='all';
  var units=all('details.task');
  var origOpen=units.map(function(u){return u.open;});
  var tip=document.createElement('span');
  tip.className='pk-tip';
  tip.style.display='none';
  if(q&&q.parentNode) q.parentNode.appendChild(tip);

  // 关键词高亮：只替换文本节点，保留 id / href / 事件，清空时还原并 normalize
  function clearMarks(){
    var ms=root.querySelectorAll('mark.pk-hit');
    var parents=[];
    for(var i=ms.length-1;i>=0;i--){
      var m=ms[i], p=m.parentNode;
      while(m.firstChild) p.insertBefore(m.firstChild,m);
      p.removeChild(m);
      if(parents.indexOf(p)<0) parents.push(p);
    }
    parents.forEach(function(p){p.normalize();});
  }
  function markText(low){
    var w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT,{
      acceptNode:function(n){
        if(!n.nodeValue||!n.nodeValue.toLowerCase().includes(low)) return NodeFilter.FILTER_REJECT;
        var p=n.parentElement;
        if(!p||p.closest('.toolbar,script,style,mark')) return NodeFilter.FILTER_REJECT;
        return NodeFilter.FILTER_ACCEPT;
      }
    });
    var nodes=[], n;
    while((n=w.nextNode())) nodes.push(n);
    nodes.forEach(function(node){
      var t=node.nodeValue, lt=t.toLowerCase(), pos=0, idx;
      var frag=document.createDocumentFragment();
      while((idx=lt.indexOf(low,pos))>-1){
        if(idx>pos) frag.appendChild(document.createTextNode(t.slice(pos,idx)));
        var mk=document.createElement('mark');
        mk.className='pk-hit';
        mk.textContent=t.slice(idx,idx+low.length);
        frag.appendChild(mk);
        pos=idx+low.length;
      }
      if(pos<t.length) frag.appendChild(document.createTextNode(t.slice(pos)));
      node.parentNode.replaceChild(frag,node);
    });
  }
  // 参照考前小抄：全文匹配 + 命中项自动展开 + 命中数/无结果提示 + 阶段筛选不隐藏附录
  function apply(){
    clearMarks();
    var kw=q?q.value.trim():'', low=kw.toLowerCase(), hits=0;
    if(kw) markText(low);
    units.forEach(function(u,i){
      var okPhase=(phase==='all'||!u.dataset.phase||u.dataset.phase===phase);
      var okKw=!kw||((u.dataset.text||'')+' '+u.textContent).toLowerCase().indexOf(low)>-1;
      var show=okPhase&&okKw;
      u.style.display=show?'':'none';
      if(!kw) u.open=origOpen[i];
      else if(show&&okKw) u.open=true;
      if(kw&&show&&okKw) hits++;
    });
    if(!kw){ tip.textContent=''; tip.style.display='none'; }
    else { tip.style.display=''; tip.textContent=hits?('命中 '+hits+' 项'):'无匹配，换个词试试'; }
  }
  function reset(){
    if(q) q.value='';
    phase='all';
    all('.filter[data-phase]').forEach(function(x){x.classList.toggle('on',x.dataset.phase==='all');});
    apply();
  }
  if(q) q.addEventListener('input',apply);
  all('.filter[data-phase]').forEach(function(b){
    b.addEventListener('click',function(){
      phase=b.dataset.phase;
      all('.filter[data-phase]').forEach(function(x){x.classList.toggle('on',x.dataset.phase===phase);});
      apply();
    });
  });
  var ex=root.querySelector('#expand-all');
  if(ex){
    ex.addEventListener('click',function(){
      var tasks=all('.task').filter(function(t){return t.style.display!=='none';});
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
    if(el.style.display==='none'||el.getClientRects().length===0) reset();
    if(el.tagName==='DETAILS') el.open=true;
    var p=el.parentElement;
    while(p){ if(p.tagName==='DETAILS') p.open=true; p=p.parentElement; }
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
    ap.add_argument("--check-urls", action="store_true",
                    help="联网预检裸 URL；仅判为不可达的保留明文并提示复制到浏览器打开")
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
    pack_css += (
        "\n%s .wrap{padding:6px 2px 44px}\n"
        "%s .flash-line{outline:2px solid var(--fg);outline-offset:4px;border-radius:2px}\n"
        "%s mark.pk-hit{background:#fff2a8;color:inherit}\n"
        "%s .pk-tip{display:inline-block;font-size:12px;color:var(--muted);margin-left:6px;white-space:nowrap}\n"
        "%s .pk-url-raw{word-break:break-all;font-family:monospace;font-size:11.5px}\n"
        "%s .pk-url-note{display:inline-block;font-size:11.5px;color:var(--muted);margin-left:4px}\n"
    ) % (scope, scope, scope, scope, scope, scope)

    # 2) pack body
    b0 = pack_html.find("<body")
    if b0 == -1:
        print("ERROR: 资料包里找不到 <body>，它必须是完整 HTML 文档（不能只给片段）", file=sys.stderr)
        sys.exit(4)
    b0 = pack_html.find(">", b0) + 1
    s_last = pack_html.rfind("<script")
    if s_last == -1:
        s_last = pack_html.rfind("</body>")
    if s_last == -1:
        print("ERROR: 资料包里找不到 </body> 或 <script>，无法定位正文结束位置", file=sys.stderr)
        sys.exit(4)
    body = pack_html[b0:s_last]
    body = body.rstrip()
    if body.endswith("</body>"):
        body = body[: -len("</body>")].rstrip()
    if not body.strip():
        print("ERROR: 从资料包里提取到的正文是空的，拒绝生成空面板", file=sys.stderr)
        sys.exit(4)
    body = rewrite_links(body, pack_name, any_html=True)
    body = re.sub(r'id=([\'"])foot-date\1', 'id="pack-foot-date"', body)
    # 去掉资料包自带标题块：岗位/公司/日期与主单页顶部 header 完全重复
    body = re.sub(r"\s*<header\b[^>]*>.*?</header>\s*", "\n", body, count=1, flags=re.S | re.I)
    # 资料包若被 sticky_summary.py 处理过，清掉残留标记/CSS：
    # 否则半截 <!--STICKY:SUMMARY:START--> 会让主单页重跑 sticky_summary.py 时
    # 误删从该标记到主单页 STICKY:END 之间的全部区块（train/cheat/review）
    body = re.sub(r"\s*<!--STICKY:SUMMARY:START-->.*?<!--STICKY:SUMMARY:END-->\s*", "\n", body, flags=re.S)
    body = re.sub(r"\s*<!--STICKY:SUMMARY:(?:START|END)-->\s*", "\n", body)
    body = re.sub(r"\n*<style id=\"sticky-summary-css\">.*?</style>\n*", "\n", body, flags=re.S)

    # 2b) 裸 URL 自动链接化（可选联网预检，不可达才保留复制引导）
    dead_urls = set()
    if args.check_urls:
        raw_urls = [html.unescape(u.rstrip(TRAILING)) for u in URL_RE.findall(body)]
        alive = check_urls(raw_urls)
        dead_urls = {u for u, ok in alive.items() if not ok}
        print("   URL check: %d ok, %d unreachable" % (len(alive) - len(dead_urls), len(dead_urls)))
    body = linkify_urls(body, dead_urls)

    # 3) strip old injections from main
    main_html = re.sub(r"\n*<!--PACK:START-->.*?<!--PACK:END-->\n*", "\n", main_html, flags=re.S)
    main_html = re.sub(r"\n*<!--PACK:PANEL:START-->.*?<!--PACK:PANEL:END-->\n*", "\n", main_html, flags=re.S)
    main_html = re.sub(r"\n*<!--PACK:SCRIPT:START-->.*?<!--PACK:SCRIPT:END-->\n*", "\n", main_html, flags=re.S)
    main_html = re.sub(r"\n*<style id=\"pack-css\">.*?</style>\n*", "\n", main_html, flags=re.S)
    main_html = re.sub(r"\s*<button class=\"tab\"[^>]*data-panel=\"%s\"[^>]*>[^<]*</button>" % re.escape(pid), "", main_html)

    # 4) rewrite main links -> in-page anchors
    main_html = rewrite_links(main_html, pack_name)

    # 5) inject tab button right after 「学习资料」(#learn), fallback to last tab
    tabs = list(re.finditer(r"<button class=\"tab\"[^>]*>[^<]*</button>", main_html))
    if not tabs:
        print("ERROR: 主单页里找不到 .tab 按钮", file=sys.stderr)
        sys.exit(3)
    anchor = next((t for t in tabs if 'data-panel="learn"' in t.group(0)), None)
    pos = (anchor or tabs[-1]).end()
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
    tn = re.search(r'\s*<section\b[^>]*\bid="train"[^>]*>', main_html)
    if tn:
        # 与 tab 顺序一致：资料全文排在 #learn 之后、#train 之前（打印顺序也一致）
        main_html = main_html[:tn.start()] + panel_block + main_html[tn.start():]
    else:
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
