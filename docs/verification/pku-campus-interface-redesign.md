# 北京大学校园报修界面验证

2026-12-07（Asia/Shanghai）。macOS arm64，Python 3.12.14，Docker 29.8.0 / Compose 5.5.1（Linux arm64 容器），OpenSpec 1.13.0，Chrome 158.0.8127.108。

| 检查 | 命令或环境 | 结果 |
| --- | --- | --- |
| 本地自动化 | 隔离虚拟环境中 `python -m pytest -q` | 退出 0，148 项通过 |
| Compose 自动化 | `docker compose --env-file .env run --rm --no-deps --build test` | 退出 0，148 项通过 |
| OpenSpec 严格校验 | `openspec validate --all --strict` | 退出 0，10 项通过 |
| JavaScript | `node --check campus_repair/static/app.js` | 退出 0 |
| PV01 字体与校景 | Chrome 1440×1000 和 390×844 | 校名及照片成功解码。检查字体 CSS 和 WOFF2 同源请求，方正大标宋简体和方正黑体简体均实际加载 |
| PV02 角色与移动端 | 隔离 Docker、虚构演示账号 | 三个角色显示对应的工作台和状态入口。窄屏列表、筛选及表单无页面横向溢出，菜单可用 Escape 关闭并恢复焦点 |
| PV03 业务闭环 | 隔离浏览器与独立 SQLite | 学生填单、真实网关整理并显示科普、提交附件，管理员筛选及查重、分配，维修人员接单、写记录、生成摘要、提交结果，学生确认。统计、个人信息和帮助均可打开 |
| 展示容器 | `docker compose --env-file .env up -d --no-deps --no-build --wait --wait-timeout 35 app` | 退出 0，保留 `campus-repair_campus_repair_data`。健康 HTTP 200。student 演示账号在 1440×960 与 390×844 验证新版界面，确认正版字体、实景和菜单可用。未写入验收工单 |

运行镜像 ID 为 `sha256:18c95eb8c21ac9038307d595d94009b70a81a6e3d052964deb5c3fd607822144`。前一镜像标记为 `campus-repair-app:pre-pku-ui`。跨机器同行评审待验证。

## 品牌、字体与照片来源

- 网页北大红采用 `#94070A`。中文校名字样选用下载包中的红色原图。方正大标宋简体和方正黑体简体来自官网下载包。旧字体在 Chrome 初次加载时被拒绝，重新生成 Unicode 字符映射并转成 WOFF2 后两款字体均成功加载，转换保留原字形。校用字体文件保存在 Git 忽略目录。 [北大 A7 标准色](https://old.pku.edu.cn/img/vis/20171026163443134569.pdf#page=4) · [A24 建议中文字体](https://vim.pku.edu.cn/docs/20240527144814943256.pdf#page=9) · [北大标识下载专区](https://vim.pku.edu.cn/xzzq/)
- 工作台照片为星外之神的未名湖湖心岛秋景，CC0。登录照片为 Charlie fong 的未名湖及石刻，作者发布至公有领域。展示图缩放并转为 WebP。 [湖心岛秋景照片](https://commons.wikimedia.org/wiki/File:Autumn_in_Peking_University%27s_Weiming_Lake_Island.jpg) · [未名湖及石刻照片](https://commons.wikimedia.org/wiki/File:%E6%9C%AA%E5%90%8D%E6%B9%96%E5%8F%8A%E7%9F%B3%E5%88%BB.jpg)
- 芝加哥大学获 Webby 的网站案例用于参考校园实景和主任务入口的组织。The Met 的网站案例用于参考信息层级、留白和照片说明。 [芝加哥大学 Webby 获奖记录](https://news.uchicago.edu/story/uchicago-wins-two-webby-awards-homepage-website-redesign) · [The Met 获奖页](https://websitedesignawards.com/site/the-met)
