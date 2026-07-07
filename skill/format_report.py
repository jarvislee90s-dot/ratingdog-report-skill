#!/usr/bin/env python3
"""format_report.py - 将 ratingdog JSON 格式化为衡泰评级报告 Markdown

用法:
    python format_report.py --json-file ".ratingdog_raw.json" [--output-dir "输出目录"]

输出:
    - {公司名}-衡泰评级报告_{日期}.md  完整的标准化评级报告
    - 默认输出到 JSON 文件同目录，可通过 --output-dir 指定
"""

import re
import argparse
import json
import os
import sys


# ============================================================
# 工具函数
# ============================================================

def _remove_hash(text: str) -> str:
    """去掉 # 分隔符，摘要句 + 正文合并为连续段落。"""
    if not text:
        return ""
    return text.replace("#", "")


def _unify_numbering(text: str) -> str:
    """统一编号格式：1）2）/(1)(2)/（1）（2）→ （1）（2）"""
    if not text:
        return ""
    # 预处理1: 清除行末孤立全角左括号 （\n → ""
    text = re.sub(r'（\s*\n\s*', '', text)
    # 预处理2: (1）混合括号 → （1）
    text = re.sub(r'\((\d+)）', r'（\1）', text)
    # 预处理3: 清除残留孤立半角左括号后跟全角编号
    text = re.sub(r'\(\s*（(\d+)）', r'（\1）', text)
    # 半角括号 (1)(2) → （1）（2）
    text = re.sub(r'\((\d+)\)', r'（\1）', text)
    # 数字+全角括号 1）2） → （1）（2），但跳过已有前导（的
    text = re.sub(r'(?<!（)(\d+)）', r'（\1）', text)
    # 收尾：清理可能残留的双（（→（
    text = re.sub(r'（（(\d+)）', r'（\1）', text)
    return text


def _add_newlines_before_numbers(text: str) -> str:
    """在每个（N）序号前插入换行，使子段独立成行。"""
    if not text:
        return ""
    # 在（N）前加换行，但不影响第一个
    text = re.sub(r'(?<=.)（(\d+)）', r'\n（\1）', text)
    return text


def _extract_bold_from_original(text: str) -> str:
    """从原始 JSON 文本中提取加粗内容，返回分号分隔的字符串。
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
    if text.rstrip().endswith("。"):
        text = text.rstrip()[:-1]
        return text + f"，第一大股东为{holder}。"
    return text + f"。第一大股东为{holder}"


def _last_sentence(text: str) -> str:
    """取文本中最后一个以句号结尾的完整句子（包含句号）。没有句号时取最后一段。"""
    text = (text or "").strip()
    sentences = re.findall(r"[^。]*。", text)
    if sentences:
        return sentences[-1].strip()
    parts = [p.strip() for p in re.split(r"[\n]", text) if p.strip()]
    return parts[-1] if parts else text


def _get_basic_type_content(basic_types: list, target_type: int) -> str:
    """从 basicTypes 数组中按 basicType 编号提取 content。"""
    for bt in basic_types:
        if bt.get("basicType") == target_type:
            return bt.get("content", "")
    return ""


def _sanitize_filename(name: str) -> str:
    """Remove characters illegal in Windows filenames."""
    illegal_chars = r'<>:"/\\|?*'
    for c in illegal_chars:
        name = name.replace(c, "")
    return name.strip()


# ============================================================
# 城投专用正则（已通过 32 个样本验证）
# ============================================================

# 经营→财务分割点（匹配到"财务"前面的位置，不包含"财务"二字）
_RE_SPLIT_CW = re.compile(r'(?:。|）|\n)#?\s*(?=财务)')
# 财务→总结分割点（匹配到"整体看"等关键词前面的位置，不包含关键词）
_RE_SPLIT_SUMMARY = re.compile(r'(?:。|\n)#?\s*(?=(?:整体来看|整体看|总的来看|总体来看|综合来看|综上))')
# 股东背景关键词
_RE_SHAREHOLDER = re.compile(
    r'(?:实控人|国资委|股东|控股|实际控制人|第一大股东)[^。]*[。]'
)


# ============================================================
# 产业主体模板 (issuerType=1001)
# ============================================================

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


# ============================================================
# 城投主体模板 (issuerType=1002)
# ============================================================

def _format_chengtou(detail: dict) -> str:
    """城投主体 (issuerType=1002) 格式化。"""
    issuer_name = detail.get("issuerName", "")
    holder = detail.get("holder", "")
    analysis = detail.get("_selectedAnalysis", {})
    credit_analysis = analysis.get("creditAnalysis", "")

    # 原始文本（用于加粗匹配）
    original_ca = credit_analysis

    # 1. 股东背景：直接使用 JSON 中的 holder 字段
    bg_text = f"第一大股东为{holder}。" if holder else ""

    # 2. 区域环境
    regional = detail.get("ctExtendInfo", {}).get("regionalAnalysis", {}).get("regionalAnalysis", "")

    # 3. 经营情况 — creditAnalysis 中财务分割点之前
    after_bg = credit_analysis

    jy_text = ""
    cw_text = ""
    summary_text = ""

    # 找经营→财务分割点
    cw_match = _RE_SPLIT_CW.search(after_bg)
    if cw_match:
        # 保留分割点前的句号/右括号/换行在经营段落，避免最后一句丢标点
        split_pos = cw_match.start() + 1
        jy_text = after_bg[:split_pos]
        after_cw = after_bg[split_pos:]

        # 找财务→总结分割点（取最后一个总结关键词）
        summary_matches = list(_RE_SPLIT_SUMMARY.finditer(after_cw))
        if summary_matches:
            summary_match = summary_matches[-1]
            split_pos = summary_match.start() + 1
            cw_text = after_cw[:split_pos]
            summary_text = after_cw[split_pos:]
        else:
            cw_text = after_cw
    else:
        jy_text = after_bg + "\n[需手动分割]"

    jy_text = _remove_hash(jy_text)
    jy_text = _unify_numbering(jy_text)
    jy_text = _add_newlines_before_numbers(jy_text).rstrip()

    cw_text = _remove_hash(cw_text)
    cw_text = _unify_numbering(cw_text)
    cw_text = _add_newlines_before_numbers(cw_text).rstrip()

    summary_text = _remove_hash(summary_text)

    # 清理段落开头的孤立句号/换行
    def _strip_leading_punct(text):
        if not text:
            return text
        return re.sub(r'^[\s。]+', '', text)

    cw_text = _strip_leading_punct(cw_text)
    summary_text = _strip_leading_punct(summary_text)

    # Fallback: 无总结关键词时，取经营段落最后一句 + 财务段落最后一句
    if not summary_text.strip():
        last_jy = _last_sentence(jy_text)
        last_cw = _last_sentence(cw_text)
        parts = [re.sub(r"。+$", "", p) for p in (last_jy, last_cw) if p.strip()]
        summary_text = "。".join(parts)
        if summary_text and not summary_text.endswith("。"):
            summary_text += "。"
        summary_text = _strip_leading_punct(summary_text)

    # 4. 重点关注 — 从原始 JSON 匹配加粗文本
    focus_parts = []
    cw_split_match = _RE_SPLIT_CW.search(original_ca)
    after_cw_orig = ""
    jy_original = original_ca[:cw_split_match.start()] if cw_split_match else original_ca
    jy_sentences = re.split(r'[。]', jy_original)
    last_jy_sentences = jy_sentences[-3:] if len(jy_sentences) > 3 else jy_sentences
    last_jy_text = "。".join(last_jy_sentences)
    bold_jy = _extract_bold_from_original(last_jy_text)
    if bold_jy:
        focus_parts.append(f"（1）{bold_jy}")

    if cw_split_match:
        after_cw_orig = original_ca[cw_split_match.start():]
        cw_sentences = re.split(r'[。]', after_cw_orig)
        last_cw_sentences = cw_sentences[-3:] if len(cw_sentences) > 3 else cw_sentences
        last_cw_text = "。".join(last_cw_sentences)
        bold_cw = _extract_bold_from_original(last_cw_text)
        if bold_cw:
            idx = len(focus_parts) + 1
            focus_parts.append(f"（{idx}）{bold_cw}")

    # Fallback: search for "整体上..." / "总体上..." pattern if no bold found
    if not focus_parts:
        for label, text_src, start_idx in [("经营", jy_original, 1), ("财务", after_cw_orig if cw_split_match else "", 2)]:
            if not text_src:
                continue
            # Get last sentence
            sentences = re.split(r'[。]', text_src)
            last_sentences = [s.strip() for s in sentences[-3:] if s.strip()]
            for s in last_sentences:
                m = re.search(r'(?:整体上|总体上)(.{0,100})', s)
                if m:
                    idx = len(focus_parts) + 1
                    focus_parts.append(f"（{idx}）{m.group(0)}")
                    break

    focus_text = "\n".join(focus_parts) if focus_parts else ""

    sections = [
        f"【股东背景】\n{bg_text}",
        f"【区域环境】\n{regional}",
        f"【经营情况】\n{jy_text}",
        f"【财务情况】\n{cw_text}",
        f"【总结】\n{summary_text}",
    ]
    sections.append(f"【重点关注】\n{focus_text if focus_text else '（待补充）'}")

    return f"{issuer_name}\n\n" + "\n\n".join(sections) + "\n"


# ============================================================
# 金融主体模板 (issuerType=1003)
# ============================================================

def _format_finance(detail: dict) -> str:
    """金融主体 (issuerType=1003) 格式化。"""
    issuer_name = detail.get("issuerName", "")
    holder = detail.get("holder", "")
    analysis = detail.get("_selectedAnalysis", {})
    credit_analysis = analysis.get("creditAnalysis", "")
    basic_types = analysis.get("basicTypes", [])

    sections = []

    # 1. 公司治理/股东背景
    content = _get_basic_type_content(basic_types, 1006)
    if not content.strip():
        # 兜底：用 basicType=1002（股东背景）
        content = _get_basic_type_content(basic_types, 1002)
        section_title = "【股东背景】"
    else:
        section_title = "【公司治理】"
    content = _remove_hash(content)
    content = _append_holder(content, holder)
    sections.append(f"{section_title}\n{content}")

    # 如果有 所处行业 (basicType=1001) 也输出
    industry_content = _get_basic_type_content(basic_types, 1001)
    if industry_content.strip():
        industry_content = _remove_hash(industry_content)
        sections.append(f"【所处行业】\n{industry_content}")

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


# ============================================================
# 调度入口
# ============================================================

def _detect_template(detail: dict) -> str:
    """基于 basicTypes 组成判断模板类型，而非 issuerType。"""
    basic_types = detail.get("_selectedAnalysis", {}).get("basicTypes", [])
    type_ids = sorted([bt.get("basicType") for bt in basic_types])

    if not type_ids:
        return "chengtou"
    elif type_ids == [1001, 1002, 1003, 1004, 1005]:
        return "industry"
    elif type_ids == [1003, 1004, 1006, 1007]:
        return "finance"
    else:
        # 兜底：按 issuerType
        it = detail.get("issuerType")
        if it == 1001:
            return "industry"
        elif it == 1002:
            return "chengtou"
        elif it == 1003:
            return "finance"
        raise ValueError(f"无法识别模板: issuerType={it}, basicTypes={type_ids}")


def format_report(detail: dict) -> str:
    """根据 basicTypes 调用对应模板，返回完整 Markdown 字符串。"""
    template = _detect_template(detail)
    if template == "industry":
        return _format_industry(detail)
    elif template == "chengtou":
        return _format_chengtou(detail)
    elif template == "finance":
        return _format_finance(detail)
    else:
        raise ValueError(f"未知的模板类型 template={template}")


def main():
    parser = argparse.ArgumentParser(
        description="将 ratingdog JSON 格式化为衡泰评级报告 Markdown"
    )
    parser.add_argument(
        "--json-file", required=True,
        help="ratingdog 原始 JSON 文件路径（.ratingdog_raw.json）"
    )
    parser.add_argument(
        "--output-dir", default=None,
        help="输出目录（可选，默认输出到 JSON 文件同目录）"
    )
    args = parser.parse_args()

    json_path = args.json_file
    if not os.path.exists(json_path):
        print(f"错误: JSON 文件不存在: {json_path}", file=sys.stderr)
        sys.exit(1)

    with open(json_path, "r", encoding="utf-8") as f:
        try:
            detail = json.load(f)
        except json.JSONDecodeError as e:
            print(f"错误: JSON 文件格式错误 - {e}", file=sys.stderr)
            sys.exit(1)

    if not isinstance(detail, dict):
        print("错误: JSON 文件内容格式不正确（应为对象）", file=sys.stderr)
        sys.exit(1)

    analysis = detail.get("_selectedAnalysis")
    if not analysis or not analysis.get("creditAnalysis"):
        issuer_name = detail.get("issuerName", "未知")
        print(f"错误: {issuer_name} 暂无信用分析数据", file=sys.stderr)
        sys.exit(1)

    try:
        md_content = format_report(detail)
    except ValueError as e:
        print(f"错误: {e}", file=sys.stderr)
        sys.exit(1)

    if args.output_dir:
        output_dir = args.output_dir
        os.makedirs(output_dir, exist_ok=True)
    else:
        output_dir = os.path.dirname(os.path.abspath(json_path))
    issuer_name = detail.get("issuerName", "未知")
    public_date = analysis.get("publicDate", "未知日期")
    safe_name = _sanitize_filename(issuer_name)
    safe_date = _sanitize_filename(public_date)
    md_filename = f"{safe_name}-衡泰评级报告_{safe_date}.md"
    md_path = os.path.join(output_dir, md_filename)

    with open(md_path, "w", encoding="utf-8") as f:
        f.write(md_content)

    issuer_type = detail.get("issuerType")
    issuer_type_name = detail.get("issuerTypeName", "未知")
    print(f"公司名: {issuer_name}")
    print(f"主体类型: {issuer_type_name} (issuerType={issuer_type})")
    print(f"更新日期: {public_date}")
    print(f"MD文件: {md_path}")


if __name__ == "__main__":
    main()
