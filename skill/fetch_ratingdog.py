#!/usr/bin/env python3
"""fetch_ratingdog.py - 从 ratingdog.cn 获取公司信用分析 JSON 数据

用法:
    python fetch_ratingdog.py --company "公司名" [--output-dir "输出目录"] [--year 2025] [--token "Bearer xxx"]

认证方式（按优先级）:
    1. --token 参数: 直接传入 Bearer token（从浏览器 cookie 获取）
    2. .env 中的 RATINGDOG_TOKEN: 从浏览器 cookie 获取的 token
    3. .env 中的 RATINGDOG_PHONE + RATINGDOG_PASSWORD: 账号密码登录

输出:
    - 原始 JSON 保存到 {output-dir}/.ratingdog_raw.json（默认当前目录下以公司名命名的文件夹）
    - stdout 打印关键信息（公司名、主体类型、更新日期、JSON文件路径）
"""

import argparse
import json
import os
import sys
from pathlib import Path

try:
    import requests
except ImportError:
    print("错误: 需要 requests 库，请运行 pip install requests", file=sys.stderr)
    sys.exit(1)


# --- API 端点 ---
AUTH_URL = "https://auth.ratingdog.cn/api/TokenAuth/Authenticate"
SEARCH_URL = "https://host.ratingdog.cn/api/services/app/CommonLookup/GetAutoCompletesForFilter"
DETAIL_URL = "https://host.ratingdog.cn/api/services/app/Issuer/GetIssuerDetail"


def load_env(env_path):
    """从 .env 文件读取凭据，返回 dict（可能含 phone, password, token）"""
    if not os.path.exists(env_path):
        env_path = os.path.join(os.getcwd(), ".env")
    if not os.path.exists(env_path):
        print(f"错误: 未找到 .env 文件 (查找路径: {env_path})", file=sys.stderr)
        sys.exit(1)

    creds = {"phone": None, "password": None, "token": None}
    with open(env_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line.startswith("RATINGDOG_PHONE="):
                val = line.split("=", 1)[1]
                creds["phone"] = val.strip().strip('"').strip("'")
            elif line.startswith("RATINGDOG_PASSWORD="):
                val = line.split("=", 1)[1]
                creds["password"] = val.strip().strip('"').strip("'")
            elif line.startswith("RATINGDOG_TOKEN="):
                val = line.split("=", 1)[1]
                creds["token"] = val.strip().strip('"').strip("'")

    if not any(creds.values()):
        print("错误: .env 文件中缺少 RATINGDOG_TOKEN 或 RATINGDOG_PHONE+RATINGDOG_PASSWORD", file=sys.stderr)
        sys.exit(1)

    return creds


def login(phone, password):
    """登录 API，返回 accessToken"""
    session = requests.Session()
    session.headers.update({
        "Content-Type": "application/json",
        "Origin": "https://www.ratingdog.cn",
        "Referer": "https://www.ratingdog.cn/",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    })
    # ratingdog 需要 TenantId cookie 才能登录成功
    session.cookies.set("RatingDog.TenantId", "394", domain=".ratingdog.cn")

    payload = {
        "UserNameOrEmailAddressOrPhone": phone,
        "password": password,
        "internationalPhoneCode": "+86",
    }
    try:
        resp = session.post(AUTH_URL, json=payload, timeout=15)
    except requests.exceptions.RequestException as e:
        print(f"错误: 登录请求失败 - {e}", file=sys.stderr)
        sys.exit(1)

    if resp.status_code != 200:
        print(f"错误: 登录失败 (HTTP {resp.status_code})", file=sys.stderr)
        sys.exit(1)

    data = resp.json()
    if not data.get("success"):
        msg = data.get("error", {}).get("message", "未知错误")
        details = data.get("error", {}).get("details", "")
        print(f"错误: 登录失败 - {msg} ({details})", file=sys.stderr)
        sys.exit(1)

    return data["result"]["accessToken"]


def search_issuer(token, company_name):
    """搜索公司，返回 issuerId"""
    headers = {"Authorization": f"Bearer {token}"}
    params = {
        "filter": company_name,
        "AutoCompleteTypes": 1001,
    }
    try:
        resp = requests.get(SEARCH_URL, headers=headers, params=params, timeout=15)
    except requests.exceptions.RequestException as e:
        print(f"错误: 搜索请求失败 - {e}", file=sys.stderr)
        sys.exit(1)

    if resp.status_code != 200:
        print(f"错误: 搜索失败 (HTTP {resp.status_code})", file=sys.stderr)
        sys.exit(1)

    data = resp.json()
    issuers = data.get("result", {}).get("issuers", [])

    if not issuers:
        print(f'错误: 未找到公司 "{company_name}"', file=sys.stderr)
        sys.exit(1)

    # 优先精确匹配
    for issuer in issuers:
        if issuer["label"] == company_name:
            return issuer["value"], issuer["label"]

    # 取第一个结果，提示用户
    issuer = issuers[0]
    print(f'提示: 未精确匹配，取第一个结果: {issuer["label"]} (搜索词: {company_name})', file=sys.stderr)
    return issuer["value"], issuer["label"]


def get_issuer_detail(token, issuer_id):
    """获取主体详情 JSON"""
    headers = {"Authorization": f"Bearer {token}"}
    params = {"id": issuer_id}
    try:
        resp = requests.get(DETAIL_URL, headers=headers, params=params, timeout=30)
    except requests.exceptions.RequestException as e:
        print(f"错误: 获取详情失败 - {e}", file=sys.stderr)
        sys.exit(1)

    if resp.status_code != 200:
        print(f"错误: 获取详情失败 (HTTP {resp.status_code})", file=sys.stderr)
        sys.exit(1)

    data = resp.json()
    if not data.get("success"):
        print(f"错误: 获取详情失败 - {data.get('error', {}).get('message', '未知错误')}", file=sys.stderr)
        sys.exit(1)

    return data["result"]


def select_credit_analysis(detail, year=None):
    """从详情 JSON 中选取指定年份的信用分析，默认取最新"""
    analyses = detail.get("creditAnalyses", [])
    if not analyses:
        return None

    if year:
        for a in analyses:
            if a.get("financialYear") == year:
                return a
        print(f"警告: 未找到 {year} 年报数据，回退到最新年份", file=sys.stderr)

    # 按 financialYear 降序，取最新
    analyses.sort(key=lambda x: x.get("financialYear", 0), reverse=True)
    return analyses[0]


def main():
    parser = argparse.ArgumentParser(description="从 ratingdog.cn 获取公司信用分析 JSON")
    parser.add_argument("--company", required=True, help="公司名称")
    parser.add_argument("--output-dir", default=None, help="输出目录（可选，默认在当前目录创建公司名文件夹）")
    parser.add_argument("--year", type=int, default=None, help="指定年报年份（可选，默认最新）")
    parser.add_argument("--token", default=None, help="直接传入 Bearer token（从浏览器 cookie 获取）")
    args = parser.parse_args()

    # 1. 确定认证方式
    token = None

    # 优先使用命令行 --token 参数
    if args.token:
        token = args.token
        print("认证方式: --token 命令行参数", file=sys.stderr)
    else:
        # 从 .env 文件读取（查找顺序：输出目录上级→当前工作目录→脚本所在目录）
        script_dir = os.path.dirname(os.path.abspath(__file__))
        env_candidates = [
            os.path.join(os.getcwd(), ".env"),
            os.path.join(script_dir, ".env"),
        ]
        if args.output_dir:
            env_candidates.insert(0, os.path.join(os.path.dirname(args.output_dir.rstrip("/\\")), ".env"))
        env_path = None
        for candidate in env_candidates:
            if os.path.exists(candidate):
                env_path = candidate
                break
        if not env_path:
            print("错误: 未找到 .env 文件。请在以下任一位置放置 .env（含 RATINGDOG_TOKEN 或 RATINGDOG_PHONE+RATINGDOG_PASSWORD）：", file=sys.stderr)
            if args.output_dir:
                print(f"  1. 输出目录的上级目录: {os.path.dirname(args.output_dir.rstrip('/\\\\'))}", file=sys.stderr)
            print(f"  {'1' if not args.output_dir else '2'}. 当前工作目录: {os.getcwd()}", file=sys.stderr)
            print(f"  {'2' if not args.output_dir else '3'}. 脚本所在目录: {script_dir}", file=sys.stderr)
            sys.exit(1)

        creds = load_env(env_path)

        # 优先使用 .env 中的 RATINGDOG_TOKEN
        if creds.get("token"):
            token = creds["token"]
            print("认证方式: .env 中的 RATINGDOG_TOKEN", file=sys.stderr)
        elif creds.get("phone") and creds.get("password"):
            # 用账号密码登录
            print("认证方式: 账号密码登录", file=sys.stderr)
            token = login(creds["phone"], creds["password"])

    if not token:
        print("错误: 无法获取认证 token，请提供 --token 参数或在 .env 中配置 RATINGDOG_TOKEN", file=sys.stderr)
        sys.exit(1)

    # 2. 搜索公司
    issuer_id, issuer_label = search_issuer(token, args.company)

    # 3. 确定输出目录（先记下 --output-dir 参数，若无则等拿到 issuer_name 后再设默认值）
    if args.output_dir:
        output_dir = args.output_dir
    else:
        output_dir = None  # 稍后根据 issuer_name 设置

    # 4. 获取详情
    detail = get_issuer_detail(token, issuer_id)
    issuer_name = detail.get("issuerName", issuer_label)
    if output_dir is None:
        output_dir = os.path.join(os.getcwd(), issuer_name)

    # 5. 选取信用分析
    analysis = select_credit_analysis(detail, args.year)
    if not analysis:
        print(f'错误: {issuer_label} 暂无信用分析数据', file=sys.stderr)
        sys.exit(1)

    # 6. 准备输出
    issuer_type = detail.get("issuerType")
    issuer_type_name = detail.get("issuerTypeName", "未知")
    public_date = analysis.get("publicDate", "未知日期")

    # 将选取的 analysis 信息追加到 detail 中，方便 agent 读取
    detail["_selectedAnalysis"] = {
        "financialYear": analysis.get("financialYear"),
        "publicDate": public_date,
        "creditAnalysis": analysis.get("creditAnalysis"),
        "basicTypes": analysis.get("basicTypes", []),
    }

    # 7. 保存 JSON
    os.makedirs(output_dir, exist_ok=True)
    json_path = os.path.join(output_dir, ".ratingdog_raw.json")
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(detail, f, ensure_ascii=False, indent=2)

    # 8. 打印关键信息到 stdout
    print(f"公司名: {detail.get('issuerName', issuer_label)}")
    print(f"主体类型: {issuer_type_name} (issuerType={issuer_type})")
    print(f"更新日期: {public_date}")
    print(f"JSON文件: {json_path}")


if __name__ == "__main__":
    main()
