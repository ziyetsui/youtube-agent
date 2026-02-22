# 🧠 Architect Agent — 爆款解构与换皮裂变引擎

> **使命**: 将任意一个爆款视频，解构其"故事内核"，然后用 N 种不同的"视觉皮囊"重写为 AI 可执行的结构化脚本
> **输入**: YouTube/TikTok 链接 → **输出**: N 个完整的 AI 视频生产脚本 (含 image_prompt + video_prompt)

---

## 📁 文件清单

| 文件 | 用途 |
|:---|:---|
| `architect_deconstructor.py` | ⭐ 核心脚本 (Part A 解构 + Part B 换皮) |
| `config.yaml` | API 密钥 & 换皮配置 |
| `output/` | 生成的故事内核 + 换皮脚本 |
| `transcripts/` | Whisper 转录缓存 |
| `downloads/` | 视频下载缓存 |

---

## 🚀 使用方式

### 完整流程 (推荐)
```bash
# 输入一个爆款视频链接 → 自动下载、转录、解构、换皮
python3 architect_deconstructor.py --url "https://youtube.com/shorts/RmCW0dEK-u4"

# 指定换皮数量
python3 architect_deconstructor.py --url "URL" --skins 20

# 批量40个
python3 architect_deconstructor.py --url "URL" --skins 40
```

### 分步执行
```bash
# 只做解构 (不换皮)
python3 architect_deconstructor.py --url "URL" --deconstruct-only

# 从已有故事内核直接换皮
python3 architect_deconstructor.py --kernel "./output/kernel_xxx.json" --skins 40

# 从本地视频文件开始 (跳过下载)
python3 architect_deconstructor.py --video "./downloads/video.mp4"

# 从已有转录文件开始 (跳过下载+转录)
python3 architect_deconstructor.py --transcript "./transcripts/video.json"
```

---

## 📊 工作流架构

```
┌──────────────┐    ┌───────────────┐    ┌──────────────┐    ┌─────────────────┐
│  📹 输入      │ → │ 🎙️ Whisper    │ → │ 🧠 解构引擎   │ → │ 🔄 换皮裂变引擎  │
│  爆款视频链接  │    │ 转录为逐字稿   │    │ 提取故事内核  │    │ 生成N个Prompt   │
│  --url        │    │ (带时间戳)     │    │ Part A       │    │ Part B          │
└──────────────┘    └───────────────┘    └──────────────┘    └─────────────────┘
     yt-dlp              Whisper            DeepSeek            DeepSeek
   (自动下载)          (本地/CLI)          (T=0.2 精准)       (T=0.7 创意)
                                                │
                                                ▼
                                    ┌─────────────────────┐
                                    │  📤 输出             │
                                    │  • JSON 故事内核     │
                                    │  • JSON 换皮脚本×N  │
                                    │  • MD 摘要报告      │
                                    │  • 飞书推送         │
                                    └─────────────────────┘
```

---

## 🔧 依赖安装

```bash
# 核心 (必须)
pip3 install openai pyyaml requests

# 视频下载 (必须)
pip3 install yt-dlp

# 语音转录 (推荐, 无则跳过转录)
pip3 install openai-whisper
brew install ffmpeg
```

---

## 📝 输出示例

### 故事内核 (kernel_xxx.json)
```json
{
  "story_kernel": {
    "one_sentence_core": "一个弱小角色通过坚持和创意逆袭强大对手",
    "emotional_arc": "好奇→同情→紧张→惊喜→感动"
  },
  "structure_blueprint": {
    "hook": { "formula": "用反差萌+悬念制造好奇心缺口" },
    "value_body": [ ... 7个原子单元 ... ],
    "closure": { "loop_potential": 8 }
  }
}
```

### 换皮脚本 (skins_xxx.json) — 每个皮囊包含:
- 完整的英文旁白 (narration_en)
- 每个场景的 **image_prompt** (直接用于 Midjourney/FLUX)
- 每个场景的 **video_prompt** (直接用于 Runway/Kling)
- 缩略图 Prompt (thumbnail_prompt)
- 3 个标题选项 (含 Emoji + CTR 优化)
- 配乐和配音建议
