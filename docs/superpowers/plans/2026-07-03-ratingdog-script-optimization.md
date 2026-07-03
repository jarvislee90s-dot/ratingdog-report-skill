# Ratingdog 报告生成流程优化 Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将文字重组逻辑从 agent 下沉到 Python 脚本。`fetch_ratingdog.py` 保持单一职责（只下载 JSON），新增 `format_report.py` 独立脚本负责格式化输出 MD。

**Architecture:** `fetch_ratingdog.py` 不变（下载 JSON → 保存 `.ratingdog_raw.json`）。`format_report.py` 独立 CLI 脚本，接收 `--json-file` 参数，读取 JSON 后按模板格式化输出 MD。SKILL.md 简化为两步命令。

**Tech Stack:** Python 3 + `re` (标准库), 无新依赖。

**设计文档:** `docs/superpowers/specs/2026-07-03-ratingdog-script-optimization-design.md`

---

### Task 1: 创建 format_report.py - 工具函数

**Files:**
- Create: `skill/format_report.py`

- [ ] **Step 1: 创建文件骨架和基础工具函数**

```python
#!/usr/bin/env python3
"""format_report.py - 将 ratingdog JSON 格式化为衡泰评级报告 Markdown"""

import re


def _remove_hash(text: str) -> str:
    """去掉 # 分隔符，摘要句 + 正文合并为连续段落。"""
    if not text:
        return ""
    return text.replace("#", "")


def _unify_numbering(text: str) -> str:
    """统一编号格式：1）2）/(1)(2)/（1）（2）→ （1）（2）"""
    if not text:
        return ""
    # 半角括号 (1)(2) → （1）（2）
    text = re.sub(r'\((\d+)\)', r'（\1）', text)
    # 数字+半角括号 1）2） → （1）（2）
    text = re.sub(r'(\d+)）', r'（\1）', text)
    return text


def _add_newlines_before_numbers(text: str) -> str:
    """在每个（N）序号前插入换行，使子段独立成行。"""
    if not text:
        return ""
    # 在（N）前加换行，但不影响第一个
    text = re.sub(r'(?<=.)（(\d+)）', r'\n（\1）', text)
    return text


def _extract_bold_from_original(text: str) -> str:
    """从原始 JSON 文本中提取加粗内容，返回逗号分隔的列表字符串。
    匹配 **...** 或 <b>...</b> 或 <strong>...</strong>。"""
    if not text:
        return ""
    parts = []
    for pattern in [r'\*\*(.+?)\*\*', r'<b>(.+?)</b>', r'<strong>(.+?)</strong>']:
        matches = re.findall(pattern, text)
        parts.extend(matches)
    if not parts:
        return ""
    return "；".join(parts)


def _append_holder(text: str, holder: str) -> str:
    """在段落末尾追加第一大股东信息。"""
    if not holder:
        return text
    holder_info = f"。第一大股东为{holder}"
    if text.rstrip().endswith("。"):
        text = text.rstrip()[:-1]  # remove trailing 。
        holder_info = f"，第一大股东为{holder}。"
    return text + holder_info


def _get_basic_type_content(basic_types: list, target_type: int) -> str:
    """从 basicTypes 数组中按 basicType 编号提取 content。"""
    for bt in basic_types:
        if bt.get("basicType") == target_type:
            return bt.get("content", "")
    return ""
```

- [ ] **Step 2: 验证语法**

```bash
python -m py_compile skill/format_report.py
```

- [ ] **Step 3: Commit**

```bash
git add skill/format_report.py
git commit -m "feat: add format_report.py with helper functions"
```

---

### Task 2: 产业主体格式化

**Files:**
- Modify: `skill/format_report.py` (append)

- [ ] **Step 1: 添加产业模板格式化函数**

在 `skill/format_report.py` 末尾追加：

```python
def _format_industry(detail: dict) -> str:
    """产业主体 (issuerType=1001) 格式化。"""
    issuer_name = detail.get("issuerName", "")
    holder = detail.get("holder", "")
    analysis = detail.get("_selectedAnalysis", {})
    credit_analysis = analysis.get("creditAnalysis", "")
    basic_types = analysis.get("basicTypes", [])

    sections = []

    # 1. 股东背景 (basicType=1002)
    content = _get_basic_type_content(basic_types, 1002)
    content = _remove_hash(content)
    content = _append_holder(content, holder)
    sections.append(f"【股东背景】\n{content}")

    # 2. 所处行业 (basicType=1001)
    content = _get_basic_type_content(basic_types, 1001)
    content = _remove_hash(content)
    sections.append(f"【所处行业】\n{content}")

    # 3. 经营情况 (basicType=1003)
    content = _get_basic_type_content(basic_types, 1003)
    content = _remove_hash(content)
    content = _unify_numbering(content)
    content = _add_newlines_before_numbers(content)
    sections.append(f"【经营情况】\n{content}")

    # 4. 财务情况 (basicType=1004)
    content = _get_basic_type_content(basic_types, 1004)
    content = _remove_hash(content)
    content = _unify_numbering(content)
    content = _add_newlines_before_numbers(content)
    sections.append(f"【财务情况】\n{content}")

    # 5. 总结
    content = _remove_hash(credit_analysis)
    sections.append(f"【总结】\n{content}")

    # 6. 重点关注 (basicType=1005)
    content = _get_basic_type_content(basic_types, 1005)
    content = _remove_hash(content)
    content = _unify_numbering(content)
    content = _add_newlines_before_numbers(content)
    sections.append(f"【重点关注】\n{content}")

    return f"{issuer_name}\n\n" + "\n\n".join(sections) + "\n"
```

- [ ] **Step 2: 验证语法**

```bash
python -m py_compile skill/format_report.py
```

- [ ] **Step 3: Commit**

```bash
git add skill/format_report.py
git commit -m "feat: add industry template formatter"
```

---

### Task 3: 城投主体格式化

**Files:**
- Modify: `skill/format_report.py` (append)

- [ ] **Step 1: 添加城投模板格式化函数**

在 `skill/format_report.py` 末尾追加：

```python

# 城投经营→财务分割正则（已通过32个样本验证）
_RE_SPLIT_CW = re.compile(r'(?:。|）|\n)#?\s*财务')
# 城投财务→总结分割正则
_RE_SPLIT_SUMMARY = re.compile(r'(?:。|\n)#?\s*(?:整体来看|总的来看|总体来看|综合来看|综上)')
# 股东背景关键词
_RE_SHAREHOLDER = re.compile(
    r'(?:实控人|国资委|股东|控股|实际控制人|第一大股东)[^。]*[。]'
)


def _format_chengtou(detail: dict) -> str:
    """城投主体 (issuerType=1002) 格式化。"""
    issuer_name = detail.get("issuerName", "")
    holder = detail.get("holder", "")
    analysis = detail.get("_selectedAnalysis", {})
    credit_analysis = analysis.get("creditAnalysis", "")

    # 原始文本（用于加粗匹配）
    original_ca = credit_analysis

    # 1. 股东背景
    bg_parts = _RE_SHAREHOLDER.findall(credit_analysis)
    bg_text = "".join(bg_parts) if bg_parts else ""
    bg_text = _remove_hash(bg_text)
    bg_text = _append_holder(bg_text, holder)

    # 2. 区域环境
    regional = detail.get("ctExtendInfo", {}).get("regionalAnalysis", {}).get("regionalAnalysis", "")

    # 3. 经营情况 — creditAnalysis 中去掉股东背景后、财务分割点之前
    after_bg = credit_analysis
    if bg_parts:
        # 去掉已匹配的股东背景句子
        for part in bg_parts:
            after_bg = after_bg.replace(part, "", 1)

    jy_text = ""
    cw_text = ""
    summary_text = ""

    # 找经营→财务分割点
    cw_match = _RE_SPLIT_CW.search(after_bg)
    if cw_match:
        jy_text = after_bg[:cw_match.start()]
        after_cw = after_bg[cw_match.start():]
        # 去掉分割标记本身（如 "财务方面，"）
        after_cw = _RE_SPLIT_CW.sub("", after_cw, count=1)

        # 找财务→总结分割点
        summary_match = _RE_SPLIT_SUMMARY.search(after_cw)
        if summary_match:
            cw_text = after_cw[:summary_match.start()]
            summary_text = after_cw[summary_match.start():]
            summary_text = _RE_SPLIT_SUMMARY.sub("", summary_text, count=1)
        else:
            cw_text = after_cw
    else:
        # 分割点匹配不到：整个 after_bg 放入经营，标记需手动分割
        jy_text = after_bg + "\n[需手动分割]"

    # 处理各板块
    jy_text = _remove_hash(jy_text)
    jy_text = _unify_numbering(jy_text)
    jy_text = _add_newlines_before_numbers(jy_text)

    cw_text = _remove_hash(cw_text)
    cw_text = _unify_numbering(cw_text)
    cw_text = _add_newlines_before_numbers(cw_text)

    summary_text = _remove_hash(summary_text)

    # 4. 重点关注 — 从原始 JSON 匹配加粗文本
    # 匹配经营最后一句和财务最后一句
    focus_parts = []
    # 经营最后一句（在原始文本中找，取分割点前最后200字符）
    jy_original = original_ca[:original_ca.find("财务")] if "财务" in original_ca else original_ca
    last_jy = jy_original[-300:] if len(jy_original) > 300 else jy_original
    bold_jy = _extract_bold_from_original(last_jy)
    if bold_jy:
        focus_parts.append(f"（1）{bold_jy}")

    cw_original = ""
    cw_split_idx = original_ca.find("财务")
    if cw_split_idx >= 0:
        after_cw_orig = original_ca[cw_split_idx:]
        last_cw = after_cw_orig[-300:] if len(after_cw_orig) > 300 else after_cw_orig
        bold_cw = _extract_bold_from_original(last_cw)
        if bold_cw:
            idx = len(focus_parts) + 1
            focus_parts.append(f"（{idx}）{bold_cw}")

    focus_text = "\n".join(focus_parts) if focus_parts else ""

    # 组装
    sections = [
        f"【股东背景】\n{bg_text}",
        f"【区域环境】\n{regional}",
        f"【经营情况】\n{jy_text}",
        f"【财务情况】\n{cw_text}",
        f"【总结】\n{summary_text}",
    ]
    if focus_text:
        sections.append(f"【重点关注】\n{focus_text}")

    return f"{issuer_name}\n\n" + "\n\n".join(sections) + "\n"
```

- [ ] **Step 2: 验证语法**

```bash
python -m py_compile skill/format_report.py
```

- [ ] **Step 3: Commit**

```bash
git add skill/format_report.py
git commit -m "feat: add chengtou template formatter"
```

---

### Task 4: 金融主体格式化

**Files:**
- Modify: `skill/format_report.py` (append)

- [ ] **Step 1: 添加金融模板格式化函数**

在 `skill/format_report.py` 末尾追加：

```python
def _format_finance(detail: dict) -> str:
    """金融主体 (issuerType=1003) 格式化。"""
    issuer_name = detail.get("issuerName", "")
    holder = detail.get("holder", "")
    analysis = detail.get("_selectedAnalysis", {})
    credit_analysis = analysis.get("creditAnalysis", "")
    basic_types = analysis.get("basicTypes", [])

    sections = []

    # 1. 公司治理 (basicType=1006)
    content = _get_basic_type_content(basic_types, 1006)
    content = _remove_hash(content)
    content = _append_holder(content, holder)
    sections.append(f"【公司治理】\n{content}")

    # 2. 经营情况 (basicType=1003)
    content = _get_basic_type_content(basic_types, 1003)
    content = _remove_hash(content)
    content = _unify_numbering(content)
    content = _add_newlines_before_numbers(content)
    sections.append(f"【经营情况】\n{content}")

    # 3. 财务情况 (basicType=1004)
    content = _get_basic_type_content(basic_types, 1004)
    content = _remove_hash(content)
    content = _unify_numbering(content)
    content = _add_newlines_before_numbers(content)
    sections.append(f"【财务情况】\n{content}")

    # 4. 监管指标 (basicType=1007)
    content = _get_basic_type_content(basic_types, 1007)
    content = _remove_hash(content)
    content = _unify_numbering(content)
    content = _add_newlines_before_numbers(content)
    sections.append(f"【监管指标】\n{content}")

    # 5. 总结
    content = _remove_hash(credit_analysis)
    sections.append(f"【总结】\n{content}")

    # 6. 重点关注 — 从原始 JSON 全文匹配加粗文本
    focus_parts = []
    for bt in basic_types:
        orig = bt.get("content", "")
        bold = _extract_bold_from_original(orig)
        if bold:
            focus_parts.append(bold)
    focus_text = ""
    if focus_parts:
        items = [f"（{i+1}）{p}" for i, p in enumerate(focus_parts)]
        focus_text = "\n".join(items)
    sections.append(f"【重点关注】\n{focus_text}")

    return f"{issuer_name}\n\n" + "\n\n".join(sections) + "\n"
```

- [ ] **Step 2: 验证语法**

```bash
python -m py_compile skill/format_report.py
```

- [ ] **Step 3: Commit**

```bash
git add skill/format_report.py
git commit -m "feat: add finance template formatter"
```

---

### Task 5: 添加 CLI 入口

**Files:**
- Modify: `skill/format_report.py` (append)

- [ ] **Step 1: 在文件末尾追加 CLI main() 和调度逻辑**

在 `skill/format_report.py` 末尾追加：

```python
import argparse
import json
import os
import sys


def format_report(detail: dict) -> str:
    """根据 issuerType 调用对应模板，返回完整 Markdown 字符串。"""
    issuer_type = detail.get("issuerType")

    if issuer_type == 1001:
        return _format_industry(detail)
    elif issuer_type == 1002:
        return _format_chengtou(detail)
    elif issuer_type == 1003:
        return _format_finance(detail)
    else:
        raise ValueError(f"未知的主体类型 issuerType={issuer_type}")


def main():
    parser = argparse.ArgumentParser(
        description="将 ratingdog JSON 格式化为衡泰评级报告 Markdown"
    )
    parser.add_argument(
        "--json-file", required=True,
        help="ratingdog 原始 JSON 文件路径（.ratingdog_raw.json）"
    )
    args = parser.parse_args()

    # 读取 JSON
    json_path = args.json_file
    if not os.path.exists(json_path):
        print(f"错误: JSON 文件不存在: {json_path}", file=sys.stderr)
        sys.exit(1)

    with open(json_path, "r", encoding="utf-8") as f:
        detail = json.load(f)

    # 检查数据
    analysis = detail.get("_selectedAnalysis")
    if not analysis or not analysis.get("creditAnalysis"):
        issuer_name = detail.get("issuerName", "未知")
        print(f"错误: {issuer_name} 暂无信用分析数据", file=sys.stderr)
        sys.exit(1)

    # 格式化
    try:
        md_content = format_report(detail)
    except ValueError as e:
        print(f"错误: {e}", file=sys.stderr)
        sys.exit(1)

    # 输出 MD 到 JSON 同目录
    output_dir = os.path.dirname(os.path.abspath(json_path))
    issuer_name = detail.get("issuerName", "未知")
    public_date = analysis.get("publicDate", "未知日期")
    md_filename = f"{issuer_name}-衡泰评级报告_{public_date}.md"
    md_path = os.path.join(output_dir, md_filename)

    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_content)

    # 打印信息到 stdout
    issuer_type = detail.get("issuerType")
    issuer_type_name = detail.get("issuerTypeName", "未知")
    print(f"公司名: {issuer_name}")
    print(f"主体类型: {issuer_type_name} (issuerType={issuer_type})")
    print(f"更新日期: {public_date}")
    print(f"MD文件: {md_path}")


if __name__ == "__main__":
    main()
```

- [ ] **Step 2: 验证语法**

```bash
python -m py_compile skill/format_report.py
```

- [ ] **Step 3: Commit**

```bash
git add skill/format_report.py
git commit -m "feat: add CLI entry point to format_report.py"
```

---

### Task 6: 简化 SKILL.md

**Files:**
- Modify: `skill/SKILL.md`

- [ ] **Step 1: 重写 SKILL.md 为两步命令版**

将 `skill/SKILL.md` 完全替换为以下内容：

```markdown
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
- **输出目录**: 生成的 .md 文件保存目录（**所有产出文件都在此目录下**）

## 工作流程

### Step 1: 下载数据（脚本）

```bash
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
```

- [ ] **Step 2: Commit**

```bash
git add skill/SKILL.md
git commit -m "docs: simplify SKILL.md for two-step script workflow"
```

---

### Task 7: 端到端测试 - 产业主体

**Files:**
- 无新建文件

- [ ] **Step 1: 用产业主体测试两步流程**

```bash
# Step 1: 下载 JSON
python "C:/Users/bunny/.agents/skills/ratingdog-report/fetch_ratingdog.py" --company "安福县海能实业股份有限公司" --output-dir "/tmp/ratingdog_test_industry"

# Step 2: 格式化输出 MD
python "C:/Users/bunny/.agents/skills/ratingdog-report/format_report.py" --json-file "/tmp/ratingdog_test_industry/.ratingdog_raw.json"
```

Expected: 两个命令均退出码 0，生成 MD 文件，JSON 文件保留。

- [ ] **Step 2: 检查输出 MD 文件**

读生成的 MD 文件，确认：
- 首行为公司全称
- 板块顺序：【股东背景】【所处行业】【经营情况】【财务情况】【总结】【重点关注】
- 编号统一为 （1）（2）
- 无残留 `#` 符号
- 经营/财务内部序号已换行

- [ ] **Step 3: 对比参考案例**

与 `skill/reference/安福县海能实业-衡泰评级报告_2026-06-11.md` 对比，确认格式一致。

- [ ] **Step 4: 清理测试文件**

```bash
rm -rf /tmp/ratingdog_test_industry
```

- [ ] **Step 5: Commit（如需要调整则修改后提交）**

---

### Task 8: 端到端测试 - 城投主体

**Files:**
- 无新建文件

- [ ] **Step 1: 用城投主体测试两步流程**

```bash
# Step 1: 下载 JSON
python "C:/Users/bunny/.agents/skills/ratingdog-report/fetch_ratingdog.py" --company "南昌市政公用集团有限公司" --output-dir "/tmp/ratingdog_test_chengtou"

# Step 2: 格式化输出 MD
python "C:/Users/bunny/.agents/skills/ratingdog-report/format_report.py" --json-file "/tmp/ratingdog_test_chengtou/.ratingdog_raw.json"
```

Expected: 两个命令均退出码 0，生成 MD 文件。

- [ ] **Step 2: 检查输出 MD 文件**

确认：
- 板块顺序：【股东背景】【区域环境】【经营情况】【财务情况】【总结】【重点关注】
- 经营/财务从 creditAnalysis 正确分割
- 编号统一、序号换行正确

- [ ] **Step 3: 对比参考案例**

与 `skill/reference/南昌市政公用集团有限公司-衡泰评级报告_2025-07-17.md` 对比。

- [ ] **Step 4: 再测一个城投验证稳定性**

```bash
python "C:/Users/bunny/.agents/skills/ratingdog-report/fetch_ratingdog.py" --company "长春市城市发展投资控股（集团）有限公司" --output-dir "/tmp/ratingdog_test_chengtou2"
python "C:/Users/bunny/.agents/skills/ratingdog-report/format_report.py" --json-file "/tmp/ratingdog_test_chengtou2/.ratingdog_raw.json"
```

确认分割点正则正确匹配。

- [ ] **Step 5: 清理测试文件**

```bash
rm -rf /tmp/ratingdog_test_chengtou /tmp/ratingdog_test_chengtou2
```

- [ ] **Step 6: Commit（如需要调整则修改后提交）**

---

### Task 9: 端到端测试 - 金融主体

**Files:**
- 无新建文件

- [ ] **Step 1: 用金融主体测试两步流程**

```bash
# Step 1: 下载 JSON
python "C:/Users/bunny/.agents/skills/ratingdog-report/fetch_ratingdog.py" --company "中国投融资担保股份有限公司" --output-dir "/tmp/ratingdog_test_finance"

# Step 2: 格式化输出 MD
python "C:/Users/bunny/.agents/skills/ratingdog-report/format_report.py" --json-file "/tmp/ratingdog_test_finance/.ratingdog_raw.json"
```

Expected: 退出码 0，生成 MD 文件。

- [ ] **Step 2: 检查输出 MD 文件**

确认：
- 板块顺序：【公司治理】【经营情况】【财务情况】【监管指标】【总结】【重点关注】
- 编号统一、序号换行正确

- [ ] **Step 3: 对比参考案例**

与 `skill/reference/中国投融资担保股份有限公司-衡泰评级报告_2025-10-24.md` 对比。

- [ ] **Step 4: 清理测试文件**

```bash
rm -rf /tmp/ratingdog_test_finance
```

- [ ] **Step 5: Commit（如需要调整则修改后提交）**

---

### Task 10: 更新 README.md

**Files:**
- Modify: `README.md`

- [ ] **Step 1: 更新工作流程图**

将 README.md 中的工作流程图替换为：

```markdown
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
│  - 按 issuerType 选模板    │
│  - 正则格式化（去#、编号、换行）│
│  - 输出 .md 文件           │
│  - 保留 .ratingdog_raw.json │
└───────────┬─────────────┘
            │
            ▼
   {公司名}-衡泰评级报告_{日期}.md  ← 最终产物
   .ratingdog_raw.json              ← 保留供 agent 精修
```
```

**b) 在底部新增"Agent 精修"章节：**

```markdown
## Agent 精修

脚本产出的 MD 是自动格式化的结果（正则匹配，无 AI 判断）。

当用户明确要求"agent整理语序""agent精修""agent重组"时，
agent 读取 `.ratingdog_raw.json` 做深度处理：
- 维度归类重排（生产→采购→销售→其他）
- 语序调整、段落重组
- 补充【重点关注】内容

完成后清理 `.ratingdog_raw.json`。
```

- [ ] **Step 2: Commit**

```bash
git add README.md
git commit -m "docs: update README for script-based workflow"
```

---

## 验证清单

完成所有 Task 后，运行以下检查：

- [ ] `python -m py_compile skill/format_report.py` 通过
- [ ] `python -m py_compile skill/fetch_ratingdog.py` 通过（确认未修改，语法仍正确）
- [ ] 产业主体两步测试通过（Task 7）
- [ ] 城投主体两步测试通过（Task 8）
- [ ] 金融主体两步测试通过（Task 9）
- [ ] 三种模板输出格式与参考案例一致
- [ ] JSON 文件保留不自动删除
