# AI Drama Studio

> 一句话创意 → 竖屏 AI 短剧 MP4  
> 角色定妆 · 参考图分镜 · 镜头动态化 · 多角色配音 · 自动字幕 · 混音成片

本仓库把本地 **ComfyUI 出图 + edge-tts 配音 + ffmpeg 合成** 串成一条可重跑、可单镜修正、可从任意阶段继续的 AI 短剧流水线，并附带两个已经跑通的完整项目。

![三版分镜对比](projects/hongbao-compare/out/三版分镜对比.jpg)

<p align="center">
  <img src="projects/demo-rain/shots/s01.png" width="30%" alt="雨夜门缝 分镜 1">
  <img src="projects/demo-rain/shots/s02.png" width="30%" alt="雨夜门缝 分镜 2">
  <img src="projects/demo-rain/shots/s03.png" width="30%" alt="雨夜门缝 分镜 3">
</p>

## 已交付样例

| 项目 | 成片 / 资产 | 说明 |
| --- | --- | --- |
| **2027 新春红包 · 三版视觉系统** | 3 × 15s 竖屏短片（720×1280 / 30fps）；每版 5 个镜头 | 同一产品拆出「国潮福气 / 萌羊童趣 / 三代同堂」三种情绪钩子；独立配色与字体、脚本、分镜、字幕、多角色配音、混音、封面与三版对比看板 |
| **《雨夜门缝》AI 竖屏短剧** | 3 个镜头 / 2 个角色 / 带字幕成片 | 以定妆照约束跨镜形象；参考图分镜、Ken Burns 动态化、多角色 TTS、字幕与混音；支持单镜重出与提示词修正 |

下载成片：

- [Releases · v1.0](https://github.com/INI-cyber/ai-drama-studio/releases/tag/v1.0)
  - `hongbao-A-guochao.mp4`（国潮福气版）
  - `hongbao-B-mengyang.mp4`（萌羊童趣版）
  - `hongbao-C-sandai.mp4`（三代同堂版）
  - `hongbao-storyboard-compare.jpg`（三版分镜对比）
  - `demo-rain-subtitled.mp4`（《雨夜门缝》带字幕成片）

## 流水线

```text
剧本 / project.json
      │
      ▼
 cast  角色定妆（Z-Image Turbo，8 步）─── 锁脸参考
      │
      ▼
 shot  分镜出图（Qwen-Image 2.1 int8，30 步 + 定妆参考）
      │
      ▼
 clip  镜头动态化（本地 Ken Burns / 云端 Seedance 2.5 / Wan）
      │
      ▼
 voice 多角色配音（edge-tts，按 at 错位）
      │
      ▼
 subs  自动字幕（SRT，按镜头进度）
      │
      ▼
 render 拼接 + 混音 + 烧字幕 → out/*.mp4
```

每个阶段都有独立命令，也可用 `run` 一条龙执行；已生成的结果可以复用，单镜重出不会影响其他镜头。

## 快速开始

### 1. 环境

- Python 3.10+（Pillow、requests、edge-tts）
- 本机 ComfyUI（默认 `http://127.0.0.1:8188`）及 Z-Image Turbo / Qwen-Image 2.1 模型
- ffmpeg（用于合成、混音与烧字幕）

```bash
python -m pip install -r requirements.txt
python tools/drama.py check
```

### 2. 新建项目

```bash
python tools/drama.py init my-drama --title "片名" --style "写实电影感，青橙对比，35mm 胶片"
# 编辑 projects/my-drama/project.json，填写角色、分镜与台词
python tools/drama.py cast my-drama
python tools/drama.py shot my-drama
python tools/drama.py clip my-drama
python tools/drama.py voice my-drama
python tools/drama.py subs my-drama
python tools/drama.py render my-drama
# 成片：projects/my-drama/out/my-drama_字幕.mp4
```

常用参数：

```bash
python tools/drama.py shot my-drama --only s03 --force
python tools/drama.py shot my-drama --dry
python tools/drama.py shot my-drama --steps 20
python tools/drama.py status my-drama
python tools/drama.py clip my-drama --engine cloud --provider seedance --dry
```

> Windows 下 `tools/drama.py` 对 Python、ComfyUI、ffmpeg 有本机默认探测路径；换机器时按下方环境变量覆盖，不要依赖固定本机路径。

## 配置

| 环境变量 | 用途 | 默认 |
| --- | --- | --- |
| `DRAMA_COMFY_HOST` | ComfyUI HTTP 地址 | `http://127.0.0.1:8188` |
| `DRAMA_COMFY_ROOT` | ComfyUI 便携包根目录 | 自动探测 / 本机路径 |
| `DRAMA_FFMPEG` | ffmpeg 可执行文件 | 自动探测 |
| `DRAMA_PYTHON` | 需要额外 Python 子进程时使用的解释器 | 当前解释器 |

云端视频 provider（Seedance / Kling / Hailuo / HappyHorse / Sora / Veo）读取 `video-keys.json` 或对应环境变量：

- `video-keys.json` 不入库，示例字段见 [`docs/云端视频API接入.md`](docs/云端视频API接入.md)。
- 只做本地预览时可用 `clip --engine kenburns`（无需密钥）。
- 指定云端前先用 `--dry` 查看请求体，确认模型、时长与价格。

## 目录

```text
tools/                 drama.py（CLI）、comfy_lib.py（ComfyUI 客户端与配方）、video_api.py（云端视频）
docs/                  全流程文档、云端视频 API 接入
projects/
  hongbao-compare/     2027 红包三版视觉系统：分镜、参考图、成片、对比板、提示词
  demo-rain/           《雨夜门缝》：角色定妆、分镜、成片、字幕与项目配置
```

两个项目的 `out/` 目录里保存了成片与对比图；`project.json` 是可复用、可重跑的制作配置。

## 设计要点

- **角色一致性**：定妆阶段生成的角色图作为参考图接入分镜阶段，同一角色在多镜头中保持脸、发型与造型。
- **可控生成**：按镜头拆分提示词，支持单镜重出、修正提示词、步数/分辨率与参考图缩放，避免整片重跑。
- **多角色配音与字幕**：台词按镜头与 `at` 时间点对齐，自动生成 SRT 并在最终合成阶段烧录。
- **双路径动态化**：本地无密钥路径用于预览；云端提供更高运动质量；两种模式共用同一剪辑与合成管线。
- **项目沉淀**：每个项目保留 JSON 配置、角色图、分镜图、字幕与提示词，方便复用与复盘。

## 关联项目

- [`dsh-ai-toolkit`](https://github.com/INI-cyber/dsh-ai-toolkit)：将本流水线注册为 11 个 DeepSeek Harness 原生工具，并附带 ComfyUI 图像插件。

## License

[MIT](LICENSE)。示例短片、角色与品牌素材仅用于作品展示。
