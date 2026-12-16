"""
drama-studio / comfy_lib.py
============================================================================
ComfyUI 最小客户端 + 本项目用到的两套配方（分镜出图 / 视频）。
不依赖第三方 ComfyUI SDK，只用 requests；图片处理用 PIL。

设计原则：
- 不用插件里的配方系统，图在这里按本机模型名现场拼（改模型只改 MODELS）。
- 参考图统一 resize 到项目画幅后丢进 ComfyUI 的 input 目录再引用，
  这样 qwen-image-21（latent 尺寸由第一张参考图决定）输出就是目标分辨率。
============================================================================
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
import uuid
from pathlib import Path

import requests

# ---------------------------------------------------------------- 路径/常量

#: 这些是「本机实际装了什么」，换机器只改这里。
COMFY_HOST = os.environ.get("DRAMA_COMFY_HOST", "http://127.0.0.1:8188")
COMFY_ROOT = Path(
    os.environ.get(
        "DRAMA_COMFY_ROOT",
        r"D:\comfyui\ComfyUI_windows_portable_nvidia\ComfyUI_windows_portable\ComfyUI",
    )
)
COMFY_OUTPUT = COMFY_ROOT / "output"
COMFY_INPUT = COMFY_ROOT / "input"

MODELS = {
    # 文生图（角色定妆照 / 场景空镜）
    "zimage": {
        "unet": "z_image_turbo_bf16.safetensors",
        "clip": "qwen_3_4b.safetensors",
        "clip_type": "lumina2",
        "vae": "ae.safetensors",
        "steps": 8,
        "cfg": 1.0,
        "sampler": "res_multistep",
        "scheduler": "simple",
        "shift": 3.0,
    },
    # 参考图改图（分镜，保角色一致性）
    "qwen21": {
        "unet": "qwen_image_2.1_int8_convrot.safetensors",
        "clip": "qwen3vl_8b_int8_convrot.safetensors",
        "clip_type": "qwen_image",
        "vae": "qwen_image_2.1_vae_bf16.safetensors",
        "steps": 30,
        "cfg": 1.0,
        "sampler": "euler",
        "scheduler": "simple",
    },
    # 视频层（需要 umt5 文本编码器，见 check_video_ready）
    "wan_animate2": {
        "unet": "wan_animate_2_int8_convrot.safetensors",
        "clip": "umt5_xxl_fp8_e4m3fn_scaled.safetensors",
        "clip_type": "wan",
        "vae": "Wan2_1_VAE_bf16.safetensors",
        "clip_vision": "clip_vision_h.safetensors",
        "lora": "lightx2v_I2V_14B_480p_cfg_step_distill_rank64_bf16.safetensors",
    },
}

NEGATIVE_DEFAULT = (
    "低质量，模糊，畸变，多余手指，断肢，错字，水印，字幕，logo，"
    "低分辨率，过曝，曝光不足，塑料感，变形脸"
)


# ---------------------------------------------------------------- 小工具


def log(msg: str) -> None:
    print(f"[drama] {msg}", flush=True)


def ensure_dirs(*dirs: Path) -> None:
    for d in dirs:
        Path(d).mkdir(parents=True, exist_ok=True)


def parse_size(size: str) -> tuple[int, int]:
    w, h = size.lower().replace("*", "x").split("x")
    return int(w) // 8 * 8, int(h) // 8 * 8


def stable_seed(*parts: object) -> int:
    h = hashlib.sha256("|".join(str(p) for p in parts).encode("utf-8")).hexdigest()
    return int(h[:12], 16)


# ---------------------------------------------------------------- ComfyUI


class ComfyError(RuntimeError):
    pass


class Comfy:
    """只做三件事：传图、提交图、等结果。"""

    def __init__(self, host: str = COMFY_HOST, timeout: int = 900):
        self.host = host.rstrip("/")
        self.timeout = timeout
        self.client_id = str(uuid.uuid4())

    # -- 探活 ---------------------------------------------------------
    def alive(self) -> bool:
        try:
            r = requests.get(f"{self.host}/system_stats", timeout=4)
            return r.status_code == 200
        except Exception:
            return False

    def object_info(self, node: str) -> dict | None:
        try:
            r = requests.get(f"{self.host}/object_info/{node}", timeout=30)
            data = r.json()
            return data.get(node)
        except Exception:
            return None

    def available_models(self, folder: str) -> list[str]:
        """从 object_info 里读某目录下真实存在的文件名（UNETLoader 等节点的 combo）。"""
        probe = {
            "diffusion_models": "UNETLoader",
            "unet": "UNETLoader",
            "text_encoders": "CLIPLoader",
            "clip": "CLIPLoader",
            "vae": "VAELoader",
            "loras": "LoraLoaderModelOnly",
            "clip_vision": "CLIPVisionLoader",
        }.get(folder)
        if not probe:
            return []
        info = self.object_info(probe)
        if not info:
            return []
        key = {"UNETLoader": "unet_name", "CLIPLoader": "clip_name", "VAELoader": "vae_name",
               "LoraLoaderModelOnly": "lora_name", "CLIPVisionLoader": "clip_name"}[probe]
        try:
            return list(info["input"]["required"][key][0])
        except Exception:
            return []

    # -- 参考图 -------------------------------------------------------
    def stage_image(self, src: Path, size: tuple[int, int] | None = None) -> str:
        """把一张图 resize + 复制到 ComfyUI input 目录，返回可在 LoadImage 里用的文件名。"""
        from PIL import Image

        src = Path(src)
        digest = hashlib.sha1(f"{src}:{src.stat().st_mtime_ns}:{size}".encode()).hexdigest()[:12]
        dst = COMFY_INPUT / f"drama_{digest}_{src.stem}.png"
        if not dst.exists():
            img = Image.open(src)
            img = img.convert("RGB")
            if size:
                img = _cover_resize(img, size)
            img.save(dst)
        ensure_dirs(COMFY_INPUT)
        if not dst.exists():
            shutil.copyfile(src, dst)
        return dst.name

    # -- 提交/等待 ----------------------------------------------------
    def submit(self, graph: dict) -> str:
        payload = {"prompt": graph, "client_id": self.client_id}
        r = requests.post(f"{self.host}/prompt", json=payload, timeout=60)
        if r.status_code != 200:
            detail = ""
            try:
                body = r.json()
                detail = json.dumps(body.get("node_errors") or body, ensure_ascii=False)[:1200]
            except Exception:
                detail = r.text[:1200]
            raise ComfyError(f"提交失败 HTTP {r.status_code}: {detail}")
        return r.json()["prompt_id"]

    def wait(self, prompt_id: str, timeout: int | None = None) -> dict:
        timeout = timeout or self.timeout
        t0 = time.time()
        while time.time() - t0 < timeout:
            r = requests.get(f"{self.host}/history/{prompt_id}", timeout=20)
            hist = r.json() or {}
            if prompt_id in hist:
                entry = hist[prompt_id]
                status = entry.get("status", {})
                if status.get("status_str") == "error":
                    msgs = status.get("messages") or []
                    raise ComfyError(f"执行报错: {json.dumps(msgs, ensure_ascii=False)[:1500]}")
                if status.get("completed") or entry.get("outputs"):
                    return entry
            time.sleep(2)
        raise ComfyError(f"等待超时（{timeout}s），prompt_id={prompt_id}")

    def run(self, graph: dict, timeout: int | None = None) -> dict:
        pid = self.submit(graph)
        log(f"已提交 prompt_id={pid}")
        return self.wait(pid, timeout=timeout)

    # -- 取产物 -------------------------------------------------------
    def collect(self, entry: dict, out_dir: Path, prefix: str | None = None) -> list[Path]:
        """把 outputs 里所有文件从 ComfyUI output 搬到项目目录。"""
        out_dir = Path(out_dir)
        ensure_dirs(out_dir)
        got: list[Path] = []
        for node_id, out in (entry.get("outputs") or {}).items():
            for kind in ("images", "videos", "gifs", "audio"):
                for item in out.get(kind) or []:
                    fn = item.get("filename")
                    if not fn:
                        continue
                    src = COMFY_OUTPUT / item.get("subfolder", "") / fn
                    if not src.exists():
                        log(f"产物找不到：{src}")
                        continue
                    ext = src.suffix
                    name = f"{prefix}{ext}" if prefix else fn
                    dst = out_dir / name
                    shutil.copyfile(src, dst)
                    got.append(dst)
        return got


def _cover_resize(img, size: tuple[int, int]):
    """等比放大到盖住目标框再居中裁切（短剧画幅统一，不拉伸人脸）。"""
    from PIL import Image

    tw, th = size
    w, h = img.size
    scale = max(tw / w, th / h)
    img = img.resize((max(1, round(w * scale)), max(1, round(h * scale))), Image.LANCZOS)
    left = (img.width - tw) // 2
    top = (img.height - th) // 2
    return img.crop((left, top, left + tw, top + th))


# ---------------------------------------------------------------- 配方：出图


def graph_zimage(prompt: str, size: tuple[int, int], seed: int, negative: str = "") -> dict:
    m = MODELS["zimage"]
    w, h = size
    g = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": m["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": m["clip"], "type": m["clip_type"]}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": m["vae"]}},
        "4": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["2", 0]}},
        "5": {"class_type": "CLIPTextEncode", "inputs": {"text": negative or "", "clip": ["2", 0]}},
        "6": {"class_type": "EmptySD3LatentImage", "inputs": {"width": w, "height": h, "batch_size": 1}},
        "7": {"class_type": "ModelSamplingAuraFlow", "inputs": {"model": ["1", 0], "shift": m["shift"]}},
        "8": {
            "class_type": "KSampler",
            "inputs": {
                "model": ["7", 0],
                "positive": ["4", 0],
                "negative": ["5", 0],
                "latent_image": ["6", 0],
                "seed": seed,
                "steps": m["steps"],
                "cfg": m["cfg"],
                "sampler_name": m["sampler"],
                "scheduler": m["scheduler"],
                "denoise": 1.0,
            },
        },
        "9": {"class_type": "VAEDecode", "inputs": {"samples": ["8", 0], "vae": ["3", 0]}},
        "10": {"class_type": "SaveImage", "inputs": {"images": ["9", 0], "filename_prefix": "drama"}},
    }
    return g


def graph_qwen21(
    prompt: str,
    refs: list[str],
    seed: int,
    negative: str = "",
    resolution: int = 0,
    steps: int | None = None,
    prefix: str = "drama",
) -> dict:
    """Qwen-Image 2.1 图生图：latent 由 TextEncodeQwenImage21 按第一张参考图给。"""
    if not refs:
        raise ValueError("qwen21 需要至少一张参考图")
    m = MODELS["qwen21"]
    g = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": m["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "QwenImage21Cache", "inputs": {"model": ["1", 0], "device": "auto", "dtype": "default"}},
        "3": {"class_type": "CLIPLoader", "inputs": {"clip_name": m["clip"], "type": m["clip_type"], "device": "default"}},
        "4": {"class_type": "VAELoader", "inputs": {"vae_name": m["vae"]}},
    }
    image_inputs = {}
    for i, name in enumerate(refs):
        nid = str(5 if i == 0 else 20 + i)
        g[nid] = {"class_type": "LoadImage", "inputs": {"image": name, "upload": "image"}}
        image_inputs[f"images.image_{i + 1}"] = [nid, 0]
    g["6"] = {
        "class_type": "TextEncodeQwenImage21",
        "inputs": {
            "clip": ["3", 0],
            "vae": ["4", 0],
            "prompt": prompt,
            "negative_prompt": negative or " ",
            "resolution": resolution,
            **image_inputs,
        },
    }
    g["7"] = {
        "class_type": "KSampler",
        "inputs": {
            "model": ["2", 0],
            "positive": ["6", 0],
            "negative": ["6", 1],
            "latent_image": ["6", 2],
            "seed": seed,
            "steps": steps or m["steps"],
            "cfg": m["cfg"],
            "sampler_name": m["sampler"],
            "scheduler": m["scheduler"],
            "denoise": 1.0,
        },
    }
    g["8"] = {"class_type": "VAEDecode", "inputs": {"samples": ["7", 0], "vae": ["4", 0]}}
    g["9"] = {"class_type": "SaveImage", "inputs": {"images": ["8", 0], "filename_prefix": prefix}}
    return g


# ---------------------------------------------------------------- 配方：视频


def check_video_ready(comfy: Comfy) -> tuple[bool, list[str]]:
    """看看本机能不能跑 wan_animate2 图生视频，返回 (能否, 缺什么)。"""
    m = MODELS["wan_animate2"]
    missing = []
    if m["unet"] not in comfy.available_models("diffusion_models"):
        missing.append(f"diffusion_models/{m['unet']}")
    if m["clip"] not in comfy.available_models("text_encoders"):
        missing.append(f"text_encoders/{m['clip']}  ← 这条一般是要补的（约 6.7GB）")
    if m["vae"] not in comfy.available_models("vae"):
        missing.append(f"vae/{m['vae']}")
    if not missing and m["lora"] not in comfy.available_models("loras"):
        missing.append(f"loras/{m['lora']}（可选加速，缺了会退回普通采样）")
    return (not missing), missing


def graph_wan_animate2(
    prompt: str,
    ref_image: str,
    size: tuple[int, int],
    length: int = 33,
    seed: int = 0,
    negative: str = "",
    prefix: str = "drama_v",
    fps: int = 16,
    use_lora: bool = True,
) -> dict:
    """WanAnimate2 图生视频：reference_image + 文本条件 → 一段连续帧。

    length 必须是 4n+1（17/33/49/81）。8GB 显存建议 33~49 帧、480p。
    """
    m = MODELS["wan_animate2"]
    w, h = size
    g = {
        "1": {"class_type": "UNETLoader", "inputs": {"unet_name": m["unet"], "weight_dtype": "default"}},
        "2": {"class_type": "CLIPLoader", "inputs": {"clip_name": m["clip"], "type": m["clip_type"], "device": "default"}},
        "3": {"class_type": "VAELoader", "inputs": {"vae_name": m["vae"]}},
        "4": {"class_type": "CLIPVisionLoader", "inputs": {"clip_name": m["clip_vision"]}},
        "5": {"class_type": "LoadImage", "inputs": {"image": ref_image, "upload": "image"}},
        "6": {"class_type": "CLIPVisionEncode", "inputs": {"clip_vision": ["4", 0], "image": ["5", 0], "crop": "none"}},
        "7": {"class_type": "CLIPTextEncode", "inputs": {"text": prompt, "clip": ["2", 0]}},
        "8": {"class_type": "CLIPTextEncode", "inputs": {"text": negative or "模糊, 畸变, 闪烁, 画面抖动, 多手多脚", "clip": ["2", 0]}},
    }
    model_ref = ["1", 0]
    if use_lora and m["lora"]:
        g["9"] = {
            "class_type": "LoraLoaderModelOnly",
            "inputs": {"model": ["1", 0], "lora_name": m["lora"], "strength_model": 1.0},
        }
        model_ref = ["9", 0]
    g["10"] = {"class_type": "WanAnimate2Cache", "inputs": {"model": model_ref, "device": "cpu", "dtype": "default"}}
    g["11"] = {
        "class_type": "WanAnimate2ToVideo",
        "inputs": {
            "positive": ["7", 0],
            "negative": ["8", 0],
            "vae": ["3", 0],
            "width": w,
            "height": h,
            "length": length,
            "batch_size": 1,
            "video_frame_offset": 0,
            "pose_strength": 1.0,
            "pose_start_percent": 0.0,
            "pose_end_percent": 1.0,
            "reference_image_strength": 1.0,
            "reference_image": ["5", 0],
            "clip_vision_output": ["6", 0],
        },
    }
    steps = 4 if use_lora else 20
    g["12"] = {
        "class_type": "KSampler",
        "inputs": {
            "model": ["10", 0],
            "positive": ["11", 0],
            "negative": ["11", 1],
            "latent_image": ["11", 2],
            "seed": seed,
            "steps": steps,
            "cfg": 1.0 if use_lora else 5.0,
            "sampler_name": "euler",
            "scheduler": "simple",
            "denoise": 1.0,
        },
    }
    g["13"] = {"class_type": "VAEDecode", "inputs": {"samples": ["12", 0], "vae": ["3", 0]}}
    g["14"] = {"class_type": "CreateVideo", "inputs": {"images": ["13", 0], "fps": float(fps), "codec": "h264"}}
    g["15"] = {"class_type": "SaveVideo", "inputs": {"video": ["14", 0], "filename_prefix": prefix, "format": "mp4", "codec": "h264"}}
    return g
