#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""股票学习日报 · 好公司深读：公开数据抓取

数据源（全公开、免密）：
- 行情快照：腾讯 qt.gtimg.cn
- 公司概况 / 财务摘要 / 主营构成 / 分红：东方财富 datacenter-web

用法（供 fetch_and_analyze.py 调用）：
    from fetch_company import fetch_company_bundle
    bundle = fetch_company_bundle({"code": "600276", "market": "sh", ...})
"""

import re
import urllib.parse

from fetch_data import http_get, jloads

DC = "https://datacenter-web.eastmoney.com/api/data/v1/get"
DC_REF = "https://data.eastmoney.com/"


def _f(x):
    try:
        return float(x)
    except Exception:
        return None


def _dc(report, filt, sort=None, page_size=40, log=print):
    extra = f"&pageSize={page_size}"
    if sort:
        extra += f"&sortColumns={sort[0]}&sortTypes={sort[1]}"
    url = (f"{DC}?reportName={report}&columns=ALL"
           f"&filter={urllib.parse.quote(filt)}{extra}")
    d = jloads(http_get(url, referer=DC_REF, log=log, tries=3))
    if not d or not isinstance(d.get("result"), dict):
        return None
    return d["result"].get("data") or None


# ----------------------------- 各数据块 -----------------------------

def fetch_quote(market, code, log=print):
    """腾讯行情快照。字段: 3现价 31涨跌 32涨跌幅 38换手% 39PE 44流通市值(亿) 45总市值(亿) 46PB"""
    raw = http_get(f"https://qt.gtimg.cn/q={market}{code}", decode="gbk", log=log)
    if not raw:
        return None
    m = re.search(r'="([^"]*)"', raw)
    if not m:
        return None
    f = m.group(1).split("~")
    if len(f) < 47:
        return None
    return {
        "name": f[1], "code": f[2],
        "price": _f(f[3]), "pct": _f(f[32]), "chg": _f(f[31]),
        "high": _f(f[33]), "low": _f(f[34]),
        "turnover": _f(f[38]),   # 换手率 %
        "pe": _f(f[39]),         # 市盈率 TTM
        "float_mcap": _f(f[44]), # 流通市值（亿）
        "mcap": _f(f[45]),       # 总市值（亿）
        "pb": _f(f[46]),         # 市净率
        "ts": f[30],
    }


def fetch_profile(secucode, log=print):
    rows = _dc("RPT_F10_BASIC_ORGINFO", f'(SECUCODE="{secucode}")', page_size=1, log=log)
    if not rows:
        return None
    r = rows[0]
    return {
        "org_name": r.get("ORG_NAME"),
        "industry": r.get("EM2016"),
        "market": r.get("TRADE_MARKET"),
        "sec_type": r.get("SECURITY_TYPE"),
        "listing_date": (r.get("LISTING_DATE") or "")[:10],
        "found_date": (r.get("FOUND_DATE") or "")[:10],
        "chairman": r.get("CHAIRMAN"),
        "actual_holder": r.get("ACTUAL_HOLDER"),
        "web": r.get("ORG_WEB"),
        "reg_address": (r.get("REG_ADDRESS") or "")[:80],
        "main_business": (r.get("MAIN_BUSINESS") or "")[:300],
        "profile": (r.get("ORG_PROFILE") or "")[:520],
    }


def fetch_financials(secucode, log=print):
    """财务摘要：近 6 份年报 + 最新报告期"""
    rows = _dc("RPT_F10_FINANCE_MAINFINADATA", f'(SECUCODE="{secucode}")',
               sort=("REPORT_DATE", -1), page_size=60, log=log)
    if not rows:
        return None
    annuals, latest = [], None
    for r in rows:
        nm = r.get("REPORT_DATE_NAME") or ""
        rec = {
            "name": nm,
            "date": (r.get("REPORT_DATE") or "")[:10],
            "rev": _f(r.get("TOTALOPERATEREVE")),
            "np": _f(r.get("PARENTNETPROFIT")),
            "rev_yoy": _f(r.get("TOTALOPERATEREVETZ")),
            "np_yoy": _f(r.get("PARENTNETPROFITTZ")),
            "roe": _f(r.get("ROEJQ")),
            "gpm": _f(r.get("XSMLL")),
            "npm": _f(r.get("XSJLL")),
            "debt": _f(r.get("ZCFZL")),
            "eps": _f(r.get("EPSJB")),
            "ocfps": _f(r.get("MGJYXJJE")),
        }
        if "年报" in nm:
            if len(annuals) < 6:
                annuals.append(rec)
        elif latest is None:
            latest = rec
    return {"annuals": annuals, "latest": latest}


def fetch_mainop(secucode, log=print):
    """主营构成（最新报告期）：type=2 产品分类 / type=3 地区分类"""
    rows = _dc("RPT_F10_FN_MAINOP", f'(SECUCODE="{secucode}")',
               sort=("REPORT_DATE", -1), page_size=60, log=log)
    if not rows:
        return None
    latest_date = rows[0].get("REPORT_DATE")
    report_name = rows[0].get("REPORT_NAME")
    products, regions = [], []
    for r in rows:
        if r.get("REPORT_DATE") != latest_date:
            continue
        item = {
            "name": r.get("ITEM_NAME"),
            "income": _f(r.get("MAIN_BUSINESS_INCOME")),
            "ratio": _f(r.get("MBI_RATIO")),
            "gpm": _f(r.get("GROSS_RPOFIT_RATIO")),
        }
        if r.get("MAINOP_TYPE") == "2":
            products.append(item)
        elif r.get("MAINOP_TYPE") == "3":
            regions.append(item)
    products.sort(key=lambda x: -(x["ratio"] or 0))
    regions.sort(key=lambda x: -(x["ratio"] or 0))
    return {"report": report_name, "products": products[:6], "regions": regions[:4]}


def fetch_dividends(secucode, log=print):
    rows = _dc("RPT_SHAREBONUS_DET", f'(SECUCODE="{secucode}")',
               sort=("REPORT_DATE", -1), page_size=8, log=log)
    if not rows:
        return None
    out = []
    for r in rows:
        prof = r.get("IMPL_PLAN_PROFILE")
        if not prof:
            continue
        out.append({
            "plan": prof,
            "report": (r.get("REPORT_DATE") or "")[:10],
            "ex_date": (r.get("EX_DIVIDEND_DATE") or "")[:10],
        })
        if len(out) >= 3:
            break
    return out or None


def fetch_company_bundle(meta, log=print):
    """meta: {code, market, name, region, board, theme} → 全部数据块（任一失败不中断）"""
    secucode = f'{meta["code"]}.{meta["market"].upper()}'
    log(f"    [company] 抓取 {meta['name']}（{secucode}）...")
    b = {"meta": meta, "secucode": secucode}
    for key, fn in (("quote", lambda: fetch_quote(meta["market"], meta["code"], log=log)),
                    ("profile", lambda: fetch_profile(secucode, log=log)),
                    ("financials", lambda: fetch_financials(secucode, log=log)),
                    ("mainop", lambda: fetch_mainop(secucode, log=log)),
                    ("dividends", lambda: fetch_dividends(secucode, log=log))):
        try:
            b[key] = fn()
        except Exception as e:
            log(f"    [company] {key} 抓取异常：{type(e).__name__} {e}")
            b[key] = None
    ok = bool(b.get("quote") or b.get("profile") or b.get("financials"))
    return b if ok else None


if __name__ == "__main__":
    import json
    from companies import COMPANIES
    import sys
    idx = int(sys.argv[1]) if len(sys.argv) > 1 else 0
    meta = COMPANIES[idx % len(COMPANIES)]
    b = fetch_company_bundle(meta, log=lambda m: print(m, file=sys.stderr))
    print(json.dumps(b, ensure_ascii=False, indent=1, default=str))