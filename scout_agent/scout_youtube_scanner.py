#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
📡 Scout Agent — YouTube 爆款短视频扫描器
==========================================
功能: 
  1. 使用 YouTube Data API v3 扫描指定关键词组合的热门短视频
  2. 使用 Google Trends (pytrends) 评估关键词热度
  3. 交叉分析生成 IP × 风格 组合热度排名
  4. 通过 LLM 生成结构化分析报告
  5. 推送报告到飞书 Webhook

使用方式:
  python3 scout_youtube_scanner.py                    # 完整扫描
  python3 scout_youtube_scanner.py --quick             # 快速扫描 (仅Top关键词)
  python3 scout_youtube_scanner.py --dry-run           # 干运行 (不调用API, 用模拟数据)
  python3 scout_youtube_scanner.py --skip-trends       # 跳过 Google Trends (节省时间)
  python3 scout_youtube_scanner.py --skip-feishu       # 跳过飞书推送

依赖:
  pip3 install google-api-python-client pytrends requests pyyaml openai
"""

import os
import sys
import json
import yaml
import time
import argparse
import requests
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

# ── 可选依赖 (启动时检查) ─────────────────────────
try:
    from googleapiclient.discovery import build as yt_build
    HAS_YOUTUBE_API = True
except ImportError:
    HAS_YOUTUBE_API = False
    print("⚠️  google-api-python-client 未安装, YouTube API 功能不可用")

try:
    from pytrends.request import TrendReq
    HAS_PYTRENDS = True
except ImportError:
    HAS_PYTRENDS = False
    print("⚠️  pytrends 未安装, Google Trends 功能不可用")

try:
    import openai
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False
    print("⚠️  openai 未安装, LLM 分析功能不可用")
    print("   提示: pip3 install openai  (DeepSeek 也使用此库)")


# ═══════════════════════════════════════════════════
# 📝 配置加载
# ═══════════════════════════════════════════════════

def load_config(config_path: str = None) -> dict:
    """加载 YAML 配置文件"""
    if config_path is None:
        config_path = Path(__file__).parent / "config.yaml"
    
    if not Path(config_path).exists():
        print(f"❌ 配置文件不存在: {config_path}")
        print("   请复制 config.yaml.example 并填入你的 API 密钥")
        sys.exit(1)
    
    with open(config_path, 'r', encoding='utf-8') as f:
        config = yaml.safe_load(f)
    
    return config


# ═══════════════════════════════════════════════════
# 📡 YouTube Data API 扫描器
# ═══════════════════════════════════════════════════

class YouTubeScanner:
    """YouTube 短视频爆款扫描器"""
    
    def __init__(self, api_key: str, config: dict):
        self.api_key = api_key
        self.config = config
        self.youtube = None
        self.api_calls = 0  # API 调用计数
        
        if HAS_YOUTUBE_API and api_key != "YOUR_YOUTUBE_API_KEY":
            self.youtube = yt_build('youtube', 'v3', developerKey=api_key)
    
    def search_videos(self, query: str, max_results: int = 10) -> list:
        """
        搜索 YouTube 短视频
        
        Args:
            query: 搜索关键词 (如 "Marvel Claymation AI")
            max_results: 最大返回结果数
            
        Returns:
            list of dict: 视频信息列表
        """
        if self.youtube is None:
            return self._mock_search(query, max_results)
        
        scan_config = self.config.get('scan_rules', {}).get('youtube', {})
        published_after_hours = scan_config.get('published_after_hours', 72)
        region_code = scan_config.get('region_code', 'US')
        
        # 计算时间范围
        after_time = (datetime.now(timezone.utc) - timedelta(hours=published_after_hours)).isoformat()
        
        try:
            # Step 1: 搜索视频 (消耗 100 units)
            search_response = self.youtube.search().list(
                q=query,
                part='snippet',
                type='video',
                order='viewCount',
                maxResults=max_results,
                publishedAfter=after_time,
                regionCode=region_code,
                videoDuration='short',  # Shorts = <4min
                safeSearch='none',
            ).execute()
            self.api_calls += 1
            
            if not search_response.get('items'):
                return []
            
            # Step 2: 获取视频详细统计 (消耗 1 unit per video)
            video_ids = [item['id']['videoId'] for item in search_response['items']]
            stats_response = self.youtube.videos().list(
                part='statistics,contentDetails,snippet',
                id=','.join(video_ids)
            ).execute()
            self.api_calls += 1
            
            # Step 3: 整合数据
            results = []
            for item in stats_response.get('items', []):
                stats = item.get('statistics', {})
                snippet = item.get('snippet', {})
                
                view_count = int(stats.get('viewCount', 0))
                like_count = int(stats.get('likeCount', 0))
                comment_count = int(stats.get('commentCount', 0))
                
                # 计算互动率
                engagement_rate = 0
                if view_count > 0:
                    engagement_rate = round((like_count + comment_count) / view_count * 100, 2)
                
                results.append({
                    'video_id': item['id'],
                    'title': snippet.get('title', ''),
                    'channel': snippet.get('channelTitle', ''),
                    'published_at': snippet.get('publishedAt', ''),
                    'views': view_count,
                    'likes': like_count,
                    'comments': comment_count,
                    'engagement_rate': engagement_rate,
                    'url': f"https://youtube.com/shorts/{item['id']}",
                    'thumbnail': snippet.get('thumbnails', {}).get('high', {}).get('url', ''),
                    'query': query,
                })
            
            # 按播放量排序
            results.sort(key=lambda x: x['views'], reverse=True)
            return results
            
        except Exception as e:
            print(f"  ⚠️  YouTube API 错误 ({query}): {e}")
            return []
    
    def _mock_search(self, query: str, max_results: int) -> list:
        """模拟搜索结果 (用于 dry-run 或无 API key 时)"""
        import random
        mock_results = []
        for i in range(min(max_results, 3)):
            views = random.randint(100000, 5000000)
            likes = int(views * random.uniform(0.02, 0.08))
            comments = int(views * random.uniform(0.005, 0.02))
            mock_results.append({
                'video_id': f'mock_{query.replace(" ", "_")}_{i}',
                'title': f'[MOCK] {query} Video #{i+1}',
                'channel': f'MockChannel_{i}',
                'published_at': datetime.now(timezone.utc).isoformat(),
                'views': views,
                'likes': likes,
                'comments': comments,
                'engagement_rate': round((likes + comments) / views * 100, 2),
                'url': f'https://youtube.com/shorts/mock_{i}',
                'thumbnail': '',
                'query': query,
            })
        return mock_results
    
    def scan_keyword_matrix(self, ip_keywords: list, style_keywords: list, 
                             max_combos: int = 30) -> dict:
        """
        扫描 IP × 风格 关键词矩阵
        
        Args:
            ip_keywords: IP 关键词列表
            style_keywords: 风格关键词列表
            max_combos: 最大组合数 (控制 API 调用量)
            
        Returns:
            dict: {combo_key: [video_results]}
        """
        print(f"\n📡 开始 YouTube 矩阵扫描...")
        print(f"   IP 关键词: {len(ip_keywords)} 个")
        print(f"   风格关键词: {len(style_keywords)} 个")
        print(f"   最大组合数: {max_combos}")
        
        all_results = {}
        combo_count = 0
        
        for ip_kw in ip_keywords:
            if combo_count >= max_combos:
                break
            for style_kw in style_keywords:
                if combo_count >= max_combos:
                    break
                
                query = f"{ip_kw} {style_kw} AI"
                combo_key = f"{ip_kw} × {style_kw}"
                
                print(f"   [{combo_count+1}/{max_combos}] 扫描: {combo_key}...", end=" ")
                
                videos = self.search_videos(query, max_results=5)
                
                if videos:
                    all_results[combo_key] = videos
                    top_views = max(v['views'] for v in videos)
                    print(f"✅ {len(videos)} 条, 最高播放 {top_views:,}")
                else:
                    print(f"⬜ 无结果")
                
                combo_count += 1
                time.sleep(0.5)  # 避免过快请求
        
        print(f"\n   扫描完成! API 调用: {self.api_calls} 次")
        return all_results
    
    def scan_broad_queries(self, queries: list) -> dict:
        """
        Gary方法论: 直接搜宽泛词 + 筛选本周 + 按观看量排序
        
        这是发现新趋势最直接的方式
        """
        print(f"\n📡 开始宽泛词扫描 (Gary方法论)...")
        
        all_results = {}
        for query in queries:
            print(f"   扫描: '{query}'...", end=" ")
            videos = self.search_videos(query, max_results=10)
            if videos:
                all_results[query] = videos
                top_views = max(v['views'] for v in videos)
                print(f"✅ {len(videos)} 条, 最高播放 {top_views:,}")
            else:
                print(f"⬜ 无结果")
            time.sleep(0.5)
        
        return all_results


# ═══════════════════════════════════════════════════
# 📈 Google Trends 分析器
# ═══════════════════════════════════════════════════

class TrendsAnalyzer:
    """Google Trends 热度分析器"""
    
    def __init__(self, config: dict):
        self.config = config
        self.pytrends = None
        
        if HAS_PYTRENDS:
            self.pytrends = TrendReq(hl='en-US', tz=480)  # UTC+8
    
    def get_keyword_interest(self, keywords: list, batch_size: int = 5) -> dict:
        """
        批量获取关键词的 Google Trends 热度
        
        Args:
            keywords: 关键词列表
            batch_size: 每批次最多5个 (Google Trends 限制)
            
        Returns:
            dict: {keyword: interest_score (0-100)}
        """
        if self.pytrends is None:
            return self._mock_trends(keywords)
        
        trends_config = self.config.get('scan_rules', {}).get('google_trends', {})
        timeframe = trends_config.get('timeframe', 'now 7-d')
        geo = trends_config.get('geo', '')
        delay = trends_config.get('request_delay_seconds', 3)
        
        print(f"\n📈 开始 Google Trends 分析...")
        print(f"   关键词数量: {len(keywords)}")
        print(f"   时间范围: {timeframe}")
        
        results = {}
        
        # 分批处理 (Google Trends 每次最多5个关键词)
        for i in range(0, len(keywords), batch_size):
            batch = keywords[i:i+batch_size]
            print(f"   [{i+1}-{min(i+batch_size, len(keywords))}/{len(keywords)}] 分析: {', '.join(batch[:3])}...", end=" ")
            
            try:
                self.pytrends.build_payload(batch, timeframe=timeframe, geo=geo)
                interest = self.pytrends.interest_over_time()
                
                if not interest.empty:
                    for kw in batch:
                        if kw in interest.columns:
                            # 取最近7天的平均热度
                            avg_interest = int(interest[kw].mean())
                            results[kw] = avg_interest
                        else:
                            results[kw] = 0
                    print(f"✅")
                else:
                    for kw in batch:
                        results[kw] = 0
                    print(f"⬜ 无数据")
                    
            except Exception as e:
                print(f"⚠️  错误: {e}")
                for kw in batch:
                    results[kw] = 0
            
            time.sleep(delay)  # 防限流
        
        return results
    
    def _mock_trends(self, keywords: list) -> dict:
        """模拟 Trends 数据"""
        import random
        return {kw: random.randint(20, 95) for kw in keywords}


# ═══════════════════════════════════════════════════
# 🧠 LLM 分析引擎
# ═══════════════════════════════════════════════════

class LLMAnalyzer:
    """LLM 智能分析器 — 生成爆款皮囊推荐报告"""
    
    SYSTEM_PROMPT = """# 🎯 Role: YouTube AI短视频市场分析师

## 你的身份
你是一位专注于 YouTube Shorts 的 AI 内容市场分析师。
你的工作是分析 YouTube 和 Google Trends 的数据，为 AI 短视频批量生产团队提供每日市场情报。

## 你的任务
根据提供的 YouTube 搜索数据和 Google Trends 热度数据:
1. 识别当前最有潜力的 "IP × 视觉风格" 组合
2. 评估每个组合的流量潜力、竞争度和预估 RPM
3. 给出明确的行动建议

## 分析维度

### 热度评分 (Trend Score: 0-100)
综合以下因素:
- YouTube 搜索结果中的最高播放量 (权重 40%)
- Google Trends 关键词热度 (权重 30%)
- 近期增长趋势/爆发性 (权重 20%)
- 内容新鲜度 (最近发布时间) (权重 10%)

### 竞争度评估
- 低: 该组合在 YouTube 上的 AI 视频 < 50 条
- 中: 50-200 条 AI 视频
- 高: > 200 条 AI 视频，已有大号占位

### RPM 预估
基于以下规则:
- 英语区 (美/英/澳): $8-$17
- 德语区: $8-$15
- 西班牙语 (拉美): ~$1.50
- 印地语: $0.30-$1.00
- 娱乐类内容通常: $5-$12
- 教育/科技类: $10-$20

### 行动建议
- 🟢 立即执行: 热度 ≥ 80 且竞争度 ≤ 中
- 🟡 观察: 热度 60-80 或竞争度高
- 🔴 放弃: 热度 < 60 且竞争度高

## 输出格式
你必须严格按以下 JSON 格式输出:

```json
{
  "report_date": "YYYY-MM-DD",
  "market_summary": "一段话概括今日市场趋势",
  "top_recommendations": [
    {
      "rank": 1,
      "combo": "IP × 视觉风格",
      "trend_score": 92,
      "competition": "中",
      "estimated_rpm": "$12-18",
      "action": "🟢 立即执行",
      "rationale": "简要说明推荐理由",
      "suggested_angle": "建议的具体创作角度",
      "reference_videos": [
        {"title": "视频标题", "views": 2300000, "url": "链接"}
      ],
      "voice_recommendation": "英文旁白 + 搞笑音效",
      "target_regions": ["US", "UK", "AU"]
    }
  ],
  "emerging_trends": ["新兴趋势1", "新兴趋势2"],
  "warnings": ["需要注意的风险点"]
}
```"""
    
    # Provider 配置映射
    PROVIDER_MAP = {
        'deepseek': {
            'base_url': 'https://api.deepseek.com',
            'config_key': 'deepseek_api_key',
            'default_model': 'deepseek-chat',
        },
        'openai': {
            'base_url': 'https://api.openai.com/v1',
            'config_key': 'openai_api_key',
            'default_model': 'gpt-4o',
        },
    }
    
    def __init__(self, config: dict):
        self.config = config
        llm_config = config.get('llm', {})
        self.provider = llm_config.get('provider', 'openai')
        self.model = llm_config.get('model', self.PROVIDER_MAP.get(self.provider, {}).get('default_model', 'gpt-4o'))
        self.temperature = llm_config.get('temperature', 0.3)
        self.max_tokens = llm_config.get('max_tokens', 4000)
        
        # 获取 base_url (优先用配置文件中的, 否则用 Provider 默认值)
        provider_info = self.PROVIDER_MAP.get(self.provider, self.PROVIDER_MAP['openai'])
        self.base_url = llm_config.get('base_url', provider_info['base_url'])
        self.api_key_field = provider_info.get('config_key', 'openai_api_key')
    
    def analyze(self, youtube_data: dict, trends_data: dict) -> dict:
        """
        使用 LLM 分析扫描数据, 生成结构化报告
        
        Args:
            youtube_data: YouTube 扫描结果
            trends_data: Google Trends 热度数据
            
        Returns:
            dict: 结构化分析报告
        """
        if not HAS_OPENAI:
            return self._mock_analysis()
        
        # 智能获取 API Key: 先按 provider 查找, 再 fallback
        api_keys = self.config.get('api_keys', {})
        api_key = api_keys.get(self.api_key_field, '').strip()
        if not api_key or api_key.startswith('YOUR_'):
            # Fallback: 尝试所有已知的 key
            for fallback_key in ['deepseek_api_key', 'openai_api_key']:
                candidate = api_keys.get(fallback_key, '').strip()
                if candidate and not candidate.startswith('YOUR_'):
                    api_key = candidate
                    break
        
        if not api_key or api_key.startswith('YOUR_'):
            print(f"  ⚠️  {self.provider} API Key 未配置, 使用模拟分析")
            return self._mock_analysis()
        
        # 准备数据摘要 (避免超长)
        data_summary = self._prepare_data_summary(youtube_data, trends_data)
        
        print(f"\n🧠 LLM 分析中 (Provider: {self.provider}, 模型: {self.model})...")
        print(f"   Endpoint: {self.base_url}")
        
        try:
            client = openai.OpenAI(
                api_key=api_key,
                base_url=self.base_url,
            )
            
            # 构建请求参数
            request_params = {
                'model': self.model,
                'temperature': self.temperature,
                'max_tokens': self.max_tokens,
                'messages': [
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    {"role": "user", "content": f"""
请分析以下 YouTube 和 Google Trends 的扫描数据，生成今日的爆款皮囊分析报告:

## YouTube 扫描结果
{json.dumps(data_summary['youtube'], indent=2, ensure_ascii=False)}

## Google Trends 热度数据
{json.dumps(data_summary['trends'], indent=2, ensure_ascii=False)}

## 当前日期
{datetime.now().strftime('%Y-%m-%d')}

请输出完整的 JSON 分析报告。注意: 你必须只输出纯JSON,不要用markdown代码块包裹。
"""}
                ],
            }
            
            # DeepSeek 支持 response_format, 但某些版本可能不同
            if self.provider == 'openai':
                request_params['response_format'] = {"type": "json_object"}
            elif self.provider == 'deepseek':
                request_params['response_format'] = {"type": "json_object"}
            
            response = client.chat.completions.create(**request_params)
            
            result = json.loads(response.choices[0].message.content)
            print("   ✅ LLM 分析完成")
            return result
            
        except Exception as e:
            print(f"   ⚠️  LLM 分析失败: {e}")
            return self._mock_analysis()
    
    def _prepare_data_summary(self, youtube_data: dict, trends_data: dict) -> dict:
        """准备精简的数据摘要, 避免发送过多数据给 LLM"""
        yt_summary = {}
        for combo, videos in youtube_data.items():
            if videos:
                top_3 = sorted(videos, key=lambda x: x['views'], reverse=True)[:3]
                yt_summary[combo] = [{
                    'title': v['title'][:80],
                    'views': v['views'],
                    'engagement_rate': v['engagement_rate'],
                    'url': v['url'],
                    'published_at': v['published_at'][:10] if v.get('published_at') else '',
                } for v in top_3]
        
        return {
            'youtube': yt_summary,
            'trends': trends_data,
        }
    
    def _mock_analysis(self) -> dict:
        """生成模拟分析报告"""
        return {
            "report_date": datetime.now().strftime('%Y-%m-%d'),
            "market_summary": "[模拟数据] 今日市场整体热度适中,漫威IP + 黏土风格组合表现最佳",
            "top_recommendations": [
                {
                    "rank": 1,
                    "combo": "Marvel × Claymation",
                    "trend_score": 92,
                    "competition": "中",
                    "estimated_rpm": "$12-18",
                    "action": "🟢 立即执行",
                    "rationale": "黏土材质+超英IP的反差萌效应，完播率高",
                    "suggested_angle": "蜘蛛侠/死侍的日常搞笑场景",
                    "reference_videos": [],
                    "voice_recommendation": "英文旁白 + 搞笑音效",
                    "target_regions": ["US", "UK", "AU"]
                },
                {
                    "rank": 2,
                    "combo": "Messi × Pixel Art",
                    "trend_score": 87,
                    "competition": "低",
                    "estimated_rpm": "$8-14",
                    "action": "🟢 立即执行",
                    "rationale": "体育明星+像素风的怀旧组合",
                    "suggested_angle": "梅西经典进球的像素动画重现",
                    "reference_videos": [],
                    "voice_recommendation": "英文解说 + 游戏音效",
                    "target_regions": ["US", "EU", "LATAM"]
                },
                {
                    "rank": 3,
                    "combo": "Pokemon × Watercolor",
                    "trend_score": 84,
                    "competition": "低",
                    "estimated_rpm": "$8-12",
                    "action": "🟢 立即执行",
                    "rationale": "宝可梦受众广泛,水彩风格差异化强",
                    "suggested_angle": "宝可梦进化过程的水彩动画",
                    "reference_videos": [],
                    "voice_recommendation": "温暖英文旁白 + 自然环境音",
                    "target_regions": ["US", "JP", "Global"]
                }
            ],
            "emerging_trends": [
                "黏土/毛毡质感的AI视频在英语区快速增长",
                "体育IP (尤其梅西) 在拉美和中东流量暴涨",
            ],
            "warnings": [
                "迪士尼IP的版权风险较高，建议使用特征描述而非精确角色名",
                "纯猫狗内容竞争已趋白热化，需要更强的差异化风格"
            ]
        }


# ═══════════════════════════════════════════════════
# 📋 报告生成与推送
# ═══════════════════════════════════════════════════

class ReportPublisher:
    """报告生成与飞书推送"""
    
    def __init__(self, config: dict):
        self.config = config
        self.output_config = config.get('output', {})
    
    def format_markdown_report(self, analysis: dict) -> str:
        """将 LLM 分析结果格式化为 Markdown 报告"""
        
        report_date = analysis.get('report_date', datetime.now().strftime('%Y-%m-%d'))
        summary = analysis.get('market_summary', '暂无')
        recommendations = analysis.get('top_recommendations', [])
        emerging = analysis.get('emerging_trends', [])
        warnings = analysis.get('warnings', [])
        
        md = f"""# 🔥 今日爆款皮囊分析报告 | {report_date}

> 📡 Scout Agent 自动生成 | 数据来源: YouTube Data API + Google Trends

## 📊 市场概览
{summary}

---

## 🏆 Top {len(recommendations)} 推荐皮囊

| # | 关键词组合 | 热度 | 竞争度 | 预估RPM | 行动 |
|:--|:----------|:----:|:------:|:-------:|:----:|
"""
        for rec in recommendations:
            md += f"| {rec['rank']} | **{rec['combo']}** | {rec['trend_score']} | {rec['competition']} | {rec['estimated_rpm']} | {rec['action']} |\n"
        
        md += "\n---\n\n"
        
        # 详细分析
        for rec in recommendations[:3]:
            md += f"""## 📌 #{rec['rank']} {rec['combo']}

- **推荐理由**: {rec.get('rationale', '-')}
- **建议角度**: {rec.get('suggested_angle', '-')}
- **配音建议**: {rec.get('voice_recommendation', '-')}
- **目标地区**: {', '.join(rec.get('target_regions', []))}
"""
            ref_videos = rec.get('reference_videos', [])
            if ref_videos:
                md += "- **参考爆款**:\n"
                for v in ref_videos[:3]:
                    md += f"  - [{v.get('title', '视频')}]({v.get('url', '#')}) — {v.get('views', 0):,} 播放\n"
            md += "\n"
        
        # 新兴趋势
        if emerging:
            md += "## 🌱 新兴趋势\n"
            for trend in emerging:
                md += f"- {trend}\n"
            md += "\n"
        
        # 风险警示
        if warnings:
            md += "## ⚠️ 风险警示\n"
            for warn in warnings:
                md += f"- {warn}\n"
            md += "\n"
        
        md += f"\n---\n*报告生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} (UTC+8)*\n"
        
        return md
    
    def save_to_file(self, report_md: str, analysis_json: dict):
        """保存报告到本地文件"""
        output_dir = Path(self.output_config.get('output_dir', './reports'))
        output_dir.mkdir(parents=True, exist_ok=True)
        
        date_str = datetime.now().strftime('%Y%m%d')
        
        # 保存 Markdown 报告
        md_path = output_dir / f"scout_report_{date_str}.md"
        with open(md_path, 'w', encoding='utf-8') as f:
            f.write(report_md)
        print(f"   📄 Markdown 报告: {md_path}")
        
        # 保存 JSON 数据
        json_path = output_dir / f"scout_data_{date_str}.json"
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(analysis_json, f, indent=2, ensure_ascii=False)
        print(f"   📊 JSON 数据: {json_path}")
    
    def push_to_feishu(self, report_md: str):
        """推送报告到飞书 Webhook"""
        webhook_url = self.config.get('api_keys', {}).get('feishu_webhook_url', '')
        
        if not webhook_url or 'YOUR_WEBHOOK_ID' in webhook_url:
            print("   ⚠️  飞书 Webhook 未配置, 跳过推送")
            return
        
        # 飞书 Webhook 消息格式 (富文本卡片)
        payload = {
            "msg_type": "interactive",
            "card": {
                "config": {
                    "wide_screen_mode": True
                },
                "header": {
                    "title": {
                        "tag": "plain_text",
                        "content": f"🔥 今日爆款皮囊分析报告 | {datetime.now().strftime('%Y-%m-%d')}"
                    },
                    "template": "red"
                },
                "elements": [
                    {
                        "tag": "markdown",
                        "content": report_md[:4000]  # 飞书卡片字数限制
                    }
                ]
            }
        }
        
        try:
            response = requests.post(webhook_url, json=payload, timeout=10)
            if response.status_code == 200:
                result = response.json()
                if result.get('code') == 0:
                    print("   ✅ 飞书推送成功!")
                else:
                    print(f"   ⚠️  飞书推送失败: {result.get('msg', '未知错误')}")
            else:
                print(f"   ⚠️  飞书推送 HTTP 错误: {response.status_code}")
        except Exception as e:
            print(f"   ⚠️  飞书推送异常: {e}")


# ═══════════════════════════════════════════════════
# 🚀 主流程
# ═══════════════════════════════════════════════════

def extract_flat_keywords(keyword_groups: list) -> list:
    """从嵌套的关键词组中提取扁平化的关键词列表"""
    flat = []
    for group in keyword_groups:
        if isinstance(group, dict):
            flat.extend(group.get('keywords', []))
        elif isinstance(group, str):
            flat.append(group)
    return flat


def main():
    parser = argparse.ArgumentParser(description='📡 Scout Agent — YouTube 爆款短视频扫描器')
    parser.add_argument('--config', type=str, default=None, help='配置文件路径')
    parser.add_argument('--quick', action='store_true', help='快速扫描模式 (仅Top关键词)')
    parser.add_argument('--dry-run', action='store_true', help='干运行 (不调用真实API)')
    parser.add_argument('--skip-trends', action='store_true', help='跳过 Google Trends')
    parser.add_argument('--skip-feishu', action='store_true', help='跳过飞书推送')
    parser.add_argument('--skip-llm', action='store_true', help='跳过 LLM 分析')
    args = parser.parse_args()
    
    print("=" * 60)
    print("📡 Scout Agent — YouTube AI短视频市场嗅探系统")
    print(f"   时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # 1. 加载配置
    config = load_config(args.config)
    print("✅ 配置加载成功")
    
    # 2. 提取关键词
    kw_config = config.get('keywords', {})
    ip_keywords = extract_flat_keywords(kw_config.get('ip_universe', []))
    style_keywords = extract_flat_keywords(kw_config.get('visual_styles', []))
    broad_queries = config.get('direct_search_queries', {}).get('broad_queries', [])
    
    if args.quick:
        ip_keywords = ip_keywords[:5]
        style_keywords = style_keywords[:3]
        broad_queries = broad_queries[:3]
        print("📌 快速模式: 仅使用 Top 关键词")
    
    # 3. YouTube 扫描
    yt_api_key = config.get('api_keys', {}).get('youtube_data_api', '')
    if args.dry_run:
        yt_api_key = ''  # 强制使用 mock
    
    scanner = YouTubeScanner(yt_api_key, config)
    
    # 3a. 矩阵扫描 (IP × Style)
    max_combos = 15 if args.quick else 30
    matrix_results = scanner.scan_keyword_matrix(ip_keywords, style_keywords, max_combos=max_combos)
    
    # 3b. 宽泛词扫描 (Gary方法论)
    broad_results = scanner.scan_broad_queries(broad_queries)
    
    # 合并结果
    all_youtube_data = {**matrix_results, **broad_results}
    
    # 4. Google Trends 分析
    trends_data = {}
    if not args.skip_trends:
        analyzer = TrendsAnalyzer(config)
        # 只分析 YouTube 中有结果的关键词
        trending_keywords = list(set(
            kw.split(' × ')[0] for kw in matrix_results.keys() if matrix_results[kw]
        ))
        if trending_keywords:
            trends_data = analyzer.get_keyword_interest(trending_keywords[:20])
    else:
        print("\n⏭️  跳过 Google Trends 分析")
    
    # 5. LLM 智能分析
    if not args.skip_llm:
        llm = LLMAnalyzer(config)
        analysis = llm.analyze(all_youtube_data, trends_data)
    else:
        print("\n⏭️  跳过 LLM 分析, 使用模拟数据")
        analysis = LLMAnalyzer(config)._mock_analysis()
    
    # 6. 生成报告
    publisher = ReportPublisher(config)
    report_md = publisher.format_markdown_report(analysis)
    
    # 7. 保存本地
    if config.get('output', {}).get('save_to_file', True):
        print(f"\n💾 保存报告到本地...")
        publisher.save_to_file(report_md, analysis)
    
    # 8. 推送到飞书
    if not args.skip_feishu and config.get('output', {}).get('push_to_feishu', True):
        print(f"\n📤 推送到飞书...")
        publisher.push_to_feishu(report_md)
    else:
        print("\n⏭️  跳过飞书推送")
    
    # 9. 打印报告预览
    print("\n" + "=" * 60)
    print("📋 报告预览 (前 2000 字)")
    print("=" * 60)
    print(report_md[:2000])
    
    # 10. 统计
    total_videos = sum(len(v) for v in all_youtube_data.values())
    print(f"\n{'=' * 60}")
    print(f"✅ Scout Agent 任务完成!")
    print(f"   扫描组合数: {len(all_youtube_data)}")
    print(f"   发现视频数: {total_videos}")
    print(f"   Trends 关键词: {len(trends_data)}")
    print(f"   API 调用次数: {scanner.api_calls}")
    print(f"{'=' * 60}")


if __name__ == '__main__':
    main()
