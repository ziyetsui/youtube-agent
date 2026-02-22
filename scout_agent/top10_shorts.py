#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🏆 YouTube Shorts Top 10 — 不限主题全球爆款检索
=================================================
任务: 近一周 | 播放量 > 1000万 | YouTube Shorts | 全品类 Top 10
时间: 2026-02-22
"""

import sys, json, time, re, warnings
warnings.filterwarnings('ignore')
from datetime import datetime, timedelta, timezone
from pathlib import Path

try:
    from googleapiclient.discovery import build as yt_build
except ImportError:
    print("❌ pip3 install google-api-python-client")
    sys.exit(1)

try:
    import openai
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False

try:
    import requests as req_lib
    HAS_REQUESTS = True
except ImportError:
    HAS_REQUESTS = False

# ── 配置 ─────────────────────────────────────────────
YOUTUBE_API_KEY  = "AIzaSyDnkG_cZ3XRBQsG6gWkS52S-PwRELZB1h4"
DEEPSEEK_API_KEY = "sk-888876c437954e8f91f418181c99df02"
FEISHU_WEBHOOK   = "https://open.feishu.cn/open-apis/bot/v2/hook/956cb84e-d6f6-4783-977c-a5170118ae1c"

MIN_VIEWS             = 10_000_000   # 1000万
PUBLISHED_AFTER_DAYS  = 30           # API 搜索不限时间→本地过滤
DURATION_MIN_SECS     = 5
DURATION_MAX_SECS     = 60           # Shorts ≤ 60s
TOP_N                 = 10

# ── 全球最热宽泛词（覆盖所有品类）──
# Gary方法论: 宽泛词 + viewCount 排序，最快找到全网爆款
BROAD_QUERIES = [
    "shorts",               # 最宽泛
    "funny",
    "viral",
    "trending",
    "satisfying",
    "cute",
    "wow",
    "amazing",
    "challenge",
    "prank",
    "dance",
    "music",
    "cooking",
    "sports",
    "animals",
    "kids",
    "gaming",
    "anime",
    "meme",
    "reaction",
    "fail",
    "baby",
    "magic",
    "nature",
    "AI",
    "celebrity",
]

# ────────────────────────────────────────────────────

def parse_duration(d: str) -> int:
    m = re.match(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?', d)
    if not m: return 0
    return int(m.group(1) or 0)*3600 + int(m.group(2) or 0)*60 + int(m.group(3) or 0)

def fmt(n: int) -> str:
    if n >= 1_000_000: return f"{n/1_000_000:.1f}M"
    if n >= 1_000:     return f"{n/1_000:.0f}K"
    return str(n)

# ────────────────────────────────────────────────────

def scan() -> list:
    print("=" * 65)
    print("🏆 YouTube Shorts Top 10 — 全品类爆款检索（不限主题）")
    print(f"   时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"   条件: 近{PUBLISHED_AFTER_DAYS}天内发布 | 播放量 > {fmt(MIN_VIEWS)} | Shorts(≤60s)")
    print("=" * 65)

    youtube    = yt_build('youtube', 'v3', developerKey=YOUTUBE_API_KEY)
    after_time = datetime.now(timezone.utc) - timedelta(days=PUBLISHED_AFTER_DAYS)
    print(f"\n📅 本地时间过滤: {after_time.strftime('%Y-%m-%d')} 起\n")

    all_ids  = set()
    api_calls = 0

    # ── Step 1: 多宽泛词搜索，按播放量排序 ──
    for q in BROAD_QUERIES:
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
            new = [x['id']['videoId'] for x in resp.get('items',[]) if x['id']['videoId'] not in all_ids]
            all_ids.update(new)
            print(f"+{len(new)} → 累计{len(all_ids)}")
            time.sleep(0.25)
        except Exception as e:
            print(f"⚠️ {e}")

    print(f"\n📦 共收集 {len(all_ids)} 个视频 ID，拉取详情...\n")

    # ── Step 2: 批量获取详情 ──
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

    print(f"📊 获取 {len(details)} 条详情，开始过滤...\n")

    # ── Step 3: 本地过滤 ──
    qualified = []
    for item in details:
        stats   = item.get('statistics', {})
        snippet = item.get('snippet', {})
        content = item.get('contentDetails', {})

        views        = int(stats.get('viewCount', 0))
        duration_str = content.get('duration', 'PT0S')
        dur_secs     = parse_duration(duration_str)
        pub_str      = snippet.get('publishedAt', '')

        # 时间过滤
        is_recent = False
        if pub_str:
            try:
                pub_dt    = datetime.fromisoformat(pub_str.replace('Z', '+00:00'))
                is_recent = pub_dt >= after_time
            except:
                is_recent = True

        if views >= MIN_VIEWS and DURATION_MIN_SECS <= dur_secs <= DURATION_MAX_SECS and is_recent:
            likes    = int(stats.get('likeCount', 0))
            comments = int(stats.get('commentCount', 0))
            eng_rate = round((likes + comments) / views * 100, 2) if views else 0

            qualified.append({
                'video_id'        : item['id'],
                'title'           : snippet.get('title', ''),
                'channel'         : snippet.get('channelTitle', ''),
                'channel_id'      : snippet.get('channelId', ''),
                'published_at'    : pub_str,
                'duration_seconds': dur_secs,
                'views'           : views,
                'likes'           : likes,
                'comments'        : comments,
                'engagement_rate' : eng_rate,
                'url'             : f"https://youtube.com/shorts/{item['id']}",
                'thumbnail'       : (snippet.get('thumbnails',{})
                                     .get('maxres', snippet.get('thumbnails',{}).get('high',{}))
                                     .get('url','')),
                'category'        : '',   # LLM 后续补充
            })

    qualified.sort(key=lambda x: x['views'], reverse=True)
    print(f"🎯 满足条件: {len(qualified)} 条 → 取 Top {TOP_N}")
    return qualified[:TOP_N], api_calls


def llm_analyze(videos: list) -> dict:
    if not HAS_OPENAI or not videos:
        return {}
    print("\n🧠 DeepSeek 分析 Top 10 爆款规律...")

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

    system = """你是 YouTube Shorts 顶级内容分析师。根据全球近期播放量 Top 10 的 Shorts 数据，
提炼当前爆款规律，帮助创作者理解流量密码。请用中文输出，只输出纯 JSON，不要 markdown。"""

    user = f"""以下是近期 YouTube Shorts 全品类播放量 Top 10：

{json.dumps(summary, ensure_ascii=False, indent=2)}

请输出:
{{
  "market_pulse": "一段话概括本周 Shorts 市场热点",
  "top10_categories": ["品类1", "品类2", ...],
  "common_success_factors": [
    {{"factor": "...", "detail": "..."}}
  ],
  "content_formula": {{
    "hook": "开头钩子特征",
    "duration_sweet_spot": "最优时长区间",
    "audio": "音频策略",
    "visual": "视觉风格"
  }},
  "creator_tips": ["建议1", "建议2", "建议3"],
  "top3_breakdown": [
    {{"rank": 1, "title": "...", "category": "...", "why_viral": "..."}}
  ]
}}"""

    try:
        client = openai.OpenAI(api_key=DEEPSEEK_API_KEY, base_url="https://api.deepseek.com")
        resp   = client.chat.completions.create(
            model='deepseek-chat', temperature=0.3, max_tokens=3000,
            response_format={"type": "json_object"},
            messages=[{"role":"system","content":system},{"role":"user","content":user}]
        )
        result = json.loads(resp.choices[0].message.content)
        print("   ✅ 分析完成")
        return result
    except Exception as e:
        print(f"   ⚠️ LLM 失败: {e}")
        return {}


def build_report(videos: list, analysis: dict, after_days: int) -> str:
    date_str = datetime.now().strftime('%Y-%m-%d %H:%M')
    md = f"""# 🏆 YouTube Shorts 全球 Top 10 | {date_str}

> 📡 Scout Agent | 筛选条件: 近{after_days}天发布 · 播放量>1000万 · Shorts(≤60s) · 不限主题
> 共发现 **{len(videos)} 条**符合条件

---

"""
    # LLM 洞察
    if analysis:
        md += f"## 🎯 本周 Shorts 市场脉搏\n\n{analysis.get('market_pulse','')}\n\n"
        cats = analysis.get('top10_categories', [])
        if cats:
            md += "**热门品类**: " + " · ".join(f"`{c}`" for c in cats) + "\n\n"

        cf = analysis.get('content_formula', {})
        if cf:
            md += "### 📐 爆款公式\n"
            md += f"- **开头钩子**: {cf.get('hook','')}\n"
            md += f"- **最优时长**: {cf.get('duration_sweet_spot','')}\n"
            md += f"- **音频策略**: {cf.get('audio','')}\n"
            md += f"- **视觉风格**: {cf.get('visual','')}\n\n"

        tips = analysis.get('creator_tips', [])
        if tips:
            md += "### 💡 创作者建议\n"
            for t in tips:
                md += f"- {t}\n"
            md += "\n"
        md += "---\n\n"

    # Top 10 表格
    md += f"## 🥇 Top {len(videos)} 排行榜\n\n"
    md += "| # | 标题 | 频道 | 播放量 | 时长 | 互动率 | 发布日期 | 链接 |\n"
    md += "|:--|:-----|:-----|:------:|:----:|:------:|:--------:|:----:|\n"
    for i, v in enumerate(videos, 1):
        medal = ["🥇","🥈","🥉"][i-1] if i <= 3 else f"#{i}"
        title_s = v['title'][:38] + "…" if len(v['title']) > 38 else v['title']
        pub = v['published_at'][:10]
        md += f"| {medal} | {title_s} | {v['channel']} | **{fmt(v['views'])}** | {v['duration_seconds']}s | {v['engagement_rate']}% | {pub} | [▶]({v['url']}) |\n"

    md += "\n---\n\n"

    # Top 3 深度分析
    if analysis and analysis.get('top3_breakdown'):
        md += "## 🔬 Top 3 爆款解析\n\n"
        for item in analysis['top3_breakdown'][:3]:
            rank  = item.get('rank', '?')
            title = item.get('title', '')
            cat   = item.get('category', '')
            why   = item.get('why_viral', '')
            v_match = next((v for v in videos if v['title'][:20] in title or title[:20] in v['title']), None)
            views_str = f" · {fmt(v_match['views'])} 播放" if v_match else ""
            md += f"### {'🥇🥈🥉'[rank-1] if isinstance(rank,int) and rank<=3 else f'#{rank}'} {title}\n"
            if cat: md += f"> 品类: **{cat}**{views_str}\n\n"
            md += f"{why}\n\n"

    md += f"---\n*报告生成: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} (UTC+8) | Scout Agent*\n"
    return md


def push_feishu(report_md: str):
    if not HAS_REQUESTS: return
    payload = {
        "msg_type": "interactive",
        "card": {
            "config": {"wide_screen_mode": True},
            "header": {
                "title": {"tag":"plain_text","content": f"🏆 YouTube Shorts Top 10 | {datetime.now().strftime('%Y-%m-%d')}"},
                "template": "green"
            },
            "elements": [{"tag":"markdown","content": report_md[:4000]}]
        }
    }
    try:
        r = req_lib.post(FEISHU_WEBHOOK, json=payload, timeout=10)
        res = r.json()
        if res.get('code') == 0: print("   ✅ 飞书推送成功!")
        else: print(f"   ⚠️ 飞书: {res.get('msg')}")
    except Exception as e:
        print(f"   ⚠️ 飞书异常: {e}")


def main():
    # 1. 扫描
    videos, api_calls = scan()

    if not videos:
        print("\n⚠️  未找到符合条件的视频!")
        print("   注: YouTube 算法特性—近期热门视频大多需超过30天才能积累1000万播放")
        print("   建议放宽时间窗口或降低播放量门槛")
        sys.exit(0)

    # 打印列表
    print(f"\n{'='*65}")
    print(f"{'#':<4}{'播放量':>12}{'时长':>6}{'发布日期':>12}  {'标题'}")
    print(f"{'-'*65}")
    for i, v in enumerate(videos, 1):
        print(f"{i:<4}{v['views']:>12,}{v['duration_seconds']:>5}s{v['published_at'][:10]:>12}  {v['title'][:48]}")

    # 2. LLM 分析
    analysis = llm_analyze(videos)

    # 3. 报告
    report_md = build_report(videos, analysis, PUBLISHED_AFTER_DAYS)

    # 4. 保存
    out_dir  = Path(__file__).parent / "reports"
    out_dir.mkdir(exist_ok=True)
    ds       = datetime.now().strftime('%Y%m%d_%H%M')
    md_path  = out_dir / f"top10_shorts_{ds}.md"
    json_path= out_dir / f"top10_data_{ds}.json"

    md_path.write_text(report_md, encoding='utf-8')
    json_path.write_text(json.dumps({
        'generated_at': datetime.now().isoformat(),
        'filter': {'min_views': MIN_VIEWS, 'published_after_days': PUBLISHED_AFTER_DAYS,
                   'duration': f"{DURATION_MIN_SECS}-{DURATION_MAX_SECS}s"},
        'total': len(videos),
        'videos': videos,
        'analysis': analysis,
    }, indent=2, ensure_ascii=False), encoding='utf-8')

    print(f"\n💾 报告已保存:")
    print(f"   📄 {md_path}")
    print(f"   📊 {json_path}")

    # 5. 飞书
    print(f"\n📤 推送飞书...")
    push_feishu(report_md)

    # 6. 预览
    print(f"\n{'='*65}")
    print("📋 报告预览")
    print('='*65)
    print(report_md[:3500])

    print(f"\n{'='*65}")
    print(f"✅ Top 10 检索完成!  符合条件: {len(videos)} 条  API调用: {api_calls} 次")
    print(f"{'='*65}")


if __name__ == '__main__':
    main()
