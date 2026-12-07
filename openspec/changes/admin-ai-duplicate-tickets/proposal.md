## Why

同一栋楼短时间内可能收到多条关于同一故障的报修。管理员需要在分配前快速找到可能相关的工单，并根据原始详情判断。

## What Changes

- 管理员工单详情新增「检查疑似重复」，匹配近期同楼栋、同分类的在办工单，并使用课程 AI 网关辅助比较故障现象。
- 结果展示候选、提交时间和核对依据，并可打开原工单。网关不可用或线索不足时展示本地待核对候选。
- 通过独立虚构数据和课程网关验收后部署到现有 Compose 应用。

## Capabilities

### New Capabilities

- `admin-ai-duplicate-detection` 为管理员提供只读疑似重复工单建议。

### Modified Capabilities

- `engineering-governance` 明确学生报修建议和管理员查重建议的独立边界。

## Impact

增加管理员工单详情卡片和 Flask 接口，复用课程网关、配额、既有数据字段及部署环境。
