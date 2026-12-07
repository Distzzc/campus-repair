# 高风险三 · 逐资源授权

| 项目 | 记录 |
| --- | --- |
| 手段 | 隔离 SQLite 中以学生本人、另一学生、未获派维修人员及管理员发起真实 API 请求。 |
| 对象 | 工单读取与补充、工单附件、未发布指南、他人的咨询会话、MCP 管理。 |
| 判据 | 工单本人和管理员可读取；未登录 401，非本人及未获派工人 403，拒绝后版本和事件保持；未发布指南和他人咨询按 404 处理；附件继承工单授权，工具管理限管理员。 |
| 结果 | 资源矩阵和附件测试通过。篡改会话标识与不存在标识返回相同的错误内容。拒绝写入后原工单版本和事件数一致。 |

复跑命令

~~~sh
python -m pytest -q tests/test_acceptance_risks.py -k authorization
python -m pytest -q tests/test_workflow.py::test_W05_image_validation_and_inherited_permissions
~~~

[风险验证输出](evidence/risk-checks.txt)
