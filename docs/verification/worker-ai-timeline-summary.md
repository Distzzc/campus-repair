# 维修端处理时间线摘要验证

2026-12-07（Asia/Shanghai）。macOS arm64，Python 3.12.14，Docker 29.8.0 / Compose 5.5.1（Linux arm64 容器），OpenSpec 1.13.0，Chrome 158.0.8127.108。

| 检查 | 命令或环境 | 结果 |
| --- | --- | --- |
| 本地自动化 | 隔离虚拟环境中 `python -m pytest -q` | 退出 0，129 项通过 |
| Compose 自动化 | `docker compose --env-file .env run --rm --no-deps --build test` | 退出 0，129 项通过 |
| OpenSpec 严格校验 | `openspec validate --all --strict` | 退出 0，8 项通过 |
| JavaScript | `node --check campus_repair/static/app.js` | 退出 0 |
| 隔离浏览器 | 临时 Docker、独立 SQLite、Chrome 390×844、虚构三角色流程 | 学生端隐藏入口。退回后显示学生反馈，新一轮为空。缺少故障词的维修记录使用本地摘要。添加实际处理说明后，用真实网关挑出本轮记录并点击原文锚点。摘要前后的工单状态、版本和事件一致 |
| 展示容器 | `docker compose --env-file .env up -d --no-deps --no-build --wait --wait-timeout 35 app` | 退出 0，保留 `campus-repair_campus_repair_data`。健康检查 HTTP 200。worker 演示账号打开获派工单，摘要 HTTP 200，空态正确并可跳回报修描述。未写入展示工单 |
| 隔离测试稳定性 | 学生端敏感值与超时用例复测 | 避免短房间号误中请求标识，等待模拟网关线程释放测试锁后结束用例。最终本地和容器回归均通过 |

运行镜像 ID 为 `sha256:e6fc8be7f6655311834278e685ab8d5cc07328933a8646ea38d5dcf17d12f766`。上一镜像标记为 `campus-repair-app:pre-worker-ai`。

## 课程网关评测

使用 `course-chat` 和 `worker-timeline-v1`。将课程密钥注入一次性容器运行环境，评测只读取版本化虚构样例。

```sh
docker run --rm -i -e APP_ENV=testing -e DATABASE_PATH=/tmp/worker-eval.sqlite3 -e AI_API_KEY -e AI_TIMEOUT_SECONDS=15 campus-repair-app:latest python scripts/evaluate_worker_timeline.py < tests/fixtures/worker-ai-timeline-v1.json
```

评测退出 0，5/5 均首试通过，覆盖必要结果、重复检查、等待配件、注入文字和仅检查未完工。隔离测试另验证真实工单编号和个人信息未进入模型输入、结果引用来自本地、无效结果回退、退回后排除旧轮次。跨机器同行评审待验证。
