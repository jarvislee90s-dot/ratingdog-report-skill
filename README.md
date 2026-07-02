# Ratingdog 评级报告抓取 Skill

从 [ratingdog.cn](https://www.ratingdog.cn) 抓取公司 YY 评级信用分析数据，按产业/城投/金融三种主体模板重组文字分段，生成标准化的衡泰评级报告 Markdown 文件。

## 工作流程

```
公司名 + 输出目录
    │
    ▼
┌─────────────────────────┐
│  fetch_ratingdog.py      │  Python 脚本
│  - 从 .env 读取凭据       │
│  - 登录 API 获取 token    │
│  - 搜索公司 → issuerId    │
│  - 获取 GetIssuerDetail   │
│  - 保存 .ratingdog_raw.json │
└───────────┬─────────────┘
            │
            ▼
┌─────────────────────────┐
│  SKILL.md 工作流          │  Agent 重组
│  - 读取 JSON              │
│  - 按 issuerType 选模板    │
│  - 板块顺序调整 + 编号分段  │
│  - 输出 .md 文件           │
└─────────────────────────┘
```

## 文件结构

```
ratingdog-report-skill/
├── README.md
├── .gitignore
├── .env                          # 凭据（不入库，需手动创建）
├── fetch_ratingdog.py            # Python 数据获取脚本
├── SKILL.md                      # Agent 工作流清单
├── reference/                    # 参考案例
│   └── 安福县海能实业-衡泰评级报告_2026-06-11.md
├── docs/                         # 设计文档和实现计划
│   └── superpowers/
│       ├── specs/
│       │   └── 2026-07-02-ratingdog-scraper-skill-design.md
│       └── plans/
│           └── 2026-07-02-ratingdog-scraper-skill.md
├── 厦门建发股份有限公司-衡泰评级报告_2025-05-16.md       # 示例产出
├── 南昌市政公用集团有限公司-衡泰评级报告_2025-07-17.md   # 示例产出
├── 中国投融资担保股份有限公司-衡泰评级报告_2025-10-24.md # 示例产出
└── 上海国际集团投资有限公司-衡泰评级报告_2026-01-23.md   # 示例产出
```

## 安装

### 1. 部署 skill

将文件复制到 agent 的 skill 目录：

```
C:/Users/bunny/.agents/skills/ratingdog-report/
├── SKILL.md
├── fetch_ratingdog.py
├── .env
└── reference/
    └── 安福县海能实业-衡泰评级报告_2026-06-11.md
```

### 2. 配置凭据

在 skill 目录下创建 `.env` 文件：

```
RATINGDOG_PHONE=你的手机号
RATINGDOG_PASSWORD=你的密码
```

### 3. 依赖

```bash
pip install requests
```

## 使用

### 命令行

```bash
python fetch_ratingdog.py --company "广州洁特生物过滤股份有限公司" --output-dir "输出目录"
```

参数：
- `--company`（必填）：公司名称
- `--output-dir`（必填）：输出目录
- `--year`（可选）：指定年报年份，默认最新
- `--token`（可选）：直接传入 Bearer token，跳过登录

### Agent Skill

在 agent 中触发 `/ratingdog-report`，提供公司名和输出目录即可。

## 三种主体模板

| 主体类型 | issuerType | basicTypes | 输出板块顺序 |
|---------|-----------|------------|------------|
| 产业 | 1001 | 5块 | 股东背景→所处行业→经营→财务→总结→重点关注 |
| 城投 | 1002 | 空 | 股东背景→区域环境→经营→财务→总结→重点关注 |
| 金融 | 1003 | 4块 | 公司治理→经营→财务→监管指标→总结→重点关注 |

### 经营情况维度排序

所有模板统一按 `生产→采购→销售→其他` 排序，有内容的维度才输出，无内容的跳过，序号保持连续。

### 财务情况维度排序

所有模板统一按 `盈利→资产→负债→其他` 排序，同样跳过无内容的维度，序号连续。

## 认证机制

脚本通过 ratingdog 的 REST API 认证：
1. 设置 `RatingDog.TenantId=394` cookie
2. 调用 `POST /api/TokenAuth/Authenticate`，使用 `UserNameOrEmailAddressOrPhone` + `password` + `internationalPhoneCode` 字段
3. 获取 `accessToken`，用于后续搜索和详情 API

如果密码变更，更新 `.env` 文件即可。
