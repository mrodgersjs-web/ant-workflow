# 🐜 ant-workflow

**基于痕记协同（Stigmergy）的多人 × 多 AI Agent 异步 Git 协作工作流与零依赖 CLI**  
*Zero-dependency Stigmergic Workflow & Skill for Multi-Human, Multi-Agent Git Repositories.*

---

## 为什么需要 `ant-workflow`？

当多名开发者（或业务搭档 + 研发搭档）各自使用 **Claude Code、Codex、Antigravity、Cursor** 在同一个 Git 仓库异步协作时，每次新开的 AI 会话默认都是**“失忆”**的：
- **静默覆盖（Ping-Pong Overwrite）**：A 刚让 AI 修好一个边界逻辑，B 在不知情的情况下按外部新反馈让另一个 AI 把代码改了回去；
- **半消化僵尸文档**：把“立即可改项 + 待讨论冲突 + 半年后的远期想法”写进同一篇交接文档，改完一半后文档永远挂着“待处理”，后续每个 AI 开工都要重复阅读死上下文；
- **公共索引表合并冲突**：要求所有人去改同一张 `docs/README.md` 状态表，分支合并时必撞 Git Conflict；
- **`.gitignore` 私有配置脑裂**：代码通过 Git 同步了，但另一台机器或生产服务器上的 `.env` / `local.yaml` 没跟着改，上线即踩坑；
- **祖传待确认注释**：配置文件里散落着没有日期、没有上下文的 `TODO` / `⏳`，三个月后无人敢删。

自然界中的蚁群没有中央调度中心，也不开会对齐，而是靠在共享环境中**分泌信息素 → 强化有效路径 → 随时间挥发失效痕迹（Stigmergy）**实现高效协同。`ant-workflow` 将这一机制工程化为一套 **零第三方依赖（纯 Python 3.9+ 标准库）的轻量 CLI + 通用 Agent Skill**。

---

## 核心四步闭环

```text
  ┌───────────────────────┐        ┌──────────────────────────────────────┐
  │ 1. Sniff（开工一键嗅探） │ ─────► │ 0.1s 输出最近提交 + 未完成 - [ ] 信息素 │
  │    ant.py sniff       │        │ + 内联 ⏳ 统计 + .gitignore 配置脑裂告警 │
  └───────────────────────┘        └──────────────────┬───────────────────┘
              ▲                                       │
              │                                       ▼
  ┌───────────┴───────────┐        ┌──────────────────────────────────────┐
  │ 4. Archive（物理挥发）  │        │ 2. Secrete（遇冲突/新口径标准留痕）    │
  │    ant.py archive     │ ◄───── │    ant.py new --domain ... --title ..│
  │ 清零后移入 docs/_archive│        │ 3. Digest（逐条勾选 - [x] 合入主文档） │
  └───────────────────────┘        └──────────────────────────────────────┘
```

### 相比传统文档协作的 5 项防退化设计
1. **条目级消痕（`- [ ]` → `- [x]`）**：`sniff` 只向 AI 展示尚未勾选的 `- [ ]` 待办项，拒绝“整篇文档半消化僵死”；
2. **物理挥发机制（Evaporation & TTL）**：所有 `- [ ]` 清零并归并至领域主文档后，执行 `ant.py archive` 移入 `docs/_archive/`；超期未处理的文档（默认 `>14` 天）自动触发过期提醒；
3. **零索引表冲突**：状态写在每篇信息素自身的 YAML Frontmatter 中，无需多人并发修改公共 `README.md` 表格；
4. **`.gitignore` 私有配置脑裂自检（只比键名，绝不读敏感值）**：自动对比 `*.example.yaml` / `.env.example` 与本地私有文件的配置键差异，并广播活跃信息素中的 `local_check` 跨机核对提醒；
5. **脱敏红线门禁**：`ant.py check` 自动扫描活跃信息素中的疑似 API Token、手机号、长银行卡号，拦截意外泄密。

---

## 快速安装与接入

### 方式 A：作为项目级或全局 Agent Skill 安装（推荐）

```bash
# 安装到当前项目（跟随仓库共享给所有协作者与 AI Agent）
git clone https://github.com/hiccup711/ant-workflow.git .agents/skills/ant-workflow

# 或安装到本机全局 Skill 目录
git clone https://github.com/hiccup711/ant-workflow.git ~/.agents/skills/ant-workflow
```

然后在你的业务仓库根目录执行一键初始化（自动创建 `docs/_archive/`、`.ant.yaml`，并可将规程写入 `AGENTS.md` 与 `CLAUDE.md`）：

```bash
python3 .agents/skills/ant-workflow/scripts/ant.py init --append-agents --with-claude
```

### 方式 B：使用 `skills` CLI 安装

```bash
npx skills add hiccup711/ant-workflow
```

---

## CLI 命令速查

`scripts/ant.py` 仅使用 Python 3.9+ 标准库，无需安装任何 `pip` 包（即使在未安装外部 `git` 命令或 Xcode CLI 被锁定的环境下，也能自动回退解析 `.git/logs/HEAD`）：

```bash
# 1. 开工嗅探（AI 每次改代码前必跑；支持按模块过滤与 JSON 输出）
python3 .agents/skills/ant-workflow/scripts/ant.py sniff
python3 .agents/skills/ant-workflow/scripts/ant.py sniff --scope billing
python3 .agents/skills/ant-workflow/scripts/ant.py sniff --json

# 2. 分泌新信息素（自动注入当前 HEAD 短哈希作为 baseline）
python3 .agents/skills/ant-workflow/scripts/ant.py new \
  --domain billing \
  --title "结算口径确认与对账评估" \
  --scope "billing,recon" \
  --local-check "config/local.yaml: 核对移除旧版固定模板"

# 3. 提交前合规与脱敏门禁检查（--strict 强制要求已完成单据归档）
python3 .agents/skills/ant-workflow/scripts/ant.py check
python3 .agents/skills/ant-workflow/scripts/ant.py check --strict

# 4. 物理挥发归档（当文档内所有 - [ ] 均已变为 - [x] 后移入 docs/_archive/）
python3 .agents/skills/ant-workflow/scripts/ant.py archive docs/billing/2026-11-29-结算口径确认与对账评估.md
```

---

## 标准信息素文档格式

由 `ant.py new` 自动生成的 `docs/<domain>/YYYY-MM-DD-<title>.md` 结构如下：

```markdown
---
status: pending
created: 2026-11-29
baseline: a1b2c3d
scope: [billing, recon]
ttl_days: 14
local_check:
  - "config/local.yaml: 核对新增渠道映射键"
---

# 2026-11-29 结算口径确认与对账评估

> 基线版本：`a1b2c3d`  
> 脱敏声明：本文不含任何真实金额、企业/对方户名、个人姓名、账号及凭据。

## 一、已确认事实（无冲突项已在本提交同步清理 ⏳）
- ...

## 二、冲突与待评估动作清单（全部 `[x]` 并合入主文档后执行 `ant.py archive`）
- [x] (f4e5d6c) 完成结算接口超时重试改造
- [ ] 评估暂估税额尾差处理方案（方案 A vs 方案 B）
```

### 内联待确认标记规范（`⏳`）
在规则表或配置文件中留下待业务确认的标记时，统一附带**出生日期与关联文档**：
```yaml
# ⏳[2026-11-29 -> docs/billing/2026-11-29-结算口径确认与对账评估.md] 待确认跨月发票暂估规则
tax_mode: provisional
```

---

## 目录结构

| 路径 | 说明 |
| :--- | :--- |
| `SKILL.md` | 标准 AI Agent 技能入口（Claude Code / Codex / Antigravity 自动识别） |
| `scripts/ant.py` | 零依赖核心 CLI（`sniff` / `new` / `check` / `archive` / `init`） |
| `templates/AGENTS.snippet.md` | 可直接嵌入任意仓库 `AGENTS.md` 的协作宪法片段 |
| `templates/pheromone.template.md` | 标准信息素文档参考模板 |
| `templates/ant.yaml.example` | 可选项目级 `.ant.yaml` 配置文件示例 |
| `references/design-rationale.md` | 架构设计原理：Stigmergy 痕记协同与五大反退化机制 |
| `tests/test_ant_cli.py` | 完整单元测试套件（`python3 -m unittest discover tests`） |

---

## 运行测试

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT
