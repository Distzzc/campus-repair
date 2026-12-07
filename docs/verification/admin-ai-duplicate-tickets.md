# 管理员疑似重复工单验证

2026-12-07（Asia/Shanghai）。macOS arm64，Python 3.12.14，Docker 29.8.0 / Compose 5.5.1（Linux arm64 容器），OpenSpec 1.13.0，Chrome 158.0.8127.108。

| 检查 | 命令或环境 | 结果 |
| --- | --- | --- |
| 本地自动化 | 隔离虚拟环境中 `python -m pytest -q` | 退出 0，115 项通过 |
| Compose 自动化 | `docker compose --env-file .env run --rm --no-deps --build test` | 退出 0，115 项通过 |
| OpenSpec 校验 | `openspec validate --all --strict` | 退出 0，7 项通过 |
| JavaScript | `node --check campus_repair/static/app.js` | 退出 0 |
| 隔离浏览器 | 临时 Docker 实例及全新 SQLite，Chrome 390×844 和 1280×900 | 学生详情无检查入口。管理员用真实网关找到预期候选并打开详情。无候选显示空态，模拟回退响应显示本地来源 |
| 展示容器 | `docker compose --env-file .env up -d --no-deps --no-build --wait --wait-timeout 35 app` | 退出 0，保留 `campus-repair_campus_repair_data`。健康检查 HTTP 200，管理员登录、查看演示工单并成功显示无候选状态 |
| 处理状态 | 隔离测试对照检查前后工单详情 | 状态、版本和处理历史一致。展示容器未插入验证工单 |

部署镜像 ID 为 `sha256:42d6e604601efe80c53eef04f5d02bc9338493429e18f102ebc25108f9ec91af`。上一镜像标记为 `campus-repair-app:pre-admin-ai`。

## 课程网关评测

使用 `course-chat` 和 `admin-duplicates-v1` 版本基线，虚构数据通过标准输入提供给独立容器。只将配置中的课程密钥注入运行环境。

```sh
docker run --rm -i -e APP_ENV=testing -e DATABASE_PATH=/tmp/admin-eval.sqlite3 -e AI_API_KEY -e AI_TIMEOUT_SECONDS=15 campus-repair-app:latest python scripts/evaluate_admin_duplicates.py < tests/fixtures/admin-ai-duplicates-v1.json
```

首次评测遗漏一组跨房间校园网中断。明确断开、掉线与无法连接的等价线索后，最终评测退出 0，6/6 整组精确匹配，3/3 反例正确排除，六组均首试成功。窗口、演示数据隔离、敏感信息不出站、无效模型结果和超时回退由受控用例覆盖。自由输入的楼栋和现象均依赖有限的本地规则，评测结果仅适用于固定样例。跨机器同行评审待验证。
