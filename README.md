# Ratingdog 评级报告抓取 Skill

从 [ratingdog.cn](https://www.ratingdog.cn) 抓取公司 YY 评级信用分析数据，按产业/城投/金融三种主体模板重组文字分段，生成标准化的衡泰评级报告 Markdown 文件。

## 工作流程

```
公司名 + 输出目录
    │
    ▼
┌─────────────────────────┐
│  fetch_ratingdog.py      │  Step 1: 下载 JSON
│  - 从 .env 读取凭据       │
│  - 登录 API 获取 token    │
│  - 搜索公司 → issuerId    │
│  - 获取 GetIssuerDetail   │
│  - 保存 .ratingdog_raw.json │
└───────────┬─────────────┘
            │
            ▼
┌─────────────────────────┐
│  format_report.py         │  Step 2: 格式化输出 MD
│  - 读取 JSON              │
│  - 按 basicTypes 选模板    │
│  - 正则格式化（去#、编号、换行）│
│  - 输出 .md 文件           │
│  - 保留 .ratingdog_raw.json │
└───────────┬─────────────┘
            │
            ▼
   {公司名}-衡泰评级报告_{日期}.md  ← 最终产物
   .ratingdog_raw.json              ← 保留供 agent 精修
```

## 文件结构

```
ratingdog-report-skill/
├── README.md
├── .gitignore
├── .env.example                  # 凭据示例（复制为 .env 后使用）
├── skill/
│   ├── fetch_ratingdog.py        # Step 1: Python 数据获取脚本
│   ├── format_report.py          # Step 2: Python 格式化输出脚本
│   ├── check_report_year.py        # Step 0: 年报年份筛选脚本
│   ├── SKILL.md                  # Agent 工作流清单
│   └── reference/                # 参考案例
│       ├── 厦门建发股份有限公司-衡泰评级报告_2025-05-16.md
│       ├── 南昌市政公用集团有限公司-衡泰评级报告_2025-07-17.md
│       ├── 中国投融资担保股份有限公司-衡泰评级报告_2025-10-24.md
│       └── 上海国际集团投资有限公司-衡泰评级报告_2026-01-23.md
└── docs/                         # 设计文档和实现计划
    └── superpowers/
        ├── specs/
        │   └── 2026-07-02-ratingdog-scraper-skill-design.md
        └── plans/
            └── 2026-07-02-ratingdog-scraper-skill.md
```

**注意**：实际运行时的产出文件默认生成在 `./{公司名}/` 下，或通过 `--output-dir` 指定，不会写入 skill 目录或本项目仓库。

## 安装

### 1. 部署 skill

将 `skill/` 目录下的文件复制到 agent 的 skill 目录：

```
C:/Users/bunny/.agents/skills/ratingdog-report/
├── SKILL.md
├── fetch_ratingdog.py
├── format_report.py
├── check_report_year.py
├── .env
└── reference/
    ├── 厦门建发股份有限公司-衡泰评级报告_2025-05-16.md
    ├── 南昌市政公用集团有限公司-衡泰评级报告_2025-07-17.md
    ├── 中国投融资担保股份有限公司-衡泰评级报告_2025-10-24.md
    └── 上海国际集团投资有限公司-衡泰评级报告_2026-01-23.md
```

### 2. 配置凭据

复制 `.env.example` 为 `.env` 并填入真实值：

```bash
cp .env.example .env
```

编辑 `.env`：

```
RATINGDOG_PHONE=你的手机号
RATINGDOG_PASSWORD=你的密码
```

或者使用浏览器 cookie 中的 `Abp.AuthToken`：

```
RATINGDOG_TOKEN=eyJhbG...
```

`.env` 已被 `.gitignore` 忽略，不会误提交。

### 3. 依赖

```bash
pip install requests
```

## 使用

### Step 0：年报筛选（可选）

```bash
python skill/check_report_year.py --company "公司名" --year 2024
```

参数：
- `--company`（必填，与 `--json-file` 二选一）：公司名称
- `--json-file`（必填，与 `--company` 二选一）：已有 JSON 文件路径
- `--year`（可选）：筛选指定 financialYear
- `--after`（可选）：筛选 publicDate >= 此日期 (YYYY-MM-DD)
- `--before`（可选）：筛选 publicDate <= 此日期 (YYYY-MM-DD)

### Step 1：下载原始 JSON

```bash
# 默认在当前目录下创建公司名文件夹
python skill/fetch_ratingdog.py --company "公司名"

# 或指定输出目录
python skill/fetch_ratingdog.py --company "公司名" --output-dir "输出目录"
```

参数：
- `--company`（必填）：公司名称
- `--output-dir`（可选，默认 `./{公司名}/`）：输出目录
- `--year`（可选）：指定年报年份，默认最新
- `--token`（可选）：直接传入 Bearer token，跳过登录

### Step 2：格式化输出 MD

```bash
python skill/format_report.py --json-file "输出目录/.ratingdog_raw.json"
```

参数：
- `--json-file`（必填）：Step 1 产出的 `.ratingdog_raw.json` 文件路径
- `--output-dir`（可选，默认 JSON 同目录）：MD 输出目录

该脚本会保留 `.ratingdog_raw.json`，供后续 agent 精修使用。

### Agent Skill

在 agent 中触发 `/ratingdog-report`，提供公司名和输出目录，agent 会依次执行 Step 1 和 Step 2。

## 三种主体模板

| 主体类型 | issuerType | basicTypes | 输出板块顺序 |
|---------|-----------|------------|------------|
| 产业 | 1001 | 5块 | 股东背景→所处行业→经营→财务→总结→重点关注 |
| 城投 | 1002 | 空 | 股东背景→区域环境→经营→财务→总结→重点关注 |
| 金融 | 1003 | 4块 | 公司治理→经营→财务→监管指标→总结→重点关注 |

### 关于经营/财务段落的维度排序

脚本目前按 JSON 原始顺序输出，不做维度重排。

如果用户要求 "agent整理语序""agent精修""agent重组" 等，agent 会按需对经营/财务子段做维度归类重排。具体排序规则见 `SKILL.md` 的 "Agent 精修" 部分。

## 认证机制

脚本通过 ratingdog 的 REST API 认证：
1. 设置 `RatingDog.TenantId=394` cookie
2. 调用 `POST /api/TokenAuth/Authenticate`，使用 `UserNameOrEmailAddressOrPhone` + `password` + `internationalPhoneCode` 字段
3. 获取 `accessToken`，用于后续搜索和详情 API

如果密码变更，更新 `.env` 文件即可。

## Agent 精修

脚本产出的 MD 是自动格式化的结果（正则匹配，无 AI 判断）。

当用户明确要求"agent整理语序""agent精修""agent重组"时，
agent 读取 `.ratingdog_raw.json` 做深度处理：
- 维度归类重排（生产→采购→销售→其他）
- 语序调整、段落重组
- 补充【重点关注】内容

完成后清理 `.ratingdog_raw.json`。

## 参考案例

`skill/reference/` 目录下包含 4 份已生成的样本报告，供 agent 参考输出格式。
