## Why

维修人员重新打开获派工单时，需要在多条记录中找到关键检查、处理结果和学生退回原因。按出处组织摘要可减少翻查时间。

## What Changes

- 在维修人员获派工单详情提供按需时间线摘要，展示报修现象、本轮处理要点和当前待确认事项。
- 课程模型筛选重点记录，页面展示原文片段并连到原记录。使用本地记录和状态提供回退。
- 用独立虚构数据验证课程网关、权限和原文引用后更新 Compose 应用。

## Capabilities

### New Capabilities

- `worker-ai-timeline-summary` 为获派维修人员提供可追溯的工单摘要。

### Modified Capabilities

- `engineering-governance` 补充维修摘要的模型边界和证据要求。

## Impact

影响维修人员工单详情、Flask API、复用的故障词表及验证记录。沿用现有课程网关和 SQLite 数据卷。
