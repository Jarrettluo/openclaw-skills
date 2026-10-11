#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
数据湖仓每日速递 - 抓取与 AI 分析脚本
Data Lakehouse Daily Digest - fetch & analyze

数据源：博客 RSS（含 Iceberg 专页解析）+ GitHub Releases + arXiv 论文
输出：Markdown 报告
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import urljoin

import requests

try:
    import feedparser
except ImportError:
    sys.stderr.write("需要 feedparser: pip install feedparser\n")
    sys.exit(2)

CST = timezone(timedelta(hours=8))  # 北京时间
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/122.0 Safari/537.36")

# ============ 数据源配置 ============
RSS_FEEDS = {
    "LanceDB Blog": "https://www.lancedb.com/blog/rss.xml",
    "Jack Vanlightly": "https://jack-vanlightly.com/blog?format=rss",
    "Delta Lake": "https://delta.io/rss.xml",
    "DuckDB": "https://duckdb.org/feed.xml",
    "DuckLake": "https://ducklake.select/feed.xml",
    "Apache Arrow": "https://arrow.apache.org/feed.xml",
    "Apache Hudi": "https://hudi.apache.org/blog/rss.xml",
    "MotherDuck": "https://motherduck.com/rss.xml",
    "Databricks": "https://www.databricks.com/feed",
    "The Data Quarry": "https://thedataquarry.com/rss.xml",
    "Polars": "https://pola.rs/rss.xml",
}

# Iceberg 官方 feed 日期不可靠，使用 HTML 专页解析
ICEBERG_BLOG_URL = "https://iceberg.apache.org/blog/"

GITHUB_REPOS = [
    "lancedb/lance", "lancedb/lancedb",
    "apache/iceberg", "delta-io/delta", "apache/hudi", "apache/paimon",
    "duckdb/duckdb", "duckdb/ducklake",
    "apache/arrow", "apache/datafusion",
    "Eventual-Inc/Daft", "spiraldb/vortex", "facebookincubator/nimble",
    "apache/polaris", "apache/incubator-xtable",
]

ARXIV_QUERIES = [
    'all:"lakehouse"',
    'all:"columnar storage"',
    'all:"columnar format"',
    'all:"data lake"',
    'all:"parquet"',
    'all:"Apache Iceberg"',
    'all:"vector database"',
    'all:"multimodal data" AND all:"storage"',
]

ARXIV_KEYWORDS = [
    "lakehouse", "data lake", "columnar", "parquet", "iceberg", "lancedb",
    "lance format", "vector search", "vector database", "storage format",
    "data storage", "data management", "feature store", "analytics",
    "database", "olap", "data warehouse",
]


def log(msg):
    print(msg, flush=True)


def http_get(url, tries=2, timeout=25, **kw):
    """带重试的 GET"""
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers={"User-Agent": UA}, timeout=timeout, **kw)
            if r.status_code >= 500 and i < tries - 1:
                time.sleep(2)
                continue
            r.raise_for_status()
            return r
        except Exception as ex:
            last = ex
            if i < tries - 1:
                time.sleep(2)
    raise last


# ============ 时间工具 ============

def parse_feed_time(st):
    if not st:
        return None
    try:
        return datetime(*st[:6], tzinfo=timezone.utc)
    except Exception:
        return None


def parse_iso(s):
    if not s:
        return None
    try:
        return datetime.fromisoformat(s.replace("Z", "+00:00"))
    except Exception:
        return None


def fmt_cst(dt):
    return dt.astimezone(CST).strftime("%m-%d") if dt else ""


# ============ 抓取：RSS 博客 ============

def fetch_rss(cutoff):
    items = []
    for name, url in RSS_FEEDS.items():
        try:
            r = http_get(url)
            parsed = feedparser.parse(r.content)
            n = 0
            for e in parsed.entries:
                dt = None
                for k in ("published_parsed", "updated_parsed", "created_parsed"):
                    st = getattr(e, k, None)
                    if st:
                        dt = parse_feed_time(st)
                        break
                if dt is None or dt < cutoff:
                    continue
                title = (getattr(e, "title", "") or "").strip()
                link = (getattr(e, "link", "") or "").strip()
                summary = re.sub(r"<[^>]+>", " ", getattr(e, "summary", "") or "")
                summary = re.sub(r"\s+", " ", summary).strip()[:400]
                items.append({
                    "type": "blog", "source": name, "title": title,
                    "url": link, "published": dt.isoformat(), "desc": summary,
                })
                n += 1
            log(f"  [RSS] {name}: {n} 条新内容")
        except Exception as ex:
            log(f"  [RSS] {name}: 失败（{type(ex).__name__}）")
    return items


def fetch_iceberg_html(cutoff):
    """Iceberg 博客专页：日期可靠"""
    items = []
    try:
        r = http_get(ICEBERG_BLOG_URL)
        html = r.text
        articles = re.findall(
            r'<article class="md-post md-post--excerpt">(.*?)</article>', html, re.S)
        n = 0
        for a in articles:
            mt = re.search(r'<time datetime="([^"]+)"', a)
            ml = re.search(r'<a class="toclink" href="([^"]+)"[^>]*>(.*?)</a>', a, re.S)
            mp = re.search(r'<p>(.*?)</p>', a, re.S)
            if not (mt and ml):
                continue
            dt = parse_iso(mt.group(1).replace(" ", "T"))
            if dt is None or dt < cutoff:
                continue
            title = re.sub(r"<[^>]+>", "", ml.group(2)).strip()
            link = urljoin(ICEBERG_BLOG_URL, ml.group(1))
            desc = re.sub(r"<[^>]+>", " ", mp.group(1)) if mp else ""
            desc = re.sub(r"\s+", " ", desc).strip()[:400]
            items.append({
                "type": "blog", "source": "Iceberg Blog", "title": title,
                "url": link, "published": dt.isoformat(), "desc": desc,
            })
            n += 1
        log(f"  [Iceberg] 专页解析: {n} 条新内容")
    except Exception as ex:
        log(f"  [Iceberg] 专页解析失败（{type(ex).__name__}）")
    return items


# ============ 抓取：GitHub Releases ============

def get_github_token():
    tok = os.environ.get("GITHUB_TOKEN", "").strip()
    if tok:
        return tok
    try:
        txt = open(os.path.expanduser("~/.config/gh/hosts.yml")).read()
        m = re.search(r"oauth_token:\s*(\S+)", txt)
        if m:
            return m.group(1)
    except Exception:
        pass
    return ""


def fetch_github(cutoff, token):
    """每个仓库只取最新 1 个 release；同窗口多 release 时标注数量"""
    items = []
    headers = {"User-Agent": UA, "Accept": "application/vnd.github+json"}
    if token:
        headers["Authorization"] = f"token {token}"
    for repo in GITHUB_REPOS:
        try:
            r = requests.get(
                f"https://api.github.com/repos/{repo}/releases",
                headers=headers, params={"per_page": 30}, timeout=25)
            if r.status_code != 200:
                log(f"  [GH] {repo}: HTTP {r.status_code}")
                continue
            rels = []
            for rel in r.json():
                dt = parse_iso(rel.get("published_at") or rel.get("created_at") or "")
                if dt is None or dt < cutoff:
                    continue
                rels.append((dt, rel))
            if not rels:
                log(f"  [GH] {repo}: 0 个新发布")
                continue
            # 优先稳定版；没有稳定版时取最新预发布版
            stables = [x for x in rels if not x[1].get("prerelease")]
            pick = stables if stables else rels
            pick.sort(key=lambda x: x[0], reverse=True)
            dt, rel = pick[0]
            body = re.sub(r"\s+", " ", (rel.get("body") or "")).strip()[:400]
            tag = rel.get("tag_name", "")
            pre = " (pre-release)" if rel.get("prerelease") else ""
            others = len(rels) - 1
            more = f"（窗口内另有 {others} 个版本）" if others > 0 else ""
            items.append({
                "type": "repo", "source": repo,
                "title": f"{repo} {tag}{pre}{more}",
                "url": rel.get("html_url", ""),
                "published": dt.isoformat(), "desc": body,
            })
            log(f"  [GH] {repo}: {len(rels)} 个发布（取最新）")
        except Exception as ex:
            log(f"  [GH] {repo}: 失败（{type(ex).__name__}）")
    return items


# ============ 抓取：arXiv ============

def fetch_arxiv(cutoff):
    items = []
    seen = set()
    for q in ARXIV_QUERIES:
        try:
            r = requests.get(
                "https://export.arxiv.org/api/query",
                params={"search_query": q, "sortBy": "submittedDate",
                        "sortOrder": "descending", "max_results": 15},
                headers={"User-Agent": UA}, timeout=30)
            r.raise_for_status()
            parsed = feedparser.parse(r.content)
            n = 0
            for e in parsed.entries:
                dt = parse_feed_time(getattr(e, "published_parsed", None))
                if dt is None or dt < cutoff:
                    continue
                aid = (e.get("id", "") or "").strip()
                if aid in seen:
                    continue
                title = re.sub(r"\s+", " ", e.get("title", "")).strip()
                summary = re.sub(r"\s+", " ", e.get("summary", "")).strip()[:400]
                blob = (title + " " + summary).lower()
                if not any(k in blob for k in ARXIV_KEYWORDS):
                    continue
                seen.add(aid)
                items.append({
                    "type": "paper", "source": "arXiv", "title": title,
                    "url": aid.replace("http://", "https://"),
                    "published": dt.isoformat(), "desc": summary,
                })
                n += 1
            log(f"  [arXiv] {q}: {n} 篇新论文")
            time.sleep(1.2)
        except Exception as ex:
            log(f"  [arXiv] {q}: 失败（{type(ex).__name__}）")
    return items


# ============ 状态：避免跨日重复 ============

def load_seen(path):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {"seen": {}}


def save_seen(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


def filter_seen(items, seen_data, dedupe_days):
    """过滤掉最近 dedupe_days 天内已报道过的条目"""
    today = datetime.now(CST).date()
    seen = seen_data.get("seen", {})
    out = []
    for it in items:
        u = it["url"]
        d = seen.get(u)
        if d:
            try:
                dd = datetime.strptime(d, "%Y-%m-%d").date()
                if (today - dd).days < dedupe_days:
                    continue
            except Exception:
                pass
        out.append(it)
    # 剪除过老记录
    seen = {u: d for u, d in seen.items()
            if _days_ago(d) is not None and _days_ago(d) < 45}
    seen_data["seen"] = seen
    return out


def _days_ago(d):
    try:
        return (datetime.now(CST).date() - datetime.strptime(d, "%Y-%m-%d").date()).days
    except Exception:
        return None


def mark_seen(items, seen_data):
    today = datetime.now(CST).strftime("%Y-%m-%d")
    for it in items:
        seen_data.setdefault("seen", {})[it["url"]] = today


# ============ 去重 ============

def dedupe(items):
    seen = set()
    out = []
    for it in items:
        k = re.sub(r"[^a-z0-9\u4e00-\u9fff]+", "", it["title"].lower())[:90]
        if k in seen:
            continue
        seen.add(k)
        out.append(it)
    return out


# ============ AI 分析 ============

PROMPT_HEAD = """你是数据湖仓与 AI 数据基础设施领域的资深分析师。读者是关注 Lance/LanceDB、Parquet、Iceberg、湖仓表格式、多模态 AI 数据存储的工程师。

以下是最近抓取到的候选条目（JSON 数组，id 为候选编号）：

"""

PROMPT_TAIL = """

请你：
1. 剔除无关或低价值内容（如与数据/存储/分析完全无关的营销内容）；重点关注与 Lance、LanceDB、Parquet、Iceberg、Delta、表格式、列式存储、多模态数据、向量检索、湖仓架构、AI 数据基础设施相关的条目。
2. 按重要性（技术深度、行业影响力、新颖性）排序，选出最重要的 {top_n} 条（用 id 引用；如果总条数不足则全选）。
3. 为每条生成：title_zh（简洁中文标题，英文术语可保留）、summary_zh（1-2 句中文摘要：讲了什么 + 为什么值得关注）。
4. 生成 overview：2-3 句"今日看点"宏观总结，说明这批更新反映了什么趋势（若无明显趋势则做平实概括）。

要求：先输出思考过程，再输出一个 <<<JSON>>> 开始、<<<END>>> 结束的 JSON 块：
<<<JSON>>>
{{
  "overview": "...",
  "picks": [
    {{"id": <候选编号>, "title_zh": "...", "summary_zh": "..."}}
  ]
}}
<<<END>>>

JSON 必须完整、语法正确。"""


def call_anthropic(prompt, api_key, api_base, model, max_tokens=16000, timeout=300):
    base = api_base.rstrip("/")
    url = f"{base}/v1/messages"
    payload = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }
    # 禁用 thinking：deepseek-v4.1-flash 默认输出超长思维链，可能吃满 max_tokens
    # 导致正文被截断（2026-10-03 统一修复）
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
    stop = data.get("stop_reason", "")
    return text, stop


def extract_json(text):
    m = re.search(r"<<<JSON>>>(.*?)<<<END>>>", text, re.S)
    raw = m.group(1) if m else None
    if raw is None:
        # 兜底：找最大的 {...} 块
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


def ai_analyze(items, top_n, api_key, api_base, model):
    """返回 (overview, picks) ；失败返回 (None, None)"""
    candidates = []
    for i, it in enumerate(items[:80], 1):
        candidates.append({
            "id": i, "type": it["type"], "source": it["source"],
            "title": it["title"], "desc": it["desc"][:300],
            "published": it["published"][:10],
        })

    for attempt, n_pick in enumerate([top_n, max(3, top_n // 2)], 1):
        prompt = PROMPT_HEAD + json.dumps(candidates, ensure_ascii=False, indent=1) \
            + PROMPT_TAIL.replace("{top_n}", str(n_pick))
        log(f"  [AI] 第 {attempt} 次分析（{len(candidates)} 条候选，选 {n_pick} 条）...")
        try:
            text, stop = call_anthropic(prompt, api_key, api_base, model)
            log(f"  [AI] 返回：{len(text)} 字符，stop_reason={stop}")
            result = extract_json(text)
            if result and "picks" in result:
                log(f"  [AI] 分析完成：overview + {len(result['picks'])} 条精选")
                return result.get("overview", ""), result["picks"]
            log(f"  [AI] JSON 解析失败，输出截尾：...{text[-200:]}")
        except Exception as ex:
            log(f"  [AI] 调用失败（{type(ex).__name__}）：{ex}")
    return None, None


# ============ 渲染 Markdown ============

def render_markdown(date_str, hours, items, ai_picks, ai_overview, stats):
    L = []
    L.append(f"# 数据湖仓每日速递 · {date_str}")
    L.append("")
    L.append("> 📡 **追踪领域**：Lance / LanceDB · Parquet · Iceberg · 湖仓表格式 · 多模态 AI 数据存储")
    L.append(f"> ⏱ **时间窗口**：最近 {hours} 小时 ｜ 共扫描 **{stats['total']}** 条新内容"
             f"（博客 {stats['blog']} · 开源 {stats['repo']} · 论文 {stats['paper']}）")
    L.append("")

    used_ids = set()
    if ai_picks:
        L.append("## 🔭 今日看点")
        L.append("")
        L.append(ai_overview or "（本期无宏观总结）")
        L.append("")
        L.append(f"## 🏆 AI 精选（{len(ai_picks)} 条）")
        L.append("")
        for idx, p in enumerate(ai_picks, 1):
            pid = p.get("id")
            if not isinstance(pid, int) or not (1 <= pid <= len(items)):
                continue
            it = items[pid - 1]
            used_ids.add(pid)
            kind = {"repo": "项目主页", "blog": "原文链接", "paper": "论文链接"}.get(it["type"], "链接")
            L.append(f"### {idx}. {p.get('title_zh') or it['title']}")
            L.append("")
            L.append(f"- 🔗 [{kind}]({it['url']}) ｜ 来源：{it['source']} ｜ {fmt_cst(parse_iso(it['published']))}")
            L.append(f"- 💬 {p.get('summary_zh') or it['desc'][:200]}")
            L.append("")
    elif items:
        L.append("## 🔭 今日看点")
        L.append("")
        L.append("⚠️ AI 分析服务暂不可用，本期为原始条目列表（按时间排序）。")
        L.append("")

    rest = [(i + 1, it) for i, it in enumerate(items) if (i + 1) not in used_ids]
    if rest:
        L.append("## 📋 其余动态")
        L.append("")
        blogs = [(i, it) for i, it in rest if it["type"] == "blog"]
        repos = [(i, it) for i, it in rest if it["type"] == "repo"]
        papers = [(i, it) for i, it in rest if it["type"] == "paper"]
        if blogs:
            L.append("### 📄 博客与文章")
            L.append("")
            for i, it in blogs[:30]:
                L.append(f"- [{it['title']}]({it['url']}) — {it['source']}（{fmt_cst(parse_iso(it['published']))}）")
            L.append("")
        if repos:
            L.append("### 🚀 开源项目动态")
            L.append("")
            for i, it in repos[:30]:
                L.append(f"- [{it['title']}]({it['url']})（{fmt_cst(parse_iso(it['published']))}）")
            L.append("")
        if papers:
            L.append("### 📚 论文速览")
            L.append("")
            for i, it in papers[:30]:
                L.append(f"- [{it['title']}]({it['url']}) — arXiv（{fmt_cst(parse_iso(it['published']))}）")
            L.append("")

    if not items:
        L.append(f"_过去 {hours} 小时内暂无新内容。_")
        L.append("")

    L.append("---")
    L.append("")
    L.append(f"*由 OpenClaw「数据湖仓每日速递」自动生成 · "
             f"数据源：{stats['n_feeds']} 个博客 RSS + Iceberg 专页 + {stats['n_repos']} 个开源项目 + arXiv*")
    return "\n".join(L)


# ============ 主流程 ============

def main():
    ap = argparse.ArgumentParser(description="数据湖仓每日速递 - 抓取与 AI 分析")
    ap.add_argument("--hours", type=int, default=48, help="时间窗口（小时）")
    ap.add_argument("--top-n", type=int, default=10, help="AI 精选条数")
    ap.add_argument("--output", required=True, help="输出 Markdown 文件路径")
    ap.add_argument("--state", default=None, help="状态文件路径（防重复）")
    ap.add_argument("--dedupe-days", type=int, default=6, help="防重复天数")
    ap.add_argument("--ignore-state", action="store_true", help="忽略防重复状态（测试用）")
    args = ap.parse_args()

    now = datetime.now(timezone.utc)
    cutoff = now - timedelta(hours=args.hours)
    log(f"📡 开始抓取（窗口 {args.hours} 小时）...")

    items = []
    items += fetch_rss(cutoff)
    items += fetch_iceberg_html(cutoff)
    items += fetch_github(cutoff, get_github_token())
    items += fetch_arxiv(cutoff)

    items = dedupe(items)

    seen_data = None
    if args.state:
        seen_data = load_seen(args.state)
        if not args.ignore_state:
            before = len(items)
            items = filter_seen(items, seen_data, args.dedupe_days)
            log(f"🔁 防重复过滤：{before} → {len(items)} 条")

    items.sort(key=lambda x: x["published"], reverse=True)
    log(f"📊 共 {len(items)} 条新内容（去重后）")

    stats = {
        "total": len(items),
        "blog": sum(1 for i in items if i["type"] == "blog"),
        "repo": sum(1 for i in items if i["type"] == "repo"),
        "paper": sum(1 for i in items if i["type"] == "paper"),
        "n_feeds": len(RSS_FEEDS), "n_repos": len(GITHUB_REPOS),
    }

    ai_overview, ai_picks = None, None
    api_key = os.environ.get("ANTHROPIC_API_KEY", "").strip()
    api_base = os.environ.get("ANTHROPIC_API_BASE", "").strip()
    model = os.environ.get("ANTHROPIC_MODEL", "").strip()
    if items and api_key and api_base and model:
        ai_overview, ai_picks = ai_analyze(items, args.top_n, api_key, api_base, model)
    elif not items:
        log("  [AI] 无内容，跳过分析")

    date_str = datetime.now(CST).strftime("%Y-%m-%d")
    md = render_markdown(date_str, args.hours, items, ai_picks, ai_overview, stats)
    os.makedirs(os.path.dirname(os.path.abspath(args.output)), exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(md)

    if seen_data is not None:
        mark_seen(items, seen_data)
        save_seen(args.state, seen_data)

    log(f"✅ 报告已生成：{args.output}")


if __name__ == "__main__":
    main()
