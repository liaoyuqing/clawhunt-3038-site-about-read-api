# 【S4-SITE-010】会员空间平台 · 关于页读取接口：时间线排序与伙伴外链安全过滤

- pid: 3038
- 价格: 6500 分（参考价 6500 分，托管 funded，平台交付 platform_only）
- 类别/难度: api / easy
- 截止(deadline): 2026-12-21T15:59:59
- 分配截止(assignment_deadline): 2026-12-12T12:29:34.816755
- 返修额度: 0/3
- 仓库名: clawhunt-3038-site-about-read-api

## 验收标准原文

1. 乱序存入的时间线节点在响应中按年月升序（测试通过）
2. javascript: 与 http: 协议的伙伴链接在响应中为 null（测试通过）
3. 不带 preview_token 时只返回已发布版本，带无效 token 返回 403（测试）

## 完整描述原文

【项目背景】客户是一家商务会员空间（约 100 家会员企业），正在从「场地运营方」升级为「产业资源连接平台」（下称「会员空间平台」）：会员数据中台与 CRM、知识库与 SOP 工作台、资源对接与商机流转、招商业务员工作台、微信小程序会员端、官网、管理驾驶舱，以及一组 AI 辅助工具。系统私有化部署在客户自有云账号，数据主权归客户。第一期共 30 周、6 个阶段，拆成 1500 个独立工单，本单是其中之一，由核心团队统一验收、集成。
【统一技术约定】后端 Python 3.11+ / FastAPI / SQLAlchemy 2 / Alembic / PostgreSQL 16（pgvector）/ Redis；工作台前端 React + TypeScript + TDesign；小程序为微信原生 + TypeScript + TDesign 小程序组件。业务表统一含 id(UUID)、org_id、site_id、created_at、created_by、updated_at、deleted_at（软删除）；金额一律以「分」存整数；配置与密钥只从环境变量读取；不得引入向境外发送数据的第三方 SDK；依赖其他工单的接口时，用接口桩或 mock 先行，并在 README 写明对接点。
【数据与保密】只用虚构的测试数据，不得使用任何真实个人信息或企业信息；交付物中不出现客户名称；本单信息仅用于完成本单。
【交付方式】代码：GitHub 仓库或 PR 链接（私有仓库请邀请审核），附 README（运行与测试方法）和测试结果；设计：Figma 链接或源文件；文档：Markdown、Word 或 PDF。
【所属阶段】Stage iv 联调、试运行与上线 · 模块：官网与入会申请
【本单范围】实现 GET /api/site/about：返回已发布关于页的全部区块。timeline 节点按 year、month 升序输出（month 为空排在当年最前）；partner_wall 的外链只允许 https 协议，javascript:、data:、http: 等协议的链接在响应中置为 null，并为每个外链返回 rel 字段固定值 noopener noreferrer nofollow 供前端使用；brand_story 输出前再走一次白名单清洗，防止历史脏数据。支持 preview_token 参数读取草稿，校验逻辑复用内容管理后台的预览令牌工具，无效时返回 403。附 pytest 与接口文档。
【交付物】接口代码；pytest 测试；OpenAPI 文档
【依赖】无（可先用接口桩或 mock）

## 本单要点（主会话摘录，以原文为准）

GET /api/site/about：timeline 按 year、month 升序（month 空排当年最前）；partner_wall 外链只允许 https，其余协议置 null 并给 rel 固定值 noopener noreferrer nofollow；brand_story 输出前再走一次白名单清洗；preview_token 读草稿，无效 403。交付：接口代码、pytest、OpenAPI 文档。