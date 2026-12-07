# 学生报修科普验证

2026-12-07（Asia/Shanghai）。macOS arm64，Python 3.12.14，Docker 29.8.0 / Compose 5.5.1（Linux arm64 容器），OpenSpec 1.13.0，Chrome 158.0.8127.108。

| 检查 | 命令或环境 | 结果 |
| --- | --- | --- |
| 本地自动化 | 隔离虚拟环境中 `python -m pytest -q` | 退出 0，148 项通过 |
| Compose 自动化 | `docker compose --env-file .env run --rm --no-deps --build test` | 退出 0，148 项通过 |
| OpenSpec 严格校验 | `openspec validate --all --strict` | 退出 0，9 项通过 |
| JavaScript | `node --check campus_repair/static/app.js` | 退出 0 |
| 隔离浏览器 | 临时 Docker、独立 SQLite、Chrome 390×844 和 1280×900 | 真实网关在空调报修中同时返回原建议与科普。采用草稿并修改后提交，独立保留原文和最终描述。模拟网关延迟和 HTTP 503，安全提示先显示，地砖和床铺科普可由本地呈现。验收了否定词、无适合主题和修改描述后隐藏旧卡 |
| 展示容器 | `docker compose --env-file .env up -d --no-deps --no-build --wait --wait-timeout 35 app` | 退出 0，原卷 `campus-repair_campus_repair_data` 保留，健康检查 HTTP 200。student 演示账号通过真实网关获得床铺加长卡和原草稿，请求 HTTP 200。未提交验收工单 |

运行镜像 ID 为 `sha256:6e00f53ab357cba57d38a98f694c277f77ffac5f14483c4cf7e94ab092505545`。上一镜像标记为 `campus-repair-app:pre-student-advice`。

## 真实课程网关

沿用 `course-chat`，提示词为 `repair-assist-v2`。评测只使用版本化虚构数据，运行时继承课程密钥。

```sh
for suite in student-repair-advice-v1 student-ai-assist-v1; do
  docker run --rm -i -e APP_ENV=testing -e DATABASE_PATH=/tmp/advice-eval.sqlite3 -e AI_API_KEY -e AI_TIMEOUT_SECONDS=15 campus-repair-app:latest python scripts/evaluate_repair_assist.py < "tests/fixtures/$suite.json"
done
```

- 科普固定集 7/7 通过，全部首试获得有效建议，耗时 66.53 秒。覆盖三类科普、两类优先安全提示、无匹配、两种主题并存时的模型选择。
- 原报修助手固定集 7/7 首试获得有效建议，分类、事实线索、补充提示和安全项各为 7/7，耗时 38.57 秒。
- 科普和安全文案由[本地目录](../../campus_repair/static/repair-advice.json)提供。内容参考[美国能源部空调指南](https://www.energy.gov/energysaver/articles/energy-saver-101-home-cooling-infographic)及[江苏消防用电安全提示](https://js.119.gov.cn/202311/35463ade55aa4cb185f79be3182b26de_c_3b534e7bb0db4cf8b867.html)。主题匹配依赖现有目录与词组，现场原因由维修人员确定。跨机器同行评审待验证。
