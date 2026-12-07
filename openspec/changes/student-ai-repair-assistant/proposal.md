## Why

学生口语报修容易遗漏维修人员需要的线索，当前提示卡只能按关键词判断。接入教师提供的课程网关，支持在提交前整理描述、分类和提示补充信息。

## What Changes

- 学生主动请求文本建议，独立采用描述草稿或分类，继续编辑并手动提交。表单保留采用草稿前的原文。
- 服务端接入课程网关 `course-chat`，最小化出站文本并校验模型输出。模型异常时继续提供基础提示和手动报修。
- 通过隔离测试和虚构报修的真实网关验证后部署至现有 Compose 服务。

## Capabilities

### New Capabilities

- `student-ai-repair-assistance` 提供学生发起报修时的可编辑草稿、建议分类和补充提示。

### Modified Capabilities

### Impact

学生报修页面、Flask API、环境配置、Compose 与验证记录。沿用已有工单字段与数据库持久卷。
