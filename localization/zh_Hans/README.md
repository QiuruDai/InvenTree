# InvenTree 简体中文本地翻译优化方案

- 维护分支：`i18n/zh-hans-local`（基于 `stable` = InvenTree 1.7.8，基线提交 `9a6029a04`）
- 范围：**仅本地自用**，只改简体中文（`zh_Hans`）译文；暂不提交上游
- 最后更新：2026-12-29

本分支只做翻译相关改动：两个 `zh_Hans` PO 文件 + 本目录（`localization/zh_Hans/`）下的术语表、覆盖表、工具与文档。**不修改任何业务代码、模型、迁移、前端组件。**

---

## 1. 目标与非目标

**目标**

1. 持续优化 InvenTree 核心前端 / 后端的简体中文译文，本地自用更顺手。
2. 用「术语表 + 覆盖表 + 脚本」管理改动，不手工维护上万行 PO，改动可审计、可回滚。
3. InvenTree 版本升级时不手工解 PO 冲突：**以覆盖表为准，在新版 PO 上重新套用**。

**非目标**

- 不处理 `zh_Hant` / 其他语言。
- 不改英文源字符串（`msgid`），那属于源码改动，需要另开分支。
- 暂不向上游提 PR（见 [§9 上游化备忘](#9-上游化备忘暂不做)）。
- 本分支不运行 `makemessages` / `lingui extract`（会重提取并重写所有语言文件，产生大量无关 diff）。

---

## 2. 分支与资产布局

| 路径 | 作用 |
|---|---|
| `src/frontend/src/locales/zh_Hans/messages.po` | 前端简体中文目录（Lingui，由 `apply` 自动改写） |
| `src/backend/InvenTree/locale/zh_Hans/LC_MESSAGES/django.po` | 后端简体中文目录（Django gettext，由 `apply` 自动改写） |
| `localization/zh_Hans/README.md` | 本方案文档 |
| `localization/zh_Hans/glossary.tsv` | 术语表数据源（人工/脚本编辑） |
| `localization/zh_Hans/glossary.html` | 术语表审阅批注页（由 `glossary.tsv` 生成，自包含离线可用） |
| `localization/zh_Hans/overrides.tsv` | 覆盖表：`msgid → 最终译文`（本地改动的唯一权威来源；1186 条已全部确认并 apply 到 PO） |
| `localization/zh_Hans/translation_review.html` | 译文待确认审阅页（2026-12-25 的 9 项已全部确认，作为历史记录保留；后续如有新待确认项再生成） |
| `localization/zh_Hans/reviews/` | 审阅归档：术语表审阅 JSON、全量译文提案 `translation-proposals-2026-12-25.json`（1186 条，全部 applied）、待确认子集 `translation-pending-review-2026-12-25.json`（status=confirmed） |
| `localization/zh_Hans/tools/zh_overrides.py` | 覆盖表 ↔ PO 工具（`check` / `apply` / `export` / `stats`） |
| `localization/zh_Hans/tools/build_glossary_html.py` | `glossary.tsv → glossary.html` 生成脚本 |
| `localization/zh_Hans/tools/build_translation_review.py` | 译文提案 JSON → `translation_review.html` 生成脚本 |

生成产物不入库（已在 `.gitignore`）：`src/frontend/src/locales/zh_Hans/messages.ts`、`src/backend/InvenTree/locale/zh_Hans/LC_MESSAGES/django.mo`。

---

## 3. 翻译机制回顾

| | 前端 | 后端 |
|---|---|---|
| 源文件 | `src/frontend/src/locales/zh_Hans/messages.po` | `src/backend/InvenTree/locale/zh_Hans/LC_MESSAGES/django.po` |
| 引擎 | Lingui v5（`.linguirc` 的 catalog 配置） | Django gettext |
| 覆盖内容 | React 页面：`t` 宏 / `<Trans>` | Python `_()`、模型 verbose_name、状态枚举、通知/邮件、API 错误、Django admin、报告模板 |
| 编译产物 | `messages.ts`（`yarn compile` / `lingui compile --typescript`） | `django.mo`（`manage.py compilemessages`） |
| 语言代码 | 目录 `zh_Hans`；选择列表键 `zh_Hans` | `LANGUAGES` 里是 `zh-hans`，Django 映射到 `zh_Hans` 目录 |

- 语言切换：前端 `LanguageContext` 动态加载 `locales/zh_Hans/messages.ts`，同时把 `Accept-Language: zh-hans` 发给后端；后端据此加载 `django.mo`。
- 状态枚举（如 `Pending`、`Placed`、`Shipped`）只在后端 Python 定义并翻译，API 按 `Accept-Language` 返回，前端没有对应条目是正常的。
- 当前基线进度（`zh_overrides.py stats`，2026-12-25）：
  - 前端：共 2544 条，已译 2294，未译 250
  - 后端：共 2670 条，已译 2510，未译 160
- 中文两个 PO 都**没有** `msgctxt` 和复数形式（`nplurals=1`）：同一英文 `msgid` 全站只有一个译文，多语境只能取通用译法。
- 空 `msgstr` 会回退英文；`#~` 开头的 obsolete 条目忽略。

> 上游正常流程是通过 Crowdin 翻译（`l10` / `l10_crowdin` 分支自动化），与本地自用无关；见 §9。

---

## 4. 术语表与覆盖表

### 4.1 术语表 `glossary.tsv` / `glossary.html`

`glossary.tsv` 是术语级决策（一个词怎么译）；列定义：

| 列 | 说明 |
|---|---|
| `id` | `G01` 等序号 |
| `category` | 分类：核心对象 / 单据与公司 / 状态与数量 / 界面通用 |
| `en` | 英文原文（术语或对应 msgid） |
| `current_fe` / `current_be` | 当前前端 / 后端译文；`—` 表示该目录无条目或未翻译 |
| `context` | 实际含义与使用场景（InvenTree 里指什么、出现在哪） |
| `proposal` | 建议译文 |
| `rationale` | 修订理由 |
| `alt` | 备选译法（不含“备选：”前缀，页面会自动加） |
| `priority` | `高` / `中` / `低` 审阅优先级 |
| `change_note` | 本轮相对上轮审阅的修订说明（仅需复审的条目填写；空表示沿用上轮决定） |

**审阅方式**：浏览器打开 `glossary.html`（离线可用）：

- 每项选择「采纳建议 / 维持现状 / 自定义译文 / 暂缓讨论」并填写批注；自动保存到浏览器 localStorage。
- 右上角「一致项标为采纳」可批量处理「现状符合建议」的条目。
- 审完点「导出审阅结果 (JSON)」把文件交回；导入 JSON 可恢复继续审。每轮导出的原始 JSON 归档到 `localization/zh_Hans/reviews/`。
- 修订稿（v2+）会把上一轮审阅 JSON 传入生成脚本：页面顶部汇总「本轮需复审」条目（橙色左边框 + 徽标），其余条目沿用上轮决定并预填、可随时修改；每条会显示「上轮审阅」「本轮修订说明」。
- **不要直接改 `glossary.html`**；改 `glossary.tsv` 后重新生成（按需传 `--review` 传入上一轮审阅导出文件）：

```bash
# 首次/无审阅上下文（v1 样式）
python localization/zh_Hans/tools/build_glossary_html.py

# 修订稿（v2+）：融合上一轮审阅，高亮需复审项并预填其余项
python localization/zh_Hans/tools/build_glossary_html.py \
  --review localization/zh_Hans/reviews/glossary-review-2026-12-25-184335.json \
  --title "InvenTree 简体中文术语表 · 审阅稿 v2"
```

### 4.2 覆盖表 `overrides.tsv`

覆盖表按 **msgid** 记录本地要强制采用的译文，是本地改动的唯一权威来源。列定义：

| 列 | 说明 |
|---|---|
| `catalog` | `frontend` / `backend` / `both`（同一 msgid 在两个 PO 都存在时用 `both`；`both` 只存在于一边时只更新存在的那边并给 warning） |
| `msgid` | PO 中的英文原文，区分大小写，必须与 PO 完全一致 |
| `msgstr` | 目标中文译文；换行/制表符/反斜杠写成 `\n` / `\t` / `\\` |
| `note` | 备注（不写入 PO） |

示例：

```tsv
catalog	msgid	msgstr	note
both	In Stock	有库存	状态列标题；原译“入库”
frontend	Location	库位	库存语境
backend	Batch	批次	修正原译“队列”
```

约定：

- 只要某个 msgid 的译文需要长期保持为我们的版本，就保留一行；若上游/Crowdin 新版已改进得更好，可删除该行采用上游译文。
- 术语表决定“术语怎么译”，覆盖表记录“具体哪些 msgid 被我们改过”；同一个术语会派生多条覆盖表记录。
- 文件支持 `#` 开头的注释行与空行；表头固定为 `catalog	msgid	msgstr	note`。
- 覆盖表由全量提案 `reviews/translation-proposals-*.json` 中已确认的条目生成并 `apply` 到 PO；待用户确认的少数条目暂存于 `reviews/translation-pending-review-*.json`（审阅页），确认后再补入覆盖表并 `apply`。

### 4.3 工具 `zh_overrides.py`

依赖 `polib`（已装进 conda 环境 `inventree-dev`；换环境时 `pip install polib`）。在仓库根目录运行：

```bash
# 校验覆盖表：列/重复/msgid 是否存在/占位符是否一致（不写文件）
python localization/zh_Hans/tools/zh_overrides.py check

# 预览将修改的条目（不写文件）；-v 列出每条 msgid
python localization/zh_Hans/tools/zh_overrides.py apply --dry-run -v

# 应用覆盖表到前端 + 后端 PO（只替换目标 msgstr 行，其余逐行保持原样）
python localization/zh_Hans/tools/zh_overrides.py apply

# 从 PO 反向导出覆盖表格式 TSV（可导出全部/未翻译/指定 msgid 列表）
python localization/zh_Hans/tools/zh_overrides.py export --catalog both --untranslated -o /tmp/untranslated.tsv

# 查看前后端已译/未译统计
python localization/zh_Hans/tools/zh_overrides.py stats

# 生成译文审阅页（默认读 reviews/translation-pending-review-*.json；全量提案可用 --proposals 指定）
python localization/zh_Hans/tools/build_translation_review.py
```

校验规则：

- `msgstr` 不能为空（空译文等于回退英文）。
- 占位符 / 富文本标签必须与 `msgid` 一致（按多重集合比较，允许调换顺序）：
  - Lingui / Python 格式：`{count}`、`{0}`、`{self}` 等 `{...}`
  - Lingui 富文本标签：`<0>`、`</0>`、`<0/>`、`<1>` 等
  - Django gettext：`%(name)s`、`%s`、`%d`、`%%`
- 换行符 `\n` 数量不一致仅 warning。
- msgid 不存在时报告最接近的现有 msgid（方便发现上游改名）。
- `apply` 只做文本级最小替换（不改文件头、`#:` 引用、obsolete 条目、其他条目格式），改完可直接用 `git diff` 审阅。

---

## 5. 翻译质量规范（术语表之外的约定）

1. **只改 `zh_Hans`**；只改 `msgstr`，不改 `msgid`；遵循术语表的最终译文。
2. **占位符 / 标签原样保留**：`{...}`、`<0>...</0>`、`%(name)s`、`%s`、`\n`、引号转义；不新增、不删除、不翻译变量名。
3. **标点与格式（全项目统一，不沿用历史 PO 里的混乱写法）**：
   - 中文句子用全角标点（，。：；！？）；
   - 中文括注一律用全角括号、中文与括号之间不加空格：`内部零件编号（IPN）`、`制造商零件编号（MPN）`；缩写单独使用时保持大写（如 `SKU`）；
   - 中英文、数字、占位符之间保留单个半角空格（如 `超过 30 天`、`查看全部 {count} 个行项目`）；中文全角标点前后不留空格；
   - 历史译文中括号全角/半角、多余空格等不一致处，批量优化时按本条统一规范（在译文审阅页逐条列出）。
4. **不翻译**：`InvenTree`、`API`、`BOM`、`SKU` 等通用缩写（按术语表）、代码/路径/URL/邮箱、单位符号、`TOTP` 等协议名。
5. **简洁自然**：按钮/列头 2–4 字优先；状态用「已……」；动作用动词（查看/筛选/核对/保存）；避免机翻腔、避免「的」堆叠。
6. **一致性**：同一英文 msgid 全站一个译文；前后端同一术语保持一致；状态名以术语表为准。
7. **未翻译条目**（空 `msgstr`）按术语表补译；与英文相同的专有词（`API`、`TOTP`）可保持原样。
8. **多语境冲突**：优先取跨语境通用译法并在术语表 `rationale` 记录；不要通过修改源码来拆分 msgid（本分支不做源码改动）。
9. **英文原文问题**（拼写错误、字符串拼接无法翻译、缺少 `t`/`_()`）只记录、不修源码；需要时另开分支处理。

---

## 6. 日常修订 SOP

1. **发现问题**：记下页面路径、界面中文/英文原文或截图。
2. **定位 msgid**：

```bash
# 在两个 zh_Hans PO 里搜索中文现状或英文原文
grep -n "库存地点" src/frontend/src/locales/zh_Hans/messages.po src/backend/InvenTree/locale/zh_Hans/LC_MESSAGES/django.po
grep -n 'msgid "Stock Location"' src/frontend/src/locales/zh_Hans/messages.po src/backend/InvenTree/locale/zh_Hans/LC_MESSAGES/django.po
```

   每条 PO 上方的 `#: 文件:行号` 是源码位置（前端相对 `src/frontend/`，后端相对 `src/backend/InvenTree/`），必要时打开看上下文。

3. **对照术语表**：已有术语按定稿译文；需要新增/修改术语时先改 `glossary.tsv`、重新生成 `glossary.html` 并与维护者确认。
4. **写覆盖表**：在 `overrides.tsv` 追加或修改一行（`catalog / msgid / msgstr / note`）。
5. **校验与应用**：

```bash
python localization/zh_Hans/tools/zh_overrides.py check
python localization/zh_Hans/tools/zh_overrides.py apply --dry-run -v
python localization/zh_Hans/tools/zh_overrides.py apply
```

6. **语法检查 + 编译 + 本地验证**：

```bash
# 0) 先激活环境（本机）
source /opt/miniconda3/etc/profile.d/conda.sh && conda activate inventree-dev
# 以下命令都在 InvenTree 仓库根目录执行
cd /Users/dqr/Projects/InvenTree-workspace/InvenTree

# 1) PO 语法检查
msgfmt --check -o /dev/null src/frontend/src/locales/zh_Hans/messages.po
msgfmt --check -o /dev/null src/backend/InvenTree/locale/zh_Hans/LC_MESSAGES/django.po

# 2) 编译后端 .mo（只编译中文，产物已 gitignore；dev server 需重启）
python src/backend/InvenTree/manage.py compilemessages -l zh_Hans

# 3) 编译前端 messages.ts（产物已 gitignore）
cd src/frontend && yarn compile

# 4) 起 dev 服务验证：两个终端分别运行
invoke dev.server          # 后端 http://localhost:8000
invoke dev.frontend-server # 前端 http://localhost:5173
```

   浏览器切到「中文（简体）」，同时看：
   - PUI 页面（前端 PO 生效）
   - API 错误 / 通知 / Django admin（后端 PO 生效）；可用 `curl -H 'Accept-Language: zh-hans' http://localhost:8000/api/...` 抽查

7. **提交**（只提交 PO + 覆盖表/术语表/文档，不提交 `.mo` / `messages.ts`）：

```bash
git add src/frontend/src/locales/zh_Hans/messages.po \
        src/backend/InvenTree/locale/zh_Hans/LC_MESSAGES/django.po \
        localization/zh_Hans/
git commit -m "i18n(zh_Hans): <本次修订摘要>"
```

---

## 7. 分阶段实施计划

| 阶段 | 内容 | 状态 |
|---|---|---|
| 0 | 建分支、工具脚本、方案文档、术语表 v1、审阅 HTML | ✅ 已完成（2026-12-25） |
| 1 | 审阅术语表：三轮审阅导出已归档（`reviews/glossary-review-2026-12-25-183634.json`、`...184335.json`、`...185332.json`）；术语表 v2 共 75 项已全部采纳定稿 | ✅ 已完成（2026-12-25） |
| 2 | 整体翻译优化：1186 条提案全部确认并 `apply` 到 PO（自动采纳 1161 条 + 用户确认 9 项/25 条，含 `Price Break`→价格阶梯、`Build Item(s)`→生产分配项、4 条 shipping notes、`Allow Link Proof`→允许链接证明）；PO 现为前端 2544/2544、后端 2670/2670 全部已译，前后端同 msgid 0 差异，`msgfmt --check` 与 `compilemessages -l zh_Hans` 通过 | ✅ 已完成（2026-12-25） |
| 3 | 验证与提交：前端 `yarn compile`/dev 冒烟（零件/库存/采购/销售/生产/退货/调拨/配送/admin）与本地自用部署（按 DEPLOY-GUIDE） | ⏳ 待开始 |
| 4 | 日常维护：按 §6 SOP；版本升级按 §8 SOP | 持续 |

阶段 2 的产物约定：`overrides.tsv` 只包含**与上游当前译文不同、且经用户确认**的条目；`translation_review.html` 列出每条 `catalog / msgid / 旧译文 / 新译文 / 类别与理由`，审阅导出后仅把确认采纳/自定义的条目落盘到 PO。

---

## 8. InvenTree 版本升级与冲突解决 SOP

**核心原则：PO 文件是可再生的派生品，覆盖表 `overrides.tsv` 是本地翻译的唯一权威来源。升级时绝不手工合并旧 PO；用新版干净 PO + 覆盖表重放。**

前提：按项目约定，更新 fork / 拉取核心新版前先与用户确认；本分支工作区干净。

### 8.1 推荐流程（新分支 + 重放，零 PO 冲突）

```bash
cd /Users/dqr/Projects/InvenTree-workspace/InvenTree

# 0) 确保旧分支已提交、工作区干净；可选给旧基线打本地 tag
git status
git describe --tags --always      # 记录旧版本，例如 1.7.8
git tag i18n-zh-hans-1.7.8        # 可选

# 1) 获取新版（只 fetch，不推送 fork；先与用户确认目标版本）
git fetch upstream --tags
# 假设目标版本 tag 为 1.8.0（或 upstream/stable 指向的版本）

# 2) 从新版基线新建分支（旧分支保留归档）
git switch -c i18n/zh-hans-local-1.8.0 1.8.0

# 3) 只移植本地翻译资产（不取旧 PO 文件）
git checkout i18n/zh-hans-local -- localization/zh_Hans/

# 4) 检查覆盖表在新版 PO 上是否可应用
python localization/zh_Hans/tools/zh_overrides.py check
```

若 `check` 报错（`msgid` 在新版改名/删除/占位符变化），按 8.2 处理；通过后：

```bash
# 5) 预览并应用覆盖表（只改目标 msgstr 行）
python localization/zh_Hans/tools/zh_overrides.py apply --dry-run -v
python localization/zh_Hans/tools/zh_overrides.py apply

# 6) 校验、编译、冒烟验证（同 §6 第 6 步）
msgfmt --check -o /dev/null src/frontend/src/locales/zh_Hans/messages.po
msgfmt --check -o /dev/null src/backend/InvenTree/locale/zh_Hans/LC_MESSAGES/django.po
python src/backend/InvenTree/manage.py compilemessages -l zh_Hans
(cd src/frontend && yarn compile)
# invoke dev.server + invoke dev.frontend-server 抽查关键页面

# 7) 提交
git add src/frontend/src/locales/zh_Hans/messages.po \
        src/backend/InvenTree/locale/zh_Hans/LC_MESSAGES/django.po \
        localization/zh_Hans/
git commit -m "i18n(zh_Hans): rebase local translations onto 1.8.0"
```

> 分支命名建议保留版本号（`i18n/zh-hans-local-1.8.0`），旧分支即天然归档；如果更想沿用 `i18n/zh-hans-local`，验证通过后可重命名：
>
> ```bash
> git branch -m i18n/zh-hans-local i18n/zh-hans-local-1.7.8-archive
> git branch -m i18n/zh-hans-local-1.8.0 i18n/zh-hans-local
> ```

### 8.2 处理新版中的 msgid 变化

`check` / `apply` 会逐条报告问题：

| 情况 | 处理方式 |
|---|---|
| msgid 英文微调（脚本给出“最接近的现有 msgid”） | 用新 msgid 替换 `overrides.tsv` 对应行（可用 `zh_overrides.py export --msgids-file` 在新 PO 中核对） |
| 原文条目已删除 | 删除 `overrides.tsv` 对应行 |
| 原文语义/占位符变化 | 按术语表重译 `msgstr` 并更新 `note`；新术语先更新 `glossary.tsv` |
| 新版新增未翻译字符串 | `zh_overrides.py export --catalog both --untranslated -o /tmp/untranslated.tsv`，筛选后补到 `overrides.tsv` |
| 新版 Crowdin 已给出更好译文 | 直接删除对应 override 行，采用上游译文 |
| `catalog=both` 但仅剩一边存在 | 脚本只给 warning，自动只更新存在的一边；必要时把 `catalog` 改为具体目录 |

处理完重新 `check` → `apply`。

### 8.3 备选：想沿用同一分支名做 rebase

优先使用 8.1。若确实要 rebase 原分支：

```bash
git switch i18n/zh-hans-local
git rebase --onto <new_base> <old_base> i18n/zh-hans-local
```

- PO 文件冲突一律**取新版基线文件**（弃用旧 PO 内容）：冲突时对两个 PO 执行 `git checkout --ours -- <po路径>`（rebase 中 `--ours` 是目标基线），`git add` 后继续；
- `localization/zh_Hans/` 冲突按文档/TSV 手工合并；
- rebase 完成后必须重新 `apply` 覆盖表并做完整验证。
- 因为手工操作容易出错，默认推荐 8.1 的“新分支 + 拷贝资产 + 重放”。

### 8.4 升级后检查清单

- [ ] `zh_overrides.py check` 无错误；缺失/警告已逐条处理
- [ ] `zh_overrides.py stats` 已译数量合理（未新增大量未译）
- [ ] 两个 PO `msgfmt --check` 通过
- [ ] `compilemessages -l zh_Hans`、`yarn compile` 成功
- [ ] 本地 dev 冒烟：零件/零件类别、库存项/库位、采购订单、销售订单、生产订单、退货订单、调拨订单、发货单、Django admin
- [ ] `git diff` 只包含 PO 目标 msgstr 行 + `localization/zh_Hans/` 资产；无 `messages.ts` / `*.mo`
- [ ] 升级记录写入 `~/inventree-prod/DEPLOY-GUIDE.md`（部署生产时）

### 8.5 故障排查

- **`apply` 报“未找到”但 msgid 明明存在**：检查是否有尾部空格/大小写差异，或上游 PO 格式变化（如新增 `msgctxt`/复数）；先在 `apply --dry-run -v` 下比对，必要时更新 `tools/zh_overrides.py` 解析逻辑。
- **PO 文件被 `lingui extract` / `makemessages` 重写**：丢弃这些非目标改动（`git checkout -- <po>`），重新 `apply` 覆盖表。
- **Crowdin 把某条改回英文/改了别的译法**：`apply` 重放会保留我们的覆盖；如决定采用上游新译，删除对应 override 行后重新 `apply`。

---

## 9. 上游化备忘（暂不做）

- 纯译文改进的官方通道是 [Crowdin](https://crowdin.com/project/inventree)（官方文档 `docs/docs/develop/contributing.md` 的 Translations 节）：crowdin 项目审核通过后由机器人经 `l10_crowdin` 分支自动合入；`l10` / `l10_crowdin` 分支不允许手动改。
- 源码字符串问题（缺 `t`/`_()`、英文拼接无法翻译等）才走普通代码 PR；后续有需要时，把 `overrides.tsv` 里的定稿译文搬到 Crowdin，源码问题另开分支处理。

---

## 10. 本地生产部署（待办）

当前生产派生镜像 `inventree/inventree:stable-plugins` 基于 `inventree/inventree:1.7.8`，前端 bundle 与后端 `.mo` 都在镜像构建期编译进去，改宿主机文件或运行中容器不生效。自用部署时二选一：

- **A. 用本分支源码构建核心镜像**（官方 `contrib/container/Dockerfile` 会编译前端 bundle 和后端 `.mo`），再叠加插件派生镜像；或
- **B. 在插件派生 Dockerfile 中覆盖两个 `zh_Hans` PO 并重新编译**（后端 `invoke int.backend-compilemessages`，前端需 node 环境 `invoke int.frontend-compile --no-extract` 或 `yarn compile && yarn build`）。

无论哪种，均按 `CLAUDE.md` / `~/inventree-prod/DEPLOY-GUIDE.md` 流程：先确认、备份、命名回滚镜像、记录升级信息；不要直接改运行中的容器。

---

## 11. 变更记录

- 2026-12-29：修复 GitHub Actions 检查：清除 `glossary.tsv` 行尾空白（`load_tsv` 允许省略空的 `change_note` 列并重新生成 `glossary.html`）；`localization/zh_Hans/tools/` 脚本通过仓库 `ruff format` / `ruff check` 并补齐审阅 JSON 文件末尾换行；修正 `docs/docs/stock/owner.md` 失效相对链接（`permissions.md/#roles` → `permissions.md#roles`）以通过文档链接检查。
- 2026-12-28：更新核心简中术语表和覆盖表，统一币种、物流单号、每包数量等表述。核心前后端沿用 Pending「待下达」、Complete「完成」、Received「已接收」、On Order「订购中」。核心只修改两个简中 PO 的译文。插件用语见 [插件术语表](../../../plugins/插件术语表.md)。
- 2026-12-25：创建分支 `i18n/zh-hans-local`（基于 `stable` 1.7.8）；建立本目录（方案、术语表 v1 74 项、审阅 HTML、覆盖表模板、`zh_overrides.py`、`build_glossary_html.py`）。
- 2026-12-25：归档两轮术语表审阅导出（`reviews/glossary-review-2026-12-25-183634.json`、`glossary-review-2026-12-25-184335.json`）；按用户第一轮意见生成术语表 v2（75 项，新增 `change_note` 列；13 项需复审：4 项自定义/维持定稿、7 项暂缓项给出修订方案、1 项排版规范化、1 项配套新增 `Issue Order`；其余 62 项沿用上轮采纳预填）。`build_glossary_html.py` 支持 `--review` 融合上轮审阅并高亮/预填。
- 2026-12-25：术语表 v2 审阅完成（75/75 采纳，归档 `reviews/glossary-review-2026-12-25-185332.json`）；生成整体译文优化提案 1186 条（`reviews/translation-proposals-2026-12-25.json`）、`overrides.tsv` 与 `translation_review.html`，新增 `tools/build_translation_review.py`；PO 尚未修改，待用户审阅确认。
- 2026-12-25：按用户指示缩小审阅量：1186 条提案拆分为自动采纳 1161 条（已 `apply` 到两份 `zh_Hans` PO，前端改 540 条、后端改 677 条，`msgfmt --check`/`compilemessages` 通过）与待确认 9 项（`Price Break` 17 条合并为 1 项、`Build Item(s)`、BOM 零数量设置说明、4 条 shipping notes、`Allow Link Proof`）；新增 `reviews/translation-pending-review-2026-12-25.json`，`translation_review.html` 仅展示待确认项。
- 2026-12-25：用户确认“都按你的建议来”，9 项待确认项（25 条实际条目）全部采纳并 `apply`：`Price Break` 17 条统一为“价格阶梯”、`Build Item(s)`→“生产分配项”、BOM 零数量设置说明、4 条 shipping notes、`Allow Link Proof`→“允许链接证明”；同时统一 `Can Build`→“可生产”。最终 PO 覆盖率：前端 2544/2544、后端 2670/2670，前后端同 msgid 0 差异；`zh_overrides.py check`、`msgfmt --check`、`compilemessages -l zh_Hans` 均通过。
