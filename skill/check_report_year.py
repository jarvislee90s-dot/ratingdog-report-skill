#!/usr/bin/env python3
"""check_report_year.py - 查询 ratingdog 公司可用的年报年份和更新日期

用法:
    python check_report_year.py --company "公司名"              # 列出所有可用年报
    python check_report_year.py --company "公司名" --year 2024  # 筛选特定年份
    python check_report_year.py --company "公司名" --after 2025-01-01  # 筛选此日期之后
    python check_report_year.py --json-file ".ratingdog_raw.json"  # 从已有JSON读取

输出:
    - stdout: 匹配的 financialYear 和 publicDate
    - 退出码: 0=有匹配数据, 1=无匹配数据或错误
"""

import argparse
import json
import os
import sys

try:
    import requests
except ImportError:
    print("错误: 需要 requests 库，请运行 pip install requests", file=sys.stderr)
    sys.exit(1)

# --- API 端点 ---
AUTH_URL = "https://auth.ratingdog.cn/api/TokenAuth/Authenticate"
SEARCH_URL = "https://host.ratingdog.cn/api/services/app/CommonLookup/GetAutoCompletesForFilter"
DETAIL_URL = "https://host.ratingdog.cn/api/services/app/Issuer/GetIssuerDetail"


def load_env():
    """从 .env 文件读取凭据"""
    script_dir = os.path.dirname(os.path.abspath(__file__))
    env_candidates = [
        os.path.join(script_dir, ".env"),
        os.path.join(os.getcwd(), ".env"),
    ]
    for env_path in env_candidates:
        if os.path.exists(env_path):
            creds = {"phone": None, "password": None, "token": None}
            with open(env_path, "r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("RATINGDOG_PHONE="):
                        creds["phone"] = line.split("=", 1)[1].strip().strip('"').strip("'")
                    elif line.startswith("RATINGDOG_PASSWORD="):
                        creds["password"] = line.split("=", 1)[1].strip().strip('"').strip("'")
                    elif line.startswith("RATINGDOG_TOKEN="):
                        creds["token"] = line.split("=", 1)[1].strip().strip('"').strip("'")
            if any(creds.values()):
                return creds
            break
    print("错误: 未找到 .env 文件或凭据", file=sys.stderr)
    sys.exit(1)


def login(phone, password):
    """登录 API，返回 accessToken"""
    session = requests.Session()
    session.headers.update({
        "Content-Type": "application/json",
        "Origin": "https://www.ratingdog.cn",
        "Referer": "https://www.ratingdog.cn/",
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    })
    session.cookies.set("RatingDog.TenantId", "394", domain=".ratingdog.cn")
    payload = {
        "UserNameOrEmailAddressOrPhone": phone,
        "password": password,
        "internationalPhoneCode": "+86",
    }
    resp = session.post(AUTH_URL, json=payload, timeout=15)
    if resp.status_code != 200:
        print(f"错误: 登录失败 (HTTP {resp.status_code})", file=sys.stderr)
        sys.exit(1)
    data = resp.json()
    if not data.get("success"):
        msg = data.get("error", {}).get("message", "未知错误")
        print(f"错误: 登录失败 - {msg}", file=sys.stderr)
        sys.exit(1)
    return data["result"]["accessToken"]


def search_issuer(token, company_name):
    """搜索公司，返回 issuerId 和 label"""
    headers = {"Authorization": f"Bearer {token}"}
    params = {"filter": company_name, "AutoCompleteTypes": 1001}
    resp = requests.get(SEARCH_URL, headers=headers, params=params, timeout=15)
    if resp.status_code != 200:
        print(f"错误: 搜索失败 (HTTP {resp.status_code})", file=sys.stderr)
        sys.exit(1)
    data = resp.json()
    issuers = data.get("result", {}).get("issuers", [])
    if not issuers:
        print(f'错误: 未找到公司 "{company_name}"', file=sys.stderr)
        sys.exit(1)
    for issuer in issuers:
        if issuer["label"] == company_name:
            return issuer["value"], issuer["label"]
    issuer = issuers[0]
    print(f'提示: 未精确匹配，取第一个结果: {issuer["label"]}', file=sys.stderr)
    return issuer["value"], issuer["label"]


def get_issuer_detail(token, issuer_id):
    """获取主体详情 JSON"""
    headers = {"Authorization": f"Bearer {token}"}
    params = {"id": issuer_id}
    resp = requests.get(DETAIL_URL, headers=headers, params=params, timeout=30)
    if resp.status_code != 200:
        print(f"错误: 获取详情失败 (HTTP {resp.status_code})", file=sys.stderr)
        sys.exit(1)
    data = resp.json()
    if not data.get("success"):
        print(f"错误: 获取详情失败", file=sys.stderr)
        sys.exit(1)
    return data["result"]


def main():
    parser = argparse.ArgumentParser(description="查询 ratingdog 公司可用的年报年份和更新日期")
    parser.add_argument("--company", default=None, help="公司名称")
    parser.add_argument("--json-file", default=None, help="已有 JSON 文件路径")
    parser.add_argument("--year", type=int, default=None, help="筛选指定 financialYear")
    parser.add_argument("--after", default=None, help="筛选 publicDate >= 此日期 (YYYY-MM-DD)")
    parser.add_argument("--before", default=None, help="筛选 publicDate <= 此日期 (YYYY-MM-DD)")
    parser.add_argument("--token", default=None, help="直接传入 Bearer token")
    args = parser.parse_args()

    # 获取 creditAnalyses
    if args.json_file:
        if not os.path.exists(args.json_file):
            print(f"错误: JSON 文件不存在: {args.json_file}", file=sys.stderr)
            sys.exit(1)
        with open(args.json_file, "r", encoding="utf-8") as f:
            detail = json.load(f)
        issuer_name = detail.get("issuerName", "未知")
        analyses = detail.get("creditAnalyses", [])
    elif args.company:
        # API 认证
        token = args.token
        if not token:
            creds = load_env()
            if creds.get("token"):
                token = creds["token"]
            elif creds.get("phone") and creds.get("password"):
                token = login(creds["phone"], creds["password"])
        if not token:
            print("错误: 无法获取认证 token", file=sys.stderr)
            sys.exit(1)
        issuer_id, issuer_label = search_issuer(token, args.company)
        detail = get_issuer_detail(token, issuer_id)
        issuer_name = detail.get("issuerName", issuer_label)
        analyses = detail.get("creditAnalyses", [])
    else:
        print("错误: 需要 --company 或 --json-file 参数", file=sys.stderr)
        sys.exit(1)

    if not analyses:
        print(f"{issuer_name}: 暂无信用分析数据")
        sys.exit(1)

    # 筛选
    results = []
    for a in analyses:
        fy = a.get("financialYear")
        pd = a.get("publicDate", "")
        # 应用筛选条件
        if args.year is not None and fy != args.year:
            continue
        if args.after and pd < args.after:
            continue
        if args.before and pd > args.before:
            continue
        results.append((fy, pd))

    if not results:
        filter_desc = []
        if args.year: filter_desc.append(f"financialYear={args.year}")
        if args.after: filter_desc.append(f"publicDate>={args.after}")
        if args.before: filter_desc.append(f"publicDate<={args.before}")
        print(f"{issuer_name}: 无匹配数据 (筛选条件: {', '.join(filter_desc)})")
        sys.exit(1)

    print(f"公司名: {issuer_name}")
    for fy, pd in sorted(results, key=lambda x: x[0] if x[0] else 0, reverse=True):
        print(f"  financialYear={fy}, publicDate={pd}")


if __name__ == "__main__":
    main()
