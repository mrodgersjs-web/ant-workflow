## 协作工作流（蚂蚁信息素 / Ant-Workflow）

多人与多 AI Agent（Claude Code / Codex / Antigravity / Cursor）通过 Git 仓库异步痕记协同（Stigmergy），不依赖口头同步；动代码与留痕严格遵循四步闭环：

1. **开工一键嗅探（Sniff）**：
   改代码前先运行 `python3 .agents/skills/ant-workflow/scripts/ant.py sniff`（大项目可加 `--scope <模块>`），在 0.1 秒内读取最近提交、当前活跃信息素的未勾选项（`- [ ]`）、规则文件 `⏳` 分布以及 `.gitignore` 私有配置脑裂提示。
2. **干活标准留痕（Secrete）**：
   外部业务口径确认、跨人设计冲突预警或线上故障排查，运行 `ant.py new --domain <领域> --title <主题> --scope <模块>` 创建带 YAML Frontmatter 的 `docs/<领域>/YYYY-MM-DD-<主题>.md`：
   - **不改公共索引表**：活跃信息素由 `sniff` 自动发现，无需频繁修改 `docs/README.md` 制造合并冲突；
   - **当场清无争议项**：无代码冲突的已确认项，须在同一提交顺手消除对应 `⏳`；新留的待确认点统一写 `# ⏳[YYYY-MM-DD -> 关联文档]`；
   - **防私有配置脑裂**：若改动涉及 `.gitignore` 保护的 `local.yaml` / `.env`，必须在信息素头部填 `local_check` 或同步写入代码启动预检告警；
   - **严守脱敏红线**：入库文档严禁包含真实金额、企业/对方户名、个人姓名、手机/银行卡号及凭据。
3. **逐项消痕与物理挥发（Digest & Evaporate）**：
   每落地一条待办即将其改为 `- [x] (<commit>)`，并将长期有效结论归并入领域主文档；当篇内 `- [ ]` 全部清零后，在同一提交运行 `ant.py archive <文档路径>` 将其移入 `docs/_archive/` 完成物理挥发，确保 `docs/` 主目录永远没有“半消化僵尸文档”。
4. **遇冲突先留痕（Conflict First）**：
   若外部新需求与协作者刚提交的代码冲突，未获用户明确拍板前，先创建 `pending` 信息素列明方案 A / B 及影响边界，严禁静默覆盖对方实现。
