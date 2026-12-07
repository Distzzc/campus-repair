# Harness 与七类核查清单

使用 Codex 作为 AI Harness。仓库根 AGENTS.md 指向六类常驻规范。OpenSpec 的提案、规约、设计、任务和 Scenario 作为实现及自审依据。AI 自审写入独立评审记录，脚本执行统一检查；需要人判断的业务语义、跨模块接口及风险取舍交给组员确认，确认后写回规则或用例。

| 类别 | 自审问题 | 手段、判据与入口 |
| --- | --- | --- |
| 接口入口 | 非法输入、未登录及替换资源标识时是否执行了授权和校验？ | make risk-checks；检查非法参数 400、未登录 401、越权工单 403、他人的咨询和未发布指南 404。接口用例位于 tests/test_workflow.py、tests/test_logistics.py、tests/test_acceptance_risks.py。 |
| 业务逻辑 | 工单六态、内容发布和 AI 建议是否与 Scenario 一致？ | 按 docs/verification/scenario-matrix.md 对照 OpenSpec；make check-tests 覆盖提报至确认、过期范围、撤下与引用、AI 失败降级。 |
| 数据库 | 旧库升级能保留数据吗？热路径使用索引吗？部分事务写入会残留吗？ | make risk-checks；工单列表与有效公告查询以 EXPLAIN QUERY PLAN 确认索引 SEARCH；注入故障后检查工单、事件和幂等表。迁移还原见 docs/verification/campus-logistics-service-desk.md。 |
| 公共函数 | 正常、空值、大小、类型和临界值有可执行断言吗？ | make check-tests；检查配置、输入、日期、向量及工具校验。以分支采集模式测覆盖率，coverage report 综合覆盖率阈值 80%。 |
| 错误处理 | 网关或工具超时、同键重投、版本过期和异常输出能恢复吗？ | make check-tests；tests/test_repair_assist.py、tests/test_logistics.py、tests/test_acceptance_risks.py 对稳定错误码、回退、重试及写入副作用作断言。 |
| 安全 | 密钥是否在 Git 或工作区，是否存在已知依赖漏洞或越权副作用？ | make check-security 和 make risk-checks；PAT/课程密钥、私钥、环境数据路径扫描须为 0，pip-audit 对锁文件须报告 0 项已知漏洞，跨资源访问拒绝且原记录无变化。 |
| 性能 | 4 客户端读并发下，学生工单和公告的 P95 与吞吐是否落在阈值内？ | make benchmark；240 请求，P95 ≤ 120 ms，吞吐 ≥ 30 req/s；见 [压测记录](bench.md)。 |

业务规则的角色权限与原规约对照；异机操作复核仍需实际成员记录。 [课程复核模板](../docs/lesson-07/peer-review.md)
