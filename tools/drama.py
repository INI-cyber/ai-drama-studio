#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
drama-studio / drama.py —— AI 短剧一条龙 CLI
============================================================================
把「一句话创意」变成能直接发的竖屏短剧 mp4：

    init   →  cast   →  shot   →  clip   →  voice   →  subs   →  render
   建项目   定妆照    分镜图     动镜头     配音       字幕      成片

所有中间产物都落在 projects/<项目>/ 里，每一步都能单独重跑、单独换。

常用：
    python tools/drama.py check
    python tools/drama.py init my-drama --title "雨夜" --style "赛博朋克，青橙对比，35mm 胶片"
    python tools/drama.py cast my-drama
    python tools/drama.py shot my-drama
    python tools/drama.py clip my-drama --engine kenburns
    python tools/drama.py voice my-drama
    python tools/drama.py subs my-drama
    python tools/drama.py render my-drama
============================================================================
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import requests

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.stderr.reconfigure(encoding="utf-8", errors="replace")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import comfy_lib as C  # noqa: E402

ROOT = HERE.parent
PROJECTS = ROOT / "projects"

FFMPEG_CANDIDATES = [
    Path(
        r"D:\comfyui\ComfyUI_windows_portable_nvidia\ComfyUI_windows_portable"
        r"\python_embeded\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
    ),
    Path(r"C:\ffmpeg\bin\ffmpeg.exe"),
]
FONT = r"C\:/Windows/Fonts/msyh.ttc"


# ---------------------------------------------------------------- 通用


def die(msg: str, code: int = 1):
    print(f"[drama][X] {msg}", flush=True)
    sys.exit(code)


def ok(msg: str):
    print(f"[drama][OK] {msg}", flush=True)


def find_ffmpeg() -> Path:
    env = os.environ.get("DRAMA_FFMPEG")
    if env and Path(env).exists():
        return Path(env)
    for p in FFMPEG_CANDIDATES:
        if p.exists():
            return p
    which = shutil.which("ffmpeg")
    if which:
        return Path(which)
    die("找不到 ffmpeg。设环境变量 DRAMA_FFMPEG 指向 ffmpeg.exe")


def ff(*args: str, capture: bool = False) -> str:
    cmd = [str(find_ffmpeg()), "-hide_banner", "-loglevel", "error", "-y", *args]
    if capture:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            die(f"ffmpeg 失败：{' '.join(args[:6])} ...\n{(r.stderr or '')[-1500:]}")
        return r.stdout or ""
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        die(f"ffmpeg 失败：{' '.join(args[:6])} ...\n{(r.stderr or '')[-1500:]}")
    return r.stderr or ""


def project_path(name: str) -> Path:
    p = PROJECTS / name
    if not (p / "project.json").exists():
        die(f"没有这个项目：{p}（先 init）")
    return p


def load(pdir: Path) -> dict:
    return json.loads((pdir / "project.json").read_text(encoding="utf-8"))


def save(pdir: Path, data: dict) -> None:
    (pdir / "project.json").write_text(
        json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def edges(pdir: Path) -> dict:
    return {
        "cast": pdir / "characters",
        "shots": pdir / "shots",
        "clips": pdir / "clips",
        "audio": pdir / "audio",
        "out": pdir / "out",
        "work": pdir / ".work",
    }


SHOT_KEYS = ["id", "beat", "scene", "action", "camera", "duration", "chars", "lines", "motion"]

CAMERA_WORDS = {
    "wide": "广角全景，人物居中偏下，环境占画面大半",
    "medium": "中景，腰部以上，背景虚化",
    "close": "面部近景特写，浅景深，眼神清晰",
    "extreme-close": "大特写，只保留眼睛或手部细节",
    "ots": "过肩镜头，前景压暗，视线指向画面深处",
    "low": "低角度仰拍，人物有压迫感",
    "high": "高角度俯拍，人物显得孤立",
    "pov": "第一人称视角，画面轻微倾斜",
}

MOTION_WORDS = {
    "zoom_in": "缓慢推近",
    "zoom_out": "缓慢拉远",
    "pan_left": "向左横移",
    "pan_right": "向右横移",
    "tilt_up": "向上摇",
    "tilt_down": "向下摇",
    "static": "固定机位",
}


# ---------------------------------------------------------------- init


def cmd_init(args):
    pdir = PROJECTS / args.name
    if (pdir / "project.json").exists() and not args.force:
        die(f"项目已存在：{pdir}（要覆盖加 --force）")
    e = edges(pdir)
    for d in e.values():
        d.mkdir(parents=True, exist_ok=True)

    size = args.size
    data = {
        "name": args.name,
        "title": args.title or args.name,
        "logline": args.logline or "一句话把冲突说清楚：谁、想要什么、被什么挡住。",
        "style": args.style
        or "竖屏电影感短剧，写实摄影，柔光，浅景深，色彩克制，35mm 胶片质感",
        "format": {"size": size, "fps": int(args.fps), "subtitle": True},
        "seed": C.stable_seed(args.name),
        "characters": {
            "lead": {
                "name": "林晚",
                "voice": "zh-CN-XiaoxiaoNeural",
                "look": "24岁中国女性，黑色长直发，冷白皮，细眉眼，穿深灰风衣，胸前一枚银色小吊坠，神情克制",
                "ref": "characters/lead.png",
            },
            "other": {
                "name": "陈默",
                "voice": "zh-CN-YunxiNeural",
                "look": "28岁中国男性，短发微乱，下颌有淡胡茬，穿黑色高领毛衣，眼神沉",
                "ref": "characters/other.png",
            },
        },
        "shots": [
            {
                "id": "s01",
                "beat": "开场钩子",
                "scene": "雨夜的老城区巷口，霓虹招牌映在积水里，暖黄路灯打在伞面的水珠上",
                "action": "林晚撑着黑伞站在巷口抬头看二楼窗户，雨水顺着伞骨滴落",
                "camera": "wide",
                "duration": 3.5,
                "chars": ["lead"],
                "motion": "zoom_in",
                "lines": [],
            },
            {
                "id": "s02",
                "beat": "情绪建立",
                "scene": "狭窄楼梯间，昏黄壁灯，墙皮剥落，楼梯扶手锈迹斑斑",
                "action": "林晚抬手敲门，指节停在半空，犹豫了一下又收回",
                "camera": "close",
                "duration": 3.0,
                "chars": ["lead"],
                "motion": "static",
                "lines": [{"who": "lead", "text": "……你还在吗。", "at": 0.6}],
            },
            {
                "id": "s03",
                "beat": "反转收尾",
                "scene": "门开了一条缝，室内冷白灯光切在走廊地板上，门后是陈默的半张脸",
                "action": "陈默低头看着门外的林晚，两人之间隔着一道门缝的光",
                "camera": "medium",
                "duration": 3.5,
                "chars": ["lead", "other"],
                "motion": "zoom_out",
                "lines": [
                    {"who": "other", "text": "你不该来的。", "at": 0.4},
                ],
            },
        ],
    }
    save(pdir, data)
    ok(f"项目已建：{pdir}")
    print("  下一步：python tools/drama.py cast " + args.name)


# ---------------------------------------------------------------- cast


def cmd_cast(args):
    pdir = project_path(args.name)
    data = load(pdir)
    e = edges(pdir)
    comfy = C.Comfy()
    if not comfy.alive():
        die("ComfyUI 没起来。先跑 comfy_control start，或手动启动 ComfyUI")

    w, h = C.parse_size(data["format"]["size"])
    for key, ch in data["characters"].items():
        out_png = pdir / ch.get("ref", f"characters/{key}.png")
        if out_png.exists() and not args.force:
            ok(f"跳过（已有定妆照）：{out_png.name}")
            continue
        prompt = (
            f"{data['style']}。角色定妆照，半身，正对镜头，{ch['look']}。"
            "干净的浅灰背景，均匀柔光，无道具，无文字"
        )
        seed = C.stable_seed(data.get("seed"), "cast", key)
        graph = C.graph_zimage(prompt, (832, 1216), seed, negative=C.NEGATIVE_DEFAULT)
        if args.dry:
            print(prompt)
            continue
        log = C.log
        log(f"出定妆照：{ch['name']}")
        entry = comfy.run(graph, timeout=600)
        got = comfy.collect(entry, out_png.parent, prefix=out_png.stem)
        if not got:
            die(f"{key} 没有产物")
        if got[0] != out_png:
            shutil.move(str(got[0]), out_png)
        ok(f"{ch['name']} → {out_png.relative_to(pdir)}")


# ---------------------------------------------------------------- shot


def compose_prompt(data: dict, shot: dict, extra: str = "", video: bool = False) -> str:
    """拼一条镜头提示词。

    video=False：出静态分镜图用（强调「取运动中的关键帧」）。
    video=True ：交给视频模型用（强调整段持续的运动与真实动作）。
    """
    chars = [data["characters"][c] for c in shot.get("chars", []) if c in data["characters"]]
    look_block = "；".join(c["look"] for c in chars)
    cam = CAMERA_WORDS.get(shot.get("camera", "medium"), shot.get("camera", ""))
    motion = MOTION_WORDS.get(shot.get("motion", "static"), "")
    parts = [
        data["style"],
        f"镜头：{shot.get('scene', '')}",
        f"动作：{shot.get('action', '')}",
    ]
    if look_block:
        parts.append(f"人物（严格保持以下外观，与参考图同一人）：{look_block}")
    if cam:
        parts.append(f"机位：{cam}")
    if motion:
        if video:
            parts.append(f"运镜：{motion}，整段持续运动，动作自然连贯，人物面部稳定不变形")
        else:
            parts.append(f"运镜意图：{motion}（这一帧取运动中的关键瞬间）")
    if video:
        parts.append("首帧与参考图一致，人物五官全程不变，光影统一，无字幕无文字")
    else:
        parts.append("竖屏构图，人物面部清晰，电影级调色，细腻光影，无文字水印")
    if extra:
        parts.append(extra)
    return "。".join(p.strip("。 ") for p in parts if p and p.strip())


def shot_refs(data: dict, shot: dict, pdir: Path, comfy: C.Comfy, size) -> list[str]:
    """参考图 = 角色定妆照（按 chars 顺序）+（可选）上一镜成图。

    上一镜只在 shot 里写 "ref_prev": true 时才当参考：同场景续接很有用，
    换场景反而会把人粘到上一镜的布景里，所以默认不接。
    """
    refs: list[str] = []
    for ckey in shot.get("chars", []):
        ch = data["characters"].get(ckey)
        if not ch:
            continue
        ref = pdir / ch.get("ref", "")
        if ref.exists():
            refs.append(comfy.stage_image(ref, size))
    prev = shot.get("_prev_frame")
    if shot.get("ref_prev") and prev and Path(prev).exists():
        refs.append(comfy.stage_image(Path(prev), size))
    return refs


def cmd_shot(args):
    pdir = project_path(args.name)
    data = load(pdir)
    e = edges(pdir)
    comfy = C.Comfy()
    if not comfy.alive():
        die("ComfyUI 没起来")
    size = C.parse_size(data["format"]["size"])

    targets = data["shots"]
    if args.only:
        wanted = set(args.only.split(","))
        targets = [s for s in data["shots"] if s["id"] in wanted]
        if not targets:
            die(f"没有这些镜头：{args.only}")

    prev_frame = None
    for shot in data["shots"]:
        # 连贯性：用上一镜的成图当软参考（只给紧邻的下一镜）
        shot["_prev_frame"] = str(prev_frame) if prev_frame else None
        if shot not in targets:
            out = e["shots"] / f"{shot['id']}.png"
            prev_frame = out if out.exists() else prev_frame
            continue

        out_png = e["shots"] / f"{shot['id']}.png"
        if out_png.exists() and not args.force:
            ok(f"跳过（已有）：{shot['id']}")
            prev_frame = out_png
            continue
        refs = shot_refs(data, shot, pdir, comfy, size)
        if not refs and not args.no_ref:
            die(f"{shot['id']} 没有可用参考图：先跑 cast，或给镜头配 chars")
        prompt = compose_prompt(data, shot, args.extra or "")
        seed = C.stable_seed(data.get("seed"), "shot", shot["id"])
        C.log(f"出分镜 {shot['id']}（{shot.get('beat','')}）参考图 {len(refs)} 张")
        if args.dry:
            print("  prompt:", prompt)
            prev_frame = None
            continue
        graph = C.graph_qwen21(
            prompt, refs, seed,
            negative=C.NEGATIVE_DEFAULT,
            resolution=args.resolution,
            steps=args.steps,
            prefix=f"drama_{data['name']}_{shot['id']}",
        )
        entry = comfy.run(graph, timeout=args.timeout)
        got = comfy.collect(entry, e["shots"], prefix=shot["id"])
        if not got:
            die(f"{shot['id']} 没有产物")
        if got[0].suffix.lower() != ".png":
            shutil.move(str(got[0]), str(out_png))
        ok(f"{shot['id']} → {out_png.name}")
        shot.setdefault("status", {})["shot"] = "done"
        prev_frame = out_png
        save(pdir, data)


# ---------------------------------------------------------------- clip


def kenburns(src: Path, dst: Path, duration: float, motion: str, size, fps: int):
    w, h = size
    frames = max(2, round(duration * fps))
    up = (
        f"scale={w * 2}:{h * 2}:force_original_aspect_ratio=increase,"
        f"crop={w * 2}:{h * 2}"
    )
    rate = 1.12 / frames
    if motion == "zoom_in":
        zp = f"z='min(1+{rate:.6f}*on,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    elif motion == "zoom_out":
        zp = f"z='max(1.12-{rate:.6f}*on,1)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    elif motion == "pan_left":
        zp = f"z=1.1:x='(iw-iw/zoom)*(1-on/{frames})':y='ih/2-(ih/zoom/2)'"
    elif motion == "pan_right":
        zp = f"z=1.1:x='(iw-iw/zoom)*(on/{frames})':y='ih/2-(ih/zoom/2)'"
    elif motion == "tilt_up":
        zp = f"z=1.1:x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*(1-on/{frames})'"
    elif motion == "tilt_down":
        zp = f"z=1.1:x='iw/2-(iw/zoom/2)':y='(ih-ih/zoom)*(on/{frames})'"
    else:  # static：给一点点呼吸，避免死图
        zp = f"z='1+0.02*on/{frames}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
    vf = f"{up},zoompan={zp}:d=1:s={w}x{h}:fps={fps},setsar=1,format=yuv420p"
    ff(
        "-loop", "1", "-framerate", str(fps), "-t", f"{duration:.3f}", "-i", str(src),
        "-vf", vf, "-frames:v", str(frames),
        "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-an", str(dst),
    )


def normalize_clip(src: Path, dst: Path, dur: float, size, fps: int):
    """把任意来路的视频（本地 wan / 云端 API）拉齐到项目画幅、帧率、时长。"""
    ff("-i", str(src), "-t", f"{dur:.3f}", "-r", str(fps),
       "-vf", f"scale={size[0]}:{size[1]}:force_original_aspect_ratio=increase,"
              f"crop={size[0]}:{size[1]},setsar=1,format=yuv420p",
       "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-an", str(dst))


def cmd_clip(args):
    pdir = project_path(args.name)
    data = load(pdir)
    e = edges(pdir)
    size = C.parse_size(data["format"]["size"])
    fps = int(data["format"].get("fps", 30))
    C.ensure_dirs(e["clips"])

    if args.engine == "wan":
        comfy = C.Comfy()
        ready, missing = C.check_video_ready(comfy)
        if not ready:
            die("视频层还没就绪，缺：\n  - " + "\n  - ".join(missing) +
                "\n补法：把 umt5_xxl_fp8_e4m3fn_scaled.safetensors 放进 "
                f"{C.COMFY_ROOT / 'models' / 'text_encoders'}（可从 hf-mirror 下）")
        ok("视频层模型齐全，开始逐镜图生视频")

    cloud_cv, provider = None, ""
    if args.engine == "cloud":
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        import video_api  # noqa: PLC0415

        cloud_cv = video_api.CloudVideo()
        provider = args.provider or cloud_cv.cfg.get("default_provider") or "seedance"
        if not args.dry:
            try:
                video_api.provider_conf(provider, cloud_cv.cfg)  # 提前校验密钥，别跑到一半才报
            except video_api.CloudError as exc:
                die(str(exc))
        ok(f"云端视频：{video_api.PROVIDER_LABEL.get(provider, provider)}，逐镜图生视频")

    for shot in data["shots"]:
        sid = shot["id"]
        dst = e["clips"] / f"{sid}.mp4"
        if dst.exists() and not args.force:
            ok(f"跳过（已有片段）：{sid}")
            continue
        src = e["shots"] / f"{sid}.png"
        if not src.exists():
            die(f"缺分镜图：{src}（先跑 shot）")
        dur = float(shot.get("duration", 3.0))

        if args.engine == "wan":
            comfy = C.Comfy()
            name = comfy.stage_image(src, size)
            length = 33 if dur <= 2.5 else 49
            graph = C.graph_wan_animate2(
                compose_prompt(data, shot, video=True), name, (480, 832), length=length,
                seed=C.stable_seed(data.get("seed"), "vid", sid), fps=16,
                prefix=f"drama_{data['name']}_{sid}",
            )
            entry = comfy.run(graph, timeout=args.timeout)
            got = comfy.collect(entry, e["work"], prefix=f"{sid}_raw")
            if not got:
                die(f"{sid} 视频没有产物")
            normalize_clip(got[0], dst, dur, size, fps)

        elif args.engine == "cloud":
            aspect = args.aspect or ("9:16" if size[1] >= size[0] else "16:9")
            # 云模型普遍只有 5s / 10s 档，按镜头长度就近取
            api_dur = 10 if dur > 6 else 5
            prompt = compose_prompt(data, shot, video=True)
            if args.dry:
                print(f"  [dry] {sid} → {provider} | {api_dur}s {aspect} "
                      f"{args.resolution}\n        图：{src}\n        词：{prompt}")
                continue
            raw = e["work"] / f"{sid}_cloud.mp4"
            C.ensure_dirs(e["work"])
            try:
                info = cloud_cv.generate(
                    provider, image=src, prompt=prompt, out=raw,
                    duration=api_dur, aspect=aspect, resolution=args.resolution,
                    timeout=args.timeout,
                )
            except Exception as exc:  # noqa: BLE001
                die(f"{sid} 云端生成失败：{exc}")
            C.log(f"{sid} 云端返回 {info['bytes'] / 1e6:.1f}MB → 拉齐画幅/时长")
            normalize_clip(raw, dst, dur, size, fps)

        else:
            kenburns(src, dst, dur, shot.get("motion", "zoom_in"), size, fps)
        ok(f"片段就绪 {sid}（{dur}s，{shot.get('motion')}）")


# ---------------------------------------------------------------- voice


VOICE_ALIAS = {
    "lead": "zh-CN-XiaoxiaoNeural",
    "other": "zh-CN-YunxiNeural",
}


def tts_one(text: str, voice: str, dst: Path) -> bool:
    """优先 edge-tts（音色自然、多角色），失败退回 Windows SAPI（离线）。"""
    edge = ["-m", "edge_tts", "--voice", voice, "--text", text, "--write-media", str(dst)]
    candidates = ([os.environ["DRAMA_PYTHON"]] if os.environ.get("DRAMA_PYTHON") else []) + [sys.executable]
    for py in candidates:
        r = subprocess.run([py, *edge], capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode == 0 and dst.exists() and dst.stat().st_size > 1000:
            return True
    # SAPI 兜底
    ps = (
        "Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.SelectVoice('Microsoft Huihui Desktop'); "
        f"$s.SetOutputToWaveFile('{dst.with_suffix('.wav')}'); $s.Speak('{text.replace(chr(39), chr(39)*2)}'); "
        "$s.Dispose()"
    )
    subprocess.run(["pwsh", "-NoProfile", "-Command", ps], capture_output=True, text=True)
    return dst.with_suffix(".wav").exists()


def cmd_voice(args):
    pdir = project_path(args.name)
    data = load(pdir)
    e = edges(pdir)
    C.ensure_dirs(e["audio"])
    made = 0
    for shot in data["shots"]:
        sid = shot["id"]
        lines = shot.get("lines") or []
        dst = e["audio"] / f"{sid}.m4a"
        if dst.exists() and not args.force:
            ok(f"跳过（已有配音）：{sid}")
            continue
        if not lines:
            continue
        parts = []
        for i, line in enumerate(lines):
            who = line.get("who", "lead")
            voice = (
                data["characters"].get(who, {}).get("voice")
                or VOICE_ALIAS.get(who)
                or "zh-CN-XiaoxiaoNeural"
            )
            raw = e["work"] / f"{sid}_{i}.mp3"
            C.ensure_dirs(e["work"])
            if not tts_one(line["text"], voice, raw):
                die(f"配音失败：{sid} 第 {i+1} 句")
            parts.append((raw, float(line.get("at", 0.0))))
        # 按 at 时间点错位混成一条音轨
        inputs, filters, labels = [], [], []
        for i, (raw, at) in enumerate(parts):
            src = raw if raw.exists() else raw.with_suffix(".wav")
            inputs += ["-i", str(src)]
            ms = int(at * 1000)
            filters.append(f"[{i}:a]aresample=48000,adelay={ms}|{ms}[a{i}]")
            labels.append(f"[a{i}]")
        fc = ";".join(filters) + f";{''.join(labels)}amix=inputs={len(parts)}:normalize=0[aout]"
        ff(*inputs, "-filter_complex", fc, "-map", "[aout]", "-c:a", "aac", "-b:a", "192k", str(dst))
        ok(f"配音就绪 {sid}（{len(parts)} 句）")
        made += 1
    if not made:
        C.log("这轮没有新配音")


# ---------------------------------------------------------------- subs


def srt_time(t: float) -> str:
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    ms = int(round((t - int(t)) * 1000))
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def cmd_subs(args):
    pdir = project_path(args.name)
    data = load(pdir)
    e = edges(pdir)
    cursor = 0.0
    items = []
    for shot in data["shots"]:
        dur = float(shot.get("duration", 3.0))
        for line in shot.get("lines") or []:
            start = cursor + float(line.get("at", 0.0))
            # 字幕时长：按字数估算，不超过镜头剩余时间
            est = max(1.2, min(dur - float(line.get("at", 0.0)), len(line["text"]) * 0.22 + 0.8))
            items.append((start, start + est, line["text"]))
        cursor += dur
    out = pdir / "subs.srt"
    buf = []
    for i, (a, b, text) in enumerate(items, 1):
        buf.append(f"{i}\n{srt_time(a)} --> {srt_time(b)}\n{text}\n")
    out.write_text("\n".join(buf), encoding="utf-8")
    ok(f"字幕 {len(items)} 条 → {out.name}，总时长 {cursor:.1f}s")


# ---------------------------------------------------------------- render


def cmd_render(args):
    pdir = project_path(args.name)
    data = load(pdir)
    e = edges(pdir)
    size = data["format"]["size"]
    w, h = C.parse_size(size)
    fps = int(data["format"].get("fps", 30))
    C.ensure_dirs(e["out"], e["work"])

    clips = []
    for shot in data["shots"]:
        clip = e["clips"] / f"{shot['id']}.mp4"
        if not clip.exists():
            die(f"缺片段 {shot['id']}（先跑 clip）")
        clips.append(clip)

    # 1) 统一参数后拼成无声主片
    silent = e["work"] / "silent.mp4"
    lst = e["work"] / "concat.txt"
    lst.write_text("\n".join(f"file '{c.as_posix()}'" for c in clips), encoding="utf-8")
    ff("-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", str(silent))
    total = sum(float(s.get("duration", 3.0)) for s in data["shots"])
    ok(f"主片拼接完成：{len(clips)} 镜 / {total:.1f}s")

    # 2) 混音：台词（按镜头起点延迟）+ 可选 BGM（-22dB 垫底，自动循环）
    audio_files = [(e["audio"] / f"{s['id']}.m4a", i) for i, s in enumerate(data["shots"])]
    audio_files = [(p, i) for p, i in audio_files if p.exists()]

    bgm_path = args.bgm or data.get("bgm")
    bgm = None
    if bgm_path:
        cand = Path(bgm_path)
        if not cand.is_absolute():
            cand = pdir / bgm_path
        if cand.exists():
            bgm = cand
        else:
            C.log(f"BGM 找不到，跳过：{cand}")

    mixed = e["work"] / "mix.m4a"
    has_voice = bool(audio_files)
    if has_voice or bgm:
        inputs, filters, labels = [], [], []
        idx = 0
        for path, shot_index in audio_files:
            inputs += ["-i", str(path)]
            ms = int(sum(float(data["shots"][j].get("duration", 3.0)) for j in range(shot_index)) * 1000)
            filters.append(f"[{idx}:a]aresample=48000,adelay={ms}|{ms},apad[a{idx}]")
            labels.append(f"[a{idx}]")
            idx += 1
        if bgm:
            inputs += ["-stream_loop", "-1", "-i", str(bgm)]
            filters.append(
                f"[{idx}:a]aresample=48000,volume={args.bgm_volume},atrim=0:{total:.3f},"
                f"apad=whole_dur={total:.3f}[abgm]"
            )
            labels.append("[abgm]")
        body = ";".join(filters) + f";{''.join(labels)}amix=inputs={len(labels)}:normalize=0," \
               f"atrim=0:{total:.3f},loudnorm=I=-16:TP=-1.5:LRA=11[aout]"
        ff(*inputs, "-filter_complex", body, "-map", "[aout]", "-ar", "48000",
           "-c:a", "aac", "-b:a", "192k", str(mixed))
        ok(f"音轨混合完成：台词 {len(audio_files)} 段" + ("（含 BGM）" if bgm else ""))
    else:
        C.log("没有配音也没有 BGM，出无声片")

    # 3) 出片（可选烧字幕）
    base = e["out"] / f"{data['name']}.mp4"
    subbed = e["out"] / f"{data['name']}_字幕.mp4"
    sub_file = pdir / "subs.srt"
    audio_in = ["-i", str(mixed)] if (audio_files or bgm) else []
    has_audio = bool(audio_in)

    ff("-i", str(silent), *audio_in, "-c:v", "copy", "-c:a", "aac",
       *(["-shortest"] if has_audio else []), str(base))
    ok(f"成片：{base}")

    if data["format"].get("subtitle", True) and sub_file.exists():
        esc = sub_file.as_posix().replace(":", r"\:").replace("'", r"\'")
        style = (
            "FontName=Microsoft YaHei,FontSize=18,PrimaryColour=&H00FFFFFF,"
            "OutlineColour=&H00000000,BorderStyle=3,Outline=1.2,Shadow=0,"
            "MarginV=64,Alignment=2"
        )
        vf = f"subtitles='{esc}':force_style='{style}'"
        try:
            ff("-i", str(silent), *audio_in, "-vf", vf,
               "-c:v", "libx264", "-preset", "medium", "-crf", "19",
               "-c:a", "aac", "-b:a", "192k",
               *(["-shortest"] if has_audio else []), str(subbed))
            ok(f"字幕版：{subbed}")
        except SystemExit:
            C.log("字幕烧制失败（libass 字体路径问题），成片仍然可用")


# ---------------------------------------------------------------- check / status


def cmd_check(args):
    print("=" * 66)
    print(" drama-studio 环境自检")
    print("=" * 66)
    ffp = find_ffmpeg()
    print(f" ffmpeg      : {ffp}")
    print(f" comfy root  : {C.COMFY_ROOT}  (存在={C.COMFY_ROOT.exists()})")
    comfy = C.Comfy()
    alive = comfy.alive()
    print(f" ComfyUI     : {'在线 ' + comfy.host if alive else '离线（comfy_control start）'}")
    if alive:
        st = requests.get(f"{C.COMFY_HOST}/system_stats", timeout=10).json()
        dev = st["devices"][0]
        print(f" 显存        : {dev['name']}  空闲 {dev['vram_free']/2**30:.1f} GiB")
        dms = comfy.available_models("diffusion_models")
        tes = comfy.available_models("text_encoders")
        print(f" 出图模型    : {'✔' if C.MODELS['zimage']['unet'] in dms else '✘ ' + C.MODELS['zimage']['unet']}"
              f" / {'✔' if C.MODELS['qwen21']['unet'] in dms else '✘ ' + C.MODELS['qwen21']['unet']}")
        ready, missing = C.check_video_ready(comfy)
        print(f" 视频层      : {'就绪' if ready else '缺 ' + ' ; '.join(missing)}")
    try:
        import edge_tts  # noqa: F401
        print(" 配音        : edge-tts ✔（多角色音色）")
    except Exception:
        print(" 配音        : 只有 Windows SAPI 兜底（pip install edge-tts 可升级）")
    print(f" 项目目录    : {PROJECTS}")
    print("=" * 66)


def cmd_status(args):
    pdir = project_path(args.name)
    data = load(pdir)
    e = edges(pdir)
    print(f"《{data['title']}》 {data['format']['size']} @ {data['format']['fps']}fps  "
          f"{len(data['shots'])} 镜 / {sum(float(s.get('duration',0)) for s in data['shots']):.1f}s")
    print("-" * 66)
    print(f"{'镜':<5}{'beat':<12}{'定妆':<6}{'分镜':<6}{'片段':<6}{'配音':<6}{'台词'}")
    for s in data["shots"]:
        sid = s["id"]
        has_cast = all((pdir / data["characters"][c]["ref"]).exists() for c in s.get("chars", []) if c in data["characters"])
        marks = [
            "✔" if has_cast else "✘",
            "✔" if (e["shots"] / f"{sid}.png").exists() else "✘",
            "✔" if (e["clips"] / f"{sid}.mp4").exists() else "✘",
            "✔" if (e["audio"] / f"{sid}.m4a").exists() else ("-" if not s.get("lines") else "✘"),
            str(len(s.get("lines") or [])),
        ]
        print(f"{sid:<5}{s.get('beat',''):<12}{marks[0]:<6}{marks[1]:<6}{marks[2]:<6}{marks[3]:<6}{marks[4]}")


# ---------------------------------------------------------------- main


def main():
    ap = argparse.ArgumentParser(prog="drama", description="AI 短剧一条龙")
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("init", help="建项目")
    p.add_argument("name")
    p.add_argument("--title", default="")
    p.add_argument("--logline", default="")
    p.add_argument("--style", default="")
    p.add_argument("--size", default="720x1280")
    p.add_argument("--fps", default="30")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_init)

    p = sub.add_parser("cast", help="出角色定妆照")
    p.add_argument("name")
    p.add_argument("--force", action="store_true")
    p.add_argument("--dry", action="store_true")
    p.set_defaults(func=cmd_cast)

    p = sub.add_parser("shot", help="出分镜图（qwen-image-21 参考图保持一致）")
    p.add_argument("name")
    p.add_argument("--only", default="")
    p.add_argument("--extra", default="", help="追加到提示词末尾")
    p.add_argument("--steps", type=int, default=0)
    p.add_argument("--resolution", type=int, default=0)
    p.add_argument("--timeout", type=int, default=1800)
    p.add_argument("--no-ref", action="store_true")
    p.add_argument("--force", action="store_true")
    p.add_argument("--dry", action="store_true")
    p.set_defaults(func=cmd_shot)

    p = sub.add_parser("clip", help="镜头动态化")
    p.add_argument("name")
    p.add_argument("--engine", choices=["kenburns", "wan", "cloud"], default="kenburns",
                   help="kenburns=静帧运镜（默认） / wan=本地真视频 / cloud=云端 API")
    p.add_argument("--provider", default="", help="cloud 引擎用哪家：seedance/kling/hailuo/happywan/sora/veo")
    p.add_argument("--aspect", default="", help="cloud 宽高比，默认按项目画幅推（9:16）")
    p.add_argument("--resolution", default="720p", help="cloud 分辨率档位（720p/1080p）")
    p.add_argument("--dry", action="store_true", help="cloud 引擎只看将发出的请求，不真调")
    p.add_argument("--timeout", type=int, default=1800)
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_clip)

    p = sub.add_parser("voice", help="台词配音")
    p.add_argument("name")
    p.add_argument("--force", action="store_true")
    p.set_defaults(func=cmd_voice)

    p = sub.add_parser("subs", help="生成 srt 字幕")
    p.add_argument("name")
    p.set_defaults(func=cmd_subs)

    p = sub.add_parser("render", help="合成成片")
    p.add_argument("name")
    p.add_argument("--bgm", default="", help="BGM 文件路径（绝对路径或项目内相对路径）")
    p.add_argument("--bgm-volume", type=float, default=0.16, dest="bgm_volume",
                   help="BGM 音量（默认 0.16，约 -16dB）")
    p.set_defaults(func=cmd_render)

    p = sub.add_parser("status", help="看项目进度")
    p.add_argument("name")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("check", help="环境自检")
    p.set_defaults(func=cmd_check)

    args = ap.parse_args()
    if args.cmd != "init" and args.cmd != "check":
        C.ensure_dirs(PROJECTS)
    args.func(args)


if __name__ == "__main__":
    main()
