# 项目报告可引用材料

## 项目与范围

北大校园后勤服务台供学生查询燕园公告、服务地点和办事指南，必要时发起报修，再由管理员派单、维修人员处理、学生确认。后勤问答使用课程对话及向量接口，选择指南来源，并通过两个 MCP 工具查有效公告和服务地点。项目地址见 [GitHub 仓库](https://github.com/Distzzc/campus-repair)。

## 代码与规约之外的 AI 产出

| 产出 | 仓库位置 |
| --- | --- |
| 工程规则、读取时机与核验约束 | [AGENTS.md](../AGENTS.md) · [领域规范](../docs/standards/) |
| 接口、迁移、权限和真实并发测试用例 | [报修流程](../tests/test_workflow.py) · [后勤服务](../tests/test_logistics.py) · [验收风险](../tests/test_acceptance_risks.py) |
| 虚构问答基线与真实网关评测 | [问答基线](../tests/fixtures/logistics-assistant-v1.json) · [评测程序](../scripts/evaluate_logistics.py) |
| 自动化编排、覆盖率、安全与压测 | [Makefile](../Makefile) · [CI](../.github/workflows/quality-gate.yml) · [压测](../scripts/benchmark_acceptance.py) · [密钥扫描](../scripts/check_secrets.py) |
| 自审、漏洞审计与高风险记录 | [三份评审与风险记录](README.md) |
| 停机、备份、迁移、部署和模型评测记录 | [README.md](../README.md) · [验证记录](../docs/verification/) · [课程交付索引](../docs/lesson-07/README.md) |

Harness、检查手段和判据集中在 [七类核查清单](checklist.md)。

## 可核对的分工线索

本项目为单人组，由提交作者 zzc 负责产品与规约、实现、测试、部署、验收证据和展示。报告可使用课程登记姓名。基线提交可用 git shortlog -sne 167472f 和 git log --oneline 167472f 核对。提交 5996918 涉及工单应用，80c8785 至 11e0e03 涉及三角色 AI，aa05fb0 涉及 UI，167472f 涉及后勤服务台。

## 复盘候选

本次有一项可复核的验收返工。已有测试可以顺序重投，旧依赖也能通过该套测试，但课程验收要求证明并发隔离和安全扫描。补入同步竞争用例和 pip-audit 后，旧版本校验被移除的临时副本失败，旧锁文件也实际检出两项有已知漏洞的依赖。为此补写了并发与事务断言、更新运行测试的锁文件、重跑本地及容器套件，并把验证统一挂进 CI。历史评审阶段及个人时间以组员实际记录为准。 [并发自审](review-02.md) · [依赖审计](review-01.md)
