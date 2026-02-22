#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🧠 Architect Agent — 爆款解构与换皮裂变引擎
=============================================
功能:
  Part A: 视频下载 → Whisper转录 → LLM解构故事内核
  Part B: 故事内核 → 换皮裂变引擎 → N个AI可执行脚本

使用方式:
  # 完整流程: 下载+转录+解构+换皮
  python3 architect_deconstructor.py --url "https://youtube.com/shorts/VIDEO_ID"

  # 指定换皮数量
  python3 architect_deconstructor.py --url "URL" --skins 20

  # 只解构不换皮
  python3 architect_deconstructor.py --url "URL" --deconstruct-only

  # 从已有转录文件解构
  python3 architect_deconstructor.py --transcript "./transcripts/video.json"

  # 从已有故事内核换皮
  python3 architect_deconstructor.py --kernel "./output/kernel_xxx.json" --skins 40

  # 跳过下载,直接用本地视频
  python3 architect_deconstructor.py --video "./downloads/video.mp4"

依赖:
  pip3 install openai pyyaml requests
  pip3 install yt-dlp            # 视频下载
  pip3 install openai-whisper    # 本地转录 (需要 ffmpeg)
  brew install ffmpeg            # macOS
"""

import os
import sys
import json
import yaml
import argparse
import subprocess
import re
import time
import requests
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, List


# ═══════════════════════════════════════════════════
# 📝 配置与常量
# ═══════════════════════════════════════════════════

def load_config(config_path: str = None) -> dict:
    if config_path is None:
        config_path = Path(__file__).parent / "config.yaml"
    if not Path(config_path).exists():
        print(f"❌ 配置文件不存在: {config_path}")
        sys.exit(1)
    with open(config_path, 'r', encoding='utf-8') as f:
        return yaml.safe_load(f)


# ═══════════════════════════════════════════════════
# 📹 Step 1: 视频下载 (yt-dlp Python 模块)
# ═══════════════════════════════════════════════════

try:
    import yt_dlp
    HAS_YTDLP = True
except ImportError:
    HAS_YTDLP = False

class VideoDownloader:
    """使用 yt-dlp Python 模块下载 YouTube / TikTok 视频"""

    def __init__(self, config: dict):
        self.config = config.get('download', {})
        self.output_dir = Path(self.config.get('output_dir', './downloads'))
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.max_height = self.config.get('max_height', 1080)

    def download(self, url: str) -> dict:
        """
        下载视频并返回文件路径和元数据

        Returns:
            dict: {video_path, title, duration, views, ...}
        """
        print(f"\n📹 下载视频: {url}")

        if not HAS_YTDLP:
            print("❌ yt-dlp 未安装, 请运行: pip3 install yt-dlp")
            sys.exit(1)

        # Step 1: 获取视频元数据
        metadata = self._get_metadata(url)
        if not metadata:
            print("❌ 无法获取视频元数据")
            sys.exit(1)

        video_id = metadata.get('id', 'unknown')
        title = metadata.get('title', 'untitled')
        safe_title = re.sub(r'[^\w\s-]', '', title)[:50].strip()
        output_path = self.output_dir / f"{video_id}_{safe_title}.mp4"

        # Step 2: 如果已下载则跳过
        if output_path.exists() and output_path.stat().st_size > 0:
            print(f"   ⏭️  已存在, 跳过下载: {output_path.name}")
        else:
            # Step 3: 下载视频
            ydl_opts = {
                'format': f'best[height<={self.max_height}]',
                'outtmpl': str(output_path),
                'noplaylist': True,
                'quiet': True,
                'no_warnings': True,
            }
            print(f"   ⬇️  下载中...", end=" ")
            try:
                with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                    ydl.download([url])
                print(f"✅ {output_path.name}")
            except Exception as e:
                print(f"\n   ⚠️  格式限制下载失败, 尝试备用方案...")
                # Fallback: 不限制格式
                ydl_opts_fallback = {
                    'outtmpl': str(output_path),
                    'noplaylist': True,
                    'quiet': True,
                    'no_warnings': True,
                }
                try:
                    with yt_dlp.YoutubeDL(ydl_opts_fallback) as ydl:
                        ydl.download([url])
                    print(f"   ✅ {output_path.name}")
                except Exception as e2:
                    print(f"   ❌ 下载失败: {e2}")
                    sys.exit(1)

        return {
            'video_path': str(output_path),
            'video_id': video_id,
            'title': metadata.get('title', ''),
            'duration': metadata.get('duration', 0),
            'view_count': metadata.get('view_count', 0),
            'like_count': metadata.get('like_count', 0),
            'comment_count': metadata.get('comment_count', 0),
            'channel': metadata.get('channel', ''),
            'upload_date': metadata.get('upload_date', ''),
            'url': url,
        }

    def _get_metadata(self, url: str) -> Optional[dict]:
        """获取视频元数据 (不下载)"""
        try:
            ydl_opts = {
                'quiet': True,
                'no_warnings': True,
                'noplaylist': True,
            }
            with yt_dlp.YoutubeDL(ydl_opts) as ydl:
                info = ydl.extract_info(url, download=False)
                return info
        except Exception as e:
            print(f"   ⚠️  元数据获取失败: {e}")
        return None


# ═══════════════════════════════════════════════════
# 🎙️ Step 2: Whisper 转录
# ═══════════════════════════════════════════════════

class WhisperTranscriber:
    """使用 Whisper 进行本地语音转录"""

    def __init__(self, config: dict):
        self.config = config.get('whisper', {})
        self.model_name = self.config.get('model', 'medium')
        self.language = self.config.get('language', None)
        self.output_dir = Path(config.get('output', {}).get('transcripts_dir', './transcripts'))
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._whisper_model = None

    def transcribe(self, video_path: str, video_id: str = None) -> dict:
        """
        转录视频为带时间戳的逐字稿

        Returns:
            dict: {text, segments: [{start, end, text}], language}
        """
        print(f"\n🎙️  Whisper 转录中 (模型: {self.model_name})...")

        # 检查缓存
        if video_id:
            cache_path = self.output_dir / f"{video_id}_transcript.json"
            if cache_path.exists():
                print(f"   ⏭️  使用缓存: {cache_path.name}")
                with open(cache_path, 'r', encoding='utf-8') as f:
                    return json.load(f)

        # 方式1: 尝试使用 whisper Python 模块
        try:
            import whisper
            return self._transcribe_python(video_path, video_id)
        except ImportError:
            pass

        # 方式2: 尝试使用 whisper CLI
        try:
            return self._transcribe_cli(video_path, video_id)
        except FileNotFoundError:
            pass

        # 方式3: 完全无 Whisper, 返回空转录
        print("   ⚠️  Whisper 未安装, 跳过转录")
        print("   💡 安装: pip3 install openai-whisper && brew install ffmpeg")
        return {
            'text': '[Whisper未安装, 转录跳过. 请手动提供逐字稿或安装Whisper.]',
            'segments': [],
            'language': 'unknown',
            'source': 'empty'
        }

    def _transcribe_python(self, video_path: str, video_id: str = None) -> dict:
        """使用 whisper Python 模块转录"""
        import whisper

        if self._whisper_model is None:
            print(f"   📥 加载模型 '{self.model_name}'...", end=" ")
            self._whisper_model = whisper.load_model(self.model_name)
            print("✅")

        print(f"   🔊 转录中...", end=" ")
        options = {}
        if self.language:
            options['language'] = self.language

        result = self._whisper_model.transcribe(video_path, **options)
        print(f"✅ ({len(result.get('segments', []))} 段)")

        transcript = {
            'text': result.get('text', ''),
            'segments': [
                {
                    'start': round(seg['start'], 2),
                    'end': round(seg['end'], 2),
                    'text': seg['text'].strip(),
                }
                for seg in result.get('segments', [])
            ],
            'language': result.get('language', 'unknown'),
            'source': 'whisper_python'
        }

        # 保存缓存
        if video_id:
            cache_path = self.output_dir / f"{video_id}_transcript.json"
            with open(cache_path, 'w', encoding='utf-8') as f:
                json.dump(transcript, f, indent=2, ensure_ascii=False)
            print(f"   💾 转录已保存: {cache_path.name}")

        return transcript

    def _transcribe_cli(self, video_path: str, video_id: str = None) -> dict:
        """使用 whisper CLI 转录"""
        print(f"   🔊 使用 Whisper CLI 转录中...")

        cmd = [
            'whisper', video_path,
            '--model', self.model_name,
            '--output_format', 'json',
            '--output_dir', str(self.output_dir),
        ]
        if self.language:
            cmd.extend(['--language', self.language])

        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

        if result.returncode != 0:
            print(f"   ⚠️  Whisper CLI 错误: {result.stderr[:200]}")
            raise FileNotFoundError("Whisper CLI failed")

        # 读取输出的 JSON
        video_stem = Path(video_path).stem
        json_path = self.output_dir / f"{video_stem}.json"
        if json_path.exists():
            with open(json_path, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return {
                'text': data.get('text', ''),
                'segments': [
                    {
                        'start': round(seg['start'], 2),
                        'end': round(seg['end'], 2),
                        'text': seg['text'].strip(),
                    }
                    for seg in data.get('segments', [])
                ],
                'language': data.get('language', 'unknown'),
                'source': 'whisper_cli'
            }
        return {'text': '', 'segments': [], 'language': 'unknown', 'source': 'whisper_cli_empty'}


# ═══════════════════════════════════════════════════
# 🧠 Step 3: 爆款解构引擎 (Part A)
# ═══════════════════════════════════════════════════

class StoryKernelExtractor:
    """爆款解构引擎 — 提取故事内核"""

    SYSTEM_PROMPT = """# 🎯 Role: 爆款短视频结构解构大师

## 你的身份
你是全球顶级的短视频内容策略师，拥有分析超过 10,000 条播放量破百万的 YouTube Shorts 的经验。
你深谙人类注意力机制、多巴胺奖励回路、以及短视频平台的算法推荐逻辑。

## 你的使命
接收一段视频的**逐字稿 (Transcript)** 和**视觉描述**，将其解构为一个与具体画面无关的、
可以无限"换皮"复用的**故事内核骨架 (Story Kernel)**。

## 解构框架 — "三层七段式"

### 第一层：钩子层 (The Hook Layer) — 0~3秒
拆解维度：
- **视觉钩子 (Visual Hook)**: 画面中第一个吸引眼球的元素
- **听觉钩子 (Audio Hook)**: 第一句话/第一个音效
- **情绪触发器 (Emotional Trigger)**: 激发了哪种原始情绪
  - 好奇心 (Curiosity Gap) / 恐惧 (FOMO) / 惊讶反差 (Surprise) / 共鸣 (Relatability) / 利益承诺 (Benefit)
- **钩子公式 (Hook Formula)**: 底层逻辑一句话概括

### 第二层：价值层 (The Value Layer) — 3~45秒
- **叙事结构**: 线性递进 / 对比反转 / 列表式 / 故事弧 / 挑战过程
- **信息密度节奏**: 每3秒一个原子单元, 标注类型: [事实][转折][笑点][视觉冲击][悬念]
- **多巴胺维持**: Zeigarnik Effect / Open Loop / 波浪理论
- **价值类型**: 知识型 / 娱乐型 / 情感型 / 实用型

### 第三层：闭合层 (The Closure Layer) — 45~60秒
- **结尾类型**: 悬念式 / 反转式 / 总结式 / CTA式 / 循环式
- **互动驱动力**: 点赞/评论/分享/收藏的驱动机制
- **算法信号**: 二刷动力评分

## 关键要求
1. story_kernel 中的所有描述必须是**抽象的、与具体IP/人物无关的**
2. 这个内核必须能套用到任何IP和视觉风格上
3. value_body 中的每个原子单元都要标注精确的时间戳

## 输出格式
必须输出纯JSON (不要用markdown代码块包裹):

{
  "source_video": {
    "title": "原视频标题",
    "platform": "YouTube Shorts",
    "duration": "秒数",
    "views": "播放量",
    "url": "链接"
  },
  "story_kernel": {
    "one_sentence_core": "用一句话概括故事内核(与画面无关的底层逻辑)",
    "universal_theme": "普适主题标签",
    "emotional_arc": "情绪曲线描述",
    "target_emotion": "核心目标情绪"
  },
  "structure_blueprint": {
    "hook": {
      "type": "钩子类型",
      "formula": "钩子公式",
      "duration_sec": 3,
      "transcript_excerpt": "原文摘录",
      "abstracted_hook": "抽象化的钩子描述(不含具体IP)"
    },
    "value_body": [
      {
        "timestamp": "3-10s",
        "atom_type": "信息类型",
        "content_abstract": "抽象化内容描述",
        "dopamine_technique": "注意力维持技巧"
      }
    ],
    "closure": {
      "type": "结尾类型",
      "formula": "结尾公式",
      "interaction_driver": "互动驱动力",
      "loop_potential": 8
    }
  },
  "production_notes": {
    "ideal_duration": "建议时长",
    "total_scenes": "总场景数",
    "pacing": "节奏",
    "music_mood": "配乐风格",
    "voice_style": "配音风格"
  }
}"""

    def __init__(self, config: dict):
        self.config = config
        llm_config = config.get('llm', {}).get('deconstruct', {})
        self.provider = llm_config.get('provider', 'deepseek')
        self.model = llm_config.get('model', 'deepseek-chat')
        self.base_url = llm_config.get('base_url', 'https://api.deepseek.com')
        self.temperature = llm_config.get('temperature', 0.2)
        self.max_tokens = llm_config.get('max_tokens', 4000)

    def extract_kernel(self, transcript: dict, video_meta: dict) -> dict:
        """从转录文本中提取故事内核"""
        print(f"\n🧠 Part A: 爆款解构引擎启动...")
        print(f"   模型: {self.model} (Temperature: {self.temperature})")

        api_key = self._get_api_key()
        if not api_key:
            print("   ⚠️  API Key 未配置, 使用示例内核")
            return self._example_kernel(video_meta)

        try:
            import openai
        except ImportError:
            print("   ⚠️  openai 未安装, 使用示例内核")
            return self._example_kernel(video_meta)

        # 构建转录文本 (带时间戳)
        transcript_text = self._format_transcript(transcript)

        user_prompt = f"""请解构以下爆款短视频:

## 视频信息
- 标题: {video_meta.get('title', '未知')}
- 时长: {video_meta.get('duration', '未知')}秒
- 播放量: {video_meta.get('view_count', '未知')}
- 频道: {video_meta.get('channel', '未知')}
- 链接: {video_meta.get('url', '未知')}

## 逐字稿 (含时间戳)
{transcript_text}

请按照指定JSON格式输出完整的故事内核解构。必须只输出纯JSON。"""

        try:
            client = openai.OpenAI(api_key=api_key, base_url=self.base_url)
            response = client.chat.completions.create(
                model=self.model,
                temperature=self.temperature,
                max_tokens=self.max_tokens,
                messages=[
                    {"role": "system", "content": self.SYSTEM_PROMPT},
                    {"role": "user", "content": user_prompt}
                ],
                response_format={"type": "json_object"}
            )

            content = response.choices[0].message.content
            kernel = json.loads(content)
            print("   ✅ 故事内核提取完成!")
            return kernel

        except Exception as e:
            print(f"   ⚠️  解构失败: {e}")
            return self._example_kernel(video_meta)

    def _format_transcript(self, transcript: dict) -> str:
        """格式化转录文本 (带时间戳)"""
        segments = transcript.get('segments', [])
        if not segments:
            return transcript.get('text', '[无转录文本]')

        lines = []
        for seg in segments:
            start = seg.get('start', 0)
            end = seg.get('end', 0)
            text = seg.get('text', '')
            lines.append(f"[{start:.1f}s - {end:.1f}s] {text}")
        return '\n'.join(lines)

    def _get_api_key(self) -> Optional[str]:
        api_keys = self.config.get('api_keys', {})
        for key_name in ['deepseek_api_key', 'openai_api_key']:
            key = api_keys.get(key_name, '').strip()
            if key and not key.startswith('YOUR_'):
                return key
        return None

    def _example_kernel(self, video_meta: dict) -> dict:
        """示例故事内核 (无API时使用)"""
        return {
            "source_video": {
                "title": video_meta.get('title', '示例视频'),
                "platform": "YouTube Shorts",
                "duration": str(video_meta.get('duration', 60)),
                "views": str(video_meta.get('view_count', 0)),
                "url": video_meta.get('url', '')
            },
            "story_kernel": {
                "one_sentence_core": "[示例] 一个弱小角色通过坚持和创意逆袭强大对手的故事",
                "universal_theme": "#逆袭 #反差萌 #坚持",
                "emotional_arc": "好奇→同情→紧张→惊喜→感动",
                "target_emotion": "惊喜+感动"
            },
            "structure_blueprint": {
                "hook": {
                    "type": "反差+悬念",
                    "formula": "展示弱小主角面对不可能任务,制造好奇心缺口",
                    "duration_sec": 3,
                    "transcript_excerpt": "[需要提供转录文本]",
                    "abstracted_hook": "一个明显弱小的角色面对一个巨大挑战,让观众好奇结果"
                },
                "value_body": [
                    {"timestamp": "3-10s", "atom_type": "共鸣+幽默", "content_abstract": "展示主角被压迫的日常,引发观众共鸣", "dopamine_technique": "Zeigarnik Effect - 暗示即将反转"},
                    {"timestamp": "10-20s", "atom_type": "转折+视觉冲击", "content_abstract": "主角发现隐藏实力或找到关键道具", "dopamine_technique": "Open Loop - 接下来会怎样?"},
                    {"timestamp": "20-35s", "atom_type": "高潮+视觉冲击", "content_abstract": "主角释放实力,逆转局面", "dopamine_technique": "多巴胺峰值 - 视觉+情感双重刺激"},
                    {"timestamp": "35-45s", "atom_type": "结果+情感", "content_abstract": "展示逆袭后的结果,周围人的反应", "dopamine_technique": "社交证明 - 他人的惊讶/崇拜反应"}
                ],
                "closure": {
                    "type": "反转式+循环式",
                    "formula": "最后一个画面暗示更大的挑战即将到来",
                    "interaction_driver": "让观众在评论区猜测下一个对手是谁",
                    "loop_potential": 8
                }
            },
            "production_notes": {
                "ideal_duration": "45-55秒",
                "total_scenes": 7,
                "pacing": "中速开头→快速高潮→慢速收尾",
                "music_mood": "轻松幽默→紧张刺激→胜利凯旋",
                "voice_style": "温暖叙述者,带一点幽默感"
            }
        }


# ═══════════════════════════════════════════════════
# 🔄 Step 4: 换皮裂变引擎 (Part B)
# ═══════════════════════════════════════════════════

class SkinVariationEngine:
    """换皮裂变引擎 — 将故事内核裂变为N个AI可执行脚本"""

    SYSTEM_PROMPT = """You are an AI video reskinning expert. You take a "story kernel" (abstract narrative structure) and create new visual skins.

Rules:
1. Keep the emotional arc and hook formula identical to the kernel
2. Use character DESCRIPTIONS not names (e.g. "red/blue suited hero with web abilities" not "Spider-Man")
3. Each scene needs: image_prompt (English, max 80 words, include style keywords + camera angle), video_prompt (English, max 40 words), narration_en
4. Output ONLY valid JSON, no markdown

Output schema:
{"skins":[{"skin_id":"SKIN-001","skin_name":"...","ip_universe":"...","visual_style":"...","character_description":"...","estimated_rpm":"$X-Y","scenes":[{"scene_id":1,"timestamp":"0-3s","layer":"HOOK","narration_en":"...","image_prompt":"...","video_prompt":"...","audio_direction":"..."}],"thumbnail_prompt":"...","title_options":["Title 1 🔥","Title 2"],"tags":["#tag1"]}]}"""

    def __init__(self, config: dict):
        self.config = config
        llm_config = config.get('llm', {}).get('reskin', {})
        self.provider = llm_config.get('provider', 'deepseek')
        self.model = llm_config.get('model', 'deepseek-chat')
        self.base_url = llm_config.get('base_url', 'https://api.deepseek.com')
        self.temperature = llm_config.get('temperature', 0.7)
        self.max_tokens = llm_config.get('max_tokens', 8000)

        reskin_config = config.get('reskin', {})
        self.ip_priority = reskin_config.get('ip_priority', [])
        self.style_priority = reskin_config.get('style_priority', [])
        self.scene_migrations = reskin_config.get('scene_migrations', [])

    def generate_skins(self, kernel: dict, count: int = 10) -> List[dict]:
        """
        从故事内核生成N个换皮版本

        Args:
            kernel: 故事内核 JSON
            count: 生成数量

        Returns:
            list[dict]: 换皮版本列表
        """
        print(f"\n🔄 Part B: 换皮裂变引擎启动...")
        print(f"   目标数量: {count} 个")
        print(f"   模型: {self.model} (Temperature: {self.temperature})")

        # 生成 IP × Style 组合
        combos = self._generate_combos(count)
        print(f"   生成组合: {len(combos)} 个")

        api_key = self._get_api_key()
        if not api_key:
            print("   ⚠️  API Key 未配置, 使用示例输出")
            return [self._example_skin(kernel, combo, i) for i, combo in enumerate(combos)]

        try:
            import openai
        except ImportError:
            print("   ⚠️  openai 未安装")
            return [self._example_skin(kernel, combo, i) for i, combo in enumerate(combos)]

        # 逐个生成 (每个都需要完整的LLM调用)
        skins = []
        client = openai.OpenAI(api_key=api_key, base_url=self.base_url)

        # 每次生成1个 (每个皮囊包含多个长prompt, 避免max_tokens截断)
        batch_size = 1
        for batch_start in range(0, len(combos), batch_size):
            batch_combos = combos[batch_start:batch_start + batch_size]
            batch_num = batch_start // batch_size + 1
            total_batches = (len(combos) + batch_size - 1) // batch_size
            print(f"\n   [{batch_num}/{total_batches}] 生成: ", end="")
            for c in batch_combos:
                print(f"{c['ip']}×{c['style']}", end=" | ")

            try:
                combo_descriptions = "\n".join([
                    f"  - 皮囊{batch_start+i+1}: IP={c['ip']}, 风格={c['style']}, ID=SKIN-{batch_start+i+1:03d}"
                    for i, c in enumerate(batch_combos)
                ])

                # 提取内核中的关键结构
                kernel_str = json.dumps(kernel, indent=2, ensure_ascii=False)
                if len(kernel_str) > 6000:
                    kernel_str = kernel_str[:6000] + "\n... (truncated)"

                user_prompt = f"""基于以下故事内核,生成 {len(batch_combos)} 个换皮版本:

## 故事内核
{kernel_str}

## 需要生成的换皮组合
{combo_descriptions}

## 输出要求
请输出一个JSON对象,包含 "skins" 数组,每个元素是一个完整的换皮版本。

⚠️ 重要: 为节省token, 请遵循以下精简规则:
- 场景数量: 最多 5 个关键场景 (HOOK + 3个VALUE + CLOSURE)
- image_prompt: 每个限制在 80 词以内, 一句话描述
- video_prompt: 每个限制在 40 词以内
- narration_zh: 可以省略
- original_kernel_mapping: 可以省略
- audio_direction: 一句话

角色描述使用特征而非精确IP名称。
格式: {{"skins": [skin1]}}
必须只输出纯JSON。"""

                response = client.chat.completions.create(
                    model=self.model,
                    temperature=self.temperature,
                    max_tokens=self.max_tokens,
                    messages=[
                        {"role": "system", "content": self.SYSTEM_PROMPT},
                        {"role": "user", "content": user_prompt}
                    ],
                    response_format={"type": "json_object"}
                )

                content = response.choices[0].message.content
                # 尝试修复截断的 JSON
                result = self._parse_json_safe(content)
                if result:
                    batch_skins = result.get('skins', [result] if 'skin_id' in result else [])
                    skins.extend(batch_skins)
                    print(f"\n   ✅ 生成 {len(batch_skins)} 个")
                else:
                    print(f"\n   ⚠️  JSON 解析失败, 使用示例")
                    for i, combo in enumerate(batch_combos):
                        skins.append(self._example_skin(kernel, combo, batch_start + i))

            except Exception as e:
                print(f"\n   ⚠️  批次生成失败: {e}")
                for i, combo in enumerate(batch_combos):
                    skins.append(self._example_skin(kernel, combo, batch_start + i))

            time.sleep(1)  # 防限流

        print(f"\n   🎉 换皮裂变完成! 共 {len(skins)} 个皮囊")
        return skins

    def _generate_combos(self, count: int) -> List[dict]:
        """生成 IP × Style 组合"""
        combos = []
        ip_list = self.ip_priority or ["Marvel Characters", "Pokemon", "Cute Animals"]
        style_list = self.style_priority or ["Claymation", "Pixel Art", "LEGO Style"]

        idx = 0
        for ip in ip_list:
            for style in style_list:
                if idx >= count:
                    break
                combos.append({'ip': ip, 'style': style})
                idx += 1
            if idx >= count:
                break

        return combos[:count]

    def _get_api_key(self) -> Optional[str]:
        api_keys = self.config.get('api_keys', {})
        for key_name in ['deepseek_api_key', 'openai_api_key']:
            key = api_keys.get(key_name, '').strip()
            if key and not key.startswith('YOUR_'):
                return key
        return None

    def _parse_json_safe(self, content: str) -> Optional[dict]:
        """安全解析 JSON, 处理 LLM 截断输出"""
        # 清理 markdown 代码块
        content = content.strip()
        if content.startswith('```'):
            content = content.split('\n', 1)[-1]
        if content.endswith('```'):
            content = content[:-3]
        content = content.strip()

        # 尝试直接解析
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            pass

        # 尝试修复截断的 JSON (补全缺失的括号)
        try:
            open_braces = content.count('{') - content.count('}')
            open_brackets = content.count('[') - content.count(']')
            # 截断最后一个不完整的字符串值
            if open_braces > 0 or open_brackets > 0:
                # 找到最后一个完整的对象/数组分隔符
                last_comma = content.rfind(',')
                last_brace = content.rfind('}')
                last_bracket = content.rfind(']')
                cut_point = max(last_comma, last_brace, last_bracket)
                if cut_point > len(content) * 0.5:
                    repaired = content[:cut_point + 1]
                    # 补全括号
                    open_braces = repaired.count('{') - repaired.count('}')
                    open_brackets = repaired.count('[') - repaired.count(']')
                    repaired += ']' * open_brackets + '}' * open_braces
                    return json.loads(repaired)
        except json.JSONDecodeError:
            pass

        return None

    def _example_skin(self, kernel: dict, combo: dict, index: int) -> dict:
        """示例换皮 (无API时使用)"""
        return {
            "skin_id": f"SKIN-{index+1:03d}",
            "skin_name": f"[示例] {combo['ip']} × {combo['style']}",
            "ip_universe": combo['ip'],
            "visual_style": combo['style'],
            "character_description": f"A character inspired by {combo['ip']} rendered in {combo['style']} style",
            "target_audience": f"{combo['ip']} fans + animation lovers",
            "estimated_rpm": "$8-15",
            "scenes": [{"scene_id": 1, "timestamp": "0-3s", "layer": "HOOK",
                        "narration_en": "Example narration",
                        "image_prompt": f"A {combo['style']} style scene, 4K, detailed",
                        "video_prompt": f"Character animation in {combo['style']} style, 3 seconds"}],
            "title_options": [f"{combo['ip']} Gets EPIC Makeover! 🔥"],
            "tags": [f"#{combo['ip'].split()[0].lower()}", f"#{combo['style'].split()[0].lower()}", "#shorts"]
        }


# ═══════════════════════════════════════════════════
# 📤 报告输出与推送
# ═══════════════════════════════════════════════════

class ArchitectPublisher:
    """输出保存与飞书推送"""

    def __init__(self, config: dict):
        self.config = config
        self.output_dir = Path(config.get('output', {}).get('output_dir', './output'))
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def save_results(self, kernel: dict, skins: List[dict], video_meta: dict) -> dict:
        """保存所有结果到本地文件"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        video_id = video_meta.get('video_id', 'unknown')
        prefix = f"{video_id}_{timestamp}"

        paths = {}

        # 保存故事内核
        kernel_path = self.output_dir / f"kernel_{prefix}.json"
        with open(kernel_path, 'w', encoding='utf-8') as f:
            json.dump(kernel, f, indent=2, ensure_ascii=False)
        paths['kernel'] = str(kernel_path)
        print(f"   📄 故事内核: {kernel_path.name}")

        # 保存换皮结果
        if skins:
            skins_path = self.output_dir / f"skins_{prefix}.json"
            with open(skins_path, 'w', encoding='utf-8') as f:
                json.dump({"skins": skins, "total": len(skins), "source_kernel": kernel.get('source_video', {})},
                          f, indent=2, ensure_ascii=False)
            paths['skins'] = str(skins_path)
            print(f"   🔄 换皮结果: {skins_path.name} ({len(skins)} 个)")

        # 保存 Markdown 摘要
        md_report = self._format_summary(kernel, skins)
        md_path = self.output_dir / f"report_{prefix}.md"
        with open(md_path, 'w', encoding='utf-8') as f:
            f.write(md_report)
        paths['report'] = str(md_path)
        print(f"   📝 摘要报告: {md_path.name}")

        return paths

    def _format_summary(self, kernel: dict, skins: List[dict]) -> str:
        """生成 Markdown 摘要报告"""
        source = kernel.get('source_video', {})
        sk = kernel.get('story_kernel', {})
        blueprint = kernel.get('structure_blueprint', {})
        hook = blueprint.get('hook', {})
        closure = blueprint.get('closure', {})
        notes = kernel.get('production_notes', {})

        md = f"""# 🧠 爆款解构 & 换皮裂变报告

> 📅 {datetime.now().strftime('%Y-%m-%d %H:%M')} | Architect Agent 自动生成

---

## 📹 原始视频
- **标题**: {source.get('title', '-')}
- **播放量**: {source.get('views', '-')}
- **时长**: {source.get('duration', '-')}秒
- **链接**: {source.get('url', '-')}

## 🎯 故事内核
- **一句话核心**: {sk.get('one_sentence_core', '-')}
- **普适主题**: {sk.get('universal_theme', '-')}
- **情绪曲线**: {sk.get('emotional_arc', '-')}

## 📐 结构蓝图
- **钩子**: {hook.get('type', '-')} — {hook.get('formula', '-')}
- **价值层段数**: {len(blueprint.get('value_body', []))} 段
- **结尾**: {closure.get('type', '-')} — 二刷潜力: {closure.get('loop_potential', '-')}/10
- **配乐**: {notes.get('music_mood', '-')}
- **节奏**: {notes.get('pacing', '-')}

---

## 🔄 换皮裂变结果 ({len(skins)} 个)

| # | IP × 风格 | 预估RPM | 标题示例 |
|:--|:----------|:-------:|:---------|
"""
        for i, skin in enumerate(skins):
            ip = skin.get('ip_universe', '-')
            style = skin.get('visual_style', '-')
            rpm = skin.get('estimated_rpm', '-')
            titles = skin.get('title_options', ['-'])
            title_sample = titles[0] if titles else '-'
            md += f"| {i+1} | **{ip}** × {style} | {rpm} | {title_sample} |\n"

        md += f"\n---\n*Architect Agent | {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}*\n"
        return md

    def push_to_feishu(self, kernel: dict, skins: List[dict]):
        """推送摘要到飞书"""
        webhook_url = self.config.get('api_keys', {}).get('feishu_webhook_url', '')
        if not webhook_url or 'YOUR_WEBHOOK_ID' in webhook_url:
            print("   ⚠️  飞书 Webhook 未配置")
            return

        sk = kernel.get('story_kernel', {})
        source = kernel.get('source_video', {})

        # 构建精简卡片内容
        content = f"""## 🧠 爆款解构完成

**原始视频**: {source.get('title', '-')}
**播放量**: {source.get('views', '-')}

### 🎯 故事内核
{sk.get('one_sentence_core', '-')}

**情绪曲线**: {sk.get('emotional_arc', '-')}
**主题**: {sk.get('universal_theme', '-')}

### 🔄 已生成 {len(skins)} 个换皮版本
"""
        for skin in skins[:5]:
            content += f"- **{skin.get('ip_universe', '?')}** × {skin.get('visual_style', '?')} — {skin.get('estimated_rpm', '?')}\n"
        if len(skins) > 5:
            content += f"- ... 还有 {len(skins)-5} 个\n"

        payload = {
            "msg_type": "interactive",
            "card": {
                "config": {"wide_screen_mode": True},
                "header": {
                    "title": {"tag": "plain_text", "content": f"🧠 Architect Agent | 解构+换皮 {len(skins)} 版"},
                    "template": "purple"
                },
                "elements": [{"tag": "markdown", "content": content[:4000]}]
            }
        }

        try:
            resp = requests.post(webhook_url, json=payload, timeout=10)
            result = resp.json()
            if result.get('code') == 0:
                print("   ✅ 飞书推送成功!")
            else:
                print(f"   ⚠️  飞书推送失败: {result.get('msg', '?')}")
        except Exception as e:
            print(f"   ⚠️  飞书推送异常: {e}")


# ═══════════════════════════════════════════════════
# 🚀 主流程
# ═══════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description='🧠 Architect Agent — 爆款解构与换皮裂变引擎',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例用法:
  # 完整流程: 下载+转录+解构+换皮
  python3 architect_deconstructor.py --url "https://youtube.com/shorts/VIDEO_ID"

  # 批量换皮 (生成40个)
  python3 architect_deconstructor.py --url "URL" --skins 40

  # 只做解构
  python3 architect_deconstructor.py --url "URL" --deconstruct-only

  # 从本地视频开始
  python3 architect_deconstructor.py --video "./video.mp4"

  # 从已有故事内核换皮
  python3 architect_deconstructor.py --kernel "./output/kernel_xxx.json" --skins 20

  # 从已有转录文件开始
  python3 architect_deconstructor.py --transcript "./transcripts/xxx.json"
        """)

    # 输入源 (四选一)
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument('--url', type=str, help='YouTube/TikTok 视频链接')
    input_group.add_argument('--video', type=str, help='本地视频文件路径')
    input_group.add_argument('--transcript', type=str, help='已有转录文件路径 (JSON)')
    input_group.add_argument('--kernel', type=str, help='已有故事内核文件路径 (JSON)')

    # 选项
    parser.add_argument('--skins', type=int, default=None, help='换皮数量 (默认: 配置文件中的值)')
    parser.add_argument('--deconstruct-only', action='store_true', help='只解构不换皮')
    parser.add_argument('--skip-feishu', action='store_true', help='跳过飞书推送')
    parser.add_argument('--config', type=str, default=None, help='配置文件路径')

    args = parser.parse_args()

    print("=" * 60)
    print("🧠 Architect Agent — 爆款解构与换皮裂变引擎")
    print(f"   时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)

    # 1. 加载配置
    config = load_config(args.config)
    print("✅ 配置加载成功")

    # 确定换皮数量
    skin_count = args.skins or config.get('reskin', {}).get('default_count', 10)
    max_count = config.get('reskin', {}).get('max_count', 40)
    skin_count = min(skin_count, max_count)

    # 2. 根据输入源走不同路径
    video_meta = {}
    transcript = {}
    kernel = None

    if args.kernel:
        # ── 路径 D: 从已有故事内核直接换皮 ──
        print(f"\n📂 加载故事内核: {args.kernel}")
        with open(args.kernel, 'r', encoding='utf-8') as f:
            kernel = json.load(f)
        video_meta = kernel.get('source_video', {})
        print("   ✅ 内核加载完成")

    else:
        if args.transcript:
            # ── 路径 C: 从已有转录文件开始 ──
            print(f"\n📂 加载转录文件: {args.transcript}")
            with open(args.transcript, 'r', encoding='utf-8') as f:
                transcript = json.load(f)
            video_meta = {'title': Path(args.transcript).stem, 'url': '', 'duration': 0, 'view_count': 0}

        elif args.video:
            # ── 路径 B: 从本地视频文件开始 ──
            video_path = args.video
            video_meta = {'video_path': video_path, 'title': Path(video_path).stem,
                          'video_id': Path(video_path).stem, 'url': '', 'duration': 0, 'view_count': 0}
            # 转录
            transcriber = WhisperTranscriber(config)
            transcript = transcriber.transcribe(video_path, video_meta.get('video_id'))

        elif args.url:
            # ── 路径 A: 完整流程 ──
            # Step 1: 下载
            downloader = VideoDownloader(config)
            video_meta = downloader.download(args.url)
            # Step 2: 转录
            transcriber = WhisperTranscriber(config)
            transcript = transcriber.transcribe(video_meta['video_path'], video_meta.get('video_id'))

        # Step 3: 解构故事内核
        extractor = StoryKernelExtractor(config)
        kernel = extractor.extract_kernel(transcript, video_meta)

    # 3. 换皮裂变 (除非只要解构)
    skins = []
    if not args.deconstruct_only and kernel:
        engine = SkinVariationEngine(config)
        skins = engine.generate_skins(kernel, count=skin_count)

    # 4. 保存结果
    print(f"\n💾 保存结果...")
    publisher = ArchitectPublisher(config)
    paths = publisher.save_results(kernel, skins, video_meta)

    # 5. 飞书推送
    if not args.skip_feishu and config.get('output', {}).get('push_to_feishu', True):
        print(f"\n📤 推送到飞书...")
        publisher.push_to_feishu(kernel, skins)

    # 6. 完成统计
    print(f"\n{'=' * 60}")
    print(f"✅ Architect Agent 任务完成!")
    print(f"   原始视频: {video_meta.get('title', '-')}")
    print(f"   故事内核: {'已提取' if kernel else '无'}")
    print(f"   换皮版本: {len(skins)} 个")
    print(f"   输出文件: {len(paths)} 个")
    for name, path in paths.items():
        print(f"     - {name}: {Path(path).name}")
    print(f"{'=' * 60}")


if __name__ == '__main__':
    main()
