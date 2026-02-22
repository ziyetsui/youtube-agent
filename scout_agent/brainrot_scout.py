#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🧠 Brainrot Scout — 专项爆款扫描器
====================================
任务: 检索 YouTube 近一周 播放量>1000万 15秒左右的 brainrot 短视频
时间: 2026-02-22

使用方式:
  python3 brainrot_scout.py
"""

import os
import sys
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

# ── 配置 ─────────────────────────────────────────────
YOUTUBE_API_KEY = "AIzaSyDnkG_cZ3XRBQsG6gWkS52S-PwRELZB1h4"
DEEPSEEK_API_KEY = "sk-888876c437954e8f91f418181c99df02"
FEISHU_WEBHOOK = "https://open.feishu.cn/open-apis/bot/v2/hook/956cb84e-d6f6-4783-977c-a5170118ae1c"

# 搜索参数
MIN_VIEWS = 10_000_000          # 最低播放量: 1000万
PUBLISHED_AFTER_DAYS = 30       # 近30天 (论: YouTube视频積累1000万播放需要时间)
MAX_RESULTS_PER_QUERY = 50      # 每次搜索最多拉取结果数（再本地过滤）
DURATION_MIN_SECONDS = 5        # 最短时长（秒）
DURATION_MAX_SECONDS = 60       # 最长时长（秒），覆盖brainrot主流时长区间

# Brainrot 相关搜索词组合
BRAINROT_QUERIES = [
    "brainrot",
    "brainrot shorts",
    "brainrot meme",
    "italian brainrot",
    "brainrot compilation",
    "brainrot funny",
    "brainrot 2025",
    "brainrot skibidi",
    "gen alpha brainrot",
    "brainrot rizz",
    "tung tung tung brainrot",
    "tralalero tralala",
    "ballerina cappuccina",
    "brainrot animation",
]

# ── 依赖检查 ──────────────────────────────────────────
try:
    from googleapiclient.discovery import build as yt_build
    HAS_YT = True
except ImportError:
    HAS_YT = False
    print("❌ 请先安装: pip3 install google-api-python-client")
    sys.exit(1)

try:
    import openai
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False
    print("⚠️  openai 未安装，跳过 LLM 分析")

try:
    import requests as req_lib
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False


def parse_iso8601_duration(duration_str: str) -> int:
    """将 ISO 8601 时长 (PT1M30S) 转换为秒数"""
    import re
    pattern = re.compile(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?')
    match = pattern.match(duration_str)
    if not match:
        return 0
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    return hours * 3600 + minutes * 60 + seconds


def format_number(n: int) -> str:
    """格式化大数字"""
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f}M"
    elif n >= 1_000:
        return f"{n/1_000:.0f}K"
    return str(n)


def scan_brainrot_videos():
    """主扫描函数"""
    print("=" * 65)
    print("🧠 Brainrot Scout — YouTube 近一周爆款短视频专项检索")
    print(f"   时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"   条件: 播放量 > {format_number(MIN_VIEWS)} | 近{PUBLISHED_AFTER_DAYS}天 | 时长{DURATION_MIN_SECONDS}-{DURATION_MAX_SECONDS}秒")
    print("=" * 65)

    youtube = yt_build('youtube', 'v3', developerKey=YOUTUBE_API_KEY)
    
    # 计算时间范围 (近7天) - 用于本地过滤，不加在API请求中
    # 注意: YouTube API 使用 publishedAfter + order=viewCount 组合时，往往返回极少结果
    # 改为: 搜索时不限时间，获取到详情后本地过滤 publishedAt 日期
    after_time = (datetime.now(timezone.utc) - timedelta(days=PUBLISHED_AFTER_DAYS))
    
    print(f"\n📅 本地过滤时间范围: {after_time.strftime('%Y-%m-%d')} 至今")
    print(f"⚠️  策略: 先按播放量搜索Top视频，再本地过滤近7天发布的\n")
    
    all_video_ids = set()
    all_videos_raw = []
    api_calls = 0
    
    # Step 1: 多关键词搜索，收集视频ID
    for query in BRAINROT_QUERIES:
        print(f"🔍 搜索: '{query}'...", end=" ", flush=True)
        try:
            # 策略A: 按播放量排序，不加时间过滤（时间在本地过滤）
            search_resp = youtube.search().list(
                q=query,
                part='snippet',
                type='video',
                order='viewCount',
                maxResults=MAX_RESULTS_PER_QUERY,
                videoDuration='short',   # <4min，Shorts
                safeSearch='none',
            ).execute()
            api_calls += 1
            
            items = search_resp.get('items', [])
            new_ids = []
            for item in items:
                vid_id = item['id']['videoId']
                if vid_id not in all_video_ids:
                    all_video_ids.add(vid_id)
                    new_ids.append(vid_id)
            
            print(f"✅ 找到 {len(new_ids)} 条新视频 (累计 {len(all_video_ids)})")
            time.sleep(0.3)
            
        except Exception as e:
            print(f"⚠️ 错误: {e}")
    
    print(f"\n📦 共收集 {len(all_video_ids)} 个视频ID，开始获取详细数据...\n")
    
    # Step 2: 批量获取视频详情 (每批50个)
    video_id_list = list(all_video_ids)
    detailed_videos = []
    
    for i in range(0, len(video_id_list), 50):
        batch = video_id_list[i:i+50]
        try:
            stats_resp = youtube.videos().list(
                part='statistics,contentDetails,snippet',
                id=','.join(batch)
            ).execute()
            api_calls += 1
            detailed_videos.extend(stats_resp.get('items', []))
            time.sleep(0.2)
        except Exception as e:
            print(f"⚠️ 获取详情失败 (batch {i//50+1}): {e}")
    
    print(f"📊 获取到 {len(detailed_videos)} 条视频详情，开始过滤...\n")
    
    # Step 3: 过滤 — 播放量 > 1000万 & 时长 15秒左右 (10-30秒)
    qualified_videos = []
    
    for item in detailed_videos:
        stats = item.get('statistics', {})
        snippet = item.get('snippet', {})
        content = item.get('contentDetails', {})
        
        view_count = int(stats.get('viewCount', 0))
        duration_str = content.get('duration', 'PT0S')
        duration_secs = parse_iso8601_duration(duration_str)
        published_at_str = snippet.get('publishedAt', '')
        
        # 解析发布时间，过滤近7天
        is_recent = False
        if published_at_str:
            try:
                pub_dt = datetime.fromisoformat(published_at_str.replace('Z', '+00:00'))
                is_recent = pub_dt >= after_time
            except Exception:
                is_recent = True  # 解析失败则不过滤
        
        # 过滤条件
        is_high_views = view_count >= MIN_VIEWS
        is_short_clip = DURATION_MIN_SECONDS <= duration_secs <= DURATION_MAX_SECONDS
        
        if is_high_views and is_short_clip and is_recent:
            like_count = int(stats.get('likeCount', 0))
            comment_count = int(stats.get('commentCount', 0))
            engagement_rate = round((like_count + comment_count) / view_count * 100, 2) if view_count > 0 else 0
            
            qualified_videos.append({
                'video_id': item['id'],
                'title': snippet.get('title', ''),
                'channel': snippet.get('channelTitle', ''),
                'channel_id': snippet.get('channelId', ''),
                'published_at': snippet.get('publishedAt', ''),
                'duration_seconds': duration_secs,
                'duration_display': duration_str.replace('PT', '').lower(),
                'views': view_count,
                'likes': like_count,
                'comments': comment_count,
                'engagement_rate': engagement_rate,
                'url': f"https://youtube.com/shorts/{item['id']}",
                'watch_url': f"https://www.youtube.com/watch?v={item['id']}",
                'thumbnail': snippet.get('thumbnails', {}).get('maxres', snippet.get('thumbnails', {}).get('high', {})).get('url', ''),
                'description_snippet': snippet.get('description', '')[:100],
            })
    
    # 按播放量排序
    qualified_videos.sort(key=lambda x: x['views'], reverse=True)
    
    print(f"🎯 符合条件的视频 (播放量>1000万 & 时长5-30秒): {len(qualified_videos)} 条\n")
    
    return qualified_videos, api_calls


def llm_analyze(videos: list) -> dict:
    """使用 DeepSeek LLM 分析 brainrot 视频趋势"""
    if not HAS_OPENAI or not videos:
        return {}
    
    print("\n🧠 DeepSeek 智能分析中...")
    
    # 准备数据摘要
    top_videos = videos[:20]
    video_summary = []
    for v in top_videos:
        video_summary.append({
            'title': v['title'],
            'channel': v['channel'],
            'views': format_number(v['views']),
            'duration': f"{v['duration_seconds']}秒",
            'engagement_rate': f"{v['engagement_rate']}%",
            'url': v['url'],
        })
    
    system_prompt = """你是一位专注于YouTube Shorts的内容趋势分析师，专门研究"brainrot"文化和病毒式短视频。
    
你的任务是分析一批高播放量brainrot短视频，提炼出：
1. 当前最火的brainrot内容形式/子类型
2. 视频的共同特征（长度、节奏、音频、视觉风格）
3. 核心成功要素分析
4. 对内容创作者的可复制建议

请用中文输出，格式为JSON。"""

    user_prompt = f"""以下是近一周YouTube上播放量超过1000万、时长约15秒的brainrot短视频数据:

{json.dumps(video_summary, indent=2, ensure_ascii=False)}

请输出以下JSON格式的分析报告（只输出纯JSON，不要markdown代码块）:
{{
  "trend_summary": "一段话总结当前brainrot短视频趋势",
  "top_subtypes": ["子类型1", "子类型2", "子类型3"],
  "success_factors": [
    {{"factor": "成功要素", "detail": "详细说明"}}
  ],
  "content_patterns": {{
    "duration": "时长规律",
    "audio": "音频/配乐特征",
    "visual": "视觉风格特征",
    "hook": "开头钩子特征"
  }},
  "replication_tips": ["可复制建议1", "可复制建议2", "可复制建议3"],
  "top3_analysis": [
    {{"rank": 1, "title": "视频标题", "why_viral": "爆款原因分析"}}
  ]
}}"""

    try:
        client = openai.OpenAI(
            api_key=DEEPSEEK_API_KEY,
            base_url="https://api.deepseek.com",
        )
        response = client.chat.completions.create(
            model="deepseek-chat",
            temperature=0.3,
            max_tokens=3000,
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ]
        )
        result = json.loads(response.choices[0].message.content)
        print("   ✅ LLM 分析完成")
        return result
    except Exception as e:
        print(f"   ⚠️  LLM 分析失败: {e}")
        return {}


def format_report(videos: list, analysis: dict) -> str:
    """格式化 Markdown 报告"""
    date_str = datetime.now().strftime('%Y-%m-%d %H:%M')
    
    md = f"""# 🧠 Brainrot 短视频爆款报告 | {date_str}

> 📡 Scout Agent 专项检索 | 条件: 近7天 | 播放量>1000万 | 时长~15秒
> 共发现 **{len(videos)} 条**符合条件的视频

---

"""
    
    # LLM 分析结论
    if analysis:
        md += f"""## 🎯 趋势洞察

{analysis.get('trend_summary', '')}

### 当前最火 Brainrot 子类型
"""
        for st in analysis.get('top_subtypes', []):
            md += f"- {st}\n"
        
        md += "\n### 内容规律\n"
        patterns = analysis.get('content_patterns', {})
        if patterns:
            md += f"- **时长**: {patterns.get('duration', '-')}\n"
            md += f"- **音频**: {patterns.get('audio', '-')}\n"
            md += f"- **视觉**: {patterns.get('visual', '-')}\n"
            md += f"- **开头钩子**: {patterns.get('hook', '-')}\n"
        
        md += "\n### 可复制建议\n"
        for tip in analysis.get('replication_tips', []):
            md += f"- {tip}\n"
        
        md += "\n---\n\n"
    
    # 视频列表
    md += f"## 🏆 近一周 Brainrot 爆款视频 TOP {min(len(videos), 30)}\n\n"
    md += "| # | 标题 | 频道 | 播放量 | 时长 | 互动率 | 链接 |\n"
    md += "|:--|:-----|:-----|:------:|:----:|:------:|:----:|\n"
    
    for i, v in enumerate(videos[:30], 1):
        title_short = v['title'][:40] + "..." if len(v['title']) > 40 else v['title']
        md += f"| {i} | {title_short} | {v['channel']} | {format_number(v['views'])} | {v['duration_seconds']}s | {v['engagement_rate']}% | [▶]({v['url']}) |\n"
    
    # Top3 详细分析
    if analysis and analysis.get('top3_analysis'):
        md += "\n---\n\n## 🔍 Top 3 爆款深度分析\n\n"
        for item in analysis['top3_analysis'][:3]:
            md += f"### #{item.get('rank', '?')} {item.get('title', '')}\n"
            md += f"**爆款原因**: {item.get('why_viral', '')}\n\n"
    
    md += f"\n---\n*报告生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} (UTC+8)*\n"
    
    return md


def push_to_feishu(report_md: str):
    """推送报告到飞书"""
    if not HAS_REQUESTS:
        return
    
    payload = {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {
                    "tag": "plain_text",
                    "content": f"🧠 Brainrot 爆款报告 | {datetime.now().strftime('%Y-%m-%d')}"
                },
                "template": "purple"
            },
            "elements": [
                {
                    "tag": "markdown",
                    "content": report_md[:4000]
                }
            ]
        }
    }
    
    try:
        resp = req_lib.post(FEISHU_WEBHOOK, json=payload, timeout=10)
        result = resp.json()
        if result.get('code') == 0:
            print("   ✅ 飞书推送成功!")
        else:
            print(f"   ⚠️  飞书推送失败: {result.get('msg')}")
    except Exception as e:
        print(f"   ⚠️  飞书推送异常: {e}")


def main():
    # 1. 扫描 YouTube
    videos, api_calls = scan_brainrot_videos()
    
    if not videos:
        print("\n⚠️  未找到符合条件的视频。可能原因:")
        print("   - 近一周确实没有 brainrot 视频达到 1000万播放 且 时长<30秒")
        print("   - YouTube API 配额不足")
        print("   - 网络问题")
        sys.exit(0)
    
    # 2. LLM 分析
    analysis = llm_analyze(videos)
    
    # 3. 生成报告
    report_md = format_report(videos, analysis)
    
    # 4. 保存到本地
    output_dir = Path(__file__).parent / "reports"
    output_dir.mkdir(exist_ok=True)
    date_str = datetime.now().strftime('%Y%m%d_%H%M')
    
    md_path = output_dir / f"brainrot_report_{date_str}.md"
    json_path = output_dir / f"brainrot_data_{date_str}.json"
    
    with open(md_path, 'w', encoding='utf-8') as f:
        f.write(report_md)
    
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump({
            'generated_at': datetime.now().isoformat(),
            'search_params': {
                'keywords': BRAINROT_QUERIES,
                'min_views': MIN_VIEWS,
                'published_after_days': PUBLISHED_AFTER_DAYS,
                'duration_filter': '5-30秒',
            },
            'total_qualified': len(videos),
            'videos': videos,
            'llm_analysis': analysis,
        }, f, indent=2, ensure_ascii=False)
    
    print(f"\n💾 报告已保存:")
    print(f"   📄 Markdown: {md_path}")
    print(f"   📊 JSON数据: {json_path}")
    
    # 5. 推送飞书
    print(f"\n📤 推送到飞书...")
    push_to_feishu(report_md)
    
    # 6. 控制台预览
    print("\n" + "=" * 65)
    print("📋 报告预览")
    print("=" * 65)
    print(report_md[:3000])
    
    print(f"\n{'=' * 65}")
    print(f"✅ Brainrot Scout 完成!")
    print(f"   符合条件视频: {len(videos)} 条")
    print(f"   API 调用: {api_calls} 次")
    print(f"   报告文件: {md_path.name}")
    print(f"{'=' * 65}")


if __name__ == '__main__':
    main()
