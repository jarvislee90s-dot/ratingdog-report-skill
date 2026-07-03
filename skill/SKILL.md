---
name: ratingdog-report
description: |
  从 ratingdog.cn 抓取公司YY评级信用分析数据，按产业/城投/金融三种模板重组文字分段，生成标准化的衡泰评级报告 Markdown 文件。
  触发场景包括：用户提到 ratingdog、衡泰评级报告、YY评级报告抓取、导出评级报告。
---

# Ratingdog 评级报告抓取

从 ratingdog.cn 抓取公司 YY 评级信用分析数据，自动生成标准化的衡泰评级报告 Markdown 文件。

## 触发条件

用户提供公司名 + 输出目录，要求从 ratingdog 生成衡泰评级报告。

## 输入参数

- **公司名**: 要抓取的公司全称或简称
- **输出目录**（可选）: 生成的 .md 文件保存目录。不传则默认在项目目录下创建 `./{公司名}/` 文件夹

## 工作流程

### Step 0: 年报筛选（可选，按需触发）

仅在用户指定了年报年份或时间范围时执行：

```bash
python "C:/Users/bunny/.agents/skills/ratingdog-report/check_report_year.py" --company "{公司名}" --year 2024
```

或从已有 JSON 检查：
```bash
python "C:/Users/bunny/.agents/skills/ratingdog-report/check_report_year.py" --json-file "{输出目录}/.ratingdog_raw.json"
```

脚本列出可用的 financialYear 和 publicDate：
- 若指定 `--year`：只显示该年份数据，无匹配时退出码非零
- 若指定 `--after YYYY-MM-DD`：只显示此日期之后更新的报告
- 若指定 `--before YYYY-MM-DD`：只显示此日期之前更新的报告
- 无筛选参数：列出所有可用年份

若无符合条件的数据，agent 提示用户并终止流程（不下载、不整理）。

### Step 1: 下载数据（脚本）

```bash
# 默认在当前目录下创建公司名文件夹
python "C:/Users/bunny/.agents/skills/ratingdog-report/fetch_ratingdog.py" --company "{公司名}"

# 或指定输出目录
python "C:/Users/bunny/.agents/skills/ratingdog-report/fetch_ratingdog.py" --company "{公司名}" --output-dir "{输出目录}"
```

脚本自动完成：登录 API → 搜索公司 → 获取 JSON → 保存到 `{输出目录}/.ratingdog_raw.json`。

脚本 stdout 输出：
- `公司名`: 主体全称
- `主体类型`: 产业/城投/金融 (issuerType=1001/1002/1003)
- `更新日期`: 报告更新日期
- `JSON文件`: 临时 JSON 文件路径

### Step 2: 格式化输出 MD（脚本）

```bash
python "C:/Users/bunny/.agents/skills/ratingdog-report/format_report.py" --json-file "{输出目录}/.ratingdog_raw.json"
```

脚本自动完成：读取 JSON → 选模板 → 正则格式化 → 输出 MD 文件。JSON 文件保留不删除。

脚本 stdout 输出：
- `公司名`: 主体全称
- `主体类型`: 产业/城投/金融
- `更新日期`: 报告更新日期
- `MD文件`: 生成的 MD 文件路径

### 错误处理

- **脚本失败**（退出码非零）：按 stderr 错误信息提示用户
- 登录失败：提示检查 `.env` 凭据
- 搜索无结果：提示检查公司名
- `creditAnalyses` 为空：提示"该公司暂无信用分析数据"
- `check_report_year.py` 无匹配：提示"指定年份/时间范围内无可用年报数据"

## Agent 精修（按需触发）

**仅在用户明确要求时**才介入。触发词包括："agent整理语序""agent换行""agent精修""agent重组"。

精修时 agent 执行：

1. 读取 `{输出目录}/.ratingdog_raw.json`（脚本已格式化好的 MD 文件也在此目录）
2. **经营情况维度归类重排**：将各子段按以下维度重新排序（脚本保留了 JSON 原始顺序，未做重排）：
   - 产业：生产/产能 → 采购/成本 → 销售/客户 → 其他（募投、研发等）
   - 城投：生产/运营 → 采购/成本 → 销售/客户 → 其他（在建项目、募投等）
   - 金融：资产 → 贷款质量 → 盈利 → 其他
   - 无内容的维度跳过，序号保持连续
3. **财务情况维度归类重排**：
   - 产业：盈利 → 资产 → 负债 → 其他（现金流、或有负债、授信等）
   - 城投：盈利 → 资产 → 负债 → 其他（或有负债/对外担保、授信、现金流等）
   - 金融：负债 → 其他（同业融资等）
4. **语序调整**：对不通顺的机翻句式做自然语言润色
5. **补充【重点关注】**：如果脚本产出的【重点关注】为空（无加粗文本匹配到），agent 从全文提取 3-4 条主要风险点，用 `（1）（2）（3）` 编号
6. 覆盖写入 MD 文件
7. 清理 `.ratingdog_raw.json`

## 输出文件格式参考

参见 `reference/安福县海能实业-衡泰评级报告_2026-06-11.md`。

## 关键 API 字段速查

```
.ratingdog_raw.json
├── issuerName                    # 公司全称
├── issuerType / issuerTypeName   # 主体类型 (1001产业/1002城投/1003金融)
├── holder                        # 第一大股东
├── _selectedAnalysis
│   ├── publicDate               # 更新日期
│   ├── creditAnalysis            # 总览段落（城投主体含全部内容）
│   └── basicTypes[]              # 分块内容
└── ctExtendInfo                  # 城投扩展
    └── regionalAnalysis
        └── regionalAnalysis      # 区域分析全文
```
