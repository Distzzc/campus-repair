# 北京大学校园后勤服务台

面向学生、后勤管理员和维修人员的校园后勤服务。当前已提供完整中文工作台与真实业务闭环，采用Python3.12、Flask、SQLite、Jinja2、原生HTML/CSS/JavaScript、pytest与Docker Compose。

## 打开应用

本机Docker部署后打开 **http://127.0.0.1:8000/**。未登录会进入登录页；**http://127.0.0.1:8000/register** 可真实注册三种账户类型。

| 角色 | 可使用的功能 | 注册条件 |
| --- | --- | --- |
| 学生 | 后勤地图、公告、指南、AI 咨询，以及发起和查询本人报修 | 直接注册 |
| 后勤管理员 | 公告与指南发布、MCP 工具连接和记录、工单调度、数据概览 | 管理员邀请码 |
| 维修人员 | 获派任务、接单、处理记录、提交结果、数据概览 | 维修人员邀请码 |

工作台、工单筛选/搜索/分页、详情时间线、附件、统计、个人信息和帮助页面均为实际功能。基础描述提示只依据关键词与缺失信息规则，**未调用AI**、不判断原因、不自动提交。学生发起报修可主动使用课程网关的 AI 整理。管理员可在在办工单详情检查疑似重复。

## 北京大学界面与字体

站点采用北京大学视觉形象识别系统的网页标准色和中文校名字样。登录及工作台使用有明确开放许可的燕园照片。素材出处与版式参考见[界面改版验证](docs/verification/pku-campus-interface-redesign.md)。

本机正式字体从[北京大学标识管理办公室下载专区](https://vim.pku.edu.cn/xzzq/)下载「视觉形象识别系统建议字体」。解压得到方正字体目录后，按下列命令将方正大标宋简体与方正黑体简体准备为浏览器字体。字体输出目录由 Git 忽略，供校内授权部署。应用也支持系统中文字体作为缺省样式。

```sh
python -m pip install fonttools brotli
python scripts/prepare_pku_fonts.py /path/to/JianYiZiTi/fangzheng
docker compose --env-file .env up --build -d
```

## 代码与准备

```sh
git clone https://github.com/Distzzc/campus-repair.git
cd campus-repair
cp .env.example .env
```

已有.env不要覆盖。代码是否已推送、教师权限及另一人异机评审需独立确认。没有公开的默认密码：演示账号student/admin/worker的密码来自本机.env的DEMO_PASSWORD，交付时另行直接提供，不写进Git文档。数据库只保存Argon2id散列。

生成演示配置和角色邀请码（仅填缺失项，不覆盖既有值）：

```sh
python3.12 scripts/configure_demo.py
```

需要Python3.12；Docker本身不需要本机安装Python依赖。也可手工编辑.env：DEMO_MODE=true，填写至少12字符的DEMO_PASSWORD，以及两个至少16字符的邀请码。学生注册不需要邀请码。首次seed创建6条演示工单；真实注册账号和新增工单独立持久化。

## Docker启动与测试

```sh
docker compose --env-file .env up --build -d
docker compose --env-file .env ps
curl -i http://127.0.0.1:8000/health
docker compose --env-file .env run --rm --no-deps --build test
```

默认127.0.0.1:8000，修改HOST_PORT时同步改访问地址。init服务准备专属卷、降权，依次init-db→migrate-db→可选seed；app以UID10001运行，镜像固定Python补丁版和digest，生产不装pytest。named volume存/data/campus-repair.sqlite3，包含业务、会话与校验后的附件BLOB；不挂载本机源码。init或配置失败时app不启动。

```sh
docker compose --env-file .env logs --tail 100 app
docker compose --env-file .env down
```

down保留数据卷；不要用down -v日常停机。Gunicorn单worker、timeout30、graceful10，停机宽限15秒；healthcheck每10秒、超时3秒、3次重试、启动宽限10秒。

## 本地运行

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.lock
python -m pip install --no-deps --no-build-isolation -e .
mkdir -p instance
```

把.env中DATABASE_PATH换成本机项目instance/campus-repair.sqlite3的绝对路径；路径有空格须用引号包住。应用不隐式发现.env，以下命令显式加载：

```sh
FLASK_SKIP_DOTENV=1 dotenv -f .env run -- python -m flask --app campus_repair.cli:create_cli_app init-db
FLASK_SKIP_DOTENV=1 dotenv -f .env run -- python -m flask --app campus_repair.cli:create_cli_app migrate-db
FLASK_SKIP_DOTENV=1 dotenv -f .env run -- python -m flask --app campus_repair.cli:create_cli_app seed-logistics
FLASK_SKIP_DOTENV=1 dotenv -f .env run -- python -m flask --app campus_repair.cli:create_cli_app seed-demo
dotenv -f .env run -- gunicorn -c gunicorn.conf.py --bind 127.0.0.1:8000 wsgi:app
```

不需要演示工单时跳过 seed-demo。init-db 建立空库，migrate-db 顺序应用版本化迁移，seed-logistics 补齐初始指南。Ctrl+C 停止前台进程。

## 配置表

| 变量 | 默认/必填 | 规则 |
| --- | --- | --- |
| APP_ENV | 必填 | development/testing/production |
| DATABASE_PATH | 必填 | 绝对.sqlite3文件；父目录已存在可写；禁止URI/内存库/目录/相对路径 |
| LOG_LEVEL | INFO | DEBUG/INFO/WARNING/ERROR；请求完成日志始终保留 |
| DB_TIMEOUT_SECONDS | 2 | 十进制整数1–10 |
| HOST_PORT | 8000（Compose） | 十进制整数1024–65535，仅绑定127.0.0.1 |
| COOKIE_SECURE | false | 精确true/false；本机HTTP为false；HTTPS正式部署必须true |
| DEMO_MODE | false | 精确 true/false，启用演示账号、工单和带演示标记的后勤内容 |
| DEMO_PASSWORD | 空，seed时必填 | >=12字符，真实值只写忽略的.env；首次创建演示账户使用 |
| ADMIN_INVITE_CODE | 空 | 非空>=16字符；空则拒绝管理员注册 |
| WORKER_INVITE_CODE | 空 | 非空>=16字符；空则拒绝维修人员注册 |
| MCP_AUTH_TOKEN | 空 | 32–128 个 URL 安全字符，供主应用与内部 MCP 进程共享。空值禁用工具调用 |

基础必填缺失/空值CONFIG_MISSING，非法CONFIG_INVALID，数据库不可达DATABASE_INIT_FAILED；可选日志/超时显式空值非法，邀请码/演示密码空值代表禁用或未配置。Compose固定传入APP_ENV=production、DATABASE_PATH=/data/campus-repair.sqlite3及上述白名单，不透传主机绝对路径。会话是不透明随机令牌，摘要存数据库，8小时过期，退出删除，Cookie HttpOnly/SameSite=Lax；没有硬编码Flask签名密钥。

## 学生 AI 报修助手

学生登录后打开「发起报修」，填写故障描述并点击「AI 整理」。助手提供描述草稿、分类和补充提示。可单独采用草稿或分类，编辑后再提交。详情页可查看采用草稿前的原始描述。网关不可用时页面显示基础提示，学生仍可继续手动报修。

「AI 整理」还可显示报修科普和注意事项，初期覆盖空调不制冷、宿舍床铺加长和地砖破损。冒烟、焦味、打火及床铺结构异常会先显示本地安全提示。模型不可用时也可展示匹配的本地卡片。科普内容独立于可采用的工单草稿。 [科普验证记录](docs/verification/student-repair-advice.md)

在本机忽略的 `.env` 中设置课程网关配置，Compose 启动或重建 app 时加载。空密钥仅启用本地提示。AI 按钮将最小化、模式脱敏的故障描述发送到课程网关，具体地点请填独立的地点栏。

| 变量 | 默认值 | 规则 |
| --- | --- | --- |
| AI_BASE_URL | `https://ai-gateway.devops.hello1023.com/v1` | 固定的课程 HTTPS 白名单 |
| AI_API_KEY | 空 | 在课程网关领取，仅设置于运行环境 |
| AI_MODEL | `course-chat` | 课程对话模型 |
| AI_TIMEOUT_SECONDS | 8 | 1–15 秒总等待上限 |

评测使用版本化虚构样例，详见[学生 AI 验证记录](docs/verification/student-ai-repair-assistant.md)。

## 后勤公告、地图和知识库

学生登录后可在工作台选择「问后勤」「后勤公告」「燕园地图」和「办事指南」。地图可按服务类别或名称筛选，点位详情有公开出处。咨询结果可打开公告、地图和引用段落。选择「带入内容去报修」后，学生可核对和编辑再提交。演示模式可试问「演示楼 A3 现在有停水公告吗？」。

管理员打开「后勤内容管理」可保存和发布公告，也可上传 UTF-8 的 TXT 或 Markdown（64 KiB 内）。发布指南前核对预览、来源及可发送范围；课程向量生成完整后才切换版本。撤下的内容即时退出学生浏览与检索。公告按燕园楼栋与北京时间有效期计算。初始公开指南提供关键词查询，可用下方命令补齐其课程向量索引。

```sh
docker compose --env-file .env exec -T app flask --app campus_repair.cli:create_cli_app seed-logistics --index
```

在忽略的 `.env` 设置随机 `MCP_AUTH_TOKEN`，重新启动 Compose，以管理员打开「MCP 工具」，选择「连接并发现」。两项工具为 `list_active_notices` 与 `find_campus_place`。连接和调用元数据可在同页核对。应用和协议进程通过专用内网连接，工具容器挂载只读数据库。课程对话和向量请求沿用固定 HTTPS 网关。模型、知识向量或工具不可用时，学生仍可直接查询已发布内容并使用报修。

在独立的演示 Compose 实例运行真实问答评测。脚本提示输入该实例的演示密码，验证后恢复工具连接。

```sh
python scripts/evaluate_logistics.py --base http://127.0.0.1:8321
```

[后勤服务台验证记录](docs/verification/campus-logistics-service-desk.md)

## 管理员疑似重复工单检查

以管理员身份打开「工单列表」，进入一条在办工单并点击「检查疑似重复」。系统从同楼栋、同分类且提交时间相差不超过 48 小时的在办工单中选取候选。课程网关比较白名单故障词，每条建议可以打开原工单核对。同一栋楼的多条断网报修可以作为体验样例。

建议只供人工核对。网关异常、未配置或故障线索不足时显示本地候选。有无 AI 建议都可照常分配和处理工单。功能使用上面的课程网关配置。[验证记录](docs/verification/admin-ai-duplicate-tickets.md)

## 维修人员处理时间线摘要

维修人员在获派工单详情点击「整理处理时间线」，可查看报修现象、本轮处理要点和当前进度。摘录可跳回原记录。学生退回工单时，摘要单独展示退回理由，本轮处理从退回后开始。网关不可用时显示本地近期记录，仍可通过原按钮处理工单。 [验证记录](docs/verification/worker-ai-timeline-summary.md)

## 演示数据重置

seed默认幂等，不覆盖既有用户密码或真实数据。只有明确需要时执行：

```sh
docker compose --env-file .env exec -T app python -m flask --app campus_repair.cli:create_cli_app seed-demo --reset --yes
```

重置仅删除demo标记的示例工单、重建示例数据、用当前DEMO_PASSWORD更新demo账号并撤销其会话。真实注册用户及非demo标记工单保留。修改.env后需重新up以更新容器环境。不会自动执行此重置。

## 业务规则与API

状态：待分配→待接单→处理中→待确认→已完成；学生在待确认反馈未解决→处理中并保留负责人。学生仅待分配/待接单可取消→已取消；终态不可再变更。每次动作原子保存操作人、时间、前后状态、说明与version；已完成工单仅本人可评价一次。

API前缀/api/v1：session、register/login/logout、tickets、tickets/id/actions、tickets/id/review、tickets/id/attachments、attachments/id、workers、stats。成功为data/request_id；错误为error(code/message/details)/request_id。业务写入需CSRF及UUID Idempotency-Key；同主体同操作同键同体24小时重放，异体409；动作需version，过期409。未登录401、越权403、未知404、校验400、状态冲突409、登录限流429。

每角色逐工单/附件授权；学生本人、维修获派、管理员全部。图片PNG/JPEG/WebP，每张<=5MB，每单<=10张，校验实际内容和像素尺寸。筛选status/category/priority/q、page>=1、page_size1–100默认20，非法或未知筛选报400；按created_at DESC,id DESC稳定排序。

GET /health免认证，每次读数据库元信息并SELECT 1；正常200及status/checks.database/request_id，依赖失败503统一错误。服务器生成请求UUID，响应头/正文/单行JSON日志一致，不记录正文、Cookie、密码、令牌、邀请码、原始URL、SQL或敏感报修信息。

## 验证与工程规范

```sh
python -m pip install -r requirements-check.lock
python -m pip install --no-deps --no-build-isolation -e .
npm install -g @fission-ai/openspec@1.13.0
make check
make risk-checks
```

`make check` 为第 11 课验收门禁。检查 CI 与主干保护、可复跑的并发／事务／权限记录及录屏材料见 [reports/README.md](reports/README.md)。

```sh
python -m pytest -q
python scripts/check_standards.py
openspec validate --all --strict --no-interactive
```

[AGENTS.md](AGENTS.md)引用六领域规范和读取时机。路由→服务→仓储→SQLite，无反向依赖；service划事务，无事务内外部调用。基础测试和新业务测试均使用临时库；[新业务验证](docs/verification/workflow.md)关联A01–A04/W01–W06/U01–U04及浏览器/Docker证据。[当前变更](openspec/changes/complete-repair-workflow/)持续记录实施，不自动提交、推送或归档。

备份恢复见[运维规范](docs/standards/operations.md)，使用scripts/database_backup.py和SQLite backup API，不热拷活动单文件；升级前备份、保留旧镜像及恢复点，迁移回滚需恢复备份。新业务表向旧骨架增加，旧基础数据保留。

.env、数据库、日志、缓存和虚拟环境均被Git/Docker排除；锁文件/示例可提交。历史[骨架归档](openspec/changes/archive/2026-11-02-bootstrap-project-foundation/)与[课程索引](docs/lesson-07/README.md)保留，历史运行结果不代表新版本或人工peer review已通过。
