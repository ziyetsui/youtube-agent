# 🏭 YouTube 批量 AI 短视频 Multi-Agent 生产系统蓝图

> **系统代号**: Project Golden Sun (金阳计划)
> **目标**: 1人管理50账号，月产能 3000+ 视频，月营收 $50,000+
> **版本**: v1.0 | 2026-02-15

---

## 📐 系统总览架构

```
                    ┌─────────────────────────────────────────────────┐
                    │           🧠 指挥中心 (Command Center)           │
                    │         飞书多维表格 / Airtable                    │
                    │   ┌──────────┬──────────┬──────────┬──────────┐  │
                    │   │ 爆款内核  │ 40种皮囊  │ 视频链接  │ 发布状态  │  │
                    │   └──────────┴──────────┴──────────┴──────────┘  │
                    └────────────┬─────────────────┬───────────────────┘
                                │                 │
                    ┌───────────▼──────┐  ┌──────▼────────────┐
                    │  📡 Scout Agent  │  │  📊 Analytics Agent │
                    │  市场嗅探 Agent   │  │  数据回流 Agent     │
                    │  (每日自动运行)   │  │  (每日自动运行)     │
                    └───────────┬──────┘  └──────┬────────────┘
                                │                 │
                    ┌───────────▼──────────────────▼────────────┐
                    │         🏛️ Architect Agent               │
                    │         编剧与架构 Agent (核心大脑)         │
                    │    Whisper + Claude + 爆款解构引擎          │
                    └───────────────────┬──────────────────────┘
                                        │
                    ┌───────────────────▼──────────────────────┐
                    │         🏭 Factory Agent                 │
                    │         生产流水线 Agent (执行终端)         │
                    │  n8n + Midjourney + Runway + ElevenLabs   │
                    └───────────────────┬──────────────────────┘
                                        │
                    ┌───────────────────▼──────────────────────┐
                    │      📤 Distribution Agent               │
                    │      分发矩阵 Agent                       │
                    │  YouTube API + 定时发布 + A/B 测试         │
                    └──────────────────────────────────────────┘
```

---

## 🔵 Agent 1: 市场嗅探 Agent (The Scout Agent)

### 使命
> 每天早上8:00，自动推送一份《今日爆款皮囊分析报告》到飞书

### 工具集成
| 工具 | 用途 | API/方案 |
|:---|:---|:---|
| Google Trends API | 全球热度趋势监控 | `serpapi.com` / `pytrends` |
| YouTube Data API v3 | 短视频播放量突增检测 | 官方 API |
| TikTok Creative Center | 全球短视频趋势 | 网页抓取 / API |
| Ahrefs / SEMrush | 关键词搜索量破万监控 | API / Webhook |
| SocialBlade | 频道增长异常检测 | API |

### Agent 核心逻辑 (n8n 工作流)

```
┌──────────────┐    ┌───────────────┐    ┌──────────────┐    ┌─────────────┐
│  ⏰ 定时触发   │ -> │ 📡 多源数据抓取 │ -> │ 🧠 LLM 分析  │ -> │ 📋 飞书推送   │
│  每日 08:00   │    │ Trends+YT+TT │    │ 热度评分排名  │    │ 爆款报告     │
└──────────────┘    └───────────────┘    └──────────────┘    └─────────────┘
```

### 监控维度
```yaml
Scout_Config:
  # 一级关键词池 (IP类)
  ip_keywords:
    - Marvel, DC Comics, Spider-Man, Batman
    - Messi, Ronaldo, NBA, FIFA
    - Harry Potter, Star Wars, Pokemon
    - Disney, Pixar, Studio Ghibli
    - Taylor Swift, BTS, K-pop
    - Minecraft, Fortnite, GTA
  
  # 二级关键词池 (风格类)
  style_keywords:
    - Clay Animation, Claymation
    - Pixel Art, 8-bit
    - Chibi, Kawaii Style
    - Steampunk, Cyberpunk
    - Watercolor, Oil Painting
    - LEGO, Stop Motion
  
  # 监控规则
  rules:
    - "YT Short 24h 播放量 > 1M 且上升率 > 200%"
    - "Google Trends 关键词7日热度 > 75"
    - "TikTok 同类标签48h新增视频 > 500"
    - "Ahrefs 关键词月搜索量突破 10K"
  
  # 输出格式
  report_format:
    title: "🔥 今日爆款皮囊分析报告"
    fields:
      - rank: 热度排名
      - keyword: 关键词组合
      - trend_score: 热度评分 (0-100)
      - suggested_style: 建议视觉风格
      - reference_videos: 参考爆款视频链接 (Top 3)
      - competition_level: 竞争度 (低/中/高)
      - recommended_action: "立即执行 / 观察 / 放弃"
```

### 输出示例
```markdown
# 🔥 今日爆款皮囊分析报告 | 2026-02-15

## Top 5 推荐皮囊

| # | 关键词组合 | 热度 | 建议风格 | 竞争度 | 行动 |
|---|----------|------|---------|-------|------|
| 1 | Marvel × Claymation | 92 | 黏土风漫威超英 | 中 | 🟢 立即执行 |
| 2 | Messi × Pixel Art | 87 | 像素风梅西进球集锦 | 低 | 🟢 立即执行 |
| 3 | Pokemon × Watercolor | 84 | 水彩风宝可梦故事 | 低 | 🟢 立即执行 |
| 4 | Star Wars × LEGO | 78 | 乐高风星战场景 | 高 | 🟡 观察 |
| 5 | Taylor Swift × Chibi | 75 | Q版霉霉MV重现 | 中 | 🟡 观察 |

## 详细分析 - #1 Marvel × Claymation
- **参考爆款**: [链接1] 播放量 2.3M (48h), [链接2] 播放量 1.8M (72h)
- **核心吸引力**: 黏土材质+超英IP的"反差萌"，完播率高
- **建议角度**: 蜘蛛侠/死侍的日常搞笑场景 (非战斗)
- **配音建议**: 英文旁白 + 搞笑音效，RPM锁定 $12-18
```

---

## 🔴 Agent 2: 编剧与架构 Agent (The Architect Agent) — ⭐核心大脑

### 使命
> 将任意一个真人爆款视频，**解构其"故事内核"**，然后用 40 种不同的"视觉皮囊"重写为 AI 可执行的结构化脚本

### 工作流程

```
┌──────────────┐    ┌───────────────┐    ┌──────────────┐    ┌─────────────────┐
│  📹 输入      │ -> │ 🎙️ Whisper    │ -> │ 🧠 解构引擎   │ -> │ 🔄 换皮裂变引擎  │
│  爆款视频链接  │    │ 转录为逐字稿   │    │ 提取故事内核  │    │ 生成40个Prompt  │
└──────────────┘    └───────────────┘    └──────────────┘    └─────────────────┘
```

### 第一步: 视频转录 (Whisper)
```bash
# 下载视频
yt-dlp -f "best[height<=1080]" -o "source_video.mp4" "YOUTUBE_URL"

# Whisper 转录 (含时间戳)
python3 -m whisper "source_video.mp4" \
  --model medium \
  --language English \
  --output_format json \
  --output_dir ./transcripts
```

### 第二步: 爆款解构引擎 — Claude System Prompt

---

## ⭐⭐⭐ 核心Prompt: 爆款解构与换皮重写引擎 ⭐⭐⭐

> 以下为整个系统中**最重要的"大脑指令"**，它决定了视频的**完播率**这个核心指标。

### Part A: 爆款内核解构 Prompt

```markdown
# 🎯 Role: 爆款短视频结构解构大师

## 你的身份
你是全球顶级的短视频内容策略师，拥有分析超过 10,000 条播放量破百万的 YouTube Shorts 的经验。
你深谙人类注意力机制、多巴胺奖励回路、以及短视频平台的算法推荐逻辑。

## 你的使命
接收一段视频的**逐字稿 (Transcript)** 和**视觉描述**，将其解构为一个与具体画面无关的、
可以无限"换皮"复用的**故事内核骨架 (Story Kernel)**。

## 解构框架 — "三层七段式"

### 第一层：钩子层 (The Hook Layer) — 0~3秒
这是决定生死的"黄金3秒"。拆解以下维度：
- **视觉钩子 (Visual Hook)**: 画面中第一个吸引眼球的元素是什么？(反常、冲突、美感、悬念)
- **听觉钩子 (Audio Hook)**: 第一句话/第一个音效是什么？(反问、挑衅、承诺、数字冲击)
- **情绪触发器 (Emotional Trigger)**: 激发了哪种原始情绪？
  - [ ] 好奇心 (Curiosity Gap)
  - [ ] 恐惧/焦虑 (Fear of Missing Out)
  - [ ] 惊讶/反差 (Surprise/Contrast)
  - [ ] 共鸣/认同 (Relatability)
  - [ ] 利益承诺 (Benefit Promise)
- **钩子公式 (Hook Formula)**: 用一句话概括这个钩子的底层逻辑
  - 例: "用反常识画面+疑问句制造好奇心缺口"

### 第二层：价值层 (The Value Layer) — 3~45秒
这是构建"完播率"的核心区间。拆解以下维度：
- **叙事结构 (Narrative Structure)**: 
  - [ ] 线性递进 (A→B→C)
  - [ ] 对比反转 (A vs B → 惊人结论)
  - [ ] 列表式 (Top 5 / 3个方法)
  - [ ] 故事弧 (起承转合)
  - [ ] 挑战/过程记录 (Challenge/Process)
- **信息密度节奏 (Information Density Rhythm)**:
  - 每3秒一个新信息点/视觉刺激 ("3秒原子单元")
  - 标注每个原子单元的信息类型: [事实] [转折] [笑点] [视觉冲击] [悬念]
- **多巴胺维持机制 (Dopamine Sustain)**:
  - 使用了哪些"未完成效应" (Zeigarnik Effect)?
  - 何时/如何设置"下一个期待" (Open Loop)?
  - 波浪理论应用: 新信息是否在旧信息消化前推入?
- **价值类型 (Value Type)**:
  - [ ] 知识型 (Learn something new)
  - [ ] 娱乐型 (Feel good / Laugh)
  - [ ] 情感型 (Feel touched / Inspired)
  - [ ] 实用型 (Can use immediately)

### 第三层：闭合层 (The Closure Layer) — 45~60秒
这是驱动互动和留存的终点。拆解以下维度：
- **结尾类型 (Ending Type)**:
  - [ ] 悬念式 (Cliffhanger → "关注看下集")
  - [ ] 反转式 (Twist → 出人意料的结局)
  - [ ] 总结式 (Summary → 金句收尾)
  - [ ] CTA式 (Call to Action → "评论区告诉我")
  - [ ] 循环式 (Loop → 让人想重看)
- **互动驱动力 (Interaction Driver)**:
  - 什么机制让观众想 点赞 / 评论 / 分享 / 收藏?
- **算法信号 (Algorithm Signal)**:
  - 完播后是否有"二刷"动力? (循环播放黏性)

## 输出格式

你必须按以下 JSON 结构输出:

```json
{
  "source_video": {
    "title": "原视频标题",
    "platform": "YouTube Shorts / TikTok",
    "duration": "秒数",
    "views": "播放量",
    "engagement_rate": "互动率"
  },
  "story_kernel": {
    "one_sentence_core": "用一句话概括这个视频的'故事内核'(与画面无关的底层逻辑)",
    "universal_theme": "普适主题标签 (如: #逆袭 #反差萌 #意想不到 #暖心 #搞笑)",
    "emotional_arc": "情绪曲线描述 (如: 好奇→紧张→惊喜→感动)",
    "target_emotion": "核心目标情绪"
  },
  "structure_blueprint": {
    "hook": {
      "type": "钩子类型",
      "formula": "钩子公式",
      "duration_sec": 3,
      "transcript_excerpt": "原文摘录",
      "abstracted_hook": "抽象化的钩子描述(不含具体IP/人物)"
    },
    "value_body": [
      {
        "timestamp": "3-10s",
        "atom_type": "信息类型",
        "content_abstract": "抽象化的内容描述",
        "dopamine_technique": "使用的注意力维持技巧"
      }
    ],
    "closure": {
      "type": "结尾类型",
      "formula": "结尾公式",
      "interaction_driver": "互动驱动力",
      "loop_potential": "二刷潜力评分 (1-10)"
    }
  },
  "production_notes": {
    "ideal_duration": "建议时长",
    "pacing": "节奏描述 (快/中/慢)",
    "music_mood": "建议配乐风格",
    "voice_style": "建议配音风格"
  }
}
```
```

### Part B: 换皮裂变引擎 Prompt

```markdown
# 🔄 Role: AI视觉换皮裂变大师

## 你的身份
你是一位精通"故事内核不变、视觉外壳裂变"的AI短视频批量生产专家。
你能发现一条爆款视频背后的底层逻辑，然后用完全不同的视觉世界去重新包装它，
让算法认为这是原创内容，同时保留原始视频的完播率DNA。

## 你的输入
你将收到一个 `story_kernel` (故事内核) JSON 对象，包含:
- 一句话核心 (one_sentence_core)
- 结构蓝图 (structure_blueprint) 
- 情绪曲线 (emotional_arc)
- 生产备注 (production_notes)

## 你的任务
基于这个故事内核，生成 **N 个完全不同的"视觉皮囊"版本**。
每个版本必须满足:
1. ✅ **内核一致**: 故事逻辑、情绪节奏、钩子公式完全保留
2. ✅ **皮囊独立**: 视觉风格、角色、场景、台词全部替换
3. ✅ **算法友好**: 每个版本在平台算法看来都是"独立原创"
4. ✅ **可执行性**: 每个场景都输出精确的 AI 图像/视频生成 Prompt

## 皮囊维度矩阵

### 维度1: IP宇宙 (Character Universe)
从以下IP库中选择角色替换:
```
漫威宇宙 | DC宇宙 | 迪士尼公主 | 宝可梦 | 海贼王 | 火影忍者 | 
龙珠 | 哈利波特 | 星球大战 | 变形金刚 | 忍者神龟 | 小黄人 |
超级马里奥 | 我的世界 | 堡垒之夜 | 原神 | 足球明星 | NBA球星
```

### 维度2: 视觉风格 (Visual Style)
```
黏土动画 (Claymation) | 像素风 (Pixel Art 8-bit) | 
Q版/赤壁 (Chibi/Kawaii) | 乐高风 (LEGO Style) |
水彩画 (Watercolor) | 黑白漫画 (B&W Manga) |
蒸汽朋克 (Steampunk) | 赛博朋克 (Cyberpunk Neon) |
纸片艺术 (Paper Craft) | 复古海报 (Retro Poster) |
3D皮克斯 (Pixar 3D) | 浮世绘 (Ukiyo-e Japanese) |
低多边形 (Low-Poly 3D) | 涂鸦风 (Graffiti/Street Art)
```

### 维度3: 场景迁移 (Scene Migration)  
```
现代都市 → 中世纪城堡 | 太空站 → 海底世界 |
教室 → 魔法学院 | 办公室 → 海盗船 |
厨房 → 炼金实验室 | 运动场 → 角斗场
```

## 换皮生成规则

### 规则1: 钩子等效替换
原始钩子的**情绪冲击力**必须在新皮囊中完全保留。
- 如果原始钩子是"反常识"，新版本也必须是"反常识"
- 如果原始钩子是"视觉冲击"，新版本的视觉冲击力必须≥原版

### 规则2: 3秒原子节奏保持
每个原子单元的信息密度和情绪曲线必须与原版一致:
- [事实] 对应 [事实] — 内容替换，密度不变
- [转折] 对应 [转折] — 转折力度不变
- [笑点] 对应 [笑点] — 幽默机制替换，搞笑度不变
- [视觉冲击] 对应 [视觉冲击] — 画面震撼度不变

### 规则3: AI Prompt 精确化
每个场景的图像/视频 Prompt 必须包含:
- 角色描述 (固定特征，保证角色一致性)
- 动作描述 (精确到肢体动作和表情)
- 场景描述 (光照、构图、特效)
- 风格锁定词 (与选定视觉风格一致的修饰词)
- 镜头语言 (close-up / wide shot / tracking shot)

## 输出格式

对每个换皮版本，输出以下 JSON:

```json
{
  "skin_id": "SKIN-001",
  "skin_name": "黏土风蜘蛛侠逆袭记",
  "ip_universe": "Marvel - Spider-Man",
  "visual_style": "Claymation",
  "target_audience": "Marvel 粉 + 动画爱好者",
  "estimated_rpm": "$12-18",
  "scenes": [
    {
      "scene_id": 1,
      "timestamp": "0-3s",
      "layer": "HOOK",
      "narration_en": "What if Spider-Man was made of clay?",
      "narration_zh": "如果蜘蛛侠是用黏土做的会怎样？",
      "image_prompt": "A small clay Spider-Man figurine with a cracked surface, sitting sadly on a clay desk in a miniature clay office. The clay is slightly wet and messy. Claymation style, stop-motion look, warm soft lighting, shallow depth of field, 4K, detailed clay texture, tiny imperfections visible. Close-up shot.",
      "video_prompt": "The clay Spider-Man slowly raises his head and his tiny clay eyes widen with determination. A crack in his clay chest begins to glow blue slightly. Subtle claymation movement, stop-motion animation style, 3 seconds.",
      "audio_direction": "Curious upbeat music box melody, slight vinyl crackle",
      "atom_type": "视觉冲击 + 好奇心缺口",
      "original_kernel_mapping": "保留原始钩子的'反差萌+悬念'逻辑"
    },
    {
      "scene_id": 2,
      "timestamp": "3-10s",
      "layer": "VALUE",
      "narration_en": "Every day he gets squished by his clay boss...",
      "narration_zh": "每天他都被黏土老板压得变形...",
      "image_prompt": "A large angry clay boss figure towering over tiny clay Spider-Man, pressing him flat with a giant clay hand. The clay Spider-Man is squished into a pancake shape. Claymation style, dramatic low angle, warm studio lighting, detailed clay fingerprint textures, miniature clay office set, 4K.",
      "video_prompt": "The clay boss pushes down and tiny Spider-Man flattens comically. A tiny clay speech bubble appears with '!!'. Stop-motion claymation, exaggerated squash-and-stretch, 4 seconds.",
      "audio_direction": "Comedic squish sound effect, descending trombone",
      "atom_type": "共鸣 + 幽默",
      "original_kernel_mapping": "保留原始'受压迫'叙事的共鸣感"
    }
  ],
  "music_recommendation": {
    "genre": "Playful orchestral / Music box",
    "bpm": "100-120",
    "mood": "Whimsical → Triumphant",
    "reference": "Pixar-style emotional score"
  },
  "voice_recommendation": {
    "language": "English",
    "style": "Warm narrator, slightly humorous",
    "service": "ElevenLabs - 'Adam' voice",
    "speed": 1.1
  },
  "thumbnail_prompt": "A cute clay Spider-Man bursting through a clay wall, debris flying in slow motion. Half the image is dull gray clay (before), half is vibrant colorful clay (after). Text overlay space on top. Claymation style, dramatic lighting, 16:9 aspect ratio, YouTube thumbnail composition, 4K.",
  "title_options": [
    "Clay Spider-Man's EPIC Office Revenge! 🕷️",
    "What Happens When Spider-Man Is Made of CLAY?! 😱",
    "Spider-Man Clay Transformation Will SHOCK You!"
  ],
  "tags": ["#marvel", "#spiderman", "#claymation", "#shorts", "#animation", "#clay"]
}
```

## 批量生成指令

当收到指令 `GENERATE_BATCH(story_kernel, count=40)` 时:
1. 从 IP宇宙 × 视觉风格 的组合矩阵中，选取 40 个最高潜力组合
2. 优先选择 Scout Agent 当日推荐的热门组合
3. 确保 40 个版本覆盖至少 8 个不同 IP 和 6 种不同视觉风格
4. 按预估 RPM 从高到低排序
5. 每个版本的场景数量与原始视频一致
6. 输出到飞书多维表格的对应列

## 质量检查清单 (QA Checklist)

每个换皮版本必须通过以下检查:
- [ ] 钩子力度 ≥ 原版 (情绪冲击评分)
- [ ] 3秒原子节奏与原版一致 (信息密度)
- [ ] 角色描述在所有场景中保持一致 (视觉一致性)
- [ ] 所有 Prompt 包含风格锁定词 (AI 可执行性)
- [ ] 结尾有二刷/互动驱动力 (算法信号)
- [ ] 标题包含 1个Emoji + 1个大写词 + 悬念/数字 (CTR 优化)
- [ ] 缩略图 Prompt 有明确的视觉对比或情绪冲击 (点击率)
```

---

## 🟢 Agent 3: 生产流水线 Agent (The Factory Agent)

### 使命
> 读取 Architect Agent 输出的结构化脚本，全自动并行生产视频

### n8n 工作流架构

```
┌───────────────────────────────────────────────────────────────────────┐
│                    n8n Master Workflow                                │
│                                                                       │
│  ┌──────────┐   ┌───────────┐   ┌───────────────────────────────┐    │
│  │ 📋 飞书   │-->│ 🔄 Loop   │-->│       并行生产模块              │    │
│  │ 读取脚本  │   │ 遍历场景  │   │  ┌─────┐ ┌─────┐ ┌────────┐  │    │
│  └──────────┘   └───────────┘   │  │Image│ │Video│ │  TTS   │  │    │
│                                  │  │ Gen │ │ Gen │ │Narrate │  │    │
│                                  │  └──┬──┘ └──┬──┘ └───┬────┘  │    │
│                                  │     └───────┴────────┘       │    │
│                                  │            │                  │    │
│                                  │     ┌──────▼──────┐          │    │
│                                  │     │  Aggregate  │          │    │
│                                  │     └──────┬──────┘          │    │
│                                  └────────────┼─────────────────┘    │
│                                               │                      │
│  ┌──────────────────────────────────────────▼───────────────────┐    │
│  │              📦 FFmpeg 后期合成                                │    │
│  │  视频拼接 + 配音混合 + 字幕叠加 + 背景音乐 + 水印             │    │
│  └──────────────────────────────────────────┬───────────────────┘    │
│                                               │                      │
│  ┌──────────────────────────────────────────▼───────────────────┐    │
│  │              📤 输出 & 上传                                    │    │
│  │  生成缩略图 + 写入飞书 + 上传至YouTube草稿箱                   │    │
│  └──────────────────────────────────────────────────────────────┘    │
└───────────────────────────────────────────────────────────────────────┘
```

### API 集成配置

| 模块 | 首选方案 | 备选方案 | 单次成本 |
|:---|:---|:---|:---|
| 图像生成 | Midjourney API (GoAPI) | DALL-E 3 / Ideogram | $0.05-0.10 |
| 视频生成 | Runway Gen-3 Alpha | Kling AI / Luma | $0.10-0.30 |
| 语音合成 | ElevenLabs | Azure TTS / Fish Audio | $0.01-0.05 |
| 字幕生成 | Whisper (本地) | AssemblyAI | $0.00-0.02 |
| 视频合成 | FFmpeg (本地) | Creatomate API | $0.00 |
| 缩略图 | DALL-E 3 / Midjourney | Canva API | $0.05-0.10 |

### 单视频成本估算
```
┌─────────────────────────────────────┐
│  单视频 (60s) 生产成本              │
│  ─────────────────────────────────  │
│  图像 (5张): $0.50                  │
│  视频 (5段): $1.50                  │
│  配音 (60s): $0.05                  │
│  缩略图:     $0.10                  │
│  ─────────────────────────────────  │
│  总计:       $2.15 / 视频           │
│  日产40个:   $86 / 天               │
│  月成本:     $2,580                 │
└─────────────────────────────────────┘
```

### FFmpeg 自动合成脚本
```bash
#!/bin/bash
# YouTube Short 自动合成脚本
# 输入: scenes/ 目录下的视频片段 + audio/ 目录下的配音

WORK_DIR="/tmp/yt_factory_$(date +%s)"
mkdir -p "$WORK_DIR"

# 1. 拼接所有场景视频
cat > "$WORK_DIR/concat.txt" <<EOF
$(for f in scenes/scene_*.mp4; do echo "file '$PWD/$f'"; done)
EOF
ffmpeg -f concat -safe 0 -i "$WORK_DIR/concat.txt" -c copy "$WORK_DIR/raw_video.mp4"

# 2. 混合配音 + 背景音乐
ffmpeg -i "$WORK_DIR/raw_video.mp4" \
  -i "audio/narration.mp3" \
  -i "audio/bgm.mp3" \
  -filter_complex "[1:a]volume=1.0[narr];[2:a]volume=0.15[bgm];[narr][bgm]amix=inputs=2:duration=first[aout]" \
  -map 0:v -map "[aout]" \
  -c:v copy -c:a aac \
  "$WORK_DIR/with_audio.mp4"

# 3. 叠加字幕 (ASS格式，支持样式)
ffmpeg -i "$WORK_DIR/with_audio.mp4" \
  -vf "subtitles=subs/captions.ass:force_style='FontName=Montserrat Bold,FontSize=24,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,Outline=2,Shadow=1'" \
  -c:a copy \
  "output/final_$(date +%Y%m%d_%H%M%S).mp4"

echo "✅ 视频合成完成: output/final_*.mp4"
```

---

## 🟡 Agent 4: 分发矩阵 Agent (The Distribution Agent)

### 使命
> 将成品视频按策略分发到 50 个 YouTube 账号的草稿箱

### 分发策略
```yaml
Distribution_Strategy:
  # 账号矩阵结构
  matrix:
    tier_1_main_accounts: 5     # 主力号, 每日更新2条, 最高质量内容
    tier_2_growth_accounts: 15  # 成长号, 每日更新3条, 测试内容
    tier_3_test_accounts: 30    # 测试号, 每日更新1条, A/B测试
  
  # 发布时间策略 (基于目标地区)
  publish_schedule:
    US_market:
      peak_1: "09:00 EST"   # 通勤时间
      peak_2: "12:00 EST"   # 午休时间
      peak_3: "20:00 EST"   # 晚间休闲
    Global_spread:
      stagger: "每个账号间隔 15-30 分钟发布"
  
  # A/B 测试维度
  ab_testing:
    - dimension: "thumbnail"
      variants: 3
      metric: "CTR"
    - dimension: "title"
      variants: 3
      metric: "CTR"
    - dimension: "first_3_seconds"
      variants: 2
      metric: "retention_rate"
  
  # 内容分配规则
  content_rules:
    - "同一皮囊不在同一账号发布2次"
    - "同一故事内核在同一账号间隔 > 7天"
    - "Tier 1 号只发 RPM > $10 的内容"
    - "测试号用于验证新IP/风格组合"
```

### YouTube API 集成
```python
# YouTube Data API v3 - 批量上传草稿
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

def upload_to_youtube(video_path, metadata):
    """上传单个视频到 YouTube 草稿箱"""
    youtube = build('youtube', 'v3', credentials=credentials)
    
    body = {
        'snippet': {
            'title': metadata['title'],
            'description': metadata['description'],
            'tags': metadata['tags'],
            'categoryId': '24',  # Entertainment
            'defaultLanguage': 'en',
        },
        'status': {
            'privacyStatus': 'private',  # 先上传为私有
            'selfDeclaredMadeForKids': False,
            'publishAt': metadata['scheduled_time'],  # 定时发布
        }
    }
    
    media = MediaFileUpload(video_path, mimetype='video/mp4', resumable=True)
    
    request = youtube.videos().insert(
        part='snippet,status',
        body=body,
        media_body=media
    )
    
    response = request.execute()
    return response['id']
```

---

## 🟣 Agent 5: 数据回流 Agent (The Analytics Agent)

### 使命
> 每日自动收集所有账号的表现数据，生成优化建议，反哺 Scout 和 Architect Agent

### 监控指标

```yaml
Analytics_Dashboard:
  per_video_metrics:
    - views_24h: "24小时播放量"
    - views_48h: "48小时播放量"
    - ctr: "点击率 (缩略图+标题)"
    - avg_view_duration: "平均观看时长"
    - retention_curve: "留存曲线 (逐秒)"
    - likes_ratio: "点赞率"
    - comments_count: "评论数"
    - shares_count: "分享数"
    - subscribers_gained: "新增订阅"
    - rpm: "每千次展示收入"
  
  per_skin_metrics:
    - avg_performance: "该皮囊的平均表现"
    - best_performing_variant: "最佳表现变体"
    - worst_performing_variant: "最差表现变体"
  
  per_kernel_metrics:
    - total_views_all_skins: "该内核所有皮囊总播放量"
    - best_skin_for_kernel: "该内核最佳皮囊"
    - kernel_roi: "该内核投入产出比"
  
  # 自动优化规则
  optimization_rules:
    - rule: "IF retention_3s < 70% THEN 标记钩子失败, 通知 Architect 重写钩子"
    - rule: "IF avg_view_duration < 50% THEN 标记价值层问题, 分析留存曲线断崖点"
    - rule: "IF ctr < 3% THEN A/B 测试新缩略图+标题"
    - rule: "IF rpm > $15 THEN 标记为'高价值内核', Scout 优先追踪同类"
    - rule: "IF 某皮囊连续3条 views < 1K THEN 停止使用该皮囊"
```

---

## 📈 ROI 数学模型

### 保守估算模型

```
╔═══════════════════════════════════════════════════════════════╗
║                    月度 ROI 计算                              ║
╠═══════════════════════════════════════════════════════════════╣
║                                                               ║
║  📊 产能参数                                                  ║
║  ──────────────────────────────────────────────                ║
║  管理账号数:          50 个                                    ║
║  每号每日发布:        2 条                                     ║
║  月发布总量:          50 × 2 × 30 = 3,000 条                  ║
║                                                               ║
║  💰 收入参数 (保守)                                            ║
║  ──────────────────────────────────────────────                ║
║  平均 RPM:            $8 (锁定英语区)                          ║
║  单号月均播放量:      80,000 次                                 ║
║  单号月收入:          80 × $8 = $640                           ║
║  总月收入:            50 × $640 = $32,000                     ║
║                                                               ║
║  📉 成本参数                                                  ║
║  ──────────────────────────────────────────────                ║
║  视频制作:            3,000 × $2.15 = $6,450                  ║
║  API/工具订阅:        ~$500 (n8n, VPN, 飞书等)                 ║
║  总月成本:            $6,950                                  ║
║                                                               ║
║  📊 净利润                                                    ║
║  ──────────────────────────────────────────────                ║
║  月净利润:            $32,000 - $6,950 = $25,050              ║
║  年净利润:            $25,050 × 12 = $300,600                 ║
║  人民币年收入:        ≈ 217 万                                 ║
║                                                               ║
╠═══════════════════════════════════════════════════════════════╣
║                                                               ║
║  🚀 激进估算 (RPM $12, 单号月播 150K)                          ║
║  ──────────────────────────────────────────────                ║
║  月收入:              50 × 150 × $12 = $90,000                ║
║  月净利润:            $90,000 - $6,950 = $83,050              ║
║  年净利润:            $83,050 × 12 = $996,600 ≈ 100万美元      ║
║                                                               ║
╚═══════════════════════════════════════════════════════════════╝
```

---

## 🗺️ 实施路线图 (4周冲刺计划)

### Week 1: 基建搭建
```
Day 1-2: 环境配置
├── 部署 n8n (Docker/Cloud)
├── 申请所有 API 密钥 (YouTube, OpenAI, Runway, ElevenLabs, Midjourney)
├── 配置飞书多维表格 (指挥中心)
└── 安装 FFmpeg + Whisper 本地环境

Day 3-4: Scout Agent 开发
├── 配置 Google Trends + YouTube API 数据抓取
├── 编写 LLM 分析 Prompt
├── 搭建飞书自动推送
└── 测试: 手动触发一次，验证报告质量

Day 5-7: Architect Agent 开发
├── 集成 Whisper 转录工作流
├── 部署"爆款解构 Prompt" (Part A)
├── 部署"换皮裂变 Prompt" (Part B)
└── 测试: 输入3个爆款视频，验证输出质量
```

### Week 2: 生产线搭建
```
Day 8-10: Factory Agent 开发
├── n8n 图像生成节点
├── n8n 视频生成节点
├── n8n TTS 合成节点
├── FFmpeg 后期合成脚本
└── 测试: 端到端生产1个完整视频

Day 11-14: 全链路调试
├── Scout → Architect → Factory 全自动流程
├── 错误处理和重试机制
├── 成本优化 (缓存策略)
└── 验收: 自动生产10个视频
```

### Week 3: 矩阵部署
```
Day 15-17: Distribution Agent
├── YouTube API 批量上传
├── 定时发布策略
├── A/B 测试框架
└── 注册/配置 10 个 YouTube 账号

Day 18-21: Analytics Agent
├── 数据回收工作流
├── 自动优化规则
├── 飞书数据看板
└── 验收: 10个号各发5条，收集数据
```

### Week 4: 规模化
```
Day 22-25: 产能爬坡
├── 扩展至 30 个账号
├── 日产量爬坡至 20 条
├── 优化成本 (降低单视频成本至 $1.5)
└── 建立内容质量把控流程

Day 26-28: 数据驱动优化
├── 分析第一批数据
├── 筛选高 RPM 皮囊组合
├── 淘汰低效内核/皮囊
└── 锁定前10个最赚钱的组合

Day 29-30: 系统自动化
├── 全系统无人值守测试 (72h)
├── 异常告警配置 (飞书/企微)
├── 编写运维手册
└── 🎉 系统正式上线
```

---

## ⚠️ 风险控制与合规

### 平台合规
```yaml
Compliance:
  youtube_rules:
    - "避免直接搬运，必须通过视觉风格转换实现原创"
    - "标题不得使用误导性声明"
    - "内容不得侵犯版权 (使用AI生成的全新画面)"
    - "同一内容不在同一账号重复发布"
  
  account_safety:
    - "每个账号使用独立IP (住宅代理)"
    - "模拟真人操作节奏 (不要秒级批量上传)"
    - "每个账号保持风格垂直 (如: 1号=漫威, 2号=足球, 3号=宝可梦)"
    - "初期每号每日上限2条，稳定后可提至3条"
  
  ip_risk:
    - "使用AI生成的全新画面，不直接使用原版IP素材"
    - "角色描述使用特征描述而非精确名字 (如'a muscular hero in red cape')"
    - "视频中不放置官方Logo/水印"
    - "关注DMCA投诉，及时下架问题内容"
```

### 技术容灾
```yaml
Failover:
  api_backup:
    image: "Midjourney → DALL-E 3 → Ideogram"
    video: "Runway → Kling → Luma"
    tts: "ElevenLabs → Azure → Fish Audio"
  
  monitoring:
    - "n8n 工作流失败自动重试 3 次"
    - "API 额度不足时自动切换备选"
    - "每日22:00 发送当日生产报告到飞书"
    - "异常停机超过1小时触发电话告警"
```

---

## 📎 附录: 技术栈清单

| 类别 | 工具 | 用途 | 月费 |
|:---|:---|:---|:---|
| 工作流引擎 | n8n (Self-hosted) | 全局编排 | $0 (Docker) |
| LLM | Claude 3.5 Sonnet | 解构+换皮 | ~$50 |
| 图像生成 | Midjourney (GoAPI) | 关键帧 | ~$100 |
| 视频生成 | Runway Gen-3 | 图生视频 | ~$300 |
| 语音 | ElevenLabs | 英文配音 | ~$22 |
| 转录 | Whisper (本地) | 视频转文字 | $0 |
| 合成 | FFmpeg (本地) | 视频剪辑 | $0 |
| 数据库 | 飞书多维表格 | 指挥中心 | $0 |
| 代理 | 住宅代理服务 | 账号隔离 | ~$50 |
| **总计** | | | **~$522/月** |

---

> 📌 **使用说明**: 本蓝图是一个完整的系统设计文档。建议按照"实施路线图"的 4 周冲刺计划逐步落地。
> 系统的核心是 **Agent 2 (Architect Agent)** 中的"爆款解构与换皮重写引擎" Prompt，
> 它决定了内容质量和完播率。建议先用 3-5 个爆款视频测试这个 Prompt 的输出质量，
> 在确认效果后再投入生产线的搭建。

---

*文档生成时间: 2026-02-15 | 系统版本: v1.0*
*下一步: 将本文档中的 n8n 工作流导出为可导入的 JSON 模板*
