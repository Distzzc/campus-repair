# 高风险一 · 并发

| 项目 | 记录 |
| --- | --- |
| 手段 | 接口自动化。两个线程用独立 Flask 客户端及 SQLite 连接，在写事务前汇合。 |
| 对象 | W04。同一学生同键同内容重复创建。同一工单同旧版本、不同键并发补充说明。 |
| 判据 | 第一组均 200，ID 相同，工单、创建事件和幂等记录各一条。第二组一个 200、一个 409，版本只加一，只追加一条新事件。 |
| 结果 | 两组通过。删除旧版本条件的临时副本出现两个成功，统一检查返回非零。 |

复跑命令

~~~sh
python -m pytest -q tests/test_acceptance_risks.py -k concurrent
python -m scripts.prove_quality_gate
~~~

[风险验证输出](evidence/risk-checks.txt) · [红绿输出](evidence/gate-red-green.txt)
