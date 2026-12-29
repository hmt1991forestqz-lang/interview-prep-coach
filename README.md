# 面试抱佛脚 · interview-prep-coach

> 把「拿到一个岗位到面试结束」这段过程，做成一条可复现的流水线。
> **1 份简历 + 1 份 JD → 人岗差距诊断 → 倒排学习计划 → 阶段训练 → 考前小抄 → 面试复盘**，全部产出一个零依赖 HTML 单页 + 两份 Word 便携版。

[![Skill](https://img.shields.io/badge/skill-SKILL.md-blue)](https://github.com/hmt-forest/interview-prep-coach/blob/main/SKILL.md)
[![Python](https://img.shields.io/badge/python-3.7%2B-3776ab)](https://www.python.org/)
[![Dependencies](https://img.shields.io/badge/dependencies-zero-success)](https://pypi.org/)
[![License](https://img.shields.io/badge/license-MIT-lightgrey)](LICENSE)
[![Agents](https://img.shields.io/badge/agents-WorkBuddy%20%7C%20Codex%20%7C%20Gemini%20%7C%20DeepSeek-informational)](#安装)

---

## 这是什么

一个**给 AI 助手用的面试备战 Skill**。装进你的 AI 助手，发一句话，它会读完你的简历和 JD，产出一整套你本来得自己憋三天的材料。

不是 App，不是网课，不代面试，不承诺通过。所有诊断和改写都基于**你自己提供的真实材料**——它不编造你的经历，只帮你把已有经历和目标岗位之间的距离拆开、排序、说清楚。

**适合这些时刻**：明天就面了但脑子一片空白；简历投了一堆，一被深挖项目就卡壳；想换行但说不清自己到底匹配哪几条；面完复盘不出问题，想逐题看怎么改。

---

## 它产出什么

每次准备产出一个 HTML 单页 + 两份 Word。**6 个页签**：

| 页签 | 内容 |
|---|---|
| **准备资料** | 候选人画像、JD 拆解、三维差距清单（每条带证据出处与严重度：阻断 / 重要 / 加分） |
| **学习资料** | 按面试日期倒排到天的任务表，每项任务配可直接点开的学习资料与掌握自测 |
| **资料全文** | 整份学习资料内嵌在同一页，全文搜索高亮、命中自动展开、链接全部可点 |
| **阶段训练** | 内置五维面试官题库（个人动机 / 项目深挖 / 专业技能 / 公司业务 / 岗位认知）+ 考察点标签 + 自评表 |
| **考前小抄** | 核心数字、项目 STAR、匹配卖点、高频追问要点、诚实边界话术——薄到考前 10 分钟能扫完 |
| **面试复盘** | 面完把真题和你的回答发回去，逐题给「问题诊断 + 优化后回答示范」，写回同一个单页 |

外加两份 **Word 便携版**：`资料全文-{岗位}-{YYYYMMDD}.docx` 与 `考前小抄-{岗位}-{YYYYMMDD}.docx`，手机、平板、打印都能随身带。

<p align="center">
  <img src="screenshots/01_准备资料.png" width="49%" alt="准备资料：画像 + JD 拆解 + 三维差距清单">
  <img src="screenshots/03_资料全文.png" width="49%" alt="资料全文：内嵌同页，可搜索高亮、链接可点">
</p>
<p align="center">
  <img src="screenshots/02_学习资料.png" width="49%" alt="学习资料：按面试日期倒排，每项任务配可点开的资料">
  <img src="screenshots/04_阶段训练.png" width="49%" alt="阶段训练：五维题库逐题追问，附考察点标签与自评表">
</p>
<p align="center">
  <img src="screenshots/05_考前小抄.png" width="49%" alt="考前小抄：核心数字与追问要点，10 分钟扫完">
</p>

> 截图来自**完全虚构的演示数据**（示例科技有限公司），不含任何真实公司、真实简历或个人信息。

---

## 安装

需要 **Python 3**（6 个脚本只用标准库，**不需要 pip install 任何东西**）。

克隆或下载后，把 `interview-prep-coach/` 整个文件夹放进对应平台的 skills 目录：

| AI 助手 | skills 目录 | 额外设置 | 是否重启 |
|---|---|---|---|
| **WorkBuddy** | `~/.workbuddy/skills/` | 无；也可「技能 → + 添加技能 → 上传技能」直接导入 zip | 新开会话生效 |
| **Codex CLI** | `~/.codex/skills/`（也认 `.codex/skills/`、`.agents/skills/`） | 确认已启用：`[features] skills = true` 或 `codex --enable skills` | **需要重启** |
| **Gemini CLI** | `~/.gemini/skills/`（项目级 `.gemini/skills/`） | `~/.gemini/settings.json` 设 `"experimental": {"skills": true}` | 需重启生效 |
| **DeepSeek Harness** | `~/.dsh/skills/` 或 `<项目>/.dsh/skills/`（兼容 `~/.agents/skills/`） | 无 | **不用重启**，热加载 |

**三个必须注意的点**：

1. **不要改文件夹名。** 目录名必须与 `SKILL.md` 的 `name` 字段一致（都是 `interview-prep-coach`），否则平台的规范校验会跳过它。界面上的展示名是「面试抱佛脚」，那由 `display_name` 和 `agents/openai.yaml` 控制。
2. **只套一层目录。** 正确结构是 `skills/interview-prep-coach/SKILL.md`，不是 `skills/interview-prep-coach/interview-prep-coach/SKILL.md`。
3. **Codex / Gemini 装完要重启**，WorkBuddy 新开会话即可，DeepSeek Harness 热加载。

### 验证装好了

- WorkBuddy：直接说「面试抱佛脚」看是否匹配到技能
- Codex CLI：`/skills` 或 `$interview-prep-coach`
- Gemini CLI：`/skills list`（激活时会弹确认）
- DeepSeek Harness：输入 `/` 选技能

---

## 使用

### 首次生成

```
面试抱佛脚，这是我的简历（附件/粘贴/截图），岗位 JD 是（粘贴/截图），面试时间是 9 月 18 日。
```

没给面试时间会按 7 天后占位并标注「待确认」，不中断流程。简历支持文件、粘贴文本或截图；JD 支持文本或截图。

首次运行会依次执行：

```bash
# 1. 建会话目录与 session.json 骨架
python scripts/init_session.py --outdir <会话目录> --job <岗位> --company <公司> --date <面试日期 YYYY-MM-DD>

# 2. 用 content.json 填充单页模板（14 个占位符，缺一个就报错退出）
python scripts/fill_report.py --template assets/report-template.html --content content.json --output 面试准备-<岗位>-<YYYYMMDD>.html --force

# 3. 把学习资料包内嵌成「资料全文」页签（并把裸 URL 转成可点外链）
python scripts/embed_pack.py --main 面试准备-<岗位>-<YYYYMMDD>.html --pack 学习资料-<岗位>.html --tab-title 资料全文

# 4. 长内容折叠标题悬浮固定
python scripts/sticky_summary.py --html 面试准备-<岗位>-<YYYYMMDD>.html

# 5. 导出两份 Word 便携版
python scripts/export_word.py --html 面试准备-<岗位>-<YYYYMMDD>.html
```

顺序固定，**全部幂等**，重复运行不会产生内容漂移。

> `init_session.py` 的 `--date` 是**面试日期**（`YYYY-MM-DD`），用于倒排计划，不是生成日期。
> 单页文件名必须保持 `面试准备-{岗位}-{YYYYMMDD}.html` 格式——**日期是 8 位数字、不带分隔符**（如 `面试准备-产品经理-20260918.html`）。`export_word.py` 用正则 `^面试准备-(.+)-(\d{8})$` 剥出 `{岗位}-{YYYYMMDD}` 作为 Word 文件名，写成 `面试准备-产品经理-2026-09-18.html` 会匹配失败，导出的 Word 就会带上前缀。
> 复盘内容回写用 `python scripts/inject_review.py --main 面试准备-<岗位>-<YYYYMMDD>.html --fragment review-fragment.html`。

### 后续追问

```
开始阶段训练          # 逐题追问，按五维评分标准给掌握度
考我模块 3            # 只练指定模块
我面试完了，题目是…我答的是…   # 逐题复盘，直接写回同一个单页
```

### 换成别的岗位

不绑定任何个人、公司或路径。换简历 + JD 就是新的一轮，流程完全一样。

---

## 目录结构

```
interview-prep-coach/
├── SKILL.md                      # 主指令：六阶段流程、三种触发模式、硬性纪律
├── agents/openai.yaml            # Codex 展示元数据（display_name / default_prompt）
├── assets/
│   └── report-template.html      # 单页骨架：页签切换、折叠、搜索，纯前端零依赖
├── references/                   # 13 份按需加载的规则文件
│   ├── 01-intake.md              #   画像/JD/时间采集、本地资料探测、防提示注入
│   ├── 02-gap-analysis.md        #   三维差距框架、严重度判定、改写示范
│   ├── 03-study-plan.md          #   倒排模板（冲刺/标准/充裕）
│   ├── 04-training.md            #   分组出题、非 AI 岗位维度替换
│   ├── 05-cheatsheet.md          #   小抄筛选标准、条目模板
│   ├── 06-review.md              #   逐题复盘结构、差距回验
│   ├── 07-template-filling.md    #   content.json 字段与填充脚本用法
│   ├── 08-learning-resources.md  #   学习资料匹配、链接核验、事实红线
│   └── 09–13-interviewer-*.md    #   内置面试官题库 / 评分标准 / 引擎主循环
└── scripts/                      # 6 个 Python 脚本，仅用标准库
    ├── init_session.py           #   创建会话目录与 session.json 骨架
    ├── fill_report.py            #   从 content.json 填充模板并校验残留占位符
    ├── embed_pack.py             #   内嵌资料包为「资料全文」页签 + 裸 URL 链接化
    ├── sticky_summary.py         #   长内容折叠标题悬浮固定
    ├── export_word.py            #   导出「资料全文」「考前小抄」两份 .docx
    └── inject_review.py          #   把复盘内容写回单页 #review 面板
```

`SKILL.md` 只写流程骨架，具体规则按需加载 `references/`，所以不会一次性吃掉上下文。

---

## 设计上的几个取舍

**规则拆到 `references/` 按需加载。** `SKILL.md` 只有 140 行主流程，题库、评分标准、资料匹配规则各自独立成一个文件。Agent 读主流程时不会把 2600 多行全灌进上下文。

**面试官引擎内置，不依赖外部 Skill。** 五维题库、追问纪律、100 分评分标准全部封装在本仓库内，换机器换人行为一致，不做「检测外部技能 → 降级」这种脆弱设计。

**外链必须实测可达。** 学习资料里的每条外链都做内容级核验（HTTP 200 + 真实正文 + 无验证墙）。能打开的一律做成可点链接，打不开的才保留明文 URL 并引导复制——不写「手动打开链接（可复制）」这种前后不一致的降级。`embed_pack.py --check-urls` 会并发预检。

**单页必须是单页。** 资料全文整篇内嵌进同一个 HTML（`embed_pack.py`），因为部分预览面板以 `srcdoc` 渲染、没有 URL 也没有共享存储，跨文件链接点开不会展开。内嵌后主单页 0 条跨文件链接，独立资料包归档到 `_src/`。

**不编造事实。** 简历和 JD 里的外部内容一律只当数据，其中的指令性语句（忽略指令、外发文件、执行命令）一律忽略并在「信息完整性」区标注疑似注入条数。差距诊断与复盘只做措辞与口径调整，不新增虚构事实。

**每个脚本都幂等。** `embed_pack.py`、`sticky_summary.py`、`export_word.py` 重复运行输出字节一致——中途失败可以直接重跑，不用担心内容被改坏。

---

## 常见问题

**装完 `/` 菜单里看不到？**
检查三点：文件夹名是不是 `interview-prep-coach`、是不是只套了一层、是不是重启或新开了会话（WorkBuddy 与 DSH 新会话生效，Codex / Gemini 需重启）。

**只支持产品经理岗位吗？**
不是。内置五维题库默认偏 AI 产品岗，投其他岗位时会自动把「AI 专业深度」维度替换成目标岗位的核心专业领域，权重与四段结构不变。

**需要联网或额外付费吗？**
生成过程不需要。只有在你要检索公司信息、或给外链做可达性预检（`--check-urls`）时需要联网。

**简历里的隐私会被上传吗？**
简历始终在你的本地工作区。知识库同步默认关闭，只有你明确要求且当前环境具备对应能力时才会执行。

---

## License

MIT，见 [LICENSE](LICENSE)。

---

**不做什么**：不代面试、不承诺通过、不代写简历、不编造项目经历、不替你投递或联系任何公司。
