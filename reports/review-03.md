# 评审 03 · 事务验证需要穿过真实写入链

| 字段 | 记录 |
| --- | --- |
| 手段 | Codex AI 自审与故障注入脚本。对照 W04、store.transaction 和工单写入流程。 |
| 检查对象 | 真实 API 的工单、审计事件与幂等表。原有回滚测试只在直接写入 users 后抛错。 |
| 判据 | 在最后一项幂等记录写入之后、提交之前抛错，三张表全部回滚。以原键重试可正常提交，继续重投得到同一工单。 |
| 结果 | 新增接口级用例，故障返回脱敏 500，三张表行数一度均为 0；重试后各恰有一行。用例通过。 |

复核命令为 python -m pytest -q tests/test_acceptance_risks.py -k transaction。 [事务记录](risk-transaction.md) · [风险验证输出](evidence/risk-checks.txt)
