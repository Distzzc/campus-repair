## Why

学生提交报修前需要了解常见情况和等待期间的注意事项。现有助手可以整理报修文字，但没有对应的科普内容。

## What Changes

- 在现有「AI 整理」结果下增加独立科普和注意事项卡片，先覆盖空调不制冷、宿舍床铺加长及地砖破损。
- 课程模型在本地匹配的已审核主题中选取卡片。冒烟、焦味或床铺结构异常时优先显示固定安全提示。
- 网关失败时仍可用本地主题匹配，报修表单沿用现有流程。验证通过后更新现有 Compose 应用。

## Capabilities

### New Capabilities

- `student-repair-advice` 随报修建议展示与现象相关的知识和安全注意事项。

### Modified Capabilities

- `engineering-governance` 将学生科普选题纳入有边界的 AI 辅助。

## Impact

涉及学生报修卡片、现有 API 新增科普主题、课程模型提示词和验证记录。沿用既有运行配置和 SQLite 数据卷。
