#!/usr/bin/env python3
"""
开源项目商业机会分析脚本
从 GitHub 热门新项目获取数据，AI 分析技术点和商业变现可能

LLM 配置（按优先级读取环境变量，三选一即可）：
  OSS_LLM_API_KEY / OSS_LLM_BASE_URL / OSS_LLM_MODEL      （推荐，通用）
  ANTHROPIC_API_KEY / ANTHROPIC_BASE_URL / ANTHROPIC_MODEL
  OPENAI_API_KEY / OPENAI_BASE_URL / OPENAI_MODEL

协议说明：
  base_url 含 "anthropic" 或 "minimaxi.com" → Anthropic Messages 协议（/v1/messages）
  否则 → OpenAI 兼容协议（/chat/completions）
  deepseek 系模型自动禁用 thinking（防超长思维链吃满 max_tokens 导致输出截断）

失败策略：
  任一项目分析失败会重试 3 次；全部失败则退出码 2（不发送坏报告）
"""

import os
import sys
import json
import time
import base64
import argparse
from datetime import datetime, timedelta
from typing import List, Dict, Optional

import requests

# 配置
DEFAULT_TOP_N = 10
DEFAULT_LANG = "zh"
REQUEST_TIMEOUT = 180
MAX_ANALYSIS_TOKENS = 4000

# 提示词模板
ANALYSIS_PROMPT_TEMPLATE = """
请分析以下 GitHub 开源项目，从技术点和商业机会两个维度进行详细分析：

**项目信息**：
- 名称：{name}
- 描述：{description}
- 语言：{language}
- Stars：{stars}
- Forks：{forks}
- URL：{url}
- README 摘要：{readme}

请按以下格式输出分析结果（使用 Markdown）：

## 项目技术分析
- 核心技术栈
- 技术亮点
- 技术难点

## 商业机会分析
### 1. 直接服务部署
- 是否可以直接部署为 SaaS 服务？
- 目标用户群体
- 定价策略建议

### 2. 二次开发服务
- 适合哪些行业或场景进行定制开发？
- 可能的二次开发方向

### 3. 直接售卖
- 是否可以作为产品直接售卖？
- 售卖形式建议（授权、订阅等）

### 4. 其他变现方式
- 咨询、培训、技术支持
- 插件、扩展、生态建设
- 其他创新想法

请用中文回答，保持专业、客观、有见地。
"""


def resolve_llm_config(args) -> tuple:
    """按优先级解析 LLM 配置（CLI 参数 > OSS_LLM_* > ANTHROPIC_* > OPENAI_*）"""
    api_key = (
        args.api_key
        or os.environ.get("OSS_LLM_API_KEY")
        or os.environ.get("ANTHROPIC_API_KEY")
        or os.environ.get("OPENAI_API_KEY")
    )
    api_base = (
        args.api_base
        or os.environ.get("OSS_LLM_BASE_URL")
        or os.environ.get("ANTHROPIC_BASE_URL")
        or os.environ.get("OPENAI_BASE_URL")
        or "https://api.openai.com/v1"
    )
    model = (
        args.model
        or os.environ.get("OSS_LLM_MODEL")
        or os.environ.get("ANTHROPIC_MODEL")
        or os.environ.get("OPENAI_MODEL")
        or "deepseek-v4.1-flash"
    )
    return api_key, api_base.strip().rstrip("/"), model


def uses_anthropic_protocol(api_base: str) -> bool:
    api_base = api_base.lower()
    return "anthropic" in api_base or "minimaxi.com" in api_base


def fetch_github_trending(language: str = "", since: str = "weekly") -> List[Dict]:
    """
    获取 GitHub 热门新项目
    使用 GitHub Search API 直接搜索近期创建的热门项目
    """
    # 计算 since 时间
    if since == "daily":
        days = 1
    elif since == "weekly":
        days = 7
    else:  # monthly
        days = 30

    since_date = (datetime.now() - timedelta(days=days)).strftime("%Y-%m-%d")

    headers = {"Accept": "application/vnd.github+json"}
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    # 使用 GitHub Search API
    url = "https://api.github.com/search/repositories"
    params = {
        "q": f"created:>={since_date}",
        "sort": "stars",
        "order": "desc",
        "per_page": 20
    }
    if language:
        params["q"] += f" language:{language}"

    try:
        response = requests.get(url, params=params, headers=headers, timeout=30)
        response.raise_for_status()
        data = response.json()
        repos = data.get("items", [])

        # 转换格式
        result = []
        for repo in repos:
            # 获取 README
            readme = ""
            try:
                readme_url = f"https://api.github.com/repos/{repo['owner']['login']}/{repo['name']}/readme"
                readme_response = requests.get(readme_url, headers=headers, timeout=10)
                if readme_response.status_code == 200:
                    readme_data = readme_response.json()
                    readme = base64.b64decode(readme_data["content"]).decode("utf-8", errors="ignore")
            except Exception:
                pass

            result.append({
                "author": repo["owner"]["login"],
                "name": repo["name"],
                "description": repo.get("description") or "",
                "language": repo.get("language", "N/A"),
                "stars": repo.get("stargazers_count", 0),
                "forks": repo.get("forks_count", 0),
                "url": repo.get("html_url", ""),
                "readme": readme[:2000]  # 截断 README
            })
        return result
    except Exception as e:
        print(f"❌ GitHub API 失败: {e}")
        return []


def analyze_project(project: Dict, api_key: str, api_base: str, model: str) -> Optional[str]:
    """使用 AI 分析单个项目（带重试机制）。失败返回 None。"""
    prompt = ANALYSIS_PROMPT_TEMPLATE.format(
        name=f"{project['author']}/{project['name']}",
        description=project.get("description", ""),
        language=project.get("language", "N/A"),
        stars=project.get("stars", 0),
        forks=project.get("forks", 0),
        url=project.get("url", ""),
        readme=project.get("readme", "")[:2000]
    )

    anthropic = uses_anthropic_protocol(api_base)

    if anthropic:
        # Anthropic Messages 协议（百炼 token-plan / MiniMax 等）
        headers = {
            "Content-Type": "application/json",
            "x-api-key": api_key,
            "anthropic-version": "2023-06-01"
        }
        data = {
            "model": model,
            "max_tokens": MAX_ANALYSIS_TOKENS,
            "messages": [
                {"role": "user", "content": prompt}
            ]
        }
        # deepseek 系模型禁用 thinking，防止超长思维链吃满 max_tokens
        if "deepseek" in model.lower():
            data["thinking"] = {"type": "disabled"}
        endpoint = f"{api_base}/v1/messages" if not api_base.endswith("/v1") else f"{api_base}/messages"
    else:
        # OpenAI 兼容协议
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}"
        }
        data = {
            "model": model,
            "messages": [
                {"role": "system", "content": "你是一个专业的技术分析师和商业顾问，擅长分析开源项目的技术价值和商业机会。"},
                {"role": "user", "content": prompt}
            ],
            "temperature": 0.7,
            "max_tokens": MAX_ANALYSIS_TOKENS
        }
        endpoint = f"{api_base}/chat/completions"

    # 重试 3 次
    for attempt in range(3):
        try:
            response = requests.post(
                endpoint,
                headers=headers,
                json=data,
                timeout=REQUEST_TIMEOUT
            )
            response.raise_for_status()
            result = response.json()

            # 兼容两种返回格式
            if anthropic:
                text = "".join(b.get("text", "") for b in result.get("content", []) if b.get("type") == "text")
                if result.get("stop_reason") == "max_tokens":
                    print("   ⚠️ 提示: 输出在 max_tokens 上限处截断，内容可能不完整")
            elif "choices" in result:
                text = result["choices"][0]["message"]["content"]
            elif "content" in result:
                text = result["content"][0]["text"]
            else:
                text = str(result)

            text = (text or "").strip()
            if not text:
                raise ValueError("LLM 返回了空内容")
            return text
        except Exception as e:
            if attempt < 2:
                print(f"   分析失败（尝试 {attempt + 1}/3），重试中... ({e})")
                time.sleep(5)
            else:
                print(f"   ❌ 最终失败: {e}")
                return None
    return None


def generate_report(projects: List[Dict], analyses: List[Optional[str]], lang: str = "zh") -> str:
    """生成 Markdown 报告"""
    date_str = datetime.now().strftime("%Y-%m-%d")

    report = f"""# 开源项目商业机会分析报告 - {date_str}

## 概览

本期共分析了 {len(projects)} 个 GitHub 热门开源项目，涵盖技术栈包括：{', '.join(set(p.get('language', 'N/A') for p in projects if p.get('language')))}

---

"""

    for i, (project, analysis) in enumerate(zip(projects, analyses), 1):
        report += f"""## {i}. {project['author']}/{project['name']}

**基本信息**：
- 🌟 Stars: {project.get('stars', 0)}
- 🍴 Forks: {project.get('forks', 0)}
- 💬 语言: {project.get('language', 'N/A')}
- 🔗 URL: {project.get('url', '')}
- 📝 描述: {project.get('description', '')}

"""
        if analysis:
            report += f"{analysis}\n\n---\n\n"
        else:
            report += "⚠️ 本期该项目的 AI 分析生成失败（已重试 3 次）。\n\n---\n\n"

    report += """## 总结

以上是本期开源项目商业机会分析报告。建议重点关注：
1. 技术成熟度高、社区活跃的项目
2. 有明确市场需求的垂直领域项目
3. 易于部署和二次开发的项目

---
*报告由 OpenClaw 开源项目商业机会技能自动生成*
"""
    return report


def main():
    parser = argparse.ArgumentParser(description="开源项目商业机会分析")
    parser.add_argument("--top-n", type=int, default=DEFAULT_TOP_N, help="分析项目数量")
    parser.add_argument("--lang", type=str, default=DEFAULT_LANG, help="报告语言")
    parser.add_argument("--output", type=str, required=True, help="输出 Markdown 文件路径")
    parser.add_argument("--api-key", type=str, help="AI API Key（覆盖环境变量）")
    parser.add_argument("--api-base", type=str, help="AI API Base URL（覆盖环境变量）")
    parser.add_argument("--model", type=str, help="AI 模型（覆盖环境变量）")

    args = parser.parse_args()

    api_key, api_base, model = resolve_llm_config(args)
    if not api_key:
        print("❌ 请提供 API Key（--api-key 或设置 OSS_LLM_API_KEY / ANTHROPIC_API_KEY 环境变量）")
        sys.exit(1)

    print(f"🚀 开始分析开源项目商业机会...")
    print(f"   项目数量: {args.top_n}")
    print(f"   模型: {model}")
    print(f"   接口: {api_base}")
    print(f"   输出文件: {args.output}")
    print()

    # 1. 获取 GitHub 热门新项目
    print("📥 Step 1/4: 获取 GitHub 热门开源项目...")
    projects = fetch_github_trending(since="weekly")[:args.top_n]
    if not projects:
        print("❌ 未能获取到项目")
        sys.exit(1)
    print(f"   成功获取 {len(projects)} 个项目")
    print()

    # 2. 分析每个项目
    print("🤖 Step 2/4: AI 分析项目...")
    analyses: List[Optional[str]] = []
    failed = 0
    for i, project in enumerate(projects, 1):
        print(f"   分析中 {i}/{len(projects)}: {project['author']}/{project['name']}...")
        analysis = analyze_project(project, api_key, api_base, model)
        if analysis is None:
            failed += 1
        analyses.append(analysis)
    print(f"   分析完成（成功 {len(projects) - failed}/{len(projects)}）")
    print()

    # 全部失败 → 中止，不生成/发送坏报告
    if failed == len(projects):
        print("❌ 全部项目分析失败，中止（请检查 API 配置）。不发送报告。")
        sys.exit(2)

    # 3. 生成报告
    print("📝 Step 3/4: 生成报告...")
    report = generate_report(projects, analyses, args.lang)
    with open(args.output, "w", encoding="utf-8") as f:
        f.write(report)
    print(f"   报告已生成: {args.output}")
    print()

    print("✅ 完成！")


if __name__ == "__main__":
    main()