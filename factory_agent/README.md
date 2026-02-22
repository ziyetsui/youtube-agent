# 🏭 Factory Agent — 使用文档

> **功能**: 读取 Architect Agent 的 `skins_*.json` → 调用 Sora 2 API 生成视频 → 本地合成 `.mp4`

---

## 快速开始

### 1. 安装依赖

```bash
pip3 install requests pyyaml openai
brew install ffmpeg   # macOS
```

### 2. 检查配置

打开 `config.yaml`，确认 API Key 已填写：

```yaml
api_keys:
  kie_api_key: "c907b5c601cf92cc7aaaf49dd1839c72"  # ✅ 已配置
```

### 3. 运行

```bash
cd factory_agent/

# 🧪 干测 (不调用 API，确认脚本正常)
python3 factory_agent.py \
  --skins "../architect_agent/output/skins_unknown_20260215_223542.json" \
  --dry-run

# 🎬 生产单个 skin (推荐首次测试)
python3 factory_agent.py \
  --skins "../architect_agent/output/skins_unknown_20260215_223542.json" \
  --skin-id SKIN-002

# 🚀 生产全部 skins
python3 factory_agent.py \
  --skins "../architect_agent/output/skins_unknown_20260215_223542.json"
```

---

## Pipeline 说明

```
skins_*.json
    │
    ├─每个 scene─►  ImageGenerator   → image_prompt → DALL-E 3 → 图片 URL
    │               SoraVideoGen     → 图片 URL + n_frames → Kie.ai Sora 2
    │                  └─ POST /api/v1/jobs/createTask  → taskId
    │                  └─ GET  /api/v1/jobs/recordInfo  → 轮询
    │                  └─ 下载 resultUrls[0] → scene_N.mp4
    │
    └─所有 scene 完成─► VideoAssembler → FFmpeg 拼接 → final_SKIN-XXX.mp4
                         ResultSaver   → metadata.json + 飞书通知
```

---

## 输出结构

```
factory_agent/output/
  {source_video_id}_{skin_id}/
    scenes/
      scene_01.mp4          ← 每个场景的原始视频
      scene_01_ref.png      ← 参考图 (如果用了 DALL-E)
      scene_02.mp4
      ...
    final_SKIN-002.mp4      ← 最终拼接成片 ✅
    metadata.json           ← 所有参数记录 (prompt/model/时间戳)
```

---

## Kie.ai API 说明

| 接口 | 方法 | URL |
|------|------|-----|
| 创建任务 | POST | `https://api.kie.ai/api/v1/jobs/createTask` |
| 查询状态 | GET  | `https://api.kie.ai/api/v1/jobs/recordInfo?taskId=xxx` |

**关键参数**:
- `model`: `sora-2-pro-storyboard` (固定)
- `n_frames`: `"10"` / `"15"` / `"25"` (视频秒数)
- `aspect_ratio`: `"portrait"` (9:16 竖屏，适合 YouTube Shorts)
- `upload_method`: `"oss"` (国内访问更快)
- `image_urls`: 参考图 URL 列表 (可选，传图片让 Sora 做动画)

**任务状态**: `waiting` → `success` / `fail`

---

## 常见问题

**Q: Sora 2 生成但结果是 Ken Burns 伪视频？**
A: Sora 生成失败时触发兜底逻辑。检查 `metadata.json` 中的 `used_fallback` 字段。

**Q: 如何提高视频质量？**
A: 在 `scenes` 的 `image_prompt` 中加更详细的描述，Architect Agent 的 prompt 质量直接决定效果。

**Q: 成本估算？**
A: 以 Kie.ai 定价，`sora-2-pro-storyboard` 生成一个 15s 视频约 ¥2-5。10个场景的 Short ≈ ¥20-50。

---

## 完整系统流程

```
Scout Agent     → 发现爆款视频
    ↓
Architect Agent → 解构故事内核 + 生成 skins JSON
    ↓
Factory Agent   → 调用 Sora 2 生成视频 + FFmpeg 合成  ← 你在这里
    ↓
YouTube Upload  → 上传到 YouTube 草稿箱 (youtube_uploader.py, 待开发)
```
