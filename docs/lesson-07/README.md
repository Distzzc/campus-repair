# Lesson 07 交付与评审索引

日期：2026-11-02（Asia/Shanghai）。当前骨架的实施证据和未完成的课程验收如下。

| 交付项 | 证据/检查方法 | 当前结论 |
| --- | --- | --- |
| 规划、严格校验、能力/Scenario | [归档变更](../../openspec/changes/archive/2026-11-02-bootstrap-project-foundation/)、[主规约](../../openspec/specs/)、[归档记录](archive.md)、[26场景映射](../verification/scenario-matrix.md) | 四项主规约已同步；变更已归档，历史验证证据保留 |
| 实现与本地/容器运行 | [实施记录](../verification/implementation.md)、[本地pytest](../verification/pytest-local.txt)、[洁净本地](../verification/clean-local-results.json)、[容器结果](../verification/compose-results.json) | 自动化运行已执行，见原始证据 |
| 常驻规范及生效 | [AGENTS](../../AGENTS.md)、[六类规范](../standards/)、test_governance.py隔离代码变异检查 | 当前AST依赖/命名与文档检查已执行；真正新会话待验证 |
| 数据不入Git/镜像 | [真实上下文检查](../verification/context-results.json) | 本地原生Git与真实Docker夹具已执行 |
| 仓库地址可访问/教师权限 | 地址见README；教师本人访问或维护者核对协作者权限 | 待验证，不能代替教师身份访问 |
| 全历史密钥 | 按所有可获取refs扫描已提交blob及未提交内容，记录范围/工具/命中 | [本地规则扫描](../verification/secret-scan.json)0命中；最终提交及远端历史仍待审查，不凭.gitignore保证 |
| 骨架标签 | 在实现提交后创建明确骨架tag，记录commit和tag | 待用户授权提交/打标签；未将旧提交标为新骨架 |
| 组内peer review | [评审记录模板](peer-review.md) | 待另一位成员在自己的机器执行 |

这里归档课程交付索引和人工评审模板；详细运行记录按设计保留在docs/verification/并通过相对链接引用，不复制生成互相冲突的多份结果。

不能将自动化通过标为教师权限、真实新会话或另一人异机评审通过；最终交付需补足这些独立证据。

## 后续主要业务版本

`complete-repair-workflow`已进入主要业务/UI/Docker实施，真实账户/工单流程及新验证见[业务验证记录](../verification/workflow.md)。原骨架归档及其结果为历史基线，不将后续实现或本机浏览器测试冒充另一人异机评审。

## 学生 AI 报修助手

第一期 `student-ai-repair-assistant` 提供学生报修前的描述整理、建议分类与补充提示。部署方式、隔离检查、课程网关评测和浏览器实测见[学生 AI 验证记录](../verification/student-ai-repair-assistant.md)。

## 管理员疑似重复工单

第二期 `admin-ai-duplicate-tickets` 的课程网关评测、管理员浏览器验收及展示容器状态见[管理员疑似重复工单验证](../verification/admin-ai-duplicate-tickets.md)。

## 维修端处理时间线摘要

第三期 `worker-ai-timeline-summary` 的课程网关评测、维修浏览器验收与 Docker 部署见[维修端处理时间线摘要验证](../verification/worker-ai-timeline-summary.md)。

## 学生报修科普

学生端增强 `student-repair-advice` 的两套课程网关评测、科普卡浏览器操作及 Docker 部署见[学生报修科普验证](../verification/student-repair-advice.md)。

## 北京大学校园报修界面

`pku-campus-interface-redesign` 的官方视觉资源、桌面与移动端浏览器、三角色闭环及部署记录见[北京大学校园报修界面验证](../verification/pku-campus-interface-redesign.md)。

## 北京大学校园后勤服务台

`extend-campus-logistics-service-desk` 的燕园地图、公告、知识库、学生问答、真实课程向量和 MCP 工具验证见[后勤服务台验证](../verification/campus-logistics-service-desk.md)。

## 第 11 课验收

课程验收命令及录屏核对、七类核查清单、评审与高风险记录统一收录在 [reports/README.md](../../reports/README.md)。
