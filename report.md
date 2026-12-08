# 北京大学校园后勤服务台项目报告

**成员与分工**　张自成（单人组，Git 作者 `zzc`）。负责需求与规约、工单和后勤问答实现、部署与验收，分别对应 [`openspec/changes/`](openspec/changes/)、[`campus_repair/`](campus_repair/)、[`compose.yaml`](compose.yaml) 和 [`reports/`](reports/)。

**仓库地址**　[Distzzc/campus-repair](https://github.com/Distzzc/campus-repair)。验收改动与检查记录见 [PR #1](https://github.com/Distzzc/campus-repair/pull/1)，支撑材料入口见 [`reports/README.md`](reports/README.md)。

**使用的 Harness**　Codex。 **报告日期**　2026 年 12 月 9 日。

**演示视频下载地址**　[北大网盘](https://disk.pku.edu.cn/link/AA26816131AB9148BFBD6825F750ECBF15)

文件 `lesson-11-demo.mp4`，时长 1 分 48 秒，提取码 `bUe3`，有效期至 2027 年 1 月 7 日 23:03（北京时间）。

## 1. 一句话介绍

校园后勤服务台面向北京大学学生、后勤管理员和维修人员，解决后勤信息分散、报修进度难跟踪的问题，让学生在同一入口查公告、办事指南和服务地点，并跟进从提交、派单、维修到确认的全过程。 [`README.md`](README.md)

## 2. AI 写了什么

我用 Codex 按 OpenSpec 的场景生成和自审代码、规约及文档。其他 AI 产出如下。

- **工程规则。** 规定分层、命名、权限和验证要求。 [`AGENTS.md`](AGENTS.md)
- **接口用例与 AI 评测。** 覆盖同键并发、事务回滚、资源越权，以及后勤问答追问、引用和工具断开。 [`tests/test_acceptance_risks.py`](tests/test_acceptance_risks.py) [`tests/fixtures/logistics-assistant-v1.json`](tests/fixtures/logistics-assistant-v1.json)
- **审核与三查记录。** 记录发现的问题、验收判据和可复跑结果。 [`reports/README.md`](reports/README.md)
- **压测脚本与报告。** 对学生工单分页、按楼栋查公告测量 P95 与吞吐。 [`scripts/benchmark_acceptance.py`](scripts/benchmark_acceptance.py) [`reports/bench.md`](reports/bench.md)
- **验证命令编排。** 把静态检查、测试、覆盖率、压测和审计接入一条命令及 CI。 [`Makefile`](Makefile) [`.github/workflows/quality-gate.yml`](.github/workflows/quality-gate.yml)
- **使用说明。** 记录本地准备、Docker 启动、配置和复跑命令。 [`README.md`](README.md)

七类核查分别覆盖接口入口、业务逻辑、数据库、公共函数、错误处理、安全和性能，每类都列出了核查问题、手段与判据。 [`reports/checklist.md`](reports/checklist.md)

## 3. 审核记录

**脚本审计。** 用 `pip-audit` 扫描基线的 `requirements-dev.lock`，要求已知漏洞数为 0。旧版 pytest 和 setuptools 命中 3 个不同公告，升级后复扫通过。 [`reports/review-01.md`](reports/review-01.md)

**AI 自审。** 按 W04 检查重投与版本竞争用例，判据为同键请求只建一单、同旧版本只允许一次写入。原用例按顺序发请求，补入两个同步竞争用例后均通过。 [`reports/review-02.md`](reports/review-02.md)

**AI 自审与故障注入。** 审查工单、事件及幂等记录的真实写入链，要求提交前报错时全部回滚、原键可重试。新增接口用例验证三张表记录数各从 1 回到 0，重试后各为 1。 [`reports/review-03.md`](reports/review-03.md)

## 4. 高风险三查

**并发。** 两个独立 Flask 客户端同时发请求。同键创建须返回同一工单 ID 且只建一单。不同键争用同一旧版本时应返回一个 200、一个 409，版本号只加 1。两项均通过。 [`reports/risk-concurrency.md`](reports/risk-concurrency.md)

**事务。** 在工单、事件和幂等记录写完后、提交前注入异常。接口返回脱敏 500，三项均回滚，原键重试只提交一套记录，符合判据。 [`reports/risk-transaction.md`](reports/risk-transaction.md)

**权限。** 换账号调用工单、附件、咨询和指南接口。判据为未登录返回 401，越权工单返回 403，他人咨询和未发布指南返回 404。实测符合，拒绝写入后工单版本和事件数保持一致。 [`reports/risk-authz.md`](reports/risk-authz.md)

三查可统一用 `make risk-checks` 复跑，实测 6 项通过。 [`reports/evidence/risk-checks.txt`](reports/evidence/risk-checks.txt)

## 5. 门禁与演示

**合并门禁。** GitHub Actions 运行 `make check`，`main` 要求 `quality-gate` 通过。同一 PR 的实测覆盖率为 82%，临时把门槛提到 100% 后，检查退出 2，GitHub 阻止合并。恢复 80% 后检查转绿。本地全量检查退出 0，本地与 Docker Compose 各通过 165 项测试。 [红灯](https://github.com/Distzzc/campus-repair/actions/runs/47824386316) [绿灯](https://github.com/Distzzc/campus-repair/actions/runs/47825026291) [`reports/gate.md`](reports/gate.md)

**录屏。** 画面依次执行下列命令并显示结果。第三条命令在隔离副本中验证并发错误被拦截，恢复后再通过。随后演示 MCP 查停水公告和校园卡中心、打开知识库引用，并走完学生报修、管理员派单、维修处理和学生确认。 [`reports/demo.md`](reports/demo.md)

```sh
make check
make risk-checks
python -m scripts.prove_quality_gate
```

## 6. 复盘

验收阶段返工最多的是并发测试。原用例按顺序重投，漏掉两个请求同时持有同一旧版本的情况。我新增 2 个并发用例，并重跑本地门禁和容器套件。临时移除版本校验后，2 项回归测试失败、门禁退出 2。恢复校验后，165 项测试通过、门禁退出 0。这两个用例已纳入日常检查。 [`reports/evidence/gate-red-green.txt`](reports/evidence/gate-red-green.txt)
