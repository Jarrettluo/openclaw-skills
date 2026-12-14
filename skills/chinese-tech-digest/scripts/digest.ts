#!/usr/bin/env bun
/**
 * 中文技术日报生成器
 * 基于 RSSHub 抓取中文技术博客内容
 */

import { parseStringPromise } from 'xml2js';

interface Config {
  name: string;
  rsshub_base: string;
  fallback_rsshub: string[];
  feeds: FeedConfig[];
  ai: AIConfig;
}

interface FeedConfig {
  name: string;
  category: string;
  url: string;
  priority: number;
}

interface AIConfig {
  provider: string;
  model: string;
  base_url: string;
  max_articles: number;
  top_n: number;
}

interface Article {
  title: string;
  link: string;
  description?: string;
  pubDate: Date;
  author?: string;
  category: string;
  source: string;
  content?: string;
}

// 加载配置
const config: Config = await Bun.file('./config/feeds.json').json();

// 颜色输出
const colors = {
  reset: '\x1b[0m',
  green: '\x1b[32m',
  yellow: '\x1b[33m',
  red: '\x1b[31m',
  blue: '\x1b[34m',
  cyan: '\x1b[36m',
};

function log(msg: string, color: keyof typeof colors = 'reset') {
  console.log(`${colors[color]}${msg}${colors.reset}`);
}

// 获取 RSS 内容
async function fetchRSS(url: string, retries = 3): Promise<string | null> {
  for (let i = 0; i < retries; i++) {
    try {
      const controller = new AbortController();
      const timeout = setTimeout(() => controller.abort(), 15000);
      
      const response = await fetch(url, {
        signal: controller.signal,
        headers: {
          'User-Agent': 'Mozilla/5.0 (compatible; ChineseTechDigest/1.0)',
        },
      });
      
      clearTimeout(timeout);
      
      if (!response.ok) {
        throw new Error(`HTTP ${response.status}`);
      }
      
      return await response.text();
    } catch (error) {
      if (i === retries - 1) return null;
      await new Promise(r => setTimeout(r, 1000 * (i + 1)));
    }
  }
  return null;
}

// 解析 RSS XML
async function parseRSS(xml: string, sourceName: string, category: string): Promise<Article[]> {
  try {
    const result = await parseStringPromise(xml, { mergeAttrs: true });
    const items = result.rss?.channel?.[0]?.item || result.feed?.entry || [];
    
    return items.slice(0, 10).map((item: any) => ({
      title: item.title?.[0] || item.title || '无标题',
      link: item.link?.[0]?.$?.href || item.link?.[0] || item.id?.[0] || '',
      description: item.description?.[0] || item.summary?.[0] || '',
      pubDate: new Date(item.pubDate?.[0] || item.published?.[0] || item.updated?.[0] || Date.now()),
      author: item.author?.[0]?.name?.[0] || item.author?.[0] || item.creator?.[0] || '未知',
      category,
      source: sourceName,
      content: item['content:encoded']?.[0] || item.content?.[0] || '',
    }));
  } catch (error) {
    log(`解析 RSS 失败: ${sourceName}`, 'red');
    return [];
  }
}

// 从多个 RSSHub 实例获取
async function fetchFromRSSHub(feed: FeedConfig): Promise<Article[]> {
  const urls = [
    `${config.rsshub_base}${feed.url}`,
    ...config.fallback_rsshub.map(base => `${base}${feed.url}`),
  ];
  
  for (const url of urls) {
    log(`  尝试: ${url.replace(/^https?:\/\/[^\/]+/, '')}`, 'cyan');
    const xml = await fetchRSS(url);
    if (xml) {
      const articles = await parseRSS(xml, feed.name, feed.category);
      if (articles.length > 0) {
        log(`  ✅ ${feed.name}: ${articles.length} 篇文章`, 'green');
        return articles;
      }
    }
  }
  
  log(`  ❌ ${feed.name}: 获取失败`, 'red');
  return [];
}

// 过滤最近的文章
function filterRecentArticles(articles: Article[], hours: number): Article[] {
  const cutoff = new Date(Date.now() - hours * 60 * 60 * 1000);
  return articles.filter(a => a.pubDate >= cutoff);
}

// AI 评分和摘要
async function scoreAndSummarize(articles: Article[]): Promise<Article[]> {
  log('\n🤖 使用 AI 分析和评分文章...', 'blue');
  
  const apiKey = process.env.ARK_API_KEY || process.env.OPENAI_API_KEY;
  if (!apiKey) {
    log('未设置 API Key，跳过 AI 评分', 'yellow');
    return articles.map(a => ({ ...a, score: 5 }));
  }
  
  const scored: Article[] = [];
  
  for (const article of articles.slice(0, config.ai.max_articles)) {
    try {
      const prompt = `分析以下技术文章，给出 1-10 的评分（技术深度、实用性、时效性），并生成 2-3 句中文摘要。

标题: ${article.title}
来源: ${article.source}
分类: ${article.category}
内容预览: ${article.description?.slice(0, 500) || article.content?.slice(0, 500) || '无内容'}

请以 JSON 格式返回: {"score": number, "summary": "string", "tags": ["tag1", "tag2"]}`;

      const response = await fetch(config.ai.base_url + '/chat/completions', {
        method: 'POST',
        headers: {
          'Authorization': `Bearer ${apiKey}`,
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          model: config.ai.model,
          messages: [{ role: 'user', content: prompt }],
          temperature: 0.3,
        }),
      });
      
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      
      const data = await response.json();
      const content = data.choices?.[0]?.message?.content || '{}';
      
      // 提取 JSON
      const jsonMatch = content.match(/\{[\s\S]*\}/);
      const result = jsonMatch ? JSON.parse(jsonMatch[0]) : { score: 5, summary: '' };
      
      scored.push({
        ...article,
        score: result.score || 5,
        aiSummary: result.summary || '',
        tags: result.tags || [],
      });
      
      log(`  ${result.score}/10 - ${article.title.slice(0, 40)}...`, 'cyan');
      
      // 避免请求过快
      await new Promise(r => setTimeout(r, 200));
    } catch (error) {
      log(`  AI 分析失败: ${article.title.slice(0, 30)}...`, 'red');
      scored.push({ ...article, score: 5 });
    }
  }
  
  return scored.sort((a: any, b: any) => b.score - a.score);
}

// 生成 Markdown 日报
function generateMarkdown(articles: Article[], hours: number): string {
  const date = new Date().toLocaleDateString('zh-CN');
  const topArticles = articles.slice(0, config.ai.top_n);
  
  let md = `# 📰 中文技术日报 — ${date}

> 基于 RSSHub 聚合 ${config.feeds.length} 个中文技术源，AI 精选 Top ${config.ai.top_n}

## 📝 今日看点

今日中文技术圈聚焦...（AI 生成摘要）

---

## 🏆 今日必读

`;

  topArticles.forEach((article, i) => {
    const medal = i === 0 ? '🥇' : i === 1 ? '🥈' : i === 2 ? '🥉' : `${i + 1}.`;
    md += `${medal} **[${article.title}](${article.link})**

> ${article.source} · ${article.category} · ${article.pubDate.toLocaleDateString('zh-CN')}

${article.aiSummary || article.description?.slice(0, 200) || '暂无摘要'}...

🏷️ ${article.tags?.join(', ') || article.category}

---

`;
  });

  md += `## 📊 数据概览

| 源数量 | 抓取文章 | 时间范围 | 精选 |
|:---:|:---:|:---:|:---:|
| ${config.feeds.length} | ${articles.length} 篇 | ${hours}h | **${config.ai.top_n} 篇** |

*本日报由 OpenClaw 中文技术日报技能自动生成*
`;

  return md;
}

// 主函数
async function main() {
  const hours = parseInt(Bun.argv[2] || '48');
  const outputFile = Bun.argv[3] || `outputs/digest-${new Date().toISOString().slice(0, 10).replace(/-/g, '')}.md`;
  
  log(`=== 中文技术日报生成器 ===`, 'blue');
  log(`时间范围: ${hours}小时`, 'cyan');
  log(`输出文件: ${outputFile}\n`, 'cyan');
  
  // 1. 抓取所有 RSS
  log(`📥 Step 1/4: 抓取 ${config.feeds.length} 个 RSS 源...`, 'blue');
  const allArticles: Article[] = [];
  
  for (const feed of config.feeds) {
    const articles = await fetchFromRSSHub(feed);
    allArticles.push(...articles);
  }
  
  log(`\n✅ 共抓取 ${allArticles.length} 篇文章`, 'green');
  
  // 2. 过滤最近文章
  log(`\n🔍 Step 2/4: 过滤最近 ${hours} 小时的文章...`, 'blue');
  const recentArticles = filterRecentArticles(allArticles, hours);
  log(`找到 ${recentArticles.length} 篇最近文章`, 'green');
  
  // 3. AI 评分
  log(`\n🤖 Step 3/4: AI 分析文章...`, 'blue');
  const scoredArticles = await scoreAndSummarize(recentArticles);
  
  // 4. 生成 Markdown
  log(`\n📝 Step 4/4: 生成 Markdown 日报...`, 'blue');
  const markdown = generateMarkdown(scoredArticles, hours);
  
  await Bun.write(outputFile, markdown);
  log(`✅ 已保存: ${outputFile}`, 'green');
  
  // 统计
  log(`\n📊 统计:`, 'cyan');
  log(`  总抓取: ${allArticles.length} 篇`, 'cyan');
  log(`  最近 ${hours}h: ${recentArticles.length} 篇`, 'cyan');
  log(`  精选 Top ${config.ai.top_n}: ${scoredArticles.slice(0, config.ai.top_n).length} 篇`, 'cyan');
  
  return outputFile;
}

main().catch(console.error);
