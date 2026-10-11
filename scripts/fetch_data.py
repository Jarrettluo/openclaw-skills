#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票学习日报 · 数据抓取模块
多源容错：EastMoney push2（主）→ Tencent/Sina（备）；push2ex / newsapi / sina(GBK) 等。

用法（供 fetch_and_analyze.py 调用）：
    from fetch_data import collect_market_data
    data = collect_market_data(log)
"""

import json
import re
import subprocess
import time
from datetime import datetime, timedelta

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/125.0 Safari/537.36")

# push2 熔断标志：一次失败后本轮跳过（避免反复重试浪费时间）
_EM_DEAD = False


def reset_em_breaker():
    global _EM_DEAD
    _EM_DEAD = False


def em_http(url, log=print, tries=2):
    """push2 专用：带熔断的抓取"""
    global _EM_DEAD
    if _EM_DEAD:
        return None
    r = http_get(url, referer="https://quote.eastmoney.com/", log=log, tries=tries)
    if r is None:
        _EM_DEAD = True
        log("    [em] push2 熔断：本轮后续请求直接走备源")
    return r


# ----------------------------- HTTP -----------------------------

def http_get(url, referer=None, timeout=20, tries=3, decode=None, log=print):
    """curl 子进程抓取（服务器直连国内行情源最稳），支持重试。
    decode: None 返回 bytes; 'utf-8' / 'gbk' 返回 str"""
    last_err = None
    for i in range(tries):
        cmd = ["curl", "-4", "-sS", "--max-time", str(timeout), "-A", UA]
        if referer:
            cmd += ["-H", f"Referer: {referer}"]
        cmd += [url]
        try:
            p = subprocess.run(cmd, capture_output=True, timeout=timeout + 5)
            if p.returncode == 0 and p.stdout:
                out = p.stdout
                if decode:
                    return out.decode(decode, errors="replace")
                return out
            last_err = f"curl rc={p.returncode} err={p.stderr[:120]!r}"
        except Exception as e:
            last_err = repr(e)
        if i < tries - 1:
            time.sleep(1.5 * (i + 1))
    log(f"    [http] FAIL {url[:90]} ... {last_err}")
    return None


def jloads(raw):
    if raw is None:
        return None
    if isinstance(raw, bytes):
        raw = raw.decode("utf-8", errors="replace")
    raw = raw.strip()
    if raw.startswith("var "):
        raw = raw.split("=", 1)[1].strip().rstrip(";")
    try:
        return json.loads(raw)
    except Exception:
        m = re.search(r"[\{\[].*[\}\]]", raw, re.S)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                return None
        return None


# ----------------------------- 指数 -----------------------------

INDEX_LIST = [
    ("sh000001", "上证指数"), ("sz399001", "深证成指"),
    ("sz399006", "创业板指"), ("sh000688", "科创50"), ("sh000300", "沪深300"),
]

EM_SECIDS = "1.000001,0.399001,0.399006,1.000688,1.000300"


def fetch_indices_em(log):
    """EastMoney push2：更准（f104/f105/f106 涨跌家数）。失败返回 None"""
    url = ("https://push2.eastmoney.com/api/qt/ulist.np/get?fltt=2&invt=2"
           "&fields=f2,f3,f4,f6,f12,f14,f104,f105,f106&secids=" + EM_SECIDS)
    d = jloads(em_http(url, log=log))
    try:
        diff = d["data"]["diff"]
        out = []
        for it in diff:
            out.append({
                "name": it["f14"], "code": it["f12"],
                "price": it["f2"], "pct": it["f3"], "chg": it["f4"],
                "amount": it.get("f6"),  # 成交额（元）
                "up": it.get("f104"), "down": it.get("f105"), "flat": it.get("f106"),
                "source": "em",
            })
        return out if out else None
    except Exception as e:
        log(f"    [indices] em parse fail: {e}")
        return None


def fetch_indices_tx(log):
    """Tencent qt.gtimg.cn（GBK）：指数行情。字段: 3现价 31涨跌 32涨跌幅 37成交额(万元) 30时间"""
    codes = ",".join(c for c, _ in INDEX_LIST)
    raw = http_get(f"https://qt.gtimg.cn/q={codes}", decode="gbk", log=log)
    if not raw:
        return None
    out = []
    for line in raw.strip().split("\n"):
        m = re.match(r'v_(\w+)="([^"]*)"', line.strip())
        if not m:
            continue
        code, body = m.group(1), m.group(2)
        f = body.split("~")
        if len(f) < 38:
            continue
        try:
            price = float(f[3]); prev = float(f[4]); chg = float(f[31]); pct = float(f[32])
            amount = float(f[37]) * 10000 if f[37] else None  # 万元→元
            ts = f[30]
            d = ts[:8] if len(ts) >= 8 else ""
            name = next((n for c, n in INDEX_LIST if c == code), f[1])
            out.append({
                "name": name, "code": code[2:], "price": price, "pct": pct, "chg": chg,
                "amount": amount, "ts": d, "up": None, "down": None, "flat": None,
                "source": "tx",
            })
        except Exception:
            continue
    return out if out else None


def fetch_indices_sina(log):
    """Sina hq.sinajs.cn（GBK） 兜底：现价/昨收/成交额。"""
    codes = ",".join(c for c, _ in INDEX_LIST)
    raw = http_get(f"https://hq.sinajs.cn/list={codes}",
                   referer="https://finance.sina.com.cn", decode="gbk", log=log)
    if not raw:
        return None
    out = []
    for line in raw.strip().split("\n"):
        m = re.match(r'var hq_str_(\w+)="([^"]*)"', line.strip())
        if not m:
            continue
        code, body = m.group(1), m.group(2)
        f = body.split(",")
        if len(f) < 10 or not f[1]:
            continue
        try:
            name_map = dict(INDEX_LIST)
            prev = float(f[2]); price = float(f[3]); amount = float(f[9]) if len(f) > 9 and f[9] else None
            chg = round(price - prev, 2); pct = round(chg / prev * 100, 2) if prev else 0
            date = f[30] if len(f) > 30 else ""
            out.append({
                "name": name_map.get(code, f[0]), "code": code[2:], "price": price,
                "pct": pct, "chg": chg, "amount": amount, "ts": date.replace("-", ""),
                "up": None, "down": None, "flat": None, "source": "sina",
            })
        except Exception:
            continue
    return out if out else None


def fetch_indices(log):
    for fn, tag in ((fetch_indices_em, "eastmoney"), (fetch_indices_tx, "tencent"), (fetch_indices_sina, "sina")):
        try:
            r = fn(log)
            if r:
                log(f"    [indices] source={tag} n={len(r)}")
                return r, tag
        except Exception as e:
            log(f"    [indices] {tag} error: {e}")
    return None, None


# ----------------------------- 板块（行业/概念） -----------------------------

def fetch_sectors_em(log):
    """EastMoney push2 clist：行业(m:90 t:2) + 概念(m:90 t:3)，含主力净流入 f62。"""
    out = {}
    for fs, key in (("m:90+t:2", "industry"), ("m:90+t:3", "concept")):
        items = []
        for po, tag in ((1, "top"), (0, "bottom")):
            url = ("https://push2.eastmoney.com/api/qt/clist/get?"
                   f"pn=1&pz=8&po={po}&np=1&fltt=2&invt=2&fid=f3&fs={fs}"
                   "&fields=f3,f12,f14,f62,f128,f136,f140,f141")
            d = jloads(em_http(url, log=log))
            try:
                for it in d["data"]["diff"]:
                    items.append({
                        "name": it.get("f14"), "code": it.get("f12"),
                        "pct": it.get("f3"), "flow": it.get("f62"),
                        "leader": it.get("f128"), "leader_pct": it.get("f136"),
                    })
            except Exception:
                pass
        if items:
            top = sorted([x for x in items if isinstance(x.get("pct"), (int, float)) and x["pct"] > 0],
                         key=lambda x: -x["pct"])[:6]
            bot = sorted([x for x in items if isinstance(x.get("pct"), (int, float)) and x["pct"] < 0],
                         key=lambda x: x["pct"])[:4]
            out[key] = {"top": top, "bottom": bot}
    return out if out else None


def _sina_sector_parse(raw, log):
    """解析 sina 板块 JSON（GBK→已解码 str）：'new_blhy,银行,19,均价,涨跌额,涨跌幅,量,额,领涨股code,领涨涨跌,领涨价,领涨额,领涨名'"""
    d = jloads(raw)
    if not isinstance(d, dict):
        return None
    rows = []
    for k, v in d.items():
        f = v.split(",")
        if len(f) < 13:
            continue
        try:
            rows.append({
                "name": f[1], "pct": float(f[5]), "amount": float(f[7]),
                "leader": f[12], "leader_pct": float(f[9]),
            })
        except Exception:
            continue
    return rows


def fetch_sectors_sina(log):
    out = {}
    raw = http_get("https://vip.stock.finance.sina.com.cn/q/view/newSinaHy.php",
                   referer="https://finance.sina.com.cn", decode="gbk", log=log)
    if raw:
        rows = _sina_sector_parse(raw, log)
        if rows:
            top = sorted([x for x in rows if x["pct"] > 0], key=lambda x: -x["pct"])[:6]
            bot = sorted([x for x in rows if x["pct"] < 0], key=lambda x: x["pct"])[:4]
            out["industry"] = {"top": top, "bottom": bot}
    raw2 = http_get("https://vip.stock.finance.sina.com.cn/q/view/newFLJK.php?param=class",
                    referer="https://finance.sina.com.cn", decode="gbk", log=log)
    if raw2:
        rows2 = _sina_sector_parse(raw2, log)
        if rows2:
            top = sorted([x for x in rows2 if x["pct"] > 0], key=lambda x: -x["pct"])[:6]
            bot = sorted([x for x in rows2 if x["pct"] < 0], key=lambda x: x["pct"])[:4]
            out["concept"] = {"top": top, "bottom": bot}
    return out if out else None


def fetch_sectors(log):
    try:
        r = fetch_sectors_em(log)
        if r and (r.get("industry") or r.get("concept")):
            log("    [sectors] source=eastmoney")
            return r, "eastmoney"
    except Exception as e:
        log(f"    [sectors] em error: {e}")
    try:
        r = fetch_sectors_sina(log)
        if r:
            log("    [sectors] source=sina")
            return r, "sina"
    except Exception as e:
        log(f"    [sectors] sina error: {e}")
    return None, None


# ----------------------------- 活跃个股 -----------------------------

def fetch_active_stocks_em(log):
    """成交额前 10 + 涨幅/跌幅榜头部（剔除 ST）"""
    out = {}
    url = ("https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=10&po=1&np=1&fltt=2&invt=2"
           "&fid=f6&fs=m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23"
           "&fields=f2,f3,f6,f12,f14,f100")
    d = jloads(em_http(url, log=log))
    try:
        rows = []
        for it in d["data"]["diff"]:
            name = it.get("f14") or ""
            if name[:1] in ("N", "C") or "ST" in name:
                continue
            rows.append({"code": it.get("f12"), "name": name, "pct": it.get("f3"),
                         "amount": it.get("f6"), "industry": it.get("f100")})
        out["turnover"] = rows
    except Exception:
        pass
    url = ("https://push2.eastmoney.com/api/qt/clist/get?pn=1&pz=15&po=1&np=1&fltt=2&invt=2"
           "&fid=f3&fs=m:0+t:6,m:0+t:80,m:1+t:2,m:1+t:23&fields=f2,f3,f12,f14")
    d = jloads(em_http(url, log=log))
    try:
        rows = []
        for it in d["data"]["diff"]:
            name = it.get("f14") or ""
            if name[:1] in ("N", "C") or "ST" in name:
                continue
            rows.append({"code": it.get("f12"), "name": name, "pct": it.get("f3"),
                         "amount": None, "industry": ""})
        out["gainers"] = rows[:8]
    except Exception:
        pass
    return out if out else None


def fetch_active_stocks_sina(log):
    """Sina 排行：成交额榜 + 涨幅榜（JSON，Unicode 转义）"""
    out = {}
    url = ("https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
           "Market_Center.getHQNodeData?page=1&num=10&sort=amount&asc=0&node=hs_a&symbol=")
    d = jloads(http_get(url, referer="https://finance.sina.com.cn", log=log))
    if isinstance(d, list):
        rows = []
        for it in d:
            try:
                name = it.get("name") or ""
                if name[:1] in ("N", "C") or "ST" in name:
                    continue
                rows.append({"code": it.get("code"), "name": name,
                             "pct": float(it.get("changepercent")), "amount": float(it.get("amount")),
                             "industry": ""})
            except Exception:
                continue
        out["turnover"] = rows[:10]
    url2 = ("https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/"
            "Market_Center.getHQNodeData?page=1&num=12&sort=changepercent&asc=0&node=hs_a&symbol=")
    d2 = jloads(http_get(url2, referer="https://finance.sina.com.cn", log=log))
    if isinstance(d2, list):
        rows = []
        for it in d2:
            try:
                name = it.get("name", "")
                if "ST" in name or "*" in name or name[:1] in ("N", "C"):
                    continue
                rows.append({"code": it.get("code"), "name": name,
                             "pct": float(it.get("changepercent")), "amount": float(it.get("amount")),
                             "industry": ""})
            except Exception:
                continue
        out["gainers"] = rows[:8]
    return out if out else None


def fetch_active_stocks(log):
    try:
        r = fetch_active_stocks_em(log)
        if r and r.get("turnover"):
            log("    [stocks] source=eastmoney")
            return r, "eastmoney"
    except Exception as e:
        log(f"    [stocks] em error: {e}")
    try:
        r = fetch_active_stocks_sina(log)
        if r and r.get("turnover"):
            log("    [stocks] source=sina")
            return r, "sina"
    except Exception as e:
        log(f"    [stocks] sina error: {e}")
    return None, None


# ----------------------------- 涨停/跌停池（push2ex） -----------------------------

def fetch_limit_up_pool(log, date_str=None):
    """涨停池：数量 + 最高连板 + 头部个股。默认从今天向前回退查找（周末/节假日自动取最近交易日）。"""
    if date_str:
        dates = [date_str]
    else:
        base = datetime.now()
        dates = [(base - timedelta(days=i)).strftime("%Y%m%d") for i in range(0, 6)]
    for d8 in dates:
        url = ("https://push2ex.eastmoney.com/getTopicZTPool?"
               f"ut=7eea3edcaed734bea9cbfc24409ed989&dpt=wz.ztzt&Pageindex=0&pagesize=60&sort=fbt%3Aasc&date={d8}")
        d = jloads(http_get(url, referer="https://quote.eastmoney.com/", log=log, tries=2))
        try:
            data = d["data"]
            pool = data.get("pool", [])
            if not pool:
                continue
            rows = []
            for it in pool:
                rows.append({"code": it.get("c"), "name": it.get("n"), "pct": it.get("zdp"),
                             "lbc": it.get("lbc"), "hybk": it.get("hybk"), "zbc": it.get("zbc")})
            rows_sorted = sorted(rows, key=lambda x: -(x.get("lbc") or 0))
            return {"count": data.get("tc"), "date": str(data.get("qdate") or d8), "top": rows_sorted[:10]}
        except Exception:
            continue
    log("    [ztpool] 未找到可用日期的涨停池")
    return None


def fetch_limit_down_count(log, date_str=None):
    """跌停池数量（含日期）。返回 {"count", "date"} 或 None。"""
    if date_str:
        dates = [date_str]
    else:
        base = datetime.now()
        dates = [(base - timedelta(days=i)).strftime("%Y%m%d") for i in range(0, 6)]
    for d8 in dates:
        url = ("https://push2ex.eastmoney.com/getTopicDTPool?"
               f"ut=7eea3edcaed734bea9cbfc24409ed989&dpt=wz.ztzt&Pageindex=0&pagesize=5&sort=fund%3Aasc&date={d8}")
        d = jloads(http_get(url, referer="https://quote.eastmoney.com/", log=log, tries=2))
        try:
            data = d["data"]
            tc = data.get("tc")
            if tc is None:
                continue
            return {"count": tc, "date": str(data.get("qdate") or d8)}
        except Exception:
            continue
    return None


# ----------------------------- 全球市场 -----------------------------

def fetch_global_sina(log):
    """Sina：外盘指数 / 黄金原油 / 汇率。美股数据'名称,点位,涨跌,涨跌幅'"""
    out = {}

    raw = http_get("https://hq.sinajs.cn/list=int_dji,int_nasdaq,int_sp500,int_hangseng,int_nikkei",
                   referer="https://finance.sina.com.cn", decode="gbk", log=log)
    if raw:
        rows = []
        name_map = {"int_dji": "道琼斯", "int_nasdaq": "纳斯达克", "int_sp500": "标普500",
                    "int_hangseng": "恒生指数", "int_nikkei": "日经225"}
        for line in raw.strip().split("\n"):
            m = re.match(r'var hq_str_(\w+)="([^"]*)"', line.strip())
            if not m:
                continue
            k, body = m.group(1), m.group(2)
            f = body.split(",")
            if len(f) >= 4 and f[1]:
                try:
                    rows.append({"name": name_map.get(k, f[0]), "price": float(f[1]),
                                 "chg": float(f[2]), "pct": float(f[3])})
                except Exception:
                    pass
        if rows:
            out["indices"] = rows

    raw = http_get("https://hq.sinajs.cn/list=hf_GC,hf_CL",
                   referer="https://finance.sina.com.cn", decode="gbk", log=log)
    if raw:
        cm = {"hf_GC": "COMEX黄金", "hf_CL": "NYMEX原油"}
        rows = []
        for line in raw.strip().split("\n"):
            m = re.match(r'var hq_str_(\w+)="([^"]*)"', line.strip())
            if not m:
                continue
            k, body = m.group(1), m.group(2)
            f = body.split(",")
            if len(f) > 7 and f[0]:
                try:
                    price = float(f[0]); prev = float(f[7])
                    chg = price - prev; pct = chg / prev * 100 if prev else 0
                    rows.append({"name": cm.get(k, k), "price": price, "chg": round(chg, 2),
                                 "pct": round(pct, 2)})
                except Exception:
                    pass
        if rows:
            out["commodities"] = rows

    raw = http_get("https://hq.sinajs.cn/list=USDCNY",
                   referer="https://finance.sina.com.cn", decode="gbk", log=log)
    if raw:
        m = re.search(r'"([^"]*)"', raw)
        if m and m.group(1):
            f = m.group(1).split(",")
            if len(f) > 1 and f[1]:
                try:
                    out["fx"] = {"name": "美元/人民币", "price": round(float(f[1]), 4), "pct": None}
                except Exception:
                    pass
    return out if out else None


# ----------------------------- 新闻 -----------------------------

def fetch_news(log, limit=40):
    """EastMoney 快讯（102=焦点 / 103=全球）。返回 [{title, digest, time, url}]"""
    rows = []
    seen = set()
    for cid in ("102", "103"):
        raw = http_get(f"https://newsapi.eastmoney.com/kuaixun/v1/getlist_{cid}_ajaxResult_50_1_.html",
                       referer="https://kuaixun.eastmoney.com/", log=log)
        d = jloads(raw)
        if not d:
            continue
        for it in d.get("LivesList", []):
            t = (it.get("title") or "").strip()
            if not t or t in seen:
                continue
            seen.add(t)
            rows.append({
                "title": t,
                "digest": (it.get("digest") or "").strip(),
                "showtime": it.get("showtime", ""),
                "url": it.get("url_w") or it.get("url_m") or "",
            })
            if len(rows) >= limit:
                break
    return rows if rows else None


# ----------------------------- 组装 -----------------------------

def collect_market_data(log=print):
    """汇总抓取，返回 dict。任一部分失败不中断。"""
    reset_em_breaker()
    data = {"fetched_at": datetime.now().strftime("%Y-%m-%d %H:%M")}

    idx, idx_src = fetch_indices(log)
    data["indices"] = idx
    data["indices_source"] = idx_src

    sectors, sec_src = fetch_sectors(log)
    data["sectors"] = sectors
    data["sectors_source"] = sec_src

    stocks, stk_src = fetch_active_stocks(log)
    data["stocks"] = stocks
    data["stocks_source"] = stk_src

    zt = fetch_limit_up_pool(log)
    if zt and (zt.get("count") or zt.get("top")):
        data["limit_up"] = zt
    ld = fetch_limit_down_count(log)
    if ld:
        data["limit_down"] = ld

    glob = fetch_global_sina(log)
    data["global"] = glob

    news = fetch_news(log)
    data["news"] = news

    return data


def trade_date_label(data):
    """根据数据推断最近交易日标签，如 '2026-10-09（周五）'。取各数据源中最新的日期。"""
    wk = ["周一", "周二", "周三", "周四", "周五", "周六", "周日"]
    cands = []
    lu = data.get("limit_up") or {}
    if lu.get("date"):
        cands.append(str(lu["date"]))
    ld = data.get("limit_down") or {}
    if ld.get("date"):
        cands.append(str(ld["date"]))
    for it in (data.get("indices") or []):
        if it.get("ts") and len(str(it["ts"])) >= 8:
            cands.append(str(it["ts"])[:8])
    best = None
    for d8 in cands:
        if len(d8) != 8 or not d8.isdigit():
            continue
        try:
            dt = datetime.strptime(d8, "%Y%m%d")
        except Exception:
            continue
        if best is None or dt > best:
            best = dt
    if best is None:
        best = datetime.now()
    return f"{best.year}-{best.month:02d}-{best.day:02d}（{wk[best.weekday()]}）", best


if __name__ == "__main__":
    import sys
    d = collect_market_data(log=lambda m: print(m, file=sys.stderr))
    print(json.dumps(d, ensure_ascii=False, indent=1))