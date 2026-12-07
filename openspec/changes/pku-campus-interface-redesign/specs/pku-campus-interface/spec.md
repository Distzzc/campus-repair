## Purpose

为北京大学校内报修提供一致的视觉身份和易读、可操作的网页界面，使三个角色都能更快找到各自的服务入口、工单状态和下一步操作。

## ADDED Requirements

### Requirement: Peking University visual identity

系统 SHALL 在身份页面和工作区呈现北京大学校园报修标识、北大红主色和统一字体层级。装配官方字体资源的运行环境 MUST 从应用同源加载方正大标宋简体及方正黑体简体。

#### Scenario: PV01 校园身份与同源字体
- **WHEN** 用户打开登录页、注册页或任一角色工作台
- **THEN** 北京大学校名及暖底红色主题清晰可见，工作区和身份页采用统一的图文层级，配置的官方字体实际加载

### Requirement: Responsive operational pages

系统 SHALL 为工单、表单、详情、统计、个人和帮助提供统一的桌面与移动端样式。导航、状态、筛选及按钮 MUST 保持可识别和可操作。

#### Scenario: PV02 三角色和窄屏可用
- **WHEN** 用户在宽屏或窄屏打开自己的工作区和工单
- **THEN** 页面适配视口，保留本角色的快捷入口、工单字段和状态，键盘可找到主要操作

### Requirement: Preserved service interactions

现有登录、报修、授权、工单动作及 AI 辅助 MUST 沿用原业务流程和响应，表单仍提供加载、空态和错误反馈。

#### Scenario: PV03 端到端操作与发布
- **WHEN** 在隔离浏览器完成三角色工单操作并部署到现有 Compose 应用
- **THEN** 既有工单及 AI 入口可用，健康检查通过，使用原数据卷
