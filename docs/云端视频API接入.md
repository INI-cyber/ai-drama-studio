# 云端视频 API 接入

> 定位：**分镜图在本机出（保脸、零成本），只把「静 → 动」交给云上的视频专用模型。**
> 原因很实际：本机 8GB 显存 + 16GB 内存跑不动 14B 级视频模型，而 2026 年效果最好的视频模型全在云上。

## 一、现在谁最强（2026-12 盲测榜）

第三方盲测总榜前列：**阿里 HappyWan（盲测代号 Black Falcon）> 字节 Seedance 2.5 > Seedance 2.0 > Sand.ai MAGI-2**，其后是 Wan 3.0、快手可灵 4.0、MiniMax 海螺 H3（[品玩盲测综述](https://www.pingwest.com/a/320437)）。

榜单不等于能用的 API。按「效果 × 国内可直连 × 价格 × 接入难度」实战排序：

| 顺位 | Provider | 模型 | 强项 | 国内直连 | 接入键 |
|---|---|---|---|---|---|
| ① 首选 | **字节 Seedance** | `doubao-seedance-2-5-260628` | 综合最强、运镜稳、人物一致性最好 | ✅ 火山方舟 | 一个 API Key |
| ② 次选 | **可灵 Kling** | `kling-4.0` / `4.0-flash` | 人物表演、口型、动作幅度最强 | ✅ api-beijing | AccessKey+SecretKey（自动 JWT） |
| ③ 性价比 | **MiniMax 海螺** | `MiniMax-Hailuo-2.3` | 动作流畅、价格友好、1080P | ✅ | 一个 API Key |
| ④ 榜单第一 | **阿里 HappyWan** | `wan2.5-i2v-preview` | 盲测第一、画面质感强 | ✅ 百炼 | 一个 API Key |
| ⑤ 海外标杆 | **OpenAI Sora 2** | `sora-2` | 物理与镜头语言最好，最长 20s | ❌ 需代理 | 一个 API Key |
| ⑥ 海外带声 | **Google Veo 3.1** | `veo-3.1-fast` | 直接出音效/对白，720p 很便宜 | ❌ 需代理 | 一个 API Key |

> 结论：**在国内能直连的三家里选**。短剧要的是「人物不崩 + 动作自然 + 批量便宜」，Seedance 2.5 与可灵 4.0 是主力，海螺兜底压成本；HappyWan 适合挑几个关键镜做质感升级。

## 二、价格（以官网为准，仅供速算）

| Provider | 已知报价 | 一集 60s（≈14 镜×5s=70s 生成量）粗算 |
|---|---|---|
| Sora 2 | `$0.10/秒`，Sora 2 Pro `$0.30/秒`（[OpenAI](https://developers.openai.com/api/docs/models/sora-2)、[fal 报价](https://lumenfall.ai/models/openai/sora-2/providers?mode=image-to-video)） | ≈ **$7**（Pro ≈ $21） |
| Veo 3.1 Fast | 720p `$0.10` / 1080p `$0.12` / 4k `$0.30` 每条（[Google Model Garden](https://cloud.google.com/model-garden/pricing)） | ≈ **$1.4~1.7**（最便宜，但只 8s/条） |
| 火山 Seedance | 视频生成按「算点/秒」计费（[计费说明](https://docs.volcengine.com/docs/large-model-of-image-generation/package-billing-instructions)、[API](https://docs.volcengine.com/docs/ark/create-video-generation-task-api)） | 见控制台套餐，通常几十元级 |
| 可灵 Kling | 积分套餐，直降后约 `¥0.95/积分`（[价格页](https://klingai.com/dev/pricing)） | 见套餐；4.0 Flash 更便宜 |
| 海螺 Hailuo | 按次/时长，见 [平台价格](https://platform.minimax.cn) | 国内最省的 1080P 之一 |
| HappyWan | 按秒，见 [百炼计费](https://www.alibabacloud.com/help/tc/model-studio/token-plan-video-generation) | 中档 |

**省钱三招**
1. 镜头只有 3~4 秒，但云模型最小 5 秒档 → 生成 5s 再裁到 3s，别为凑时长多花钱。
2. 先全片 `kenburns` 出可发版；只把「必须有人动/雨落/转身」的 3~5 镜换成云端（成本降 70%）。
3. 同一镜先 `720p` 试，满意再 `1080p` 重出一遍。

## 三、接入（3 步，5 分钟）

### 1. 填密钥

`drama-studio\video-keys.json` 里对应那家的 `api_key` 填上（推荐用环境变量，优先级更高）：

```powershell
$env:ARK_API_KEY = "..."            # 火山方舟（Seedance）
$env:KLING_ACCESS_KEY = "..."       # 可灵
$env:KLING_SECRET_KEY = "..."
$env:MINIMAX_API_KEY = "..."        # 海螺
$env:DASHSCOPE_API_KEY = "..."      # 阿里百炼（HappyWan）
$env:OPENAI_API_KEY = "..."         # Sora 2
$env:GEMINI_API_KEY = "..."         # Veo 3.1
```

申请入口：
- 火山方舟：`console.volcengine.com/ark` → API Key（开通「视频生成」模型）
- 可灵：`klingai.com/dev` → API 密钥（AccessKey / SecretKey）
- 海螺：`platform.minimax.cn` → 接口密钥
- 百炼：`bailian.console.aliyun.com` → API-KEY
- OpenAI：`platform.openai.com/api-keys`
- Google：`aistudio.google.com/apikey`

### 2. 看配置与试跑

```powershell
cd ai-drama-studio
python tools\video_api.py                 # 六家配置状态一览
python tools\drama.py clip my-drama --engine cloud --dry    # 只看请求，不花钱
python tools\drama.py clip my-drama --engine cloud --provider seedance --only s01
```

### 3. 全片推进

```powershell
python tools\drama.py clip my-drama --engine cloud --provider kling --resolution 1080p
python tools\drama.py voice my-drama
python tools\drama.py subs my-drama
python tools\drama.py render my-drama
```

产物自动拉齐到项目画幅/帧率/时长（`normalize_clip`），后面 voice/subtitles/render 完全不用改。

## 四、三家字段对照（出问题照这里改）

| 项 | Seedance | Kling 4.0 | Hailuo 2.3 |
|---|---|---|---|
| 提交端点 | `POST {base}/contents/generations/tasks` | `POST {base}/image-to-video/{model}` | `POST {base}/v1/video_generation` |
| 首帧图 | `content[]` 里 `type:image_url` + `role:first_frame` | `contents[]` 里 `type:first_frame` | `first_frame_image`（data URL） |
| 时长 | 顶层 `duration` | `duration`（5/10） | `duration`（6/10） |
| 查询 | `GET /contents/generations/tasks/{id}` | `GET /image-to-video/{model}/{id}` | `GET /v1/query/video_generation?task_id=` |
| 取片 | `content.video_url` | `data.task_result.videos[0].url` | 先查 `file_id` → `/v1/files/retrieve` |
| 鉴权 | `Bearer {ARK_API_KEY}` | `Bearer {JWT(ak,sk)}` | `Bearer {MINIMAX_API_KEY}` |

Sora 2 用 multipart 上传（`model/prompt/seconds/size/input_reference`），Veo 用 `predictLongRunning` + 轮询 operation 名。字段以官方文档为准；跑报错时脚本会把原始响应打出来，照着改 `video-keys.json` 的 `model` / `base` / `body_extra` 即可，不用改代码。

## 五、常见报错

| 报错 | 原因 | 处理 |
|---|---|---|
| `401 / 403` | key 无效、没开通该模型 | 控制台确认已开通「视频生成」并实名 |
| `HTTP 400 ... duration` | 时长档位不合规 | 改 `video-keys.json` 的 `body_extra`，或调 `drama.py` 里 `api_dur = 5/10` |
| `图片尺寸不符合` | 分镜图比例与 `aspect` 不一致 | 加 `--aspect 9:16`；本机分镜默认就是 704x1280 |
| 轮询一直 running | 时长太短/队列长 | 正常，云上 1~3 分钟一镜；`--timeout` 调大 |
| `下载结果过小` | 返回的是错误页 | 用控制台看该 task 状态，多为内容审核拦截 |
| 人物脸变了 | 首帧没被当作首帧 | 检查该家是否需要 `role:first_frame` / `first_frame_image`，别只塞 prompt |

## 六、与本地链路的分工（推荐做法）

```
本机（免费、可控）                      云端（按秒付费、效果最好）
─────────────────────                ─────────────────────
定妆照  z-image-turbo                真视频 seedance / kling / hailuo
分镜图  qwen-image-2.1（锁脸）   →    只换「动」这一步
运镜    kenburns（默认成片）
配音    edge-tts
字幕/合成 ffmpeg
```

**一句话原则**：镜头能不能看，80% 取决于分镜图；动得自不自然，才交给云。所以先把本机出图调好，云上只做最后一段。
