# 质量门禁与红绿验证

MAKE 门禁调用静态检查、OpenSpec 严格校验、pytest 和覆盖率、基准测试、依赖及密钥审计。CI 的 quality-gate 作业调用同一命令，在拉取请求和 main 推送时执行。 [Makefile](../Makefile) · [CI 配置](../.github/workflows/quality-gate.yml)

## 本地实测

2026-12-07，macOS Apple Silicon、Python 3.12.14。make check 退出 0，165 项测试通过，coverage 综合覆盖率 82%（门槛 80%），11 项 OpenSpec 校验全过，安全审计未发现已知漏洞。Docker Compose 测试也通过 165 项。

红绿实测使用 python -m scripts.prove_quality_gate。在临时副本取消旧版本校验后，两个竞争请求都成功，违反只有一个请求能写入的判据。两个用例失败，make check 退出 2。恢复版本条件后复跑，165 项通过，make check 退出 0。测试始终使用临时数据库。 [本地完整红绿输出](evidence/gate-red-green.txt)

## GitHub 证据

基线 main 为 167472f，先核对默认分支保护状态及 Actions 列表。验收 PR 的运行结果、主干保护规则、红灯阻止合并的观察值和最终绿灯将在真实执行后记录。
