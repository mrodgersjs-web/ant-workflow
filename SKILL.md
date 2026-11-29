---
name: ant-workflow
description: >-
  蚂蚁信息素异步协作工作流（Stigmergic Multi-Agent & Multi-Human Git Workflow）。
  在以下场景激活：多开发者或多 AI Agent 通过 Git 仓库异步协作时开工前嗅探仓库最新改动与未决事项（sniff）、
  记录外部业务口径确认或线上排查结论（new）、遇到跨人代码设计冲突需留痕讨论而非静默覆盖、
  消化待评估文档后执行物理挥发归档（archive），或在任意新项目中初始化 AGENTS.md 蚂蚁信息素协作规范（init）。
---

# 蚂蚁信息素工作流（Ant-Workflow Skill）

本 Skill 通过 Git 仓库内的结构化痕记（Pheromones）协调多个“无共享上下文”的 AI Agent 与人类协作者，防止静默覆盖、半消化僵尸文档、公共索引表合并冲突与 `.gitignore` 私有配置脑裂。

核心脚本位于本 Skill 目录下的 `scripts/ant.py`（纯 Python 3.9+ 标准库，零外部依赖）。设 `<ANT_PY>` 为本文件同级目录的 `scripts/ant.py`。

---

## 四步强制执行规程

### 1. 开工先嗅探（Pre-Work Sniff）
在修改任何业务代码、配置或规则前，**第一步先运行一键嗅探器**：
```bash
python3 <ANT_PY> sniff
# 若只关注特定模块，可加作用域过滤：
python3 <ANT_PY> sniff --scope <module_name>
```
重点检查输出中的 4 项信号：
1. **最近提交**：了解协作者刚合入的改动，避免重复造轮子或改回旧逻辑；
2. **活跃信息素未勾选项（`- [ ]`）**：查看是否与当前任务相关或存在前置阻塞；
3. **内联 `⏳` 标记**：确认涉及的规则是否处于“待外部确认”状态；
4. **私有配置脑裂告警**：若提示本地 `local.yaml` / `.env` 缺少模板键或存在 `local_check` 跨机核对项，主动提醒用户。

### 2. 干活标准留痕（Secrete Pheromone）
当完成外部业务口径核对、线上故障排查，或发现新需求与协作者刚提交的代码存在设计冲突时，**不要静默覆盖对方代码，也不要手改 `docs/README.md` 索引表**，运行命令创建标准信息素文档：
```bash
python3 <ANT_PY> new --domain <领域目录> --title "<简明主题>" --scope "<模块1>,<模块2>"
```
编写信息素时遵守 4 条纪律：
- **当场清无争议项**：已确认且与现有代码一致的口径，必须在本次提交同步删掉规则文件里对应的 `⏳`，不留尾巴；
- **待办原子化**：需要后续开发评估或改代码的事项，逐条写成 `- [ ]` 任务项；**半年后的远期演进想法直接写进 `docs/plan/` Backlog，严禁混入信息素阻塞归档**；
- **私有配置跨机广播**：若需要其他机器或服务器同步调整 `.gitignore` 保护的私有配置文件（如 `config/local.yaml`、`.env`），在 Frontmatter 填写 `local_check`，或同步写入代码启动预检；
- **脱敏铁律**：入库文档严禁包含真实金额、企业/对方户名、个人姓名、手机号、银行账号或密钥凭据。提交前运行：
  ```bash
  python3 <ANT_PY> check
  ```

### 3. 逐项消化与物理挥发（Digest & Evaporate）
当你落地了某篇信息素中的部分或全部事项时：
1. 将已完成的条目由 `- [ ]` 改为 `- [x] (<commit-sha> 或简明说明)`，并将长期生效的规则同步更新到该领域的权威主文档；
2. 若仍有未完成条目，将 Frontmatter 的 `status` 设为 `partial`；
3. **一旦篇内所有 `- [ ]` 清零，必须在同一提交执行物理挥发归档**：
   ```bash
   python3 <ANT_PY> archive docs/<领域>/YYYY-MM-DD-<主题>.md
   ```
   脚本会自动注入 `status: archived`、`archived_at` 与 `resolved_by` 并将其移入 `docs/_archive/<领域>/`，确保 `docs/` 主目录下看到的每一篇日期文档都是 100% 鲜活有效的待办信息素。

### 4. 在新仓库接入本工作流
当用户要求为某个项目配置蚂蚁信息素工作流时，运行：
```bash
python3 <ANT_PY> init --append-agents --with-claude
```
参考模板见同级目录下的 `templates/AGENTS.snippet.md` 与 `templates/pheromone.template.md`，架构原理解析见 `references/design-rationale.md`。
