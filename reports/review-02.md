# 评审 02 · 并发测试原先只覆盖顺序重投

| 字段 | 记录 |
| --- | --- |
| 手段 | Codex AI 自审，对照工单规约 W04、workorders.write_once 与原 tests/test_workflow.py 的重投断言。 |
| 检查对象 | 同一学生、同一幂等键的并发请求，及同一工单旧版本、不同幂等键的并发操作。 |
| 判据 | 每条路径在两个独立 Flask 客户前同步放行到真实 SQLite 写事务。重投返回同一工单 ID，旧版本竞态只有一个成功。 |
| 结果 | 原测试依次执行请求，无法证实竞争时的行为。补充两个重叠用例，两条均通过。临时复制源码并移除版本校验后，旧版本竞争用例真实失败，恢复后统一门禁通过。 |

复核命令为 python -m pytest -q tests/test_acceptance_risks.py -k concurrent 和 python -m scripts.prove_quality_gate。 [并发记录](risk-concurrency.md) · [本地红绿输出](evidence/gate-red-green.txt)
