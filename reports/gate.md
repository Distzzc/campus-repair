# 质量门禁与红绿验证

`make check` 调用静态检查、OpenSpec 严格校验、pytest 和覆盖率、基准测试、依赖及密钥审计。CI 的 quality-gate 作业调用同一命令，在拉取请求和 main 推送时执行。 [Makefile](../Makefile) · [CI 配置](../.github/workflows/quality-gate.yml)

## 本地实测

2026-12-07，macOS Apple Silicon、Python 3.12.14。make check 退出 0，165 项测试通过，coverage 综合覆盖率 82%（门槛 80%），11 项 OpenSpec 校验全过，安全审计未发现已知漏洞。Docker Compose 测试也通过 165 项。

红绿实测使用 python -m scripts.prove_quality_gate。在临时副本取消旧版本校验后，两个竞争请求都成功，违反只有一个请求能写入的判据。两个用例失败，make check 退出 2。恢复版本条件后复跑，165 项通过，make check 退出 0。测试始终使用临时数据库。 [本地完整红绿输出](evidence/gate-red-green.txt)

## GitHub 证据

- 基线 main 为 167472f；验收改动位于 `lesson-11-acceptance`，由 PR #1 检查。首次 GitHub Actions 运行成功。 [首次绿灯](https://github.com/Distzzc/campus-repair/actions/runs/47823629161) · [状态原始记录](evidence/github-first-green.json)
- `main` 已启用严格的必需检查 `quality-gate`，要求通过 PR 更新，管理员同样受约束。单人组使用零个必需人工批准。 [主干保护配置](evidence/github-main-protection.json)
- 在同一验收 PR 的临时提交 0ea3301，将覆盖率门槛从 80 提高到 100。自动检查记录 165 项测试通过、实测覆盖率 82%、门禁退出 2。GitHub 返回 `mergeable_state=blocked`。该提交仅改动门槛，不含故障业务代码。 [红灯检查](https://github.com/Distzzc/campus-repair/actions/runs/47824386316) · [覆盖率日志](evidence/github-red-coverage.txt) · [实际阻断状态](evidence/github-red-blocked.json)
- 恢复后门槛为 80。可在同一个 PR 查看最新提交及其检查结果。 [PR 检查与合并状态](https://github.com/Distzzc/campus-repair/pull/1/checks)
