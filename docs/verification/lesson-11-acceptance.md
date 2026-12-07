# 第 11 课验收检查记录

2026-12-07（Asia/Shanghai）。业务基线 `167472f`，验收 PR 单独记录。 [课件证据索引](../../reports/README.md) · [验收 PR](https://github.com/Distzzc/campus-repair/pull/1)

- macOS Apple Silicon、Python 3.12.14、SQLite 临时库。执行 `make check`，165 项测试通过，综合覆盖率 82%，OpenSpec 严格校验 11 项通过，依赖和密钥扫描通过，退出 0。
- 执行 `docker compose --env-file .env run --rm --no-deps --build test`，165 项通过，退出 0。执行 `make risk-checks`，6 项通过，退出 0。
- 通过 `python -m scripts.prove_quality_gate` 在隔离副本验证旧版竞争校验被移除时门禁退出 2，恢复后退出 0。完整输出见 [红绿记录](../../reports/evidence/gate-red-green.txt)。
- GitHub Actions 首轮通过后启用 main 必需检查。在同一验收 PR 临时提高覆盖率门槛时，GitHub 检查失败，PR 的 `mergeable_state` 为 `blocked`。检查门槛已恢复为 80%。 [GitHub 门禁与失败证据](../../reports/gate.md)
- 在独立 Compose 项目录制学生问答、真实 MCP 调用与三角色工单闭环。视频保存在本机，片长 107.60 秒。 [演示核对单](../../reports/demo.md)
- 本项目为单人组。另一个人异机复核未执行。CI 的 GitHub 托管运行与人工评审分别记录。
