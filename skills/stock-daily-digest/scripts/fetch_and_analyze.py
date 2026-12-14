#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
股票学习日报 · 抓取 + AI 分析 + Markdown 渲染

用法：
    python3 fetch_and_analyze.py --output /path/stock-YYYYMMDD.md [--no-ai]
环境变量（.env）：ANTHROPIC_API_KEY / ANTHROPIC_API_BASE / ANTHROPIC_MODEL
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fetch_data import collect_market_data, trade_date_label
from lessons import LESSONS
from companies import COMPANIES
from fetch_company import fetch_company_bundle

try:
    import requests
except ImportError:
    requests = None


def log(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)


# ------------------------- LLM -------------------------

def call_anthropic(prompt, api_key, api_base, model, max_tokens=8000, timeout=300):
    if requests is None:
        raise RuntimeError("requests not installed")
    base = api_base.rstrip("/")
    url = f"{base}/v1/messages"
    payload = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }
    if "deepseek" in model.lower():
        payload["thinking"] = {"type": "disabled"}
    r = requests.post(url, headers={
        "x-api-key": api_key,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }, json=payload, timeout=timeout)
    r.raise_for_status()
    data = r.json()
    text = ""
    for blk in data.get("content", []):
        if blk.get("type") == "text":
            text += blk.get("text", "")
    return text, data.get("stop_reason", "")


def extract_json(text):
    m = re.search(r"<<<JSON>>>(.*?)<<<END>>>", text, re.S)
    raw = m.group(1) if m else None
    if raw is None:
        m2 = re.search(r"\{.*\}", text, re.S)
        raw = m2.group(0) if m2 else None
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        s = re.sub(r",\s*}", "}", raw)
        s = re.sub(r",\s*]", "]", s)
        try:
            return json.loads(s)
        except Exception:
            return None


# ------------------------- 课件状态 -------------------------

def lesson_for_today(state):
    """返回今日课程索引（1-based），并更新状态。
    同一天重复运行返回同一课；新的一天则 +1（循环）。"""
    today = datetime.now().strftime("%Y-%m-%d")
    idx = state.get("lesson_idx", 0)
    last = state.get("last_run_date")
    if last != today:
        idx += 1
        state["lesson_idx"] = idx
        state["last_run_date"] = today
    n = len(LESSONS)
    pos = ((idx - 1) % n) if idx > 0 else 0
    return idx, LESSONS[pos]


def company_for_today(state):
    """返回今日深读公司索引（1-based），并更新状态。规则同课程：同日重复运行不推进。"""
    today = datetime.now().strftime("%Y-%m-%d")
    idx = state.get("company_idx", 0)
    last = state.get("company_last_date")
    if last != today:
        idx += 1
        state["company_idx"] = idx
        state["company_last_date"] = today
    n = len(COMPANIES)
    pos = ((idx - 1) % n) if idx > 0 else 0
    return idx, COMPANIES[pos]


def save_state(path, state):
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=1)
    except Exception as e:
        log(f"state save fail: {e}")


# ------------------------- AI：市场解读 + 新闻 -------------------------

def build_market_prompt(data, date_label):
    idx_lines = []
    for it in (data.get("indices") or []):
        amt = f"{it['amount']/1e8:.0f}亿" if it.get("amount") else "-"
        idx_lines.append(f"{it['name']}: {it['price']} ({it['pct']:+.2f}%) 成交额{amt}")
    s = data.get("sectors") or {}
    sec_lines = []
    for k, label in (("industry", "行业"), ("concept", "概念")):
        g = s.get(k) or {}
        tops = "、".join(f"{x['name']}({x['pct']:+.1f}%)" for x in (g.get("top") or [])[:6])
        bots = "、".join(f"{x['name']}({x['pct']:+.1f}%)" for x in (g.get("bottom") or [])[:4])
        if tops:
            sec_lines.append(f"{label}涨幅前列: {tops}")
        if bots:
            sec_lines.append(f"{label}跌幅前列: {bots}")
    st = data.get("stocks") or {}
    st_lines = []
    if st.get("turnover"):
        st_lines.append("成交额居前: " + "、".join(
            f"{x['name']}({x['pct']:+.1f}%)" for x in st["turnover"][:10]))
    if st.get("gainers"):
        st_lines.append("涨幅居前(剔除ST/新股): " + "、".join(
            f"{x['name']}({x['pct']:+.1f}%)" for x in st["gainers"][:8]))
    lu = data.get("limit_up") or {}
    zt = f"涨停家数 {lu.get('count')}；连板梯队: " + "、".join(
        f"{x['name']}({x['lbc']}板)" for x in (lu.get("top") or [])[:8]) if lu else ""
    dt = (data.get("limit_down") or {}).get("count")
    if dt is not None:
        zt += f"；跌停 {dt} 家"
    g = data.get("global") or {}
    gl = []
    for it in (g.get("indices") or []):
        gl.append(f"{it['name']} {it['pct']:+.2f}%")
    for it in (g.get("commodities") or []):
        gl.append(f"{it['name']} {it['pct']:+.2f}%")
    if g.get("fx"):
        gl.append(f"美元/人民币 {g['fx']['price']}")
    news = data.get("news") or []
    news_lines = []
    for i, n in enumerate(news[:40]):
        t = n["title"]
        news_lines.append(f"[{i}] {t}")

    prompt = f"""你是一位面向股市新手的财经编辑。下面是市场数据（最近交易日：{date_label}；数据抓取时间：{data.get('fetched_at','')}）。请完成两件事：

1. 写一段 3-5 句的"市场解读"：概括最近交易日整体表现（指数、成交、情绪如涨停家数/连板高度、热点板块方向、资金偏好），语言平实、面向初学者，不做涨跌预测、不给投资建议。若数据显示为非交易日，则做"最近交易日回顾"风格；若抓取于交易日午间（11:30-13:00），成交额等为上午数据，请以"截至午间"口径描述。
2. 从下面新闻列表中挑选最多 6 条对理解市场/热门题材最有价值的新闻，按重要度排序。为每条写出：title（保留原意、可精简）、why（1-2 句解释这条消息为什么重要、可能影响哪些行业或板块，面向新手）。

要求：先输出思考过程，再输出 <<<JSON>>> 开始、<<<END>>> 结束的 JSON：
<<<JSON>>>
{{"market_overview": "...", "picks": [{{"idx": <新闻编号>, "title": "...", "why": "..."}}]}}
<<<END>>>

数据：
{chr(10).join(idx_lines)}

板块数据：
{chr(10).join(sec_lines) if sec_lines else "（缺失）"}

个股/情绪数据：
{chr(10).join(st_lines) if st_lines else "（缺失）"}
{zt}

全球市场：
{"；".join(gl) if gl else "（缺失）"}

新闻列表：
{chr(10).join(news_lines) if news_lines else "（缺失）"}
"""
    return prompt


def build_lesson_prompt(lesson, lesson_idx, total):
    pts = "\n".join(f"- {p}" for p in lesson["points"])
    return f"""你是一位耐心、幽默的股市入门讲师，正在写"每日一课"（第 {lesson_idx} 课 / 共 {total} 课，阶段：{lesson["stage"]}）。
今日课程：《{lesson["title"]}》
要点：
{pts}

请把这一课写成初学者能读懂、读起来轻松的讲解，包含：
1. intro：2-4 句引入（说清"为什么你应该懂这个"，可用生活化类比，{lesson["hint"]}）
2. explain：用 2-3 段把要点展开讲清楚（每段 2-4 句，中文，术语出现时要解释）
3. example：1 个具体的小例子（可以是数字演算或生活场景，面向新手）
4. takeaways：3 条要点总结（每条一句话，凝练好记）
5. quiz：1 道自测小题 + 答案。格式：quiz_q / quiz_a
6. next_teaser：一句话预告"明天你会学到什么"（不要剧透标题，给出悬念）

语言要求：平实、简洁、零门槛，全部用简体中文表达（不得夹杂英文单词）；不要出现"投资建议/推荐买入"等字眼；不承诺收益。
先输出思考过程，再输出 <<<JSON>>>...<<<END>>> JSON：
<<<JSON>>>
{{"intro": "...", "explain": ["段1", "段2", "段3"], "example": "...", "takeaways": ["...", "...", "..."], "quiz_q": "...", "quiz_a": "...", "next_teaser": "..."}}
<<<END>>>"""


def build_company_prompt(bundle):
    """好公司深读：把公开数据整理成提示词，交给 AI 写学习案例"""
    meta = bundle["meta"]
    q = bundle.get("quote") or {}
    p = bundle.get("profile") or {}
    f = bundle.get("financials") or {}
    m = bundle.get("mainop") or {}
    dv = bundle.get("dividends") or []

    lines = [f"公司：{meta['name']}（A股代码 {meta['code']}，{meta.get('board','')}）",
             f"所在地：{meta.get('region','')}；标签：{meta.get('theme','')}"]
    if p.get("org_name"):
        lines.append(f"公司全称：{p['org_name']}")
    if p.get("industry"):
        lines.append(f"行业（东财分类）：{p['industry']}")
    if p.get("listing_date"):
        lines.append(f"上市日期：{p['listing_date']}")
    if p.get("actual_holder"):
        lines.append(f"实际控制人：{p['actual_holder']}")
    if p.get("main_business"):
        lines.append(f"主营范围：{p['main_business']}")
    if p.get("profile"):
        lines.append(f"公司简介：{p['profile']}")
    if q:
        lines.append(f"行情快照：收盘 {q.get('price')} 元，涨跌幅 {q.get('pct')}%，总市值约 {q.get('mcap')} 亿元，市盈率TTM {q.get('pe')}，市净率 {q.get('pb')}")
    if m:
        if m.get("products"):
            lines.append(f"主营构成（{m.get('report','')}）：")
            for x in m["products"]:
                lines.append(f"- {x['name']}：收入占比 {(x.get('ratio') or 0)*100:.1f}%，毛利率 {(x.get('gpm') or 0)*100:.1f}%")
        if m.get("regions"):
            lines.append("地区构成：" + "；".join(
                f"{x['name']} {(x.get('ratio') or 0)*100:.1f}%" for x in m["regions"]))
    for a in (f.get("annuals") or [])[:5]:
        lines.append(f"- {a['name']}：营收 {fmt_yi(a.get('rev'))}（同比 {fmt_pct1(a.get('rev_yoy'))}）、"
                     f"归母净利 {fmt_yi(a.get('np'))}（同比 {fmt_pct1(a.get('np_yoy'))}）、ROE {a.get('roe')}%、毛利率 {a.get('gpm')}%")
    lt = f.get("latest")
    if lt:
        lines.append(f"- 最新报告期（{lt['name']}）：营收 {fmt_yi(lt.get('rev'))}（同比 {fmt_pct1(lt.get('rev_yoy'))}）、"
                     f"归母净利 {fmt_yi(lt.get('np'))}（同比 {fmt_pct1(lt.get('np_yoy'))}）")
    if dv:
        lines.append("分红记录：" + "；".join(
            f"{x['report'][:4]}年度 {x['plan']}" + (f"（除息 {x['ex_date']}）" if x.get("ex_date") else "")
            for x in dv[:3]))

    return f"""你是一位面向股市新手的财经研究编辑。下面是 A 股上市公司「{meta['name']}」的公开资料与数据。请写一篇“好公司深读”学习案例，教初学者如何系统地研究一家公司。请包含以下字段：

1. business：业务拆解（2-3 句）——公司靠什么赚钱、主要产品与客户是谁，用新手能懂的话讲清楚。
2. region：地域与产业生态（1-2 句）——公司所在地（{meta.get('region','')}）对它的意义，如产业集群、供应链、人才与客户资源（结合长三角/沿海经济带角度）。
3. profit：利润与财务质量（2-3 句）——结合数据谈增长与盈利趋势（营收/净利/ROE/毛利率），指出值得留意之处。
4. outlook：前景与长期价值（2-3 句）——行业空间与公司看点；只做事实与逻辑描述，不预测股价、不给目标价。
5. risks：风险提示（2 句）——客观列出主要不确定性（竞争、政策、周期、客户集中等）。
6. watch_points：后续观察清单（3 条，每条一句话）——新手之后可跟踪什么（季报指标、新业务进展、行业数据）。
7. summary：一句话总结（40 字内，中立表述）。

数据与资料：
{chr(10).join(lines)}

写作要求：平实、简洁、面向零基础读者，全部用简体中文表达（不得夹杂英文单词）；专业术语顺带解释；不得出现“推荐买入/卖出、目标价、稳赚、必涨”等表述。先输出思考过程，再输出 <<<JSON>>> 开始、<<<END>>> 结束的 JSON：
<<<JSON>>>
{{"business": "...", "region": "...", "profit": "...", "outlook": "...", "risks": "...", "watch_points": ["...", "...", "..."], "summary": "..."}}
<<<END>>>"""


# ------------------------- 渲染 -------------------------

def fmt_amt(v):
    if v is None:
        return "-"
    try:
        v = float(v)
        if v >= 1e12:
            return f"{v/1e12:.2f}万亿"
        return f"{v/1e8:.0f}亿"
    except Exception:
        return "-"


def fmt_pct(v, plus=True):
    if v is None:
        return "-"
    try:
        return f"{v:+.2f}%" if plus else f"{v:.2f}%"
    except Exception:
        return "-"


def fmt_pct1(v):
    if v is None:
        return "-"
    try:
        return f"{v:+.1f}%"
    except Exception:
        return "-"


def fmt_yi(v):
    if v is None:
        return "-"
    try:
        return f"{v/1e8:.1f} 亿"
    except Exception:
        return "-"


def render_company_section(L, bundle, ai_co, comp_idx):
    """好公司深读：公开数据摘要 + AI 学习案例"""
    meta = bundle["meta"]
    total = len(COMPANIES)
    q = bundle.get("quote") or {}
    p = bundle.get("profile") or {}
    f = bundle.get("financials") or {}
    m = bundle.get("mainop") or {}
    dv = bundle.get("dividends") or []

    L.append(f"## 🏢 好公司深读（学习案例）：{meta['name']}")
    L.append("")
    L.append(f"> 🏷️ {meta.get('board','')} ｜ {meta.get('region','')} ｜ {meta.get('theme','')} ｜ 第 {comp_idx} 家 / 共 {total} 家")
    L.append("")

    brief = []
    if p.get("org_name"):
        brief.append(p["org_name"])
    if p.get("industry"):
        brief.append(p["industry"])
    if p.get("listing_date"):
        brief.append(f"上市 {p['listing_date']}")
    if p.get("actual_holder"):
        brief.append(f"实控人：{p['actual_holder']}")
    if brief:
        L.append("**📌 公司速览：**" + " ｜ ".join(brief))
        L.append("")
    if q:
        snap = [f"最新收盘 **{q.get('price')}** 元（{fmt_pct(q.get('pct'))}）"]
        if q.get("mcap"):
            snap.append(f"总市值约 **{q['mcap']:.0f}** 亿元")
        L.append("**📈 行情快照：**" + " ｜ ".join(snap))
        val = []
        if q.get("pe"):
            val.append(f"市盈率（TTM）{q['pe']:.1f} 倍")
        if q.get("pb"):
            val.append(f"市净率 {q['pb']:.1f} 倍")
        if val:
            L.append("")
            L.append("**📐 估值参考：**" + " ｜ ".join(val))
        L.append("")

    if m and (m.get("products") or m.get("regions")):
        L.append(f"**🗂️ 主营拆解（{m.get('report','')}）：**")
        L.append("")
        for x in (m.get("products") or [])[:5]:
            gpm = f"（毛利率 {(x.get('gpm') or 0)*100:.1f}%）" if x.get("gpm") is not None else ""
            L.append(f"- {x['name']}：收入占比 {(x.get('ratio') or 0)*100:.1f}%{gpm}")
        if m.get("regions"):
            L.append("- 地区分布：" + "、".join(
                f"{x['name']} {(x.get('ratio') or 0)*100:.1f}%" for x in m["regions"]))
        L.append("")

    ann = (f.get("annuals") or [])[:5]
    if ann:
        L.append("**📊 近年财务（年报口径）：**")
        L.append("")
        L.append("| 年度 | 营业收入 | 营收同比 | 归母净利 | 净利同比 | ROE | 毛利率 |")
        L.append("| --- | ---: | ---: | ---: | ---: | ---: | ---: |")
        for a in ann:
            roe = f"{a['roe']:.1f}%" if a.get("roe") is not None else "-"
            gpm = f"{a['gpm']:.1f}%" if a.get("gpm") is not None else "-"
            L.append(f"| {str(a.get('name',''))[:4]} | {fmt_yi(a.get('rev'))} | {fmt_pct1(a.get('rev_yoy'))} | "
                     f"{fmt_yi(a.get('np'))} | {fmt_pct1(a.get('np_yoy'))} | {roe} | {gpm} |")
        L.append("")

    lt = f.get("latest")
    if lt:
        L.append(f"**🕐 最新报告期（{lt.get('name','')}）：**营收 {fmt_yi(lt.get('rev'))}（{fmt_pct1(lt.get('rev_yoy'))}）｜ "
                 f"归母净利 {fmt_yi(lt.get('np'))}（{fmt_pct1(lt.get('np_yoy'))}）")
        L.append("")

    if dv:
        L.append("**💵 近年分红：** " + "；".join(
            f"{str(x.get('report',''))[:4]} 年度 {x.get('plan','')}" for x in dv[:3]))
        L.append("")

    if ai_co:
        for title, key in (("💼 业务拆解", "business"), ("🌏 地域与产业生态", "region"),
                           ("💰 利润与财务质量", "profit"), ("🔭 前景与长期价值", "outlook"),
                           ("⚠️ 风险提示", "risks")):
            txt = ai_co.get(key)
            if txt:
                L.append(f"### {title}")
                L.append("")
                L.append(txt)
                L.append("")
        wp = ai_co.get("watch_points") or []
        if wp:
            L.append("### 🧭 后续观察点")
            L.append("")
            for w in wp[:4]:
                L.append(f"- {w}")
            L.append("")
        if ai_co.get("summary"):
            L.append(f"**📝 研究小结：**{ai_co['summary']}")
            L.append("")
    else:
        L.append("（AI 解读暂不可用，以上为公开数据摘要，可先自行阅读。）")
        L.append("")

    L.append("> ℹ️ 本板块为学习研究案例，展示研究上市公司的方法，不构成任何投资建议。")
    L.append("")


def render_markdown(date_str, date_label, lesson_idx, lesson, ai_mkt, ai_lesson, data, stale=False, midday=False,
                    co_bundle=None, ai_co=None, comp_idx=0):
    L = []
    total = len(LESSONS)
    L.append(f"# 📈 股票学习日报 · {date_str}")
    L.append("")
    L.append(f"> 🎓 每日一课：第 **{lesson_idx}** 课 / 共 {total} 课 ｜ 阶段：**{lesson['stage']}**")
    if co_bundle:
        _cm = co_bundle["meta"]
        L.append(f"> 🏢 好公司深读：**{_cm['name']}**（{_cm.get('region','')} · {_cm.get('board','')}）")
    tag = "（截至午间）" if midday else ""
    L.append(f"> 📊 市场数据：{date_label}{tag} ｜ 数据抓取：{data.get('fetched_at','')}")
    L.append("")
    if stale:
        L.append("> ℹ️ **今日为非交易日**（周末或节假日），以下为最近交易日回顾；「每日一课」与「要闻精选」每日更新。")
        L.append("")

    # ---- 每日一课 ----
    L.append("## 📖 每日一课：" + lesson["title"])
    L.append("")
    if ai_lesson:
        intro = ai_lesson.get("intro", "")
        if intro:
            L.append(intro)
            L.append("")
        for para in (ai_lesson.get("explain") or []):
            L.append(para)
            L.append("")
        if ai_lesson.get("example"):
            L.append("**🌰 举个例子：**" + ai_lesson["example"])
            L.append("")
        tk = ai_lesson.get("takeaways") or []
        if tk:
            L.append("**✅ 记住这几点：**")
            L.append("")
            for t in tk:
                L.append(f"- {t}")
            L.append("")
        if ai_lesson.get("quiz_q"):
            L.append(f"**🧠 今日自测：**{ai_lesson['quiz_q']}")
            L.append("")
            if ai_lesson.get("quiz_a"):
                L.append(f"**参考答案：**{ai_lesson['quiz_a']}")
                L.append("")
    else:
        # 降级：直接列要点
        for p in lesson["points"]:
            L.append(f"- {p}")
        L.append("")
    if ai_lesson and ai_lesson.get("next_teaser"):
        L.append(f"> 🔮 {ai_lesson['next_teaser']}")
        L.append("")

    # ---- 好公司深读 ----
    if co_bundle:
        try:
            render_company_section(L, co_bundle, ai_co, comp_idx)
        except Exception as e:
            log(f"公司深读渲染失败：{type(e).__name__} {e}")

    # ---- 市场速览 ----
    L.append("## 📊 市场速览")
    L.append("")
    idx = data.get("indices") or []
    if idx:
        L.append("| 指数 | 最新价 | 涨跌幅 | 成交额 |")
        L.append("| --- | ---: | ---: | ---: |")
        for it in idx:
            L.append(f"| {it['name']} | {it['price']} | {fmt_pct(it['pct'])} | {fmt_amt(it.get('amount'))} |")
        L.append("")
        if idx[0].get("up") is not None:
            up, down, flat = idx[0].get("up"), idx[0].get("down"), idx[0].get("flat")
            L.append(f"沪市涨跌家数：上涨 **{up}** ｜ 下跌 **{down}** ｜ 平盘 {flat}")
            L.append("")
    else:
        L.append("（指数数据暂缺）")
        L.append("")

    g = data.get("global") or {}
    gl = []
    for it in (g.get("indices") or []):
        gl.append(f"{it['name']} {fmt_pct(it['pct'])}")
    for it in (g.get("commodities") or []):
        gl.append(f"{it['name']} {fmt_pct(it['pct'])}")
    if g.get("fx"):
        gl.append(f"美元/人民币 {g['fx']['price']}")
    if gl:
        L.append("**🌍 全球市场：**" + " ｜ ".join(gl))
        L.append("")

    # ---- AI 市场解读 ----
    if ai_mkt and ai_mkt.get("market_overview"):
        L.append("## 🔍 今日解读")
        L.append("")
        L.append(ai_mkt["market_overview"])
        L.append("")

    # ---- 热门板块 ----
    s = data.get("sectors") or {}
    L.append("## 🔥 热门板块")
    L.append("")
    for k, label in (("industry", "行业板块"), ("concept", "概念板块")):
        grp = s.get(k) or {}
        tops = grp.get("top") or []
        bots = grp.get("bottom") or []
        if not tops and not bots:
            continue
        L.append(f"**{label} · 领涨：**")
        L.append("")
        L.append("| 板块 | 涨跌幅 | 领涨股 |")
        L.append("| --- | ---: | --- |")
        for x in tops[:6]:
            lead = f"{x.get('leader','')} {fmt_pct(x.get('leader_pct'))}" if x.get("leader") else "-"
            L.append(f"| {x['name']} | {fmt_pct(x['pct'])} | {lead} |")
        L.append("")
        if bots:
            L.append(f"**{label} · 领跌：** " + "、".join(
                f"{x['name']}({fmt_pct(x['pct'])})" for x in bots[:4]))
            L.append("")

    # ---- 活跃个股 ----
    st = data.get("stocks") or {}
    L.append("## 📈 活跃个股观察")
    L.append("")
    if st.get("turnover"):
        L.append("**成交额居前：**")
        L.append("")
        L.append("| 代码 | 名称 | 涨跌幅 | 成交额 |")
        L.append("| --- | --- | ---: | ---: |")
        for x in st["turnover"][:10]:
            L.append(f"| {x['code']} | {x['name']} | {fmt_pct(x['pct'])} | {fmt_amt(x.get('amount'))} |")
        L.append("")
    lu = data.get("limit_up") or {}
    if lu and lu.get("count") is not None:
        dt = (data.get("limit_down") or {}).get("count")
        L.append(f"**市场情绪：** 涨停 **{lu['count']}** 家" + (f" ｜ 跌停 {dt} 家" if dt is not None else ""))
        L.append("")
        ladder = lu.get("top") or []
        if ladder:
            L.append("**连板梯队（观察用）：** " + "、".join(
                f"{x['name']}（{x['lbc']}板{'/'+x.get('hybk','') if x.get('hybk') else ''}）" for x in ladder[:8]))
            L.append("")

    # ---- 要闻精选 ----
    news = data.get("news") or []
    picks = (ai_mkt or {}).get("picks") or []
    L.append("## 📰 要闻精选")
    L.append("")
    if picks:
        for p in picks[:6]:
            try:
                n = news[int(p["idx"])]
            except Exception:
                n = None
            title = p.get("title") or (n["title"] if n else "")
            L.append(f"- **{title}**")
            if p.get("why"):
                L.append(f"  {p['why']}")
            if n and n.get("url"):
                L.append(f"  [原文链接]({n['url']})（{n.get('showtime','')}）")
        L.append("")
    elif news:
        for n in news[:8]:
            L.append(f"- {n['title']}（{n.get('showtime','')}）")
        L.append("")
    else:
        L.append("（新闻数据暂缺）")
        L.append("")

    # ---- 免责声明 ----
    L.append("---")
    L.append("")
    L.append("⚠️ **免责声明**：本日报仅用于学习与信息参考，不构成任何投资建议。"
             "数据来自公开行情接口，可能存在延迟或误差；股市有风险，投资需谨慎，请独立判断并对自己的决策负责。")
    L.append("")
    L.append(f"> 📚 学习进度：第 {lesson_idx} 课 / 共 {total} 课 ｜ 每日一课，循序渐进 ｜ 由 OpenClaw「股票学习日报」自动生成")
    return "\n".join(L)


# ------------------------- main -------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--output", required=True)
    ap.add_argument("--state", default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "state", "lesson_state.json"))
    ap.add_argument("--no-ai", action="store_true")
    args = ap.parse_args()

    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    api_base = os.environ.get("ANTHROPIC_API_BASE", "").strip()
    model = os.environ.get("ANTHROPIC_MODEL", "").strip() or "deepseek-v4.1-flash"
    use_ai = bool(api_key and api_base) and not args.no_ai
    if not use_ai:
        log("⚠️ 无 AI 配置或 --no-ai：生成降级版（无 AI 解读）")

    # 状态与课程
    state = {}
    if os.path.exists(args.state):
        try:
            state = json.load(open(args.state, encoding="utf-8"))
        except Exception:
            state = {}
    lesson_idx, lesson = lesson_for_today(state)
    comp_idx, company_meta = company_for_today(state)

    date_str = datetime.now().strftime("%Y-%m-%d")
    log(f"开始抓取市场数据...")
    data = collect_market_data(log=log)
    date_label, trade_dt = trade_date_label(data)
    now = datetime.now()
    stale = trade_dt.date() != now.date()
    midday = (not stale) and ("11:30" <= now.strftime("%H:%M") <= "13:00")
    log(f"数据完成。交易日标签={date_label}，非交易日={stale}，午间={midday}")

    ai_mkt = None
    ai_lesson = None
    if use_ai:
        # 1) 市场解读 + 新闻
        try:
            prompt = build_market_prompt(data, date_label)
            text, stop = call_anthropic(prompt, api_key, api_base, model, max_tokens=6000)
            ai_mkt = extract_json(text)
            if ai_mkt:
                log(f"AI 市场解读 OK（stop={stop}）")
            else:
                log(f"AI 市场解读 JSON 解析失败：...{text[-160:]}")
        except Exception as e:
            log(f"AI 市场解读调用失败：{type(e).__name__} {e}")
        # 2) 课程
        try:
            prompt = build_lesson_prompt(lesson, lesson_idx, len(LESSONS))
            text, stop = call_anthropic(prompt, api_key, api_base, model, max_tokens=5000)
            ai_lesson = extract_json(text)
            if ai_lesson:
                log(f"AI 课程 OK（stop={stop}）")
            else:
                log(f"AI 课程 JSON 解析失败：...{text[-160:]}")
        except Exception as e:
            log(f"AI 课程调用失败：{type(e).__name__} {e}")

    # 3) 好公司深读
    co_bundle = None
    ai_co = None
    try:
        co_bundle = fetch_company_bundle(company_meta, log=log)
    except Exception as e:
        log(f"好公司数据抓取失败：{type(e).__name__} {e}")
    if co_bundle is None:
        # 数据全部不可用时保留区块占位，避免用户以为板块消失
        log("好公司数据全部不可用，保留板块占位")
        co_bundle = {"meta": company_meta}
    if use_ai and (co_bundle.get("quote") or co_bundle.get("financials")):
        try:
            prompt = build_company_prompt(co_bundle)
            text, stop = call_anthropic(prompt, api_key, api_base, model, max_tokens=6000)
            ai_co = extract_json(text)
            if ai_co:
                log(f"AI 公司深读 OK（stop={stop}）")
            else:
                log(f"AI 公司深读 JSON 解析失败：...{text[-160:]}")
        except Exception as e:
            log(f"AI 公司深读调用失败：{type(e).__name__} {e}")

    md = render_markdown(date_str, date_label, lesson_idx, lesson, ai_mkt, ai_lesson, data, stale=stale, midday=midday,
                         co_bundle=co_bundle, ai_co=ai_co, comp_idx=comp_idx)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(md)
    log(f"Markdown 已生成：{args.output}（{len(md)} 字符）")

    save_state(args.state, state)


if __name__ == "__main__":
    main()