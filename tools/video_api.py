"""云端视频模型接入层（图生视频 i2v）。

为什么要这一层：本机 8GB 显存跑不动 14B 级别的视频模型，而 2026 年效果最好的
视频模型都在云上（Seedance 2.5 / Kling 4.0 / HappyWan / Sora 2 / Veo 3.1 / Hailuo 2.3）。
分镜图在本机出（qwen-image-2.1 保脸），只把「静 → 动」这一步交给云 API。

用法（一般不用直接调，走 drama.py clip --engine cloud）：

    from video_api import CloudVideo
    cv = CloudVideo()
    out = cv.generate("seedance", image=Path("shots/s01.png"),
                      prompt="雨夜，女孩撑伞抬头，镜头缓慢推近",
                      duration=5, aspect="9:16", out=Path("clips/s01_cloud.mp4"))

鉴权：读 drama-studio/video-keys.json，或环境变量（优先级：环境变量 > 文件）。
    ARK_API_KEY            豆包 Seedance（火山方舟）
    KLING_ACCESS_KEY / KLING_SECRET_KEY   可灵
    MINIMAX_API_KEY        海螺 Hailuo
    DASHSCOPE_API_KEY      阿里百炼 HappyWan
    OPENAI_API_KEY         Sora 2
    GEMINI_API_KEY         Veo 3.1

设计取舍：每家一个 submit/poll 函数（十几行），字段按官方文档写死默认值；
出错时把原始响应打出来，方便 30 秒内对照文档改。想换模型/端点/参数，
不改代码，改 video-keys.json 里的对应字段即可。
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import time
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
KEYS_FILE = ROOT / "video-keys.json"

ENV_MAP = {
    "seedance": ("ARK_API_KEY",),
    "kling": ("KLING_ACCESS_KEY", "KLING_SECRET_KEY"),
    "hailuo": ("MINIMAX_API_KEY",),
    "happywan": ("DASHSCOPE_API_KEY",),
    "sora": ("OPENAI_API_KEY",),
    "veo": ("GEMINI_API_KEY",),
}

PROVIDER_LABEL = {
    "seedance": "字节 Seedance 2.5（火山方舟）",
    "kling": "快手可灵 Kling 4.0",
    "hailuo": "MiniMax 海螺 2.3",
    "happywan": "阿里 HappyWan（百炼）",
    "sora": "OpenAI Sora 2",
    "veo": "Google Veo 3.1",
}


class CloudError(RuntimeError):
    pass


def log(msg: str) -> None:
    print(f"[video] {msg}", flush=True)


# ----------------------------------------------------------------- 基础工具

def _b64(path: Path) -> str:
    p = Path(path)
    data = p.read_bytes()
    suffix = p.suffix.lower()
    mime = {".png": "image/png", ".webp": "image/webp", ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg"}.get(suffix, "image/png")
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


def _req(method: str, url: str, *, headers=None, json_body=None, files=None,
         data=None, timeout=180, stream=False):
    try:
        r = requests.request(method, url, headers=headers or {}, json=json_body,
                             files=files, data=data, timeout=timeout, stream=stream)
    except requests.RequestException as exc:
        raise CloudError(f"网络失败：{exc}") from exc
    if r.status_code >= 400:
        body = r.text[:900] if not stream else "<stream>"
        raise CloudError(f"HTTP {r.status_code} {url}\n{body}")
    if stream:
        return r
    try:
        return r.json()
    except ValueError:
        return {"_raw": r.content}


def _download(url: str, dst: Path, headers=None) -> Path:
    dst.parent.mkdir(parents=True, exist_ok=True)
    with _req("GET", url, headers=headers, stream=True, timeout=600) as r:
        with open(dst, "wb") as fh:
            for chunk in r.iter_content(1 << 16):
                fh.write(chunk)
    if not dst.exists() or dst.stat().st_size < 10_000:
        raise CloudError(f"下载结果过小，可能不是视频：{dst}")
    return dst


# ----------------------------------------------------------------- 配置

def load_config() -> dict:
    cfg = {"default_provider": "seedance", "providers": {}}
    if KEYS_FILE.exists():
        try:
            cfg.update(json.loads(KEYS_FILE.read_text(encoding="utf-8")))
        except Exception as exc:  # noqa: BLE001
            raise CloudError(f"video-keys.json 解析失败：{exc}") from exc
    return cfg


def provider_conf(name: str, cfg: dict | None = None) -> dict:
    cfg = cfg or load_config()
    conf = dict(cfg.get("providers", {}).get(name, {}))
    conf.pop("_note", None)
    envs = ENV_MAP.get(name, ())
    if name == "kling":
        # 可灵：AccessKey+SecretKey（自动签 JWT），也支持直接给 api_key
        if os.environ.get("KLING_ACCESS_KEY"):
            conf["access_key"] = os.environ["KLING_ACCESS_KEY"]
        if os.environ.get("KLING_SECRET_KEY"):
            conf["secret_key"] = os.environ["KLING_SECRET_KEY"]
        missing = not conf.get("api_key") and not (conf.get("access_key") and conf.get("secret_key"))
    else:
        if envs and os.environ.get(envs[0]):
            conf["api_key"] = os.environ[envs[0]]
        missing = not conf.get("api_key")
    if missing:
        raise CloudError(
            f"{PROVIDER_LABEL.get(name, name)} 没配密钥。"
            f"在 {KEYS_FILE} 里填 providers.{name}，或设环境变量 {', '.join(envs)}。"
        )
    return conf


# ----------------------------------------------------------------- Seedance（火山方舟）

ARK_BASE = "https://ark.cn-beijing.volces.com/api/v3"


def _seedance_submit(c, prompt, image, duration, aspect, resolution):
    body = {
        "model": c.get("model", "doubao-seedance-2-5-260628"),
        "content": [
            {"type": "text", "text": prompt},
            {"type": "image_url", "image_url": {"url": _b64(image)}, "role": "first_frame"},
        ],
    }
    # 火山不同版本的时长/分辨率参数位置不同，两个都给，多余的字段会被忽略
    body.setdefault("duration", duration)
    body.setdefault("ratio", aspect)
    body.setdefault("resolution", resolution)
    body.update(c.get("body_extra", {}))
    r = _req("POST", f"{c.get('base', ARK_BASE)}/contents/generations/tasks",
             headers={"Authorization": f"Bearer {c['api_key']}",
                      "Content-Type": "application/json"}, json_body=body)
    return r.get("id") or r.get("task_id") or _die_shape(r, "seedance")


def _seedance_poll(c, task_id):
    r = _req("GET", f"{c.get('base', ARK_BASE)}/contents/generations/tasks/{task_id}",
             headers={"Authorization": f"Bearer {c['api_key']}"})
    status = (r.get("status") or "").lower()
    if status in ("succeeded", "success"):
        url = (r.get("content") or {}).get("video_url") or r.get("video_url")
        return "done", url
    if status in ("failed", "canceled", "cancelled"):
        return "failed", json.dumps(r, ensure_ascii=False)[:600]
    return "running", None


# ----------------------------------------------------------------- Kling 可灵

KLING_BASE = "https://api-beijing.klingai.com"


def _kling_jwt(ak: str, sk: str) -> str:
    def b64(raw: bytes) -> str:
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

    now = int(time.time())
    header = b64(json.dumps({"alg": "HS256", "typ": "JWT"}, separators=(",", ":")).encode())
    payload = b64(json.dumps({"iss": ak, "exp": now + 1800, "nbf": now - 5},
                             separators=(",", ":")).encode())
    signing = f"{header}.{payload}".encode()
    sig = b64(hmac.new(sk.encode(), signing, hashlib.sha256).digest())
    return f"{header}.{payload}.{sig}"


def _kling_submit(c, prompt, image, duration, aspect, resolution):
    model = c.get("model", "kling-4.0-flash")
    body = {
        "model_name": model,
        "contents": [
            {"type": "prompt", "text": prompt},
            {"type": "first_frame", "image_url": _b64(image)},
        ],
        "duration": int(duration),
        "aspect_ratio": aspect,
        "mode": c.get("mode", "std"),
    }
    body.update(c.get("body_extra", {}))
    headers = {"Content-Type": "application/json"}
    if c.get("api_key"):
        headers["Authorization"] = f"Bearer {c['api_key']}"
    else:
        headers["Authorization"] = f"Bearer {_kling_jwt(c['access_key'], c['secret_key'])}"
    base = c.get("base", KLING_BASE)
    r = _req("POST", f"{base}/image-to-video/{model}", headers=headers, json_body=body)
    data = r.get("data") or {}
    return data.get("task_id") or r.get("task_id") or _die_shape(r, "kling")


def _kling_poll(c, task_id):
    model = c.get("model", "kling-4.0-flash")
    base = c.get("base", KLING_BASE)
    headers = {}
    if c.get("api_key"):
        headers["Authorization"] = f"Bearer {c['api_key']}"
    else:
        headers["Authorization"] = f"Bearer {_kling_jwt(c['access_key'], c['secret_key'])}"
    r = _req("GET", f"{base}/image-to-video/{model}/{task_id}", headers=headers)
    data = r.get("data") or {}
    status = (data.get("task_status") or r.get("task_status") or "").lower()
    if status in ("succeed", "succeeded", "success"):
        videos = (data.get("task_result") or {}).get("videos") or []
        url = videos[0].get("url") if videos else None
        return "done", url
    if status in ("failed", "failed_task"):
        return "failed", json.dumps(r, ensure_ascii=False)[:600]
    return "running", None


# ----------------------------------------------------------------- 海螺 Hailuo

HAILUO_BASE = "https://api.minimax.cn"


def _hailuo_submit(c, prompt, image, duration, aspect, resolution):
    body = {
        "model": c.get("model", "MiniMax-Hailuo-2.3"),
        "prompt": prompt,
        "first_frame_image": _b64(image),
        "duration": int(duration),
        "resolution": c.get("resolution", "1080P"),
    }
    body.update(c.get("body_extra", {}))
    r = _req("POST", f"{c.get('base', HAILUO_BASE)}/v1/video_generation",
             headers={"Authorization": f"Bearer {c['api_key']}",
                      "Content-Type": "application/json"}, json_body=body)
    base_resp = r.get("base_resp") or {}
    if base_resp.get("status_code") not in (0, None):
        raise CloudError(f"hailuo: {json.dumps(base_resp, ensure_ascii=False)}")
    return r.get("task_id") or _die_shape(r, "hailuo")


def _hailuo_poll(c, task_id):
    base = c.get("base", HAILUO_BASE)
    headers = {"Authorization": f"Bearer {c['api_key']}"}
    r = _req("GET", f"{base}/v1/query/video_generation?task_id={task_id}", headers=headers)
    status = (r.get("status") or "").lower()
    if status in ("success", "succeed"):
        file_id = r.get("file_id")
        if not file_id:
            return "failed", f"没有 file_id：{json.dumps(r, ensure_ascii=False)[:400]}"
        f = _req("GET", f"{base}/v1/files/retrieve?file_id={file_id}", headers=headers)
        url = ((f.get("file") or {}).get("download_url")) or f.get("download_url")
        return "done", url
    if status in ("fail", "failed"):
        return "failed", json.dumps(r, ensure_ascii=False)[:600]
    return "running", None


# ----------------------------------------------------------------- HappyWan（阿里百炼）

DASHSCOPE_BASE = "https://dashscope.aliyuncs.com"


def _happywan_submit(c, prompt, image, duration, aspect, resolution):
    body = {
        "model": c.get("model", "wan2.5-i2v-preview"),
        "input": {"prompt": prompt, "img_url": _b64(image)},
        "parameters": {
            "duration": int(duration),
            "resolution": c.get("resolution", "1080P"),
            "size": c.get("size", "720*1280"),
        },
    }
    body.update(c.get("body_extra", {}))
    r = _req("POST", f"{c.get('base', DASHSCOPE_BASE)}/api/v1/services/aigc/"
                     "video-generation/video-synthesis",
             headers={"Authorization": f"Bearer {c['api_key']}",
                      "Content-Type": "application/json",
                      "X-DashScope-Async": "enable"}, json_body=body)
    return (r.get("output") or {}).get("task_id") or _die_shape(r, "happywan")


def _happywan_poll(c, task_id):
    r = _req("GET", f"{c.get('base', DASHSCOPE_BASE)}/api/v1/tasks/{task_id}",
             headers={"Authorization": f"Bearer {c['api_key']}"})
    out = r.get("output") or {}
    status = (out.get("task_status") or "").upper()
    if status == "SUCCEEDED":
        return "done", out.get("video_url")
    if status in ("FAILED", "CANCELED", "UNKNOWN"):
        return "failed", json.dumps(r, ensure_ascii=False)[:600]
    return "running", None


# ----------------------------------------------------------------- Sora 2

OPENAI_BASE = "https://api.openai.com/v1"


def _sora_submit(c, prompt, image, duration, aspect, resolution):
    size = c.get("size") or ("720x1280" if aspect == "9:16" else "1280x720")
    files = {
        "model": (None, c.get("model", "sora-2")),
        "prompt": (None, prompt),
        "seconds": (None, str(int(duration))),
        "size": (None, size),
        "input_reference": (Path(image).name, Path(image).read_bytes(), "image/png"),
    }
    r = _req("POST", f"{c.get('base', OPENAI_BASE)}/videos",
             headers={"Authorization": f"Bearer {c['api_key']}"},
             files=files, timeout=300)
    return r.get("id") or _die_shape(r, "sora")


def _sora_poll(c, task_id):
    base = c.get("base", OPENAI_BASE)
    headers = {"Authorization": f"Bearer {c['api_key']}"}
    r = _req("GET", f"{base}/videos/{task_id}", headers=headers)
    status = (r.get("status") or "").lower()
    if status in ("completed", "succeeded"):
        return "done", f"{base}/videos/{task_id}/content"
    if status in ("failed", "cancelled", "canceled"):
        return "failed", json.dumps(r.get("error") or r, ensure_ascii=False)[:600]
    return "running", None


# ----------------------------------------------------------------- Veo 3.1（Gemini）

GEMINI_BASE = "https://generativelanguage.googleapis.com/v1beta"


def _veo_submit(c, prompt, image, duration, aspect, resolution):
    model = c.get("model", "veo-3.1-fast-generate-preview")
    body = {
        "instances": [{
            "prompt": prompt,
            "image": {"bytesBase64Encoded": _b64(image).split(",", 1)[1], "mimeType": "image/png"},
        }],
        "parameters": {
            "aspectRatio": aspect,
            "durationSeconds": int(duration),
            "resolution": c.get("resolution", "720p"),
        },
    }
    body.update(c.get("body_extra", {}))
    r = _req("POST", f"{c.get('base', GEMINI_BASE)}/models/{model}:predictLongRunning",
             headers={"x-goog-api-key": c["api_key"], "Content-Type": "application/json"},
             json_body=body, timeout=300)
    return r.get("name") or _die_shape(r, "veo")


def _veo_poll(c, task_id):
    r = _req("GET", f"{c.get('base', GEMINI_BASE)}/{task_id}",
             headers={"x-goog-api-key": c["api_key"]})
    if r.get("done"):
        if r.get("error"):
            return "failed", json.dumps(r["error"], ensure_ascii=False)[:600]
        resp = r.get("response") or {}
        samples = ((resp.get("generateVideoResponse") or {}).get("generatedSamples")
                   or resp.get("generatedSamples") or [])
        url = (samples[0].get("video") or {}).get("uri") if samples else None
        return ("done", url) if url else ("failed", json.dumps(resp, ensure_ascii=False)[:600])
    return "running", None


# ----------------------------------------------------------------- 调度

SUBMIT = {
    "seedance": _seedance_submit,
    "kling": _kling_submit,
    "hailuo": _hailuo_submit,
    "happywan": _happywan_submit,
    "sora": _sora_submit,
    "veo": _veo_submit,
}
POLL = {
    "seedance": _seedance_poll,
    "kling": _kling_poll,
    "hailuo": _hailuo_poll,
    "happywan": _happywan_poll,
    "sora": _sora_poll,
    "veo": _veo_poll,
}
NEEDS_AUTH = {"sora", "veo"}  # 下载产物需要带鉴权头


def _die_shape(r, provider: str):
    raise CloudError(f"{provider}: 提交返回里找不到 task id，原始响应："
                     f"{json.dumps(r, ensure_ascii=False)[:800]}")


class CloudVideo:
    def __init__(self, config: dict | None = None):
        self.cfg = config or load_config()

    def providers(self) -> list[str]:
        return list(SUBMIT)

    def generate(self, provider: str, *, image: Path, prompt: str, out: Path,
                 duration: int = 5, aspect: str = "9:16", resolution: str = "720p",
                 timeout: int = 900, poll: int = 5) -> dict:
        if provider not in SUBMIT:
            raise CloudError(f"不认识的 provider：{provider}（可选 {', '.join(SUBMIT)}）")
        conf = provider_conf(provider, self.cfg)
        log(f"{PROVIDER_LABEL.get(provider, provider)}：提交任务…")
        task_id = SUBMIT[provider](conf, prompt, Path(image), duration, aspect, resolution)
        log(f"task_id = {task_id}，开始轮询（最多 {timeout}s）")

        deadline = time.time() + timeout
        state, payload = "running", None
        while time.time() < deadline:
            time.sleep(poll)
            state, payload = POLL[provider](conf, task_id)
            if state == "done":
                break
            if state == "failed":
                raise CloudError(f"{provider} 生成失败：{payload}")
            left = int(deadline - time.time())
            log(f"  …还在跑（剩 {left}s）")
        if state != "done" or not payload:
            raise CloudError(f"{provider} 超时（{timeout}s），task_id={task_id}")

        headers = {"Authorization": f"Bearer {conf.get('api_key', '')}"} if provider in NEEDS_AUTH else None
        if provider == "veo":
            headers = {"x-goog-api-key": conf["api_key"]}
        log(f"下载成片 → {out}")
        _download(payload, Path(out), headers=headers)
        return {"provider": provider, "task_id": task_id, "url": payload,
                "path": str(out), "bytes": Path(out).stat().st_size}


def check(provider: str | None = None) -> None:
    """打印每个 provider 的配置状态，不联网。"""
    cfg = load_config()
    names = [provider] if provider else list(SUBMIT)
    for name in names:
        try:
            conf = provider_conf(name, cfg)
            has = "已配置" if conf.get("api_key") or conf.get("access_key") else "缺 key"
            extra = conf.get("model") or ""
            print(f"  {name:<10} {PROVIDER_LABEL.get(name, name):<26} {has}  {extra}")
        except CloudError as exc:
            print(f"  {name:<10} {PROVIDER_LABEL.get(name, name):<26} 未配置（{str(exc)[:60]}…）")


if __name__ == "__main__":
    print("云端视频 provider 状态：")
    check()
