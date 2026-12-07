# 评审 01 · 开发依赖和门禁失败

| 字段 | 记录 |
| --- | --- |
| 手段 | 脚本审计，以 pip-audit 检查基线 Git 版本 167472f 的实际依赖锁文件。 |
| 检查对象 | requirements-dev.lock 及其运行时传递依赖。 |
| 判据 | 依赖扫描没有已知漏洞，审计失败返回非零。 |
| 结果 | 旧版 pytest 8.4.2 和 setuptools 80.9.0 被拦截。原始输出 5 条匹配，归并为 3 个公告 ID。升级至 pytest 9.0.3 和 setuptools 84.1.0，同步 pyproject.toml 并纳入 make check-security。修复后扫描通过。 |

复核命令为 make check-security。 [原锁文件审计](evidence/dependency-baseline.txt) · [修复后的审计](evidence/security-check.txt)
