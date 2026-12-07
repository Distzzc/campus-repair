# 验收压测

2026-12-07，macOS Apple Silicon、Python 3.12.14、SQLite 临时库。

| 项目 | 结论 |
| --- | --- |
| 手段 | make benchmark，4 个独立 Flask 客户端线程，共 240 个带会话请求。 |
| 对象 | 学生工单分页与按楼栋查有效公告。使用 960 条虚构工单及 80 条虚构公告，预热模板。 |
| 判据 | 请求均为 200 且按权限及楼栋返回预期记录；P95 ≤ 120 ms，吞吐 ≥ 30 req/s。 |
| 采样结果 | P95 5.51 ms、1326.35 req/s，退出 0。结论只覆盖 Flask 请求处理及本机 SQLite 查询。 |

外部模型响应、生产网络和 Gunicorn 高负载另行评测。 [压测输出](evidence/benchmark.txt)
