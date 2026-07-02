# Ratingdog 评级报告抓取 Skill 设计文档

**日期**: 2026-07-02
**状态**: 已批准

## 目标

从 ratingdog.cn 抓取公司的 YY 评级信用分析数据，按照标准化的板块顺序和内部分段结构，生成 `XX公司-衡泰评级报告_更新日期.md` 文件。

## 背景

用户需要从 ratingdog.cn 的"主体详情"页面抓取信用分析内容，按照参考案例（安福县海能实业股份有限公司-衡泰评级报告_2026-06-11.md）的格式重新组织文字分段，生成标准化的衡泰评级报告 Markdown 文件。

### 页面数据来源

ratingdog 有三个关键 REST API：

1. **登录**: `POST https://auth.ratingdog.cn/api/TokenAuth/Authenticate`
   - Body: `{tenancyName: "", usernameOrEmailAddress: "{phone}", password: "{password}"}`
   - 返回 `accessToken`

2. **搜索**: `GET https://host.ratingdog.cn/api/services/app/CommonLookup/GetAutoCompletesForFilter?filter={公司名}&AutoCompleteTypes=1001`
   - Headers: `Authorization: Bearer {token}`
   - 返回 `issuers[]`，每个含 `value`(issuerId) 和 `label`(公司名)

3. **详情**: `GET https://host.ratingdog.cn/api/services/app/Issuer/GetIssuerDetail?id={issuerId}`
   - Headers: `Authorization: Bearer {token}`
   - 返回完整 JSON

### 三种主体类型的 JSON 结构差异

| 特征 | 产业 (1001) | 城投 (1002) | 金融 (1003) |
|------|------------|------------|------------|
| 扩展信息字段 | `cyExtendInfo` | `ctExtendInfo` (含区域分析、经济数据) | `jrExtendInfo` |
| `basicTypes` 分块 | 5块: 所处行业/股东背景/经营情况/财务情况/重点关注 | **空数组** | 4块: 经营情况/财务情况/公司治理/监管指标 |
| 分析内容分布 | 分块在 `basicTypes[].content` | 全部在 `creditAnalysis` 一个字段 | 分块在 `basicTypes[].content` |
| 有息债务结构 | 无 | `dsFinDataExtendInfo` | 无 |

### API 中 content 的 `#` 分隔约定

`basicTypes[].content` 和 `creditAnalysis` 中使用 `#` 分隔摘要句和详细内容：
- `#` 前为段落摘要句（一两句话概括）
- `#` 后为详细分析内容

## 整体架构

```
用户输入: 公司名 + 输出目录
        │
        ▼
┌─────────────────────────┐
│  Step 1: Python脚本       │  agent调用 fetch_ratingdog.py
│  - 从.env读取凭据          │  python fetch_ratingdog.py --company "公司名" --output-dir "目录"
│  - 登录API获取token        │
│  - 搜索公司名→获取issuerId │
│  - 调GetIssuerDetail API  │
│  - 原始JSON存为临时文件     │  → {output-dir}/.ratingdog_raw.json
└───────────┬─────────────┘
            │
            ▼
┌─────────────────────────┐
│  Step 2: Agent重组        │  agent按SKILL.md指令操作
│  - 读取原始JSON            │
│  - 根据issuerType选模板    │  1001=产业 / 1002=城投 / 1003=金融
│  - 规则化分段重组           │  板块顺序调整 + 内部编号分段
│  - LLM微调异常情况          │  非标格式由agent判断处理
│  - 生成最终.md             │  → {输出目录}/{公司名}-衡泰评级报告_{日期}.md
└─────────────────────────┘
```

**核心设计原则**：
- Python 脚本只管"拿数据"，不做任何文字处理
- Agent 只管"重组文字"，不直接调网络 API
- 两者通过 JSON 临时文件解耦

## 组件设计

### 组件 1: `fetch_ratingdog.py`

**职责**: 从 ratingdog API 获取完整 JSON 并保存到临时文件

**输入参数**:
- `--company` (必填): 公司名
- `--output-dir` (必填): 输出目录，临时 JSON 文件也存于此
- `--year` (可选): 指定年报年份，默认取最新。如果指定年份在 `creditAnalyses` 中不存在，脚本打印警告并回退到最新年份

**API 调用链**:
```
1. POST https://auth.ratingdog.cn/api/TokenAuth/Authenticate
   Body: {tenancyName: "", usernameOrEmailAddress: "{phone}", password: "{password}"}
   → 获取 accessToken

2. GET https://host.ratingdog.cn/api/services/app/CommonLookup/GetAutoCompletesForFilter
   ?filter={公司名}&AutoCompleteTypes=1001
   Headers: Authorization: Bearer {token}
   → 返回 issuerId 列表，取第一个精确匹配或第一个结果

3. GET https://host.ratingdog.cn/api/services/app/Issuer/GetIssuerDetail
   ?id={issuerId}
   Headers: Authorization: Bearer {token}
   → 返回完整JSON
```

**凭据来源**: 从项目根目录或当前工作目录的 `.env` 文件读取:
```
RATINGDOG_PHONE=17891946810
RATINGDOG_PASSWORD=QWEqwe123,
```

**输出**:
- 原始 JSON 保存到 `{output-dir}/.ratingdog_raw.json`
- stdout 打印关键信息供 agent 读取:
  ```
  公司名: {issuerName}
  主体类型: {issuerTypeName} (issuerType={issuerType})
  更新日期: {publicDate}
  JSON文件: {output-dir}/.ratingdog_raw.json
  ```
- API 失败时退出码非零，stderr 打印错误信息

**搜索匹配策略**: API 返回多个结果时，优先精确匹配公司名，找不到则取第一个，并在 stdout 提示。

**依赖**: 仅需 `requests` 库（标准 Python 环境）

### 组件 2: SKILL.md 工作流清单

**职责**: 指导 agent 读取 JSON → 选择模板 → 规则化分段重组 → LLM 微调 → 输出 .md 文件

**SKILL.md 结构**:
```
# Ratingdog 评级报告抓取

## 触发条件
用户提供公司名 + 输出目录，要求生成衡泰评级报告

## 工作流程

### Step 1: 数据获取【脚本职责，agent不介入】
- agent 执行命令: python fetch_ratingdog.py --company "公司名" --output-dir "目录"
- 脚本自动完成: 登录→搜索→获取JSON→保存到 {output-dir}/.ratingdog_raw.json
- 脚本 stdout 输出: 公司名、主体类型、更新日期、JSON文件路径
- 如果脚本退出码非零（登录失败/搜索无结果/网络错误），agent 回退到 Playwright MCP 方式

### Step 2: 模板选择【agent职责】
- agent 读取 .ratingdog_raw.json
- 取 creditAnalyses 数组中最新一条（按 financialYear 降序）
- 读取 issuerType 字段: 1001 → 产业模板, 1002 → 城投模板, 1003 → 金融模板
- 记录 publicDate（报告更新日期），用于输出文件名

### Step 3: 文字重组【agent职责】
- 按所选模板的板块顺序和重组规则处理文字
- 处理 # 分隔符、编号统一、维度排序
- 对非标格式由 agent（LLM）判断处理
- 详见下方"文字重组规则"章节

### Step 4: 文件输出【agent职责】
- 文件名: {公司名}-衡泰评级报告_{publicDate}.md
  ※ publicDate 来自 creditAnalyses[0].publicDate，即 ratingdog 页面上的"更新日期"
- 保存到用户指定目录
- 清理临时 JSON 文件 (.ratingdog_raw.json)
```

## 文字重组规则

### 通用格式规则

1. **`#` 分隔处理**: API 中 `#` 用于分隔摘要句和详细内容。输出时保留摘要句作为段落首句，紧接详细内容，去掉 `#` 符号
2. **编号统一**: 输出统一使用 `（1）（2）（3）` 全角括号格式
3. **空行分隔**: 各板块之间用空行分隔，板块内子段无空行连续
4. **文件首行**: 公司全称（不加任何前缀，不加 `#` 标题标记）

### 产业主体模板 (issuerType=1001)

**数据来源**: `creditAnalyses[0].basicTypes[]` 含5个分块

**板块顺序与重组规则**:

| 输出板块 | 数据来源 (basicType) | 重组规则 |
|---------|---------------------|---------|
| 【股东背景】 | 1002 | `#`前为摘要，`#`后为正文，合并为一段 |
| 【所处行业】 | 1001 | 同上 |
| 【经营情况】 | 1003 | `#`后正文按 `1）2）3）4）` 或 `（1）（2）` 拆分子段；LLM 判断每个子段属于生产/采购/销售/其他维度，按维度重新排列；也可能按业务板块分段（LLM 判断） |
| 【财务情况】 | 1004 | `#`后正文按编号拆分子段；维度映射为盈利→资产→负债→其他；编号统一为 `（1）（2）（3）` |
| 【总结】 | `creditAnalysis` | 直接取总览段落，不加编号 |
| 【重点关注】 | 1005 | 按 `（1）（2）` 或 `1）2）` 拆分为列表项 |

### 城投主体模板 (issuerType=1002)

**数据来源**: `creditAnalysis` 一个字段含全部内容（`basicTypes` 为空），`ctExtendInfo.regionalAnalysis` 含区域分析

**板块顺序与重组规则**:

| 输出板块 | 数据来源 | 重组规则 |
|---------|---------|---------|
| 【股东背景】 | 从 `creditAnalysis` 中 LLM 识别含"实控人""国资委""股东"的段落 | 提取相关句子组成一段 |
| 【区域环境】 | `ctExtendInfo.regionalAnalysis.regionalAnalysis` | 直接取区域分析全文 |
| 【经营情况】 | 从 `creditAnalysis` 中 LLM 识别含"经营方面"开头或业务板块描述的段落 | 按 `（1）（2）（3）（4）` 拆分子段；也可按业务板块分段（如水务/环境/置业/路桥），LLM 判断 |
| 【财务情况】 | 从 `creditAnalysis` 中 LLM 识别含"财务方面"开头的段落 | 按资产/负债/或有负债/授信分段子段 |
| 【总结】 | `creditAnalysis` 中 `#...#` 包裹的总结句 | 提取总结句 |
| 【重点关注】 | 原文可能无此板块 | LLM 从内容中提取3-4条风险点生成 |

### 金融主体模板 (issuerType=1003)

**数据来源**: `creditAnalyses[0].basicTypes[]` 含4个分块

**板块顺序与重组规则**:

| 输出板块 | 数据来源 (basicType) | 重组规则 |
|---------|---------------------|---------|
| 【公司治理】 | 1006 | `#`分摘要和正文，合并为一段 |
| 【经营情况】 | 1003 | `#`后按资产/贷款质量/盈利等维度分段，LLM 判断维度归属 |
| 【财务情况】 | 1004 | `#`后按负债/存款结构分段 |
| 【监管指标】 | 1007 | `#`后按资本充足率/拨备覆盖率分段 |
| 【总结】 | `creditAnalysis` | 直接取总览段落 |
| 【重点关注】 | 原文无此板块 | LLM 从内容中提取3-4条风险点生成 |

## 输出文件格式

参考案例文件: `C:\Users\bunny\Desktop\转债\安福县海能实业股份有限公司\安福县海能实业股份有限公司-衡泰评级报告_2026-06-11.md`

```markdown
{公司全称}

【股东背景】
{摘要句}{正文内容}

【所处行业】
{摘要句}{正文内容}

【经营情况】
{摘要句}{正文内容}
（1）{生产维度内容}
（2）{采购/成本维度内容}
（3）{销售维度内容}

【财务情况】
{摘要句}{正文内容}
（1）{盈利内容}
（2）{资产内容}
（3）{负债内容}

【总结】
{总览段落}

【重点关注】
（1）{风险点1}
（2）{风险点2}
（3）{风险点3}
```

## 错误处理

### Python 脚本层
- 登录失败（密码变更等）→ 非零退出码 + stderr 打印错误，agent 提示用户检查 `.env`
- 搜索无结果 → 非零退出码 + stderr 提示"未找到公司"，agent 提示用户检查公司名
- API 超时/网络错误 → 非零退出码 + stderr 打印错误，agent 可重试一次

### Agent 层
- Python 脚本失败 → 回退到 Playwright MCP 方式：手动登录→搜索→进入详情页→从 DOM 快照中提取文本
- JSON 中 `creditAnalyses` 为空 → 提示"该公司暂无信用分析数据"，不生成文件
- `creditAnalysis` 中无法识别段落归属 → 保留原文不强行分段

### 不做的事
- 不自动重试登录多次（避免账号锁定）
- 不缓存 token（每次运行重新登录）

## 文件结构

```
{skill目录}/
├── SKILL.md                    # 工作流清单
├── fetch_ratingdog.py          # Python数据获取脚本
├── templates/                  # 模板参考（可选）
│   ├── industry_template.md    # 产业主体输出模板
│   ├── chengtou_template.md     # 城投主体输出模板
│   └── finance_template.md     # 金融主体输出模板
└── reference/                  # 参考案例
    └── 安福县海能实业-衡泰评级报告_2026-06-11.md
```

## 关键 API 字段速查

### GetIssuerDetail 响应关键字段

```
result
├── issuerName                    # 公司全称
├── issuerType / issuerTypeName   # 主体类型 (1001产业/1002城投/1003金融)
├── holder                        # 第一大股东
├── nature                        # 企业性质
├── yyRating                      # YY评级
├── externalCreditRatingDisplay   # 外部评级
├── creditAnalyses[]              # 信用分析数组（多年份）
│   ├── financialYear             # 年份
│   ├── publicDate               # 更新日期
│   ├── creditAnalysis            # 总览段落（城投主体含全部内容）
│   └── basicTypes[]              # 分块内容（产业5块/金融4块/城投为空）
│       ├── basicType             # 类型编号
│       ├── basicTypeName         # 类型名称
│       └── content               # 内容（#分隔摘要和正文）
├── ctExtendInfo                  # 城投扩展
│   ├── regionalAnalysis
│   │   ├── regionalAnalysis      # 区域分析全文
│   │   └── datas[]               # 区域经济数据
│   └── platformImportanceName    # 平台重要性
├── cyExtendInfo                  # 产业扩展
│   ├── yyIndustry                # YY行业
│   └── industryKindName          # 行业类型
└── jrExtendInfo                  # 金融扩展
    └── yyIndustry                # YY行业
```
