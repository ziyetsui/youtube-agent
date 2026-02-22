#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🤖 AI Shorts Scout — AI主题 YouTube Shorts 爆款检索
=====================================================
任务: 近30天 | 播放量 > 1000万 | AI 相关主题 | 不限时长(Shorts≤60s)
时间: 2026-02-22
"""

import sys, json, time, re, warnings
warnings.filterwarnings('ignore')
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from googleapiclient.discovery import build as yt_build
except ImportError:
    print("❌ pip3 install google-api-python-client"); sys.exit(1)

try:
    import openai; HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False

try:
    import requests as req_lib; HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

# ── 配置 ──────────────────────────────────────────────
YOUTUBE_API_KEY  = "AIzaSyDnkG_cZ3XRBQsG6gWkS52S-PwRELZB1h4"
DEEPSEEK_API_KEY = "sk-888876c437954e8f91f418181c99df02"
FEISHU_WEBHOOK   = "https://open.feishu.cn/open-apis/bot/v2/hook/956cb84e-d6f6-4783-977c-a5170118ae1c"

MIN_VIEWS            = 10_000_000   # 1000万
PUBLISHED_AFTER_DAYS = 30           # 本地过滤窗口（新视频积累播放量需要时间）
DURATION_MIN         = 5
DURATION_MAX         = 60           # Shorts ≤ 60s
TOP_N                = 20           # 取 Top N（AI 品类相对少，放宽到20）

# ── AI 专项关键词矩阵 ────────────────────────────────
# 覆盖: AI工具/模型、AI生成内容(AIGC)、AI新闻/趋势、AI娱乐应用
AI_QUERIES = [
    # 核心 AI 工具词
    "ChatGPT",
    "GPT-4",
    "Claude AI",
    "Gemini AI",
    "DeepSeek AI",
    "Grok AI",
    "OpenAI",
    "Sora AI",
    # AI 生成内容 (AIGC)
    "AI generated",
    "AI video",
    "AI animation",
    "AI art",
    "AI image",
    "AI music",
    "AI shorts",
    # AI 功能/应用场景
    "AI voice",
    "AI avatar",
    "AI clone",
    "AI filter",
    "AI cover",          # AI 翻唱
    "AI trend",
    # 特定热点
    "artificial intelligence",
    "machine learning",
    "AI robot",
    "humanoid robot",    # 人形机器人
    "Figure robot",
    "Boston Dynamics",
    "Tesla Optimus",
    # AI创作
    "AI painting",
    "AI deepfake",
    "AI face swap",
    "stable diffusion",
    "midjourney",
]

# ─────────────────────────────────────────────────────

def parse_duration(d: str) -> int:
    m = re.match(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', d)
    if not m: return 0
    return int(m.group(1) or 0)*3600 + int(m.group(2) or 0)*60 + int(m.group(3) or 0)

def fmt(n: int) -> str:
    if n >= 1_000_000: return f"{n/1_000_000:.1f}M"
    if n >= 1_000:     return f"{n/1_000:.0f}K"
    return str(n)

# ─────────────────────────────────────────────────────

def scan():
    print("=" * 68)
    print("🤖 AI Shorts Scout — AI主题 YouTube Shorts 爆款检索")
    print(f"   时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"   条件: 近{PUBLISHED_AFTER_DAYS}天发布 | 播放 > {fmt(MIN_VIEWS)} | Shorts(≤60s) | AI主题")
    print("=" * 68)

    youtube    = yt_build('youtube', 'v3', developerKey=YOUTUBE_API_KEY)
    after_time = datetime.now(timezone.utc) - timedelta(days=PUBLISHED_AFTER_DAYS)
    print(f"\n📅 本地过滤: {after_time.strftime('%Y-%m-%d')} 起 | 关键词: {len(AI_QUERIES)} 个\n")

    all_ids   = set()
    api_calls = 0

    # ── Step 1: 多关键词搜索 ──
    for q in AI_QUERIES:
        print(f"  🔍 '{q}'...", end=" ", flush=True)
        try:
            resp = youtube.search().list(
                q=q,
                part='snippet',
                type='video',
                order='viewCount',
                maxResults=50,
                videoDuration='short',
                safeSearch='none',
            ).execute()
            api_calls += 1
            new = [x['id']['videoId'] for x in resp.get('items', [])
                   if x['id']['videoId'] not in all_ids]
            all_ids.update(new)
            print(f"+{len(new)} → 累计{len(all_ids)}")
            time.sleep(0.25)
        except Exception as e:
            print(f"⚠️ {e}")

    print(f"\n📦 共收集 {len(all_ids)} 个视频 ID，拉取详情...\n")

    # ── Step 2: 批量拉详情 ──
    id_list = list(all_ids)
    details = []
    for i in range(0, len(id_list), 50):
        batch = id_list[i:i+50]
        try:
            r = youtube.videos().list(
                part='statistics,contentDetails,snippet',
                id=','.join(batch)
            ).execute()
            api_calls += 1
            details.extend(r.get('items', []))
            time.sleep(0.2)
        except Exception as e:
            print(f"  ⚠️ batch {i//50+1}: {e}")

    print(f"📊 获取 {len(details)} 条详情，过滤中...\n")

    # ── Step 3: 本地过滤 ──
    qualified = []
    for item in details:
        stats   = item.get('statistics', {})
        snippet = item.get('snippet', {})
        content = item.get('contentDetails', {})

        views    = int(stats.get('viewCount', 0))
        dur_secs = parse_duration(content.get('duration', 'PT0S'))
        pub_str  = snippet.get('publishedAt', '')

        is_recent = False
        if pub_str:
            try:
                pub_dt    = datetime.fromisoformat(pub_str.replace('Z', '+00:00'))
                is_recent = pub_dt >= after_time
            except:
                is_recent = True

        if views >= MIN_VIEWS and DURATION_MIN <= dur_secs <= DURATION_MAX and is_recent:
            likes    = int(stats.get('likeCount', 0))
            comments = int(stats.get('commentCount', 0))
            eng      = round((likes + comments) / views * 100, 2) if views else 0
            qualified.append({
                'video_id'        : item['id'],
                'title'           : snippet.get('title', ''),
                'channel'         : snippet.get('channelTitle', ''),
                'published_at'    : pub_str,
                'duration_seconds': dur_secs,
                'views'           : views,
                'likes'           : likes,
                'comments'        : comments,
                'engagement_rate' : eng,
                'url'             : f"https://youtube.com/shorts/{item['id']}",
                'thumbnail'       : (snippet.get('thumbnails', {})
                                    .get('maxres', snippet.get('thumbnails', {}).get('high', {}))
                                    .get('url', '')),
            })

    qualified.sort(key=lambda x: x['views'], reverse=True)
    result = qualified[:TOP_N]
    print(f"🎯 满足条件: {len(qualified)} 条 → 展示 Top {len(result)}")
    return result, api_calls


def llm_analyze(videos: list) -> dict:
    if not HAS_OPENAI or not videos: return {}
    print("\n🧠 DeepSeek 分析 AI Shorts 趋势...")

    summary = [{
        'rank'    : i+1,
        'title'   : v['title'],
        'channel' : v['channel'],
        'views'   : fmt(v['views']),
        'duration': f"{v['duration_seconds']}s",
        'eng_rate': f"{v['engagement_rate']}%",
        'url'     : v['url'],
        'pub_date': v['published_at'][:10],
    } for i, v in enumerate(videos)]

    system = """你是 YouTube AI内容趋势分析师，专注分析 AI 相关短视频的爆款规律。
根据全球近期 AI 主题 Shorts 播放量排行数据，提炼内容策略和趋势洞察，供华人创作者参考。
只输出纯 JSON，不要 markdown。用中文。"""

    user = f"""以下是近期 YouTube AI主题 Shorts 播放量 Top {len(videos)} 排行：

{json.dumps(summary, ensure_ascii=False, indent=2)}

请输出:
{{
  "market_pulse": "一段话概括当前 AI Shorts 市场热点",
  "ai_subcategories": [
    {{"name": "子品类名", "desc": "简短说明", "example_count": 数字}}
  ],
  "success_factors": [
    {{"factor": "成功要素", "detail": "详细说明"}}
  ],
  "content_formula": {{
    "hook": "开头钩子策略",
    "duration_sweet_spot": "最优时长区间",
    "format": "内容形式特征",
    "emotion": "情绪调性"
  }},
  "opportunity_gaps": ["中文创作者可切入的空缺机会1", "机会2", "机会3"],
  "creator_tips": ["可落地建议1", "建议2", "建议3"],
  "top3_breakdown": [
    {{"rank": 1, "title": "...", "ai_category": "...", "why_viral": "..."}}
  ]
}}"""

    try:
        client = openai.OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com")
        resp   = client.chat.completions.create(
            model='deepseek-chat', temperature=0.3, max_tokens=3500,
            response_format={"type": "json_object"},
            messages=[{"role":"system","content":system},{"role":"user","content":user}]
        )
        result = json.loads(resp.choices[0].message.content)
        print("   ✅ 分析完成")
        return result
    except Exception as e:
        print(f"   ⚠️ LLM 失败: {e}"); return {}


def build_report(videos: list, analysis: dict) -> str:
    date_str = datetime.now().strftime('%Y-%m-%d %H:%M')
    md = f"""# 🤖 AI Shorts 全球爆款报告 | {date_str}

> 📡 Scout Agent | 条件: 近30天发布 · 播放量>1000万 · Shorts(≤60s) · **AI相关主题**
> 搜索词矩阵: {len(AI_QUERIES)} 个 AI 品类关键词 | 共发现 **{len(videos)} 条**

---

"""
    # ── 市场脉搏 ──
    if analysis:
        md += f"## 🎯 AI Shorts 市场脉搏\n\n{analysis.get('market_pulse','')}\n\n"

        cats = analysis.get('ai_subcategories', [])
        if cats:
            md += "### 🗂 AI 内容子品类\n\n"
            md += "| 子品类 | 说明 |\n|:------|:-----|\n"
            for c in cats:
                md += f"| **{c.get('name','')}** | {c.get('desc','')} |\n"
            md += "\n"

        cf = analysis.get('content_formula', {})
        if cf:
            md += "### 📐 AI Shorts 爆款公式\n"
            md += f"- **开头钩子**: {cf.get('hook','')}\n"
            md += f"- **最优时长**: {cf.get('duration_sweet_spot','')}\n"
            md += f"- **内容形式**: {cf.get('format','')}\n"
            md += f"- **情绪调性**: {cf.get('emotion','')}\n\n"

        gaps = analysis.get('opportunity_gaps', [])
        if gaps:
            md += "### 🚀 中文创作者机会点\n"
            for g in gaps: md += f"- {g}\n"
            md += "\n"

        tips = analysis.get('creator_tips', [])
        if tips:
            md += "### 💡 可落地建议\n"
            for t in tips: md += f"- {t}\n"
            md += "\n"

        md += "---\n\n"

    # ── 排行榜 ──
    md += f"## 🏆 AI Shorts Top {len(videos)} 排行榜\n\n"
    md += "| # | 标题 | 频道 | 播放量 | 时长 | 互动率 | 发布日期 | 链接 |\n"
    md += "|:--|:-----|:-----|:------:|:----:|:------:|:--------:|:----:|\n"
    for i, v in enumerate(videos, 1):
        medal   = ["🥇","🥈","🥉"][i-1] if i <= 3 else f"#{i}"
        title_s = v['title'][:36]+"…" if len(v['title'])>36 else v['title']
        pub     = v['published_at'][:10]
        md += f"| {medal} | {title_s} | {v['channel']} | **{fmt(v['views'])}** | {v['duration_seconds']}s | {v['engagement_rate']}% | {pub} | [▶]({v['url']}) |\n"

    md += "\n---\n\n"

    # ── Top 3 深度分析 ──
    if analysis and analysis.get('top3_breakdown'):
        md += "## 🔬 Top 3 爆款深度解析\n\n"
        medals = ["🥇","🥈","🥉"]
        for item in analysis['top3_breakdown'][:3]:
            rank = item.get('rank', 1)
            idx  = (rank-1) if isinstance(rank,int) and 0<rank<=3 else 0
            v_match = videos[rank-1] if isinstance(rank,int) and rank<=len(videos) else None
            views_s = f"**{fmt(v_match['views'])}** 播放" if v_match else ""
            md += f"### {medals[idx]} {item.get('title','')}\n"
            ai_cat = item.get('ai_category','')
            if ai_cat: md += f"> AI 品类: **{ai_cat}** | {views_s}\n\n"
            md += f"{item.get('why_viral','')}\n\n"

    md += f"---\n*报告生成: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} (UTC+8) | Scout Agent*\n"
    return md


def push_feishu(report_md: str):
    if not HAS_REQUESTS: return
    payload = {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag":"plain_text","content":f"🤖 AI Shorts 爆款报告 | {datetime.now().strftime('%Y-%m-%d')}"},
                "template": "blue"
            },
            "elements": [{"tag":"markdown","content": report_md[:4000]}]
        }
    }
    try:
        r   = req_lib.post(FEISHU_WEBHOOK, json=payload, timeout=10)
        res = r.json()
        if res.get('code')==0: print("   ✅ 飞书推送成功!")
        else: print(f"   ⚠️ 飞书: {res.get('msg')}")
    except Exception as e:
        print(f"   ⚠️ 飞书异常: {e}")


def main():
    videos, api_calls = scan()

    if not videos:
        print("\n⚠️  未找到符合条件的 AI 视频。")
        print("   → 近30天内 AI Shorts 达到1000万播放的较少，可尝试降低门槛至500万")
        sys.exit(0)

    # 打印简要排行
    print(f"\n{'='*68}")
    print(f"{'#':<4}{'播放量':>12}{'时长':>6}{'发布':>12}  标题")
    print("-"*68)
    for i, v in enumerate(videos, 1):
        print(f"{i:<4}{v['views']:>12,}{v['duration_seconds']:>5}s{v['published_at'][:10]:>12}  {v['title'][:46]}")

    # LLM 分析
    analysis = llm_analyze(videos)

    # 生成报告
    report_md = build_report(videos, analysis)

    # 保存
    out_dir   = Path(__file__).parent / "reports"
    out_dir.mkdir(exist_ok=True)
    ds        = datetime.now().strftime('%Y%m%d_%H%M')
    md_path   = out_dir / f"ai_shorts_report_{ds}.md"
    json_path = out_dir / f"ai_shorts_data_{ds}.json"

    md_path.write_text(report_md, encoding='utf-8')
    json_path.write_text(json.dumps({
        'generated_at': datetime.now().isoformat(),
        'filter': {
            'keywords': AI_QUERIES,
            'min_views': MIN_VIEWS,
            'published_after_days': PUBLISHED_AFTER_DAYS,
            'duration': f"{DURATION_MIN}-{DURATION_MAX}s",
        },
        'total': len(videos),
        'videos': videos,
        'analysis': analysis,
    }, indent=2, ensure_ascii=False), encoding='utf-8')

    print(f"\n💾 报告已保存:")
    print(f"   📄 {md_path}")
    print(f"   📊 {json_path}")

    print(f"\n📤 推送飞书...")
    push_feishu(report_md)

    print(f"\n{'='*68}")
    print("📋 报告预览")
    print("="*68)
    print(report_md[:3800])

    print(f"\n{'='*68}")
    print(f"✅ AI Shorts Scout 完成!  符合: {len(videos)} 条  API: {api_calls} 次")
    print(f"{'='*68}")


if __name__ == '__main__':
    main()
