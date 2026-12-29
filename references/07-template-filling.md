# 07 · 模板填充规则

生成 HTML 单页时读取本文件。目标：用标准化脚本把内容填进 `assets/report-template.html`，不写一次性脚本。

## 1. 标准流程

1. 运行 `scripts/init_session.py` 创建会话目录、`session.json` 骨架与 HTML 初稿（初稿已填入 job/company/date 等头部占位符，其余为「待填充」）。
2. 把阶段 1-5 的内容整理成一个 `content.json`，放在会话目录下（文件名 `content.json`）。
3. 运行填充脚本：
   ```
   python <skill>/scripts/fill_report.py \
     --template <skill>/assets/report-template.html \
     --content <会话目录>/content.json \
     --output <会话目录>/面试准备-<岗位>-<日期>.html \
     --force
   ```
4. 脚本检查退出码：`0` 全部填满；`5` 有残留占位符（看 stderr 的 missing 列表补齐后重跑）；其他码按错误信息处理。
5. 呈现成品（环境支持预览面板则打开预览，否则给出文件路径）。

## 2. content.json 字段

键为占位符名，**不带大括号**（如 `JOB_TITLE`）；带大括号也能识别。值为字符串或 HTML 片段。

| 字段 | 内容 | 来源阶段 |
|------|------|----------|
| `JOB_TITLE` | 岗位名 | 阶段 1 |
| `COMPANY` | 公司名 | 阶段 1 |
| `INTERVIEW_DATE` | 日期，缺时用「YYYY-MM-DD（占位·待确认）」 | 阶段 1 |
| `DAYS_LEFT` | 倒计时，缺日期时写「按7天标准型排」 | 阶段 1/3 |
| `GENERATED_DATE` | 生成当天 YYYY-MM-DD | — |
| `PROFILE_SUMMARY` | 候选人画像 HTML 片段（`<ul><li>`） | 阶段 1 |
| `JOB_SUMMARY` | 岗位画像 HTML 片段（`<ul><li>`） | 阶段 1 |
| `GAP_TABLE_ROWS` | 差距清单 `<tr>` 行 | 阶段 2 |
| `PLAN_TABLE_ROWS` | 倒排任务 `<tr>` 行 | 阶段 3 |
| `LEARNING_RESOURCES` | 逐任务学习资料 `.res-card` 片段（每项任务必配可点击链接） | 阶段 3，见 `08-learning-resources.md` |
| `INTEGRITY_NOTE` | 信息完整性说明，无注入写「无」 | 全阶段 |
| `TRAINING_MODULES` | 训练模块 `<details>` 片段 | 阶段 4 |
| `CHEATSHEET_GROUPS` | 小抄分组 `<details>` 片段 | 阶段 5 |
| `REVIEW_SECTION` | 复盘区块，首次生成写「面试尚未进行…」占位；模式 C 用 `scripts/inject_review.py` 整体替换，不单独出复盘文件 | 阶段 6 |

## 3. HTML 片段结构（务必按模板类名写，否则样式/交互失效）

差距表行：
```
<tr><td>G1</td><td>技能</td><td>差距描述</td><td>证据原文</td>
<td><span class="sev block">阻断</span></td><td>补齐动作</td></tr>
```
严重度 class：`block`（阻断）/ `major`（重要）/ `bonus`（加分）。

训练模块：
```
<details class="module" open><summary>模块 1 · 领域认知</summary><div class="body">
  <div class="q-item" data-status="未练">
    <div class="q"><span class="num">1</span>题目文本</div>
    <div class="hint">思考框架：一句话提示</div>
    <div class="tags"><span class="tag">考察点</span><span class="tag status-未练">未练</span></div>
  </div>
</div></details>
```
`data-status` 取 `未练/掌握/待补`，供区块三筛选按钮用；状态变更时同步改 `status-XXX` 标签的文字与 class。**每道题的「已掌握 / 待补 / 未练」操作按钮由模板脚本在页面加载时自动注入 `.tags` 末尾，content.json 不要手写按钮**；按钮点击后同步更新 `data-status`、状态标签、顶部「已掌握 X / N」统计、当前筛选结果，并写入 `localStorage`（key 含路径+文档标题，`qid` 为 `M模块号-Q题号`），刷新不丢状态、打印时隐藏按钮。

学习资料卡：
```
<details class="res-card" open><summary>T1 · 任务名 <span class="tag">D-7~D-6 · G1</span></summary>
<div class="body"><p><b>核心速讲：</b>3-6 条要点</p>
<div class="res-links"><a href="..." target="_blank" rel="noopener"><span class="badge">官方</span>标题<span class="hint">来源/说明</span></a></div>
</div></details>
```
`.badge` 取 `官方/本地/论文/行业/完整资料`；长内容另存 `学习资料-{岗位}.html`（仅作内嵌输入）时先按 `学习资料-{岗位}.html#T1` 写链接，**填完主单页后立刻跑 `scripts/embed_pack.py`**：脚本会把这类链接改写成页内 `#T1` 并把资料包全文内嵌成「资料全文」页签（只留跨文件锚点在预览里点不开，见 `08-learning-resources.md` §3.3）；随后只对主单页跑一次 `scripts/sticky_summary.py`，让展开超一屏的标题行悬浮顶部，内嵌后的独立资料包归档到 `_src/` 或删除，不交付。

小抄分组：
```
<details class="cs-group" open><summary>A · 核心数字</summary><div class="body">
  <div class="cs-item" data-text="项目A 3.6w 项目 年收入700万"><span class="k">项目A</span> <span class="v">3.6w+项目，年收入400万→700万</span></div>
</div></details>
```
`data-text` 供搜索框实时过滤，填「关键词 + 别名/近义词」；搜索同时匹配 `data-text` 与条目的可见文本，两者缺一都会漏搜（规则见 `05-cheatsheet.md` §4）。

## 4. 常见坑

- **HTML 里的内容要转义**：候选人的经历文本若含 `<` `>` `&`，先转义再拼进片段，否则破坏 DOM。
- **不要留占位符在值里**：值里若出现 `{{XXX}}` 会被脚本当成新占位符处理（虽然不认得会保留），检查一遍。
- **content.json 用 UTF-8 写**：中文不要转义成 `\uXXXX`，脚本按原样读入。
- **复盘区块**：首次生成时填一段「面试尚未进行」的占位说明；模式 C 时用 `scripts/inject_review.py` 把复盘 HTML 片段直接替换进主单页 `#review` 面板（**不生成独立复盘文件**），并更新 `session.json` 的 `reviews`。
- **禁止跨目录相对链接**：预览服务只挂载单个 HTML 所在目录，`../../xxx.md` 实测 404。指向工作区其他目录的资料时，把内容内嵌进同目录资料包（`#REF-*`/`#L*` 锚点），再跑 `scripts/embed_pack.py` 把资料包内嵌进主单页成为「资料全文」页签，主单页链接最终全部是页内 `#锚点`（详见 `08-learning-resources.md` §3.3）。
- **不要手写完整 HTML**：只填 content.json，模板的样式与交互逻辑不要改。

## 5. 试跑验证过的用法

以某次完整试跑（医疗信息化方向产品岗）为例：7 条差距、10 项任务、4 训练模块、6 组小抄，全部通过上述流程填充，脚本报告 13/13 占位符填满、0 残留；后续迭代再加学习资料包（`embed_pack.py` 内嵌「资料全文」页签）与面试复盘（`inject_review.py` 写入 `#review`）。此路径可直接复用。
