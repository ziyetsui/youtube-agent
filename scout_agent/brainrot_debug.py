#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""调试脚本：查看 brainrot 视频的真实数据分布"""

import sys
import json
import warnings
warnings.filterwarnings('ignore')

from googleapiclient.discovery import build as yt_build
from datetime import datetime, timedelta, timezone

YOUTUBE_API_KEY = "AIzaSyDnkG_cZ3XRBQsG6gWkS52S-PwRELZB1h4"

def parse_iso8601_duration(duration_str: str) -> int:
    import re
    pattern = re.compile(r'PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?')
    match = pattern.match(duration_str)
    if not match:
        return 0
    hours = int(match.group(1) or 0)
    minutes = int(match.group(2) or 0)
    seconds = int(match.group(3) or 0)
    return hours * 3600 + minutes * 60 + seconds

youtube = yt_build('youtube', 'v3', developerKey=YOUTUBE_API_KEY)
after_time = datetime.now(timezone.utc) - timedelta(days=7)

print("=== 调试: brainrot 视频数据分布 ===\n")

# 搜索 brainrot
search_resp = youtube.search().list(
    q="brainrot",
    part='snippet',
    type='video',
    order='viewCount',
    maxResults=50,
    videoDuration='short',
    safeSearch='none',
).execute()

video_ids = [item['id']['videoId'] for item in search_resp.get('items', [])]
print(f"搜索到 {len(video_ids)} 个视频，获取详情...\n")

stats_resp = youtube.videos().list(
    part='statistics,contentDetails,snippet',
    id=','.join(video_ids)
).execute()

print(f"{'#':<3} {'播放量':>12} {'时长':>6} {'日期':>12} {'标题':<50}")
print("-" * 90)

view_distribution = {'<100K': 0, '100K-1M': 0, '1M-5M': 0, '5M-10M': 0, '>10M': 0}
duration_distribution = {'<10s': 0, '10-30s': 0, '30-60s': 0, '>60s': 0}
recent_videos = []

for i, item in enumerate(sorted(stats_resp.get('items', []), key=lambda x: int(x.get('statistics', {}).get('viewCount', 0)), reverse=True)):
    stats = item.get('statistics', {})
    snippet = item.get('snippet', {})
    content = item.get('contentDetails', {})
    
    views = int(stats.get('viewCount', 0))
    duration_str = content.get('duration', 'PT0S')
    duration_secs = parse_iso8601_duration(duration_str)
    published_at = snippet.get('publishedAt', '')
    title = snippet.get('title', '')[:48]
    
    # 解析发布时间
    is_recent = False
    if published_at:
        try:
            pub_dt = datetime.fromisoformat(published_at.replace('Z', '+00:00'))
            is_recent = pub_dt >= after_time
        except:
            pass
    
    recent_marker = "✓" if is_recent else " "
    print(f"{i+1:<3} {views:>12,} {duration_secs:>5}s {published_at[:10]:>12} {recent_marker} {title}")
    
    # 统计分布
    if views < 100_000: view_distribution['<100K'] += 1
    elif views < 1_000_000: view_distribution['100K-1M'] += 1
    elif views < 5_000_000: view_distribution['1M-5M'] += 1
    elif views < 10_000_000: view_distribution['5M-10M'] += 1
    else: view_distribution['>10M'] += 1
    
    if duration_secs < 10: duration_distribution['<10s'] += 1
    elif duration_secs <= 30: duration_distribution['10-30s'] += 1
    elif duration_secs <= 60: duration_distribution['30-60s'] += 1
    else: duration_distribution['>60s'] += 1
    
    if is_recent:
        recent_videos.append({'title': title, 'views': views, 'duration': duration_secs, 'url': f"https://youtube.com/shorts/{item['id']}"})

print(f"\n{'='*90}")
print(f"\n📊 播放量分布:")
for k, v in view_distribution.items():
    print(f"   {k}: {v} 条")

print(f"\n⏱️  时长分布:")
for k, v in duration_distribution.items():
    print(f"   {k}: {v} 条")

print(f"\n📅 近7天发布的视频数: {len(recent_videos)}")
if recent_videos:
    print("   近期视频:")
    for v in sorted(recent_videos, key=lambda x: x['views'], reverse=True):
        print(f"   - {v['views']:,} 播放 | {v['duration']}s | {v['title']}")
