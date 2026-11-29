---
status: pending
created: YYYY-MM-DD
baseline: <git-short-sha>
scope: [module_a, module_b]
ttl_days: 14
local_check:
  - "<可选：若需其他机器同步修改 gitignored 私有配置如 config/local.yaml 或 .env，在此写明核对项>"
---

# YYYY-MM-DD <主题简述>

> 基线版本：`<git-short-sha>`  
> 脱敏声明：本文不含任何真实金额、企业/对方户名、个人姓名、账号及凭据。

---

## 一、已确认事实（无冲突项已在本提交同步清理 ⏳）

- <列出已核实的业务规则、接口实测行为或线上根因>

## 二、冲突与待评估动作清单（全部 `[x]` 并合入主文档后执行 `ant.py archive`）

- [ ] <具体待评估/待改动项 1（指明模块/文件与方案选项）>
- [ ] <具体待评估/待改动项 2>

## 三、边界说明（远期演进请直接写入 `docs/plan/` Backlog，勿留在本单阻塞挥发）

- <记录回滚条件或兼容性注意事项>
