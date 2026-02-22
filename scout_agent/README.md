# 📡 Scout Agent — 市场嗅探 Agent 实施手册

> **使命**: 每天早上8:00，自动推送一份《今日爆款皮囊分析报告》到飞书
> **技术栈**: n8n + Python + YouTube Data API + Google Trends + LLM

---

## 📁 文件清单

| 文件 | 用途 |
|:---|:---|
| `scout_agent_n8n_workflow.json` | n8n 可直接导入的工作流 JSON |
| `scout_youtube_scanner.py` | YouTube 爆款扫描脚本 (独立可运行) |
| `scout_trends_analyzer.py` | Google Trends 分析脚本 |
| `scout_llm_prompt.md` | LLM 分析的 System Prompt |
| `config.yaml` | 关键词池 & 监控规则配置 |
| `feishu_report_template.md` | 飞书推送的报告模板 |

---

## 🚀 快速开始

### 1. 环境准备

```bash
# Python 依赖
pip3 install google-api-python-client pytrends requests pyyaml

# n8n (Docker)
docker run -d --name n8n -p 5678:5678 \
  -v ~/.n8n:/home/node/.n8n \
  -e N8N_ENCRYPTION_KEY="your_secure_key" \
  n8nio/n8n
```

### 2. API 密钥获取

| API | 获取地址 | 免费额度 |
|:----|:--------|:---------|
| YouTube Data API v3 | [Google Cloud Console](https://console.cloud.google.com/) | 10,000 units/day |
| Google Trends | 无需密钥 (pytrends库) | 无限制 (有频率限制) |
| OpenAI / Claude | 各自官网 | 按用量付费 |
| 飞书 Webhook | [飞书开放平台](https://open.feishu.cn/) | 免费 |

### 3. 配置文件

编辑 `config.yaml` 填入你的 API 密钥和关键词池。

### 4. 运行方式

**方式 A: 独立 Python 脚本 (推荐先用这个测试)**
```bash
python3 scout_youtube_scanner.py
```

**方式 B: n8n 工作流 (生产环境)**
1. 打开 n8n: `http://localhost:5678`
2. 导入 `scout_agent_n8n_workflow.json`
3. 配置各节点的 API 凭证
4. 启用定时触发器

---

## 📊 工作流架构

```
⏰ CRON (08:00 UTC+8)
    │
    ├──→ 📡 YouTube Data API ──→ 热门短视频扫描 (播放量突增检测)
    │     └── 每个 IP 关键词 × 每个风格关键词 = 搜索矩阵
    │
    ├──→ 📈 Google Trends ────→ 关键词热度评分 (7日趋势)
    │
    └──→ 🌐 TikTok Creative Center ──→ 短视频趋势补充
          (可选, 网页抓取)
    │
    ▼
🧠 LLM 智能分析 (Claude/GPT-4o)
    │  输入: 多源数据汇总
    │  输出: 结构化分析报告 (JSON)
    │
    ▼
📋 飞书 Webhook 推送
    │  格式化为 Markdown 卡片
    │
    ▼
📊 飞书多维表格写入 (可选)
    │  自动更新"皮囊热度库"
```

---

## ⚠️ 注意事项

1. **YouTube API 配额**: 免费额度 10,000 units/day，每个 search.list 调用消耗 100 units
2. **Google Trends 频率限制**: pytrends 库会被限流，建议每次请求间隔 2-5 秒
3. **飞书 Webhook 限流**: 每分钟最多 100 条消息
4. **LLM 成本**: 每日分析报告约消耗 $0.05-0.10 (GPT-4o) 或 $0.02-0.05 (Claude Haiku)
