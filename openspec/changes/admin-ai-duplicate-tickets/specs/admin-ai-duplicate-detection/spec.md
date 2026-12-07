## Purpose

帮助后勤管理员在处理报修时发现同一楼栋短时间内可能相关的在办工单，提供可核对的故障线索和原工单入口，避免重复安排同一故障的现场检查。

## ADDED Requirements

### Requirement: Administrator-only duplicate review

系统 SHALL 在管理员工单详情提供主动检查。服务 MUST 校验身份、管理员角色、CSRF 及当前工单访问权限。检查结果只供人工核对，MUST 保持工单、状态和处理历史原样。

#### Scenario: AD01 管理员查看建议
- **WHEN** 管理员在有候选的在办工单详情发起检查
- **THEN** 页面展示临时建议、故障线索和可打开的候选工单，仍可走正常业务流程

#### Scenario: AD02 拒绝未授权检查
- **WHEN** 未登录、非管理员、CSRF 无效、目标不存在或请求包含非空输入
- **THEN** 请求被拒绝且不会访问模型

### Requirement: Bounded and private candidate comparison

系统 SHALL 查找同楼栋、同分类和提交时间相差不超过48小时的在办候选。演示工单与常规工单各自在同组内比对，最多比较5条。模型输入 MUST 限于故障词表中的词、已有分类、临时编号和同一地点标记；输出 MUST 只引用提供的候选和固定类型的依据。

#### Scenario: AD03 候选与模型输出约束
- **WHEN** 当前工单附近有同类、不同楼栋、超时窗、终态及同楼栋候选
- **THEN** 仅允许范围内候选进入比对，以本地原工单作为结果依据，任何未知候选或依据均触发本地提示

### Requirement: Operational fallback and release verification

网关禁用、超时、错误、配额不足或缺少白名单线索时，系统 SHALL 显示本地候选供人工核对。无候选或目标已办结时 MUST 跳过网关。上线 MUST 使用版本化的虚构数据验证准确性与无副作用。

#### Scenario: AD04 退化与空态
- **WHEN** 模型不可用、缺少线索、没有候选或目标已办结
- **THEN** 页面显示带来源的本地候选或对应空态，管理员仍可继续处理工单

#### Scenario: AD05 课程网关与 Docker 验收
- **WHEN** 在独立数据中使用真实网关运行固定的虚构候选集
- **THEN** 通过版本化阈值，部署的应用健康且可访问管理员检查功能
