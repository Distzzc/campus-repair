# 能力、Scenario、测试及证据映射

首表对应项目骨架，后续各节记录已扩展的业务场景。实际运行结果在各版本验证记录中。

| 能力 | Scenario | 自动化/文档检查 | 任务 |
| --- | --- | --- | --- |
| C1 | F01、F02 | test_foundation.py：启动/独立实例；test_runtime.py：真实服务 | 1.1、1.4、2.2 |
| C1 | F03、F04、F05 | test_foundation.py：必填、非法输入、边界、子进程监听前失败 | 1.2、2.2 |
| C1 | F06、F07、F08 | test_foundation.py：CLI幂等、启动依赖失败、连接关闭 | 1.3、2.2 |
| C2 | H01、H02 | test_health.py：查询观测、实际锁超时、文件移除恢复；test_runtime.py：真实HTTP故障恢复 | 1.4、2.3 |
| C2 | H03、H04、H05 | test_health.py：404/405/500/标准错误与协议头/脱敏 | 2.3 |
| C2 | H06、H07、H08 | test_health.py：UUID/HEAD/一行JSON/字段级别/哨兵；真实Gunicorn日志检查 | 2.4 |
| C3 | R01 | README洁净本地复现、test_runtime.py | 4.1、5.1 |
| C3 | R02 | Compose洁净构建/init/app健康/非root/端口校验 | 3.2、3.3、5.1 |
| C3 | R03 | 隔离Compose卷写哨兵、down/up、重复初始化再查询 | 3.5、5.1 |
| C3 | R04 | test_runtime.py：备份/恢复/停机；隔离容器备份恢复/停机 | 3.5、5.1 |
| C3 | R05 | test_runtime.py：受控失败/恢复/宿主哨兵；Compose test | 2.1、2.5、3.4 |
| C3 | R06 | test_governance.py、Git忽略检查、真实Docker上下文夹具检查 | 3.1、5.2 |
| C4 | G01、G02、G04 | test_governance.py文档/AST/隔离代码变异；六份领域规范与AGENTS审阅 | 4.2 |
| C4 | G03 | test_governance.py映射完整性；实施记录逐项核验 | 4.3、5.2 |

治理自动化只能证明所检查的依赖/命名/文档约束；真正另起会话和另一人异机评审需独立证据，不能冒充已执行。

## 学生 AI 报修助手

| Scenario | 验证途径 |
| --- | --- |
| AI01 | `test_AI01_suggestion_is_read_only_and_original_is_saved`，浏览器采用、编辑、提交和原文对照 |
| AI02 | `test_AI02_authentication_csrf_role_input_and_quota` |
| AI03 | `test_AI03_*`，配置、脱敏、事务边界、地址校验、TLS 主机名和输出校验 |
| AI04 | `test_AI04_*`，受控超时、模型禁用和失败时手动报修，浏览器回退 |
| AI05 | Docker 健康检查、学生端实测和 `repair-assist-v1` 课程网关评测 |

## 管理员疑似重复检查

| Scenario | 验证途径 |
| --- | --- |
| AD01 | `test_AD01_AD03_admin_matches_only_authorized_local_candidates`，浏览器检查并打开原工单 |
| AD02 | `test_AD02_checks_role_csrf_resource_and_empty_body` |
| AD03 | `test_AD03_*`，时间窗、分类、楼栋、候选上限、脱敏输入和输出验证 |
| AD04 | `test_AD04_*`，以及浏览器验证空态和本地候选 |
| AD05 | 课程网关 `admin-duplicates-v1`、隔离浏览器实测与 Compose 部署 |

## 维修端处理时间线摘要

| Scenario | 验证途径 |
| --- | --- |
| WS01 | `test_WS01_selected_highlights_are_local_quotes_and_read_only`，隔离浏览器核对摘录和原文跳转 |
| WS02 | `test_WS02_denies_roles_other_worker_bad_csrf_and_extra_body` |
| WS03 | `test_WS03_*`，退回轮次、确认和更新时的刷新保护 |
| WS04 | `test_WS04_*`，数据最小化、建议编号校验、上限、缺失及回退 |
| WS05 | 课程网关 `worker-timeline-v1`、隔离浏览器与展示 Docker |

## 学生报修科普

| Scenario | 验证途径 |
| --- | --- |
| SA01 | `test_SA01_*`，检查独立科普、原草稿与提交流程 |
| SA02 | `test_SA02_*`，匹配范围、主题枚举和无适用结果 |
| SA03 | `test_SA01_SA02_SA03_catalog_matching`、`test_SA02_SA03_topic_cannot_promote_risk_or_override_priority`，浏览器验证等待、回退和描述变动 |
| SA04 | 原助手与科普固定集的真实网关评测、隔离浏览器和 Compose 部署 |

## 北京大学工作台界面

| Scenario | 验证途径 |
| --- | --- |
| PV01 | Chrome 登录、注册和工作台检查，同源方正字体加载、校名、真实校景和样式 |
| PV02 | Chrome 宽屏与窄屏验证菜单、状态深链接、筛选、列表、表单和详情；检查横向溢出与键盘焦点 |
| PV03 | 隔离库三角色报修闭环、附件及 AI 功能浏览器验证，本地及 Compose 回归，现有容器健康和数据卷 |

## 北京大学校园后勤服务台

| 场景 | 自动化与运行证据 |
| --- | --- |
| LI01–LI02 | `tests/test_logistics.py` 验证旧工单保留、学生入口和地图，浏览器检查桌面、手机和键盘选点 |
| LI03–LI04 | `tests/test_logistics.py` 验证时段边界、楼栋筛选、版本冲突、权限与 CSRF |
| LI05–LI06 | `tests/test_logistics.py` 验证资料提取、发布切换、并发撤下与索引失败，浏览器核对管理员预览和学生可见性 |
| LA01–LA05 | `tests/test_logistics.py`、固定评测集和真实课程网关评测验证引用、追问、预填、安全和隔离 |
| LM01–LM03 | `tests/test_logistics.py` 验证协议约束、冻结工具、越权和错误结果，隔离 Compose 验证真实调用链 |

[运行记录](campus-logistics-service-desk.md)
