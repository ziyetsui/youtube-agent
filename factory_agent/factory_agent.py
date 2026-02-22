#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🏭 Factory Agent — 视频生产流水线 (Text-to-Video 精简版)
=========================================================
4 步流水线:
  Step 1: SkinReader       — 读取 skins JSON
  Step 2: VideoGenerator   — video_prompt → Kie.ai Sora 2 (text-to-video)
  Step 3: VideoAssembler   — 单场景视频 / FFmpeg 拼接所有场景
  Step 4: ResultSaver      — 按命名规范保存 + 写元数据 JSON

API (Kie.ai Sora 2 Pro Storyboard):
  创建任务: POST https://api.kie.ai/api/v1/jobs/createTask
  查询状态: GET  https://api.kie.ai/api/v1/jobs/recordInfo?taskId=xxx
  状态值: waiting / success / fail

使用方式:
  # 处理全部 skins
  python3 factory_agent.py --skins "../architect_agent/output/skins_xxx.json"

  # 只处理指定 skin (如 SKIN-002)
  python3 factory_agent.py --skins "skins_xxx.json" --skin-id SKIN-002

  # dry-run 模式 (不调 API，只打印)
  python3 factory_agent.py --skins "skins_xxx.json" --dry-run

  # 只处理指定场景
  python3 factory_agent.py --skins "skins_xxx.json" --skin-id SKIN-002 --scene-id 1

依赖:
  pip3 install requests pyyaml
  brew install ffmpeg
"""

import os
import sys
import json
import yaml
import time
import shutil
import argparse
import subprocess
import requests
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict


# ═══════════════════════════════════════════════════
# 📝 配置加载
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
# 🏷️ 本地图片上传工具
# ═══════════════════════════════════════════════════

def upload_local_image_to_tmpfiles(filepath: str) -> Optional[str]:
    import urllib3
    urllib3.disable_warnings()
    print(f"      📤 上传本地图片: {Path(filepath).name}...")
    url = "https://tmpfiles.org/api/v1/upload"
    try:
        with open(filepath, 'rb') as f:
            files = {'file': f}
            response = requests.post(url, files=files, timeout=60, verify=False)
            response.raise_for_status()
            data = response.json()
            if data.get('status') == 'success':
                dl_url = data['data']['url'].replace('tmpfiles.org/', 'tmpfiles.org/dl/')
                print(f"      ✅ 上传成功! URL: {dl_url}")
                return dl_url
    except Exception as e:
        print(f"      ❌ 上传本地图片失败: {e}")
    return None

def find_local_image_for_scene(scene_id: int) -> Optional[str]:
    input_dir = Path("input")
    if not input_dir.exists():
        return None
    for f in input_dir.iterdir():
        if f.is_file() and f.name.startswith(f"{scene_id}-") and f.suffix.lower() in [".png", ".jpg", ".jpeg"]:
            return str(f)
    return None

# ═══════════════════════════════════════════════════
# Step 1: SkinReader — 读取 skins JSON
# ═══════════════════════════════════════════════════


class SkinReader:
    """解析 Architect Agent 输出的 skins JSON"""

    def load(self, skins_path: str) -> Dict:
        path = Path(skins_path)
        if not path.exists():
            print(f"❌ 文件不存在: {skins_path}")
            sys.exit(1)
        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        count = len(data.get('skins', []))
        print(f"✅ 读取到 {count} 个皮囊")
        return data



# ═══════════════════════════════════════════════════
# Step 2A: KieImageGenerator — 生成参考图（传给 Sora storyboard 作为分镜输入）
# Kie.ai API: POST https://api.kie.ai/api/v1/jobs/createTask
# 注意: sora-2-pro-storyboard 实际必须传 image_urls，不传会返回 422 shots is empty
# ═══════════════════════════════════════════════════

class KieImageGenerator:
    """
    第一步: 用 Kie.ai Flux 2 Pro API 生成分镜参考图
    第二步: 把返回的图片 URL 传给 Sora 2 Pro Storyboard (必填)

    API: POST https://api.kie.ai/api/v1/jobs/createTask
    请求体:
      {
        "model": "flux-2/pro-text-to-image",
        "input": {
          "prompt": "...",
          "aspect_ratio": "9:16",
          "resolution": "1K"
        }
      }
    响应:
      {
        "code": 200,
        "data": { "taskId": "xxx" }
      }
    查询状态与 Sora一致: GET /api/v1/jobs/recordInfo?taskId=xxx
    成功后 resultJson.resultUrls[0] 就是图片 URL
    """

    CREATE_URL = "https://api.kie.ai/api/v1/jobs/createTask"
    QUERY_URL  = "https://api.kie.ai/api/v1/jobs/recordInfo"
    MODEL      = "flux-2/pro-text-to-image"

    def __init__(self, config: dict, dry_run: bool = False):
        self.dry_run = dry_run
        self.api_key = config.get('api_keys', {}).get('kie_api_key', '').strip()
        vid = config.get('video_generation', {})
        self.poll_interval = int(vid.get('poll_interval_sec', 15))
        self.max_polls = int(vid.get('max_poll_attempts', 40))

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def generate(self, image_prompt: str, scene_id: int) -> Optional[str]:
        """
        根据 image_prompt 生成参考图，返回图片 URL

        Returns:
            str: 图片公网 URL，失败返回 None
        """
        if self.dry_run:
            print(f"      [DRY-RUN] 🖼️  图像生成 场景{scene_id}: {image_prompt[:50]}...")
            return "https://placeholder.kie.ai/image.png"

        if not self.api_key:
            return None

        print(f"      🖼️  场景{scene_id}: 生成参考图...", end=" ")

        payload = {
            "model": self.MODEL,
            "input": {
                "prompt": image_prompt[:2000],
                "aspect_ratio": "9:16",
                "resolution": "1K"
            }
        }

        try:
            resp = requests.post(
                self.CREATE_URL,
                headers=self._headers(),
                json=payload,
                timeout=30,
            )
            result = resp.json()
        except Exception as e:
            print(f"\n         ⚠️  图像 API 请求失败: {e}")
            return None

        if result.get('code') != 200:
            print(f"\n         ⚠️  图像 API 错误 {result.get('code')}: {result.get('msg')}")
            return None

        task_id = result.get('data', {}).get('taskId')
        if not task_id:
            # 部分 API 直接返回 URL
            urls = result.get('data', {}).get('resultUrls', [])
            if urls:
                print(f"✅")
                return urls[0]
            print(f"\n         ⚠️  未得到 taskId")
            return None

        print(f"✅ taskId={task_id[:12]}...", end=" ")

        # 轮询直到图片生成完成
        return self._poll_image(task_id, scene_id)

    def _poll_image(self, task_id: str, scene_id: int) -> Optional[str]:
        print(f"\n      ⏳ 场景{scene_id}: 等待图像生成", end="", flush=True)
        for _ in range(self.max_polls):
            time.sleep(self.poll_interval)
            print(".", end="", flush=True)
            try:
                resp = requests.get(
                    self.QUERY_URL,
                    headers=self._headers(),
                    params={"taskId": task_id},
                    timeout=30,
                )
                resp_json = resp.json() or {}
                data = resp_json.get('data') or {}
                state = data.get('state', 'waiting')
            except Exception:
                continue

            if state == 'success':
                print(f" ✅")
                result_raw = data.get('resultJson', '{}')
                result_json = json.loads(result_raw) if isinstance(result_raw, str) else result_raw
                urls = result_json.get('resultUrls', [])
                return urls[0] if urls else None
            elif state == 'fail':
                print(f"\n         ❌ 图像生成失败")
                return None

        print(f"\n         ❌ 图像生成超时")
        return None


# ═══════════════════════════════════════════════════
# Step 2B: SoraVideoGenerator — 截图 URL → Sora 2 Pro Storyboard → 视频
# ═══════════════════════════════════════════════════

class SoraVideoGenerator:
    """
    第二步: 把图片 URL 传给 Sora 2 Pro Storyboard API

    必须传 image_urls！不传会返回 422 shots is empty。
    视频时长由 n_frames 控制: "10" / "15" / "25" 秒
    aspect_ratio = "portrait" → 9:16 竖屏 (YouTube Shorts)
    """

    CREATE_URL = "https://api.kie.ai/api/v1/jobs/createTask"
    QUERY_URL  = "https://api.kie.ai/api/v1/jobs/recordInfo"
    MODEL      = "sora-2-pro-storyboard"

    def __init__(self, config: dict, dry_run: bool = False):
        self.config = config
        self.dry_run = dry_run
        self.api_key = config.get('api_keys', {}).get('kie_api_key', '').strip()
        vid = config.get('video_generation', {})
        self.n_frames      = str(vid.get('default_n_frames', '15'))
        self.aspect_ratio  = vid.get('aspect_ratio', 'portrait')
        self.upload_method = vid.get('upload_method', 'oss')
        self.poll_interval = int(vid.get('poll_interval_sec', 15))
        self.max_polls     = int(vid.get('max_poll_attempts', 40))

    # ── 内部工具 ──────────────────────────────────

    def _headers(self) -> dict:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }

    def _n_frames_for_scene(self, timestamp: str) -> str:
        """根据场景时间戳估算合适的 n_frames"""
        try:
            # 例: "0-3s" → 3秒 → 用 "10"
            parts = timestamp.replace('s', '').split('-')
            duration = float(parts[1]) - float(parts[0])
            if duration <= 10:
                return "10"
            elif duration <= 20:
                return "15"
            else:
                return "25"
        except Exception:
            return self.n_frames

    # ── 核心接口 ──────────────────────────────────

    def generate(
        self,
        video_prompt: str,
        image_url: str,
        scene_id: int,
        output_dir: Path,
        timestamp: str = "",
    ) -> Optional[str]:
        """
        生成单个场景视频

        Args:
            video_prompt: skins JSON 中的 video_prompt 字段
            image_url:    本地图片上传后在 tmpfiles.org 的 URL (对于sora-2-pro-storyboard是必需或强烈推荐)
            scene_id:     场景序号（用于文件命名）
            output_dir:   场景视频输出目录
            timestamp:    时间戳字符串（用于自适应 n_frames）

        Returns:
            str: 本地 .mp4 路径，失败返回 None
        """
        output_path = output_dir / f"scene_{scene_id:02d}.mp4"
        n_frames = self._n_frames_for_scene(timestamp) if timestamp else self.n_frames

        if self.dry_run:
            print(f"      [DRY-RUN] 🎬 场景{scene_id} ({timestamp}): n_frames={n_frames}s")
            print(f"               prompt: {video_prompt[:80]}...")
            return None

        if not self.api_key or self.api_key.startswith('YOUR_'):
            print(f"      ❌ 场景{scene_id}: Kie.ai API Key 未配置")
            return None

        if not image_url:
            print(f"      ❌ 场景{scene_id}: 未提供 image_url, sora-2-pro-storyboard 必须传图片 URL！")
            return None

        # 构建请求体 (正确的sora-2-pro-storyboard Storyboard 格式)
        payload = {
            "model": self.MODEL,
            "input": {
                "n_frames": n_frames,
                "aspect_ratio": self.aspect_ratio,
                "upload_method": self.upload_method,
                "shots": [
                    {
                        "image_url": image_url,
                        "prompt": video_prompt,
                        "duration": int(n_frames)
                    }
                ]
            }
        }

        print(f"      🎬 场景{scene_id} ({timestamp}): 提交 Sora 2 任务 (n_frames={n_frames}s)...", end=" ")

        # ── Step A: 创建任务 ──
        try:
            resp = requests.post(
                self.CREATE_URL,
                headers=self._headers(),
                json=payload,
                timeout=30,
            )
            resp.raise_for_status()
            result = resp.json()
        except Exception as e:
            print(f"\n         ❌ 创建任务失败: {e}")
            return None

        if result.get('code') != 200:
            print(f"\n         ❌ API 错误 {result.get('code')}: {result.get('msg')}")
            return None

        task_id = result['data']['taskId']
        print(f"✅ taskId={task_id[:12]}...")

        # ── Step B: 轮询直到生成完成 ──
        video_url = self._poll(task_id, scene_id)
        if not video_url:
            return None

        # ── Step C: 下载视频文件 ──
        return self._download(video_url, output_path, scene_id)

    def _poll(self, task_id: str, scene_id: int) -> Optional[str]:
        """轮询任务状态，返回视频 URL"""
        print(f"      ⏳ 场景{scene_id}: 等待 Sora 2 生成", end="", flush=True)

        for attempt in range(self.max_polls):
            time.sleep(self.poll_interval)
            print(".", end="", flush=True)

            try:
                resp = requests.get(
                    self.QUERY_URL,
                    headers=self._headers(),
                    params={"taskId": task_id},
                    timeout=30,
                )
                data = resp.json().get('data', {})
            except Exception as e:
                continue  # 网络抖动，继续轮询

            state = data.get('state', 'waiting')

            if state == 'success':
                elapsed = (attempt + 1) * self.poll_interval
                print(f" ✅ ({elapsed}s)")
                result_raw = data.get('resultJson', '{}')
                result_json = json.loads(result_raw) if isinstance(result_raw, str) else result_raw
                urls = result_json.get('resultUrls', [])
                return urls[0] if urls else None

            elif state == 'fail':
                print(f"\n         ❌ Sora 生成失败: [{data.get('failCode')}] {data.get('failMsg')}")
                return None
            # else: waiting，继续

        print(f"\n         ❌ 超时 ({self.max_polls * self.poll_interval}s)")
        return None

    def _download(self, url: str, output_path: Path, scene_id: int) -> Optional[str]:
        """流式下载视频"""
        print(f"      ⬇️  场景{scene_id}: 下载中...", end=" ")
        try:
            resp = requests.get(url, stream=True, timeout=120)
            resp.raise_for_status()
            with open(output_path, 'wb') as f:
                for chunk in resp.iter_content(chunk_size=8192):
                    f.write(chunk)
            size_mb = output_path.stat().st_size / 1024 / 1024
            print(f"✅ {output_path.name} ({size_mb:.1f} MB)")
            return str(output_path)
        except Exception as e:
            print(f"❌ {e}")
            return None


# ═══════════════════════════════════════════════════
# Step 3: VideoAssembler — FFmpeg 拼接
# ═══════════════════════════════════════════════════

class VideoAssembler:
    """
    保存单个场景视频 + 用 FFmpeg 拼接所有场景为最终成片
    输出分辨率: 1080x1920 (9:16 竖屏)
    """

    def __init__(self, config: dict, dry_run: bool = False):
        self.dry_run = dry_run
        self.ffmpeg = config.get('ffmpeg', {})
        self.resolution = self.ffmpeg.get('output_resolution', '1080x1920')
        self.fps = self.ffmpeg.get('fps', 30)
        self.crf = self.ffmpeg.get('crf', 23)

    def check_ffmpeg(self) -> bool:
        try:
            subprocess.run(['ffmpeg', '-version'], capture_output=True, check=True)
            return True
        except (FileNotFoundError, subprocess.CalledProcessError):
            return False

    def assemble(self, scene_paths: List[str], output_path: Path) -> bool:
        """
        拼接所有场景视频 → output_path (final.mp4)

        - 如果只有 1 个场景，直接复制
        - 多个场景用 ffmpeg concat

        Returns:
            bool: 是否成功
        """
        valid = [p for p in scene_paths if p and Path(p).exists()]

        if not valid:
            print("   ❌ 没有可用的场景视频，跳过合成")
            return False

        if self.dry_run:
            print(f"   [DRY-RUN] 🎞️  会拼接 {len(valid)} 个场景 → {output_path.name}")
            return True

        print(f"\n   🎞️  FFmpeg 合成: {len(valid)} 个场景 → {output_path.name}")

        if len(valid) == 1:
            shutil.copy2(valid[0], output_path)
            self._print_size(output_path)
            return True

        # 生成 concat 列表
        concat_txt = output_path.parent / "_concat.txt"
        with open(concat_txt, 'w') as f:
            for p in valid:
                f.write(f"file '{Path(p).absolute()}'\n")

        cmd = [
            'ffmpeg', '-y',
            '-f', 'concat', '-safe', '0',
            '-i', str(concat_txt),
            '-vf', (
                f"scale={self.resolution}:force_original_aspect_ratio=decrease,"
                f"pad={self.resolution}:(ow-iw)/2:(oh-ih)/2"
            ),
            '-r', str(self.fps),
            '-c:v', 'libx264',
            '-c:a', 'aac',
            '-crf', str(self.crf),
            '-preset', 'fast',
            str(output_path),
        ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        concat_txt.unlink(missing_ok=True)

        if result.returncode == 0:
            self._print_size(output_path)
            return True
        else:
            print(f"   ❌ FFmpeg 失败: {result.stderr[-400:]}")
            return False

    def _print_size(self, path: Path):
        size_mb = path.stat().st_size / 1024 / 1024
        print(f"   ✅ 成片: {path.name} ({size_mb:.1f} MB)")


# ═══════════════════════════════════════════════════
# Step 4: ResultSaver — 保存 + metadata.json
# ═══════════════════════════════════════════════════

class ResultSaver:
    """
    输出目录结构:
    output/
      {source_id}_{skin_id}/
        scene_01.mp4
        scene_02.mp4
        ...
        final_{skin_id}.mp4     ← 最终成片
        metadata.json           ← 所有参数 (prompt/model/时间戳)
    """

    def __init__(self, config: dict):
        self.base_dir = Path(config.get('output', {}).get('base_dir', './output'))
        self.base_dir.mkdir(parents=True, exist_ok=True)
        self.feishu_url = config.get('api_keys', {}).get('feishu_webhook_url', '')
        self.push = config.get('output', {}).get('push_to_feishu', False)

    def make_skin_dir(self, source_id: str, skin_id: str) -> Path:
        d = self.base_dir / f"{source_id}_{skin_id}"
        d.mkdir(parents=True, exist_ok=True)
        return d

    def save_metadata(self, skin_dir: Path, skin: dict, scenes_log: List[dict]) -> Path:
        """写 metadata.json"""
        ok = sum(1 for s in scenes_log if s.get('status') == 'success')
        meta = {
            "generated_at": datetime.now().isoformat(),
            "model": SoraVideoGenerator.MODEL,
            "skin_id": skin.get('skin_id'),
            "skin_name": skin.get('skin_name'),
            "ip_universe": skin.get('ip_universe'),
            "visual_style": skin.get('visual_style'),
            "title_options": skin.get('title_options', []),
            "tags": skin.get('tags', []),
            "stats": {
                "total_scenes": len(scenes_log),
                "success": ok,
                "failed": len(scenes_log) - ok,
            },
            "scenes": scenes_log,
        }
        path = skin_dir / "metadata.json"
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(meta, f, indent=2, ensure_ascii=False)
        print(f"   💾 metadata.json → {path}")
        return path

    def notify_feishu(self, skin: dict, final_path: Path, stats: dict):
        if not self.push or not self.feishu_url:
            return
        ok = stats.get('success', 0)
        total = stats.get('total_scenes', 1)
        text = (
            f"🏭 Factory Agent 完成\n"
            f"皮囊: {skin.get('skin_name', skin.get('skin_id'))}\n"
            f"成片: {final_path.name}\n"
            f"场景: {ok}/{total} 成功\n"
            f"时间: {datetime.now().strftime('%H:%M:%S')}"
        )
        try:
            requests.post(self.feishu_url, json={"msg_type": "text", "content": {"text": text}}, timeout=10)
            print("   📬 飞书通知已发送")
        except Exception:
            pass


# ═══════════════════════════════════════════════════
# 🎯 主控制器
# ═══════════════════════════════════════════════════

class FactoryAgent:
    """4 步流水线主控制器"""

    def __init__(self, config: dict, dry_run: bool = False):
        self.dry_run = dry_run
        self.reader    = SkinReader()
        self.video_gen = SoraVideoGenerator(config, dry_run)  # 直接调用 Sora 2 生成视频
        self.assembler = VideoAssembler(config, dry_run)
        self.saver     = ResultSaver(config)

        if not dry_run and not self.assembler.check_ffmpeg():
            print("⚠️  FFmpeg 未安装，合成步骤会失败。安装: brew install ffmpeg")

    def run(self, skins_path: str, target_skin: str = None, target_scene: int = None):
        print(f"\n{'='*60}")
        print(f"🏭 Factory Agent 启动 ({'DRY-RUN' if self.dry_run else '生产模式'})")
        print(f"{'='*60}\n")

        data  = self.reader.load(skins_path)
        skins = data.get('skins', [])
        source_id = data.get('source_kernel', {}).get('title', 'unknown')[:20].replace(' ', '_')

        if target_skin:
            skins = [s for s in skins if s.get('skin_id') == target_skin]
            if not skins:
                print(f"❌ 找不到 skin_id={target_skin}")
                return

        total = len(skins)
        print(f"📋 待处理: {total} 个皮囊\n")

        for idx, skin in enumerate(skins, 1):
            skin_id = skin.get('skin_id', f'SKIN-{idx:03d}')
            print(f"{'─'*60}")
            print(f"[{idx}/{total}] 🎨 {skin.get('skin_name', skin_id)}")
            print(f"{'─'*60}")
            self._process(skin, source_id, target_scene)

        print(f"\n{'='*60}")
        print(f"✅ 全部完成！输出目录: {self.saver.base_dir}")
        print(f"{'='*60}")

    def _process(self, skin: dict, source_id: str, target_scene: int = None):
        skin_id = skin.get('skin_id', 'SKIN-000')
        scenes  = skin.get('scenes', [])

        if target_scene is not None:
            scenes = [s for s in scenes if s.get('scene_id') == target_scene]
            if not scenes:
                print(f"   ❌ 找不到 scene_id={target_scene}")
                return

        skin_dir = self.saver.make_skin_dir(source_id, skin_id)
        print(f"   📁 {skin_dir}")
        print(f"   📋 场景数: {len(scenes)}\n")

        prompt_cfg   = {}  # 可在 config 里扩展 global_suffix
        scene_paths  = []
        scenes_log   = []

        # ─── Step 2: 逐场景调用 Sora 2 ───────────────
        for scene in scenes:
            sid        = scene.get('scene_id', 0)
            layer      = scene.get('layer', 'VALUE')
            timestamp  = scene.get('timestamp', '')
            video_prompt = scene.get('video_prompt', '')
            narration    = scene.get('narration_en', '')

            # 拼接旁白到 prompt（让 Sora 2 理解语境）
            full_prompt = video_prompt
            if narration:
                full_prompt = f'Narration: "{narration}". {video_prompt}'

            print(f"   📍 场景 {sid:02d} [{layer}] {timestamp}")

            # 查找本地图片
            local_img_path = find_local_image_for_scene(sid)
            image_url = None
            if local_img_path:
                image_url = upload_local_image_to_tmpfiles(local_img_path)
            
            if not image_url:
                print(f"      ❌ 未找到场景 {sid} 的本地图片或上传失败，本场景将被跳过")
                video_path = None
            else:
                # 调用 Sora 2 生产视频
                video_path = self.video_gen.generate(
                    video_prompt=full_prompt,
                    image_url=image_url,
                    scene_id=sid,
                    output_dir=skin_dir,
                    timestamp=timestamp,
                )

            scene_paths.append(video_path)
            scenes_log.append({
                "scene_id":    sid,
                "layer":       layer,
                "timestamp":   timestamp,
                "video_prompt": full_prompt,
                "local_video": video_path,
                "status":      "success" if video_path else "failed",
            })

        # ─── Step 3: FFmpeg 合成 ─────────────────────
        final_path = skin_dir / f"final_{skin_id}.mp4"
        self.assembler.assemble(scene_paths, final_path)

        # ─── Step 4: 保存元数据 ──────────────────────
        stats = {
            "total_scenes": len(scenes_log),
            "success": sum(1 for s in scenes_log if s['status'] == 'success'),
        }
        self.saver.save_metadata(skin_dir, skin, scenes_log)
        self.saver.notify_feishu(skin, final_path, stats)


# ═══════════════════════════════════════════════════
# 🚀 CLI
# ═══════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(
        description='🏭 Factory Agent — Sora 2 Text-to-Video 流水线',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python3 factory_agent.py --skins "../architect_agent/output/skins_xxx.json" --dry-run
  python3 factory_agent.py --skins "skins_xxx.json" --skin-id SKIN-002
  python3 factory_agent.py --skins "skins_xxx.json" --skin-id SKIN-002 --scene-id 1
  python3 factory_agent.py --skins "skins_xxx.json"
        """
    )
    parser.add_argument('--skins',    required=True, help='skins JSON 路径')
    parser.add_argument('--skin-id',  default=None,  help='只处理指定 skin (如 SKIN-002)')
    parser.add_argument('--scene-id', type=int, default=None, help='只处理指定场景序号')
    parser.add_argument('--config',   default=None,  help='配置文件 (默认 ./config.yaml)')
    parser.add_argument('--dry-run',  action='store_true', help='不调 API，只打印计划')
    args = parser.parse_args()

    config = load_config(args.config)
    agent  = FactoryAgent(config, dry_run=args.dry_run)
    agent.run(
        skins_path   = args.skins,
        target_skin  = args.skin_id,
        target_scene = args.scene_id,
    )


if __name__ == '__main__':
    main()
