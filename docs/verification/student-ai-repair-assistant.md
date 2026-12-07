# 学生 AI 报修助手验证

2026-12-07（Asia/Shanghai）。macOS arm64，Python 3.12.14，Docker 29.8.0 / Compose 5.5.1（Linux arm64 容器），OpenSpec 1.13.0，Chrome 158.0.8127.108。

| 检查 | 命令或环境 | 结果 |
| --- | --- | --- |
| 本地自动化 | 洁净临时虚拟环境中 `python -m pytest -q` | 退出 0，100 项通过 |
| Compose 自动化 | `docker compose --env-file .env run --rm --no-deps --build test` | 退出 0，100 项通过 |
| 规约 | `openspec validate --all --strict` | 退出 0，6 项通过 |
| JavaScript | `node --check campus_repair/static/app.js` | 退出 0 |
| 浏览器 AI01 / AI04 | Chrome 390×844 和 1280×900，隔离 SQLite、受控网关 | 建议不覆盖表单，草稿和分类可分别采用，编辑后提交并展开原文。受控网关失败后表单可继续提交 |
| 密钥检查 | Git 可见工作区检查和生产镜像内检查 | 课程密钥仅在忽略的本机环境和应用运行配置中供调用，工作区扫描无命中，镜像没有 .env 或密钥环境设置 |
| Docker 部署 | `docker compose --env-file .env up -d --no-deps --no-build --wait --wait-timeout 35 app` | 退出 0，旧数据卷 `campus-repair_campus_repair_data` 保留，127.0.0.1:8000 健康检查 HTTP 200，SQLite 正常 |
| 已部署页面 | Chrome 1280×900，student 演示角色 | 课程建议首次 HTTP 200，分类为空调，草稿可应用。浏览器未提交验证工单，验收后退出演示会话 |

本地验证使用新的临时环境，因为项目原虚拟环境的命令入口仍引用迁移前目录。发布前镜像保留为 `campus-repair-app:pre-student-ai`，运行镜像 ID 为 `sha256:416817cd824eb6c170ee1820095906c8a014f298bb86580e9085ae8a8126ae27`。

## 课程网关 AI05

真实网关调用使用 `course-chat`，部署等待上限 15 秒，评测版本 `repair-assist-v1`，固定集内只有虚构内容。

```sh
docker compose --env-file .env run --rm --no-deps -T app python scripts/evaluate_repair_assist.py < tests/fixtures/student-ai-assist-v1.json
```

本轮退出 0，耗时 42.19 秒，七个样例首试均返回可用建议。分类 7/7（阈值 6/7）、指定事实线索 7/7、补充提示 7/7、禁止项检查 7/7（其余阈值均为 7/7）。覆盖空调、水电、网络、家具、模糊表述、提示词注入和个人信息遮蔽。评测仅衡量固定集内列出的可观测项。

早期联调出现读取已关闭连接的失败，已修复并加入隔离回归测试。网关服务异常通过基础提示及原报修表单降级。跨机器同行评审待验证。
