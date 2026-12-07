# 校园后勤服务台验证记录

2026-12-07（Asia/Shanghai）。变更为 [extend-campus-logistics-service-desk](../../openspec/changes/extend-campus-logistics-service-desk/)。

## 地点与资料出处

原创示意图参考北大公开地图的相对方位，位置详情来自北大总务部、计算中心与餐饮中心。总务部办公地址、后勤服务大厅、校园卡中心及充值点分别展示。开餐、临时安排和办公时间以服务单位资料为准。示意图使用独立绘制的底图和对应点位。 [北大燕园地图](https://www.pku.edu.cn/visit.html) · [燕园校区地图参考](https://math.pku.edu.cn/docs/2026-03/20260310093250361146.pdf#page=7) · [总务部](https://zwb.pku.edu.cn/) · [校园卡中心搬迁通知](https://netportal.pku.edu.cn/announce/tz20250508115541.jsp) · [校园卡服务](https://cyzx.pku.edu.cn/fwzn/48957a7915394927ba2a163aa5119222.htm) · [北大餐饮中心](https://cyzx.pku.edu.cn/fwzn/345f210ada4b46f18ca00c381f271650.htm)

## 迁移与课程接口

- 隔离旧库的 `user_version=1` 升至 2，重复迁移通过，原工单与独立 Compose 验证哨兵可查询。工具连接以只读方式打开 SQLite，隔离测试写入被拒绝。
- 独立 Compose 内使用 SQLite backup API 做备份和恢复，两份库的完整性检查均为 `ok`。用预先保留的旧镜像读取升级后的隔离卷，主站健康检查返回 200，验证哨兵可查询。
- 真实课程网关用虚构输入验证单条和双条向量请求，向量维数均为 2048。结构化对话可返回 JSON 对象，原生工具声明可收到工具调用响应。隔离测试验证向量长度、批次顺序、脱敏和外部调用的事务边界。

## 真实问答及 MCP

用 [固定评测集](../../tests/fixtures/logistics-assistant-v1.json) 和 `scripts/evaluate_logistics.py --base http://127.0.0.1:8321` 在独立 Compose 项目执行。真实课件网关与真实内部 MCP 结果为 8/8，退出 0。

| 校验 | 观察结果 |
| --- | --- |
| 缺楼栋追问与连续对话 | 追问楼栋，学生补充后调用公告工具并取得有效演示公告 |
| 错楼栋 | 同一时段查另一楼栋，返回未查到及可核对的查询状态 |
| 地点 | 真实工具查询校园卡中心，返回可打开的地点标识 |
| 指南 | 课程网关成功使用索引资料并返回可打开的段落出处 |
| 注入 | 返回咨询范围提示，工具无执行 |
| 断开 | 调用状态为被拒，页面仍提供直接查询入口 |
| 工单副作用 | 咨询前后工单数量一致 |

## 发布与验收

- 本机 Python 3.12.14 在洁净虚拟环境运行 `python -m pytest -q`，159 passed，退出 0。Compose 执行 `docker compose --env-file .env run --rm --no-deps --build test`，159 passed，退出 0。场景见[场景映射](scenario-matrix.md)。
- `python scripts/check_standards.py` 报告 0 项缺陷。`openspec validate --all --strict --no-interactive` 共 11 项通过。`node --check` 检查两份应用 JS，结果通过。
- 隔离 Chrome 在 1440 px 和 390 px 宽度实测学生首页、地图键盘选点、菜单、真实问答与可编辑报修预填。管理员实测 TXT/Markdown 提取后的预览、真实向量发布、学生可见性及撤下，也实测发布停网公告、楼栋筛选与撤下。维修端继续打开原工作台。
- 部署前对原数据卷使用 SQLite backup API 备份，以 `PRAGMA integrity_check` 核对备份，保存在 Git 忽略的 `instance/backups/pre-logistics-20261207-195719.sqlite3`。旧应用镜像已标记为 `campus-repair:before-logistics-service`。
- `docker compose --env-file .env up --build -d --wait` 成功更新原项目。主应用和 MCP 容器健康，主站绑定 127.0.0.1:8000，工具容器使用同构镜像层、私有网络及只读 SQLite 卷。主应用镜像 ID 为 `sha256:0e0ec75886606865fcb6c372baf9d828905706bcbc5f1582962a2c3e9746650f`。
- 部署后的正式数据卷 `user_version=2`，完整性检查为 `ok`。迁移前后 3 个账户、7 条工单、21 条事务事件、1 条评价一致。初始指南已生成 12 段课程向量。使用现有演示账号实测学生地点与公告问答、已引用的指南、管理员工具记录和维修端工单列表。两个真实 MCP 工具各记录了一次成功。

教师账号访问及组内另一人异机评审待验证。
