# 高风险二 · 事务

| 项目 | 记录 |
| --- | --- |
| 手段 | 在测试数据库的真实工单创建接口中注入受控异常，检查事务内及事务后的记录计数。 |
| 对象 | W04 的 tickets、events、idempotency。 |
| 判据 | 三项实际写入后抛错，返回 500 且隐藏内部异常；三个写入全部回滚；原键重试成功，再次重投无重复。 |
| 结果 | 注入时事务内三表各 1，返回后均 0，重试及重投后均 1。通过。 |

复跑命令

~~~sh
python -m pytest -q tests/test_acceptance_risks.py -k transaction
~~~

[风险验证输出](evidence/risk-checks.txt)
