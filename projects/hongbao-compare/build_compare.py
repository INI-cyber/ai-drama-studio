#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Build three 15s New-Year red-envelope promo samples + comparison assets."""
import argparse
import math
import random
import subprocess
import sys
import wave
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

PROJ = Path(__file__).resolve().parent
REF = PROJ / "refs"
STILL = PROJ / "stills"
AUDIO = PROJ / "audio"
WORK = PROJ / "work"
OUT = PROJ / "out"
for _p in (WORK, OUT):
    _p.mkdir(exist_ok=True)

FFMPEG = r"D:\comfyui\ComfyUI_windows_portable_nvidia\ComfyUI_windows_portable\python_embeded\Lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe"
W, H = 720, 1280
BW, BH = 1080, 1920
FPS = 30
DUR = 15.0
SR = 44100

SIMKAI = r"C:\Windows\Fonts\simkai.ttf"
MSYHBD = r"C:\Windows\Fonts\msyhbd.ttc"
MSYH = r"C:\Windows\Fonts\msyh.ttc"

# ---------------------------------------------------------------------------
# theme / style config
# ---------------------------------------------------------------------------
THEMES = {
    "A": {
        "label": "A · 国潮福气版",
        "short": "A",
        "name": "国潮福气版",
        "desc": "红金国潮 · 长辈质感 · 祝福分量",
        "styles": {
            "main": {"font": SIMKAI, "top": (255, 246, 207), "bottom": (222, 168, 68),
                     "stroke": (74, 7, 11), "sw": 4, "shadow": 0.45},
            "end_sub": {"font": MSYHBD, "top": (255, 240, 200), "bottom": (245, 211, 140),
                        "stroke": (64, 6, 9), "sw": 3, "shadow": 0.35},
        },
        "sub": {"font": MSYHBD, "size": 28, "fill": (255, 243, 215),
                "bg": (30, 3, 5, 205), "outline": (230, 184, 104, 220), "sw": 1,
                "stroke": (30, 3, 5), "stroke_w": 1},
        "cta": {"bg": (240, 199, 118, 248), "outline": (255, 241, 205, 255),
                "text": (88, 14, 12, 255), "icon": (88, 14, 12, 255)},
        "badge": {"fill": (58, 8, 10, 228), "outline": (229, 180, 95, 255), "text": (255, 230, 175, 255)},
        "card": {"mat": 24, "radius": 36, "mat_color": (82, 7, 12), "border_color": (228, 181, 96), "border_w": 6},
        "flash": 55, "flash_color": (255, 238, 205),
        "title_in": 0.28,
        "grad_tint": (26, 1, 3),
    },
    "B": {
        "label": "B · 萌羊童趣版",
        "short": "B",
        "name": "萌羊童趣版",
        "desc": "小羊IP · 高饱和萌趣 · 孩子第一眼",
        "styles": {
            "main": {"font": MSYHBD, "top": (255, 252, 235), "bottom": (255, 240, 204),
                     "stroke": (140, 8, 20), "sw": 6, "shadow": 0.32},
            "alt": {"font": MSYHBD, "top": (255, 234, 95), "bottom": (255, 196, 60),
                    "stroke": (140, 8, 20), "sw": 6, "shadow": 0.32},
            "end_sub": {"font": MSYHBD, "top": (255, 248, 225), "bottom": (255, 232, 190),
                        "stroke": (140, 8, 20), "sw": 3, "shadow": 0.3},
        },
        "sub": {"font": MSYHBD, "size": 28, "fill": (143, 12, 20),
                "bg": (255, 246, 225, 238), "outline": (185, 20, 30, 255), "sw": 2,
                "stroke": None, "stroke_w": 0},
        "cta": {"bg": (255, 246, 226, 248), "outline": (255, 217, 120, 255),
                "text": (160, 15, 24, 255), "icon": (160, 15, 24, 255)},
        "badge": {"fill": (255, 246, 226, 240), "outline": (194, 28, 36, 255), "text": (160, 15, 24, 255)},
        "card": {"mat": 24, "radius": 42, "mat_color": (255, 246, 226), "border_color": (190, 23, 33), "border_w": 5},
        "flash": 70, "flash_color": (255, 244, 220),
        "title_in": 0.22,
        "grad_tint": (38, 0, 2),
    },
    "C": {
        "label": "C · 三代同堂版",
        "short": "C",
        "name": "三代同堂版",
        "desc": "家庭情感 · 温暖电影感 · 老人小孩通吃",
        "styles": {
            "main": {"font": MSYHBD, "top": (255, 248, 233), "bottom": (255, 236, 212),
                     "stroke": (46, 15, 10), "sw": 3, "shadow": 0.48},
            "alt": {"font": MSYHBD, "top": (255, 223, 164), "bottom": (235, 176, 96),
                    "stroke": (46, 15, 10), "sw": 3, "shadow": 0.48},
            "end_sub": {"font": MSYHBD, "top": (255, 246, 228), "bottom": (255, 232, 205),
                        "stroke": (40, 12, 8), "sw": 2, "shadow": 0.4},
        },
        "sub": {"font": MSYHBD, "size": 28, "fill": (255, 240, 215),
                "bg": (26, 6, 8, 218), "outline": (214, 160, 100, 195), "sw": 1,
                "stroke": (24, 6, 4), "stroke_w": 1},
        "cta": {"bg": (40, 18, 13, 230), "outline": (216, 166, 100, 255),
                "text": (255, 236, 205, 255), "icon": (233, 194, 140, 255)},
        "badge": {"fill": (32, 13, 9, 228), "outline": (215, 165, 100, 255), "text": (248, 222, 175, 255)},
        "card": {"mat": 18, "radius": 30, "mat_color": (244, 227, 201), "border_color": (208, 159, 96), "border_w": 4},
        "flash": 36, "flash_color": (255, 237, 205),
        "title_in": 0.34,
        "grad_tint": (18, 5, 2),
    },
}

# ---------------------------------------------------------------------------
# image helpers
# ---------------------------------------------------------------------------
@lru_cache(maxsize=256)
def font(path, size):
    return ImageFont.truetype(path, size)


def cover_crop(im, tw, th, focus=(0.5, 0.5)):
    im = im.convert("RGB")
    w, h = im.size
    s = max(tw / w, th / h)
    nw, nh = max(tw, int(round(w * s))), max(th, int(round(h * s)))
    im = im.resize((nw, nh), Image.LANCZOS)
    left = int(round((nw - tw) * focus[0]))
    top = int(round((nh - th) * focus[1]))
    left = max(0, min(nw - tw, left))
    top = max(0, min(nh - th, top))
    return im.crop((left, top, left + tw, top + th))


def grade(im, ver):
    im = im.convert("RGB")
    if ver == "A":
        im = ImageEnhance.Contrast(im).enhance(1.08)
        im = ImageEnhance.Color(im).enhance(1.10)
        im = ImageEnhance.Brightness(im).enhance(0.99)
        im = Image.blend(im, Image.new("RGB", im.size, (255, 188, 90)), 0.035)
    elif ver == "B":
        im = ImageEnhance.Contrast(im).enhance(1.06)
        im = ImageEnhance.Color(im).enhance(1.14)
        im = ImageEnhance.Brightness(im).enhance(1.02)
    else:
        im = ImageEnhance.Contrast(im).enhance(1.05)
        im = ImageEnhance.Color(im).enhance(1.02)
        im = ImageEnhance.Brightness(im).enhance(1.00)
        im = Image.blend(im, Image.new("RGB", im.size, (255, 215, 170)), 0.03)
    return im


def vignette(im, ver, strength=0.5):
    vig = Image.radial_gradient("L").resize((BW, BH), Image.BILINEAR)
    vig = vig.point([int(v * strength) for v in range(256)])
    dark = Image.new("RGB", (BW, BH), THEMES[ver]["grad_tint"])
    return Image.composite(dark, im, vig)


def add_gradients(im, ver, top=150, bottom=145, top_h=640, bottom_start=1250):
    overlay = Image.new("RGBA", (BW, BH), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    col = THEMES[ver]["grad_tint"]
    for y in range(top_h):
        a = int(top * ((1 - y / top_h) ** 1.55))
        d.line([(0, y), (BW, y)], fill=col + (a,))
    for y in range(bottom_start, BH):
        p = (y - bottom_start) / max(1, BH - bottom_start)
        a = int(bottom * (p ** 1.35))
        d.line([(0, y), (BW, y)], fill=col + (a,))
    return Image.alpha_composite(im.convert("RGBA"), overlay).convert("RGB")


def make_bleed(im, ver, focus=(0.5, 0.5)):
    img = cover_crop(im, BW, BH, focus)
    img = grade(img, ver)
    img = vignette(img, ver, 0.42)
    img = add_gradients(img, ver, top=165, bottom=160)
    return img


def rounded_card(im, ver, size=920, focus=(0.5, 0.5)):
    c = THEMES[ver]["card"]
    mat, radius = c["mat"], c["radius"]
    outer = size + 2 * mat
    sq = cover_crop(im, 1000, 1000, focus).resize((size, size), Image.LANCZOS)
    sq = grade(sq, ver)
    layer = Image.new("RGBA", (outer, outer), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle([0, 0, outer - 1, outer - 1], radius=radius,
                        fill=c["mat_color"] + (255,))
    d.rounded_rectangle([0, 0, outer - 1, outer - 1], radius=radius,
                        outline=c["border_color"] + (255,), width=c["border_w"])
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).rounded_rectangle(
        [0, 0, size - 1, size - 1], radius=max(4, radius - mat // 2), fill=255)
    img = sq.convert("RGBA")
    img.putalpha(mask)
    layer.alpha_composite(img, (mat, mat))
    # inner hairline
    d.rounded_rectangle([mat - 1, mat - 1, outer - mat, outer - mat],
                        radius=max(4, radius - mat // 2),
                        outline=(255, 250, 235, 70), width=1)
    return layer


def place_layer(base, layer, x, y, shadow=0.5, blur=24, off=(12, 20)):
    if shadow > 0:
        alpha = layer.getchannel("A")
        sm = Image.new("L", base.size, 0)
        sm.paste(alpha, (x + off[0], y + off[1]))
        sm = sm.filter(ImageFilter.GaussianBlur(blur)).point(
            [int(v * shadow) for v in range(256)])
        black = Image.new("RGB", base.size, (0, 0, 0))
        base = Image.composite(black, base, sm)
        base = base.convert("RGB")
    base = base.convert("RGBA")
    base.alpha_composite(layer, (x, y))
    return base.convert("RGB")


def make_framed(im, ver, size=920, focus=(0.5, 0.5), tilt=0.0, y=545):
    bg = cover_crop(im, BW, BH, focus)
    bg = bg.filter(ImageFilter.GaussianBlur(40))
    bg = ImageEnhance.Brightness(bg).enhance(0.55)
    bg = ImageEnhance.Color(bg).enhance(1.08)
    bg = Image.blend(bg, Image.new("RGB", (BW, BH), THEMES[ver]["grad_tint"]), 0.5)
    bg = vignette(bg, ver, 0.55)
    bg = add_gradients(bg, ver, top=170, bottom=140)
    layer = rounded_card(im, ver, size=size, focus=focus)
    if abs(tilt) > 0.01:
        layer = layer.rotate(tilt, resample=Image.BICUBIC, expand=True)
    x = (BW - layer.width) // 2
    return place_layer(bg, layer, x, y, shadow=0.55, blur=24, off=(14, 22))


def make_end(im, ver, focus=(0.5, 0.42)):
    bg = cover_crop(im, BW, BH, focus)
    bg = bg.filter(ImageFilter.GaussianBlur(36))
    bg = ImageEnhance.Brightness(bg).enhance(0.45)
    bg = ImageEnhance.Color(bg).enhance(1.05)
    bg = Image.blend(bg, Image.new("RGB", (BW, BH), THEMES[ver]["grad_tint"]), 0.56)
    bg = vignette(bg, ver, 0.58)
    bg = add_gradients(bg, ver, top=175, bottom=190)
    layer = rounded_card(im, ver, size=880, focus=focus)
    x = (BW - layer.width) // 2
    return place_layer(bg, layer, x, 645, shadow=0.62, blur=26, off=(14, 22))


def overlay():
    return Image.new("RGBA", (W, H), (0, 0, 0, 0))


def make_text_layer(text, size, fpath, top, bottom, stroke, sw, pad=8):
    """Return RGBA layer, visual width, visual height, pad."""
    ft = font(fpath, size)
    probe = Image.new("L", (8, 8))
    bbox = ImageDraw.Draw(probe).textbbox((0, 0), text, font=ft, stroke_width=sw)
    vw, vh = bbox[2] - bbox[0], bbox[3] - bbox[1]
    layer = Image.new("RGBA", (vw + 2 * pad, vh + 2 * pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    org = (pad - bbox[0], pad - bbox[1])
    if sw > 0 and stroke is not None:
        d.text(org, text, font=ft, fill=stroke + (255,), stroke_width=sw,
               stroke_fill=stroke + (255,))
    mask = Image.new("L", layer.size, 0)
    ImageDraw.Draw(mask).text(org, text, font=ft, fill=255)
    grad = Image.new("RGBA", layer.size, (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for yy in range(layer.size[1]):
        p = min(1.0, max(0.0, (yy - pad) / max(1, vh)))
        col = tuple(int(top[i] * (1 - p) + bottom[i] * p) for i in range(3))
        gd.line([(0, yy), (layer.size[0], yy)], fill=col + (255,))
    layer.paste(grad, (0, 0), mask)
    return layer, vw, vh, pad


def add_text_line(canvas, line_img, cx, y, shadow=0.4, blur=6, shadow_y=6):
    x = int(round(cx - line_img.width / 2))
    if shadow > 0:
        sm = Image.new("L", canvas.size, 0)
        sm.paste(line_img.getchannel("A"), (x, y + shadow_y))
        sm = sm.filter(ImageFilter.GaussianBlur(blur)).point(
            [int(v * shadow) for v in range(256)])
        sh = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        sh.putalpha(sm)
        canvas.alpha_composite(sh)
    canvas.alpha_composite(line_img, (x, y))
    return x


def add_badge(canvas, text, ver):
    th = THEMES[ver]["badge"]
    ft = font(MSYHBD, 21)
    tw = ImageDraw.Draw(canvas).textlength(text, font=ft)
    w = int(tw + 38)
    x0, y0 = 30, 32
    d = ImageDraw.Draw(canvas)
    d.rounded_rectangle([x0, y0, x0 + w, y0 + 40], radius=20,
                        fill=th["fill"], outline=th["outline"], width=2)
    d.text((x0 + w / 2, y0 + 21), text, font=ft, fill=th["text"], anchor="mm")


def make_subtitle_layer(ver, text):
    th = THEMES[ver]["sub"]
    size = th["size"]
    ft = font(th["font"], size)
    probe = ImageDraw.Draw(Image.new("L", (8, 8)))
    tw = probe.textlength(text, font=ft)
    maxw = 664
    while tw + 64 > maxw and size > 20:
        size -= 1
        ft = font(th["font"], size)
        tw = probe.textlength(text, font=ft)
    bw = int(tw + 64)
    bh = 60
    x0 = (W - bw) // 2
    y0 = 1120
    layer = overlay()
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle([x0, y0, x0 + bw, y0 + bh], radius=30,
                        fill=th["bg"], outline=th["outline"], width=th["sw"])
    # tiny gold/cream dot before the text
    dot = th["fill"]
    d.ellipse([x0 + 12, y0 + bh / 2 - 3, x0 + 18, y0 + bh / 2 + 3], fill=dot + (210,))
    if th.get("stroke"):
        d.text((W / 2 + 4, y0 + bh / 2 + 1), text, font=ft, fill=th["fill"],
               anchor="mm", stroke_width=th.get("stroke_w", 0), stroke_fill=th["stroke"] + (220,))
    else:
        d.text((W / 2 + 4, y0 + bh / 2 + 1), text, font=ft, fill=th["fill"], anchor="mm")
    return layer


def make_cta_layer(ver, text):
    th = THEMES[ver]["cta"]
    ft = font(MSYHBD, 25)
    probe = ImageDraw.Draw(Image.new("L", (8, 8)))
    tw = probe.textlength(text, font=ft)
    icon_w = 24
    total = 24 + icon_w + 10 + tw + 26
    if total > 680:
        ft = font(MSYHBD, 23)
        tw = probe.textlength(text, font=ft)
        total = 24 + icon_w + 10 + tw + 26
    x0 = int((W - total) / 2)
    y0 = 1076
    h = 58
    layer = overlay()
    d = ImageDraw.Draw(layer)
    # soft shadow
    sh = Image.new("L", (W, H), 0)
    ImageDraw.Draw(sh).rounded_rectangle([x0 + 3, y0 + 7, x0 + total + 3, y0 + h + 7],
                                         radius=h // 2, fill=110)
    sh = sh.filter(ImageFilter.GaussianBlur(7))
    black = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    black.putalpha(sh)
    layer.alpha_composite(black)
    d = ImageDraw.Draw(layer)
    d.rounded_rectangle([x0, y0, x0 + total, y0 + h], radius=h // 2,
                        fill=th["bg"], outline=th["outline"], width=2)
    # speech bubble icon
    ix, iy = x0 + 22, y0 + 17
    d.rounded_rectangle([ix, iy, ix + 24, iy + 17], radius=6,
                        outline=th["icon"], width=2)
    d.polygon([(ix + 7, iy + 17), (ix + 13, iy + 24), (ix + 14, iy + 17)], fill=th["icon"])
    d.text((x0 + 24 + icon_w + 10, y0 + h / 2 + 1), text, font=ft,
           fill=th["text"], anchor="lm")
    return layer


def paste_overlay(frame, layer, opacity=1.0, dy=0):
    if opacity <= 0.002:
        return
    if dy == 0:
        if opacity >= 0.999:
            frame.paste(layer, (0, 0), layer)
        else:
            lut = [int(v * opacity) for v in range(256)]
            frame.paste(layer, (0, 0), layer.getchannel("A").point(lut))
    else:
        shifted = Image.new("RGBA", layer.size, (0, 0, 0, 0))
        shifted.paste(layer, (0, int(dy)))
        if opacity >= 0.999:
            frame.paste(shifted, (0, 0), shifted)
        else:
            lut = [int(v * opacity) for v in range(256)]
            frame.paste(shifted, (0, 0), shifted.getchannel("A").point(lut))


def ease_out(p):
    p = max(0.0, min(1.0, p))
    return 1 - (1 - p) ** 2


def smooth(p):
    p = max(0.0, min(1.0, p))
    return 0.5 - 0.5 * math.cos(math.pi * p)


# ---------------------------------------------------------------------------
# source / bases
# ---------------------------------------------------------------------------
def load_source(name):
    paths = {
        "ref1": REF / "ref1_hand_fan.jpg",
        "ref2": REF / "ref2_flatlay.jpg",
        "ref3": REF / "ref3_pile.jpg",
        "ref4": REF / "ref4_hand_fan.jpg",
        "ref5": REF / "ref5_table.jpg",
        "ref6": REF / "ref6_fan_sheep.jpg",
        "ref7": REF / "ref7_stack_sheep.jpg",
        "b_hero": STILL / "b_hero.png",
        "c_hero": STILL / "c_hero.png",
        "c_hands": STILL / "c_hands.png",
        "stage_b": STILL / "stage_b.png",
    }
    return Image.open(paths[name]).convert("RGB")


def build_bases():
    src = {k: load_source(k) for k in
           ["ref1", "ref2", "ref4", "ref5", "ref6", "ref7", "b_hero", "c_hero", "c_hands"]}
    bases = {
        "A1": make_bleed(src["ref4"], "A", focus=(0.5, 0.48)),
        "A2": make_framed(src["ref1"], "A", size=920, focus=(0.5, 0.5), y=545),
        "A3": make_framed(src["ref6"], "A", size=920, focus=(0.5, 0.43), y=545),
        "A4": make_framed(src["ref2"], "A", size=920, focus=(0.5, 0.5), y=545),
        "A5": make_end(src["ref5"], "A", focus=(0.5, 0.45)),
        "B1": make_bleed(src["b_hero"], "B", focus=(0.5, 0.5)),
        "B2": make_framed(src["ref4"], "B", size=920, focus=(0.5, 0.5), y=545, tilt=-0.8),
        "B3": make_framed(src["ref2"], "B", size=920, focus=(0.5, 0.5), y=545, tilt=0.9),
        "B4": make_framed(src["ref7"], "B", size=920, focus=(0.5, 0.45), y=545, tilt=-0.8),
        "B5": make_end(src["b_hero"], "B", focus=(0.5, 0.42)),
        "C1": make_bleed(src["c_hero"], "C", focus=(0.5, 0.5)),
        "C2": make_bleed(src["ref1"], "C", focus=(0.5, 0.55)),
        "C3": make_framed(src["ref6"], "C", size=920, focus=(0.5, 0.43), y=545),
        "C4": make_bleed(src["c_hands"], "C", focus=(0.5, 0.5)),
        "C5": make_end(src["c_hero"], "C", focus=(0.5, 0.42)),
    }
    return bases


# ---------------------------------------------------------------------------
# story data
# ---------------------------------------------------------------------------
VOICE_FILES = {
    "a1": "vo_a1.mp3", "a2": "vo_a2.mp3", "a3": "vo_a3.mp3", "a4": "vo_a4.mp3", "a5": "vo_a5.mp3",
    "b1": "vo_b1.mp3", "b2": "vo_b2.mp3", "b3": "vo_b3.mp3", "b4": "vo_b4.mp3",
    "c1": "vo_c1.mp3", "c2": "vo_c2.mp3", "c3": "vo_c3.mp3", "c4": "vo_c4.mp3",
}

SEGMENTS = {
    "A": [
        {
            "id": "A1", "base": "A1", "start": 0.0, "end": 2.8,
            "head": [{"t": "今年的红包", "size": 82, "style": "main"},
                     {"t": "要有分量", "size": 82, "style": "main"}],
            "vo": {"file": "a1", "start": 0.04, "text": "今年的红包，要有分量。"},
            "motion": {"z0": 1.02, "z1": 1.11, "pan0": (0.0, 0.12), "pan1": (0.0, -0.10), "ease": "smooth"},
        },
        {
            "id": "A2", "base": "A2", "start": 2.8, "end": 6.15,
            "head": [{"t": "红底烫金", "size": 80, "style": "main"},
                     {"t": "字字好彩头", "size": 80, "style": "main"}],
            "vo": {"file": "a2", "start": 2.84, "text": "红底烫金，字字好彩头。"},
            "motion": {"z0": 1.0, "z1": 1.05, "pan0": (0.0, 0.0), "pan1": (0.0, -0.05), "ease": "out"},
        },
        {
            "id": "A3", "base": "A3", "start": 6.15, "end": 8.8,
            "head": [{"t": "连小羊", "size": 82, "style": "main"},
                     {"t": "也来送福", "size": 82, "style": "main"}],
            "vo": {"file": "a3", "start": 6.22, "text": "连小羊都来送福了。"},
            "motion": {"z0": 1.0, "z1": 1.055, "pan0": (0.0, 0.0), "pan1": (0.0, -0.04), "ease": "out"},
        },
        {
            "id": "A4", "base": "A4", "start": 8.8, "end": 12.0,
            "head": [{"t": "长辈拿得出手", "size": 70, "style": "main"},
                     {"t": "孩子也喜欢", "size": 76, "style": "main"}],
            "vo": {"file": "a4", "start": 8.8, "text": "长辈拿得出手，孩子也喜欢。"},
            "motion": {"z0": 1.0, "z1": 1.05, "pan0": (0.0, 0.0), "pan1": (0.0, -0.05), "ease": "out"},
        },
        {
            "id": "A5", "base": "A5", "start": 12.0, "end": 15.0, "endcard": True,
            "head": [{"t": "新年红包", "size": 106, "style": "main", "gap": 4},
                     {"t": "把福气包进去", "size": 42, "style": "end_sub"}],
            "head_y": 104,
            "vo": {"file": "a5", "start": 12.18, "text": "今年，把福气包进去。"},
            "cta": "评论区：你最爱哪句祝福？",
            "motion": {"z0": 1.0, "z1": 1.018, "pan0": (0.0, 0.0), "pan1": (0.0, 0.0), "ease": "smooth"},
        },
    ],
    "B": [
        {
            "id": "B1", "base": "B1", "start": 0.0, "end": 4.0,
            "head": [{"t": "今年的红包", "size": 78, "style": "main"},
                     {"t": "小羊来送福", "size": 84, "style": "alt"}],
            "vo": {"file": "b1", "start": 0.30, "text": "今年红包，小羊来送福啦！"},
            "motion": {"z0": 1.01, "z1": 1.12, "pan0": (0.0, 0.14), "pan1": (0.0, -0.10), "ease": "out"},
        },
        {
            "id": "B2", "base": "B2", "start": 4.0, "end": 6.9,
            "head": [{"t": "金字祝福", "size": 78, "style": "main", "gap": 2},
                     {"t": "一拆就开心", "size": 80, "style": "alt"}],
            "vo": {"file": "b2", "start": 4.03, "text": "金字祝福，一拆就开心。"},
            "motion": {"z0": 1.0, "z1": 1.06, "pan0": (-0.1, 0.0), "pan1": (0.1, 0.0), "ease": "out"},
        },
        {
            "id": "B3", "base": "B3", "start": 6.9, "end": 9.6,
            "head": [{"t": "孩子喜欢", "size": 80, "style": "main", "gap": 2},
                     {"t": "长辈也爱", "size": 80, "style": "alt"}],
            "vo": {"file": "b3", "start": 6.93, "text": "孩子喜欢，长辈也爱。"},
            "motion": {"z0": 1.0, "z1": 1.055, "pan0": (0.1, 0.0), "pan1": (-0.08, 0.0), "ease": "out"},
        },
        {
            "id": "B4", "base": "B4", "start": 9.6, "end": 12.6,
            "head": [{"t": "今年过年", "size": 76, "style": "main", "gap": 2},
                     {"t": "就送这份福气", "size": 72, "style": "alt"}],
            "vo": {"file": "b4", "start": 9.63, "text": "今年过年，就送这份福气。"},
            "motion": {"z0": 1.0, "z1": 1.06, "pan0": (0.0, 0.06), "pan1": (0.0, -0.05), "ease": "out"},
        },
        {
            "id": "B5", "base": "B5", "start": 12.6, "end": 15.0, "endcard": True,
            "head": [{"t": "小羊送福", "size": 100, "style": "alt", "gap": 2},
                     {"t": "新年红包 · 一拆就开心", "size": 34, "style": "end_sub"}],
            "head_y": 98,
            "cta": "评论区：你最想收到哪句祝福？",
            "motion": {"z0": 1.0, "z1": 1.02, "pan0": (0.0, 0.0), "pan1": (0.0, 0.0), "ease": "smooth"},
        },
    ],
    "C": [
        {
            "id": "C1", "base": "C1", "start": 0.0, "end": 3.7,
            "head": [{"t": "今年奶奶的红包", "size": 64, "style": "main", "gap": 2},
                     {"t": "有点不一样", "size": 76, "style": "alt"}],
            "vo": {"file": "c1", "start": 0.30, "text": "奶奶发的红包，不一样。"},
            "motion": {"z0": 1.01, "z1": 1.08, "pan0": (0.0, 0.10), "pan1": (0.0, -0.08), "ease": "smooth"},
        },
        {
            "id": "C2", "base": "C2", "start": 3.7, "end": 7.35,
            "head": [{"t": "红底烫金", "size": 76, "style": "main", "gap": 2},
                     {"t": "祝福送到手上", "size": 68, "style": "alt"}],
            "vo": {"file": "c2", "start": 3.74, "text": "红底烫金，祝福送到手上。"},
            "motion": {"z0": 1.0, "z1": 1.075, "pan0": (0.0, 0.12), "pan1": (0.0, -0.10), "ease": "smooth"},
        },
        {
            "id": "C3", "base": "C3", "start": 7.35, "end": 11.0,
            "head": [{"t": "老人爱传统", "size": 74, "style": "main", "gap": 2},
                     {"t": "孩子爱小羊", "size": 74, "style": "alt"}],
            "vo": {"file": "c3", "start": 7.40, "text": "老人爱传统，孩子爱小羊。"},
            "motion": {"z0": 1.0, "z1": 1.055, "pan0": (0.0, 0.0), "pan1": (0.0, -0.05), "ease": "smooth"},
        },
        {
            "id": "C4", "base": "C4", "start": 11.0, "end": 12.5,
            "head": [{"t": "一份红包", "size": 82, "style": "main", "gap": 2},
                     {"t": "三代人都喜欢", "size": 80, "style": "alt"}],
            "motion": {"z0": 1.0, "z1": 1.055, "pan0": (0.0, 0.0), "pan1": (0.0, -0.04), "ease": "out"},
        },
        {
            "id": "C5", "base": "C5", "start": 12.5, "end": 15.0, "endcard": True,
            "head": [{"t": "把福气", "size": 88, "style": "main", "gap": 0},
                     {"t": "包给全家", "size": 88, "style": "alt", "gap": 4},
                     {"t": "一份红包，三代人都喜欢", "size": 30, "style": "end_sub"}],
            "head_y": 82,
            "vo": {"file": "c4", "start": 12.65, "text": "把福气包给全家。"},
            "cta": "评论区：今年想把福气送给谁？",
            "motion": {"z0": 1.0, "z1": 1.018, "pan0": (0.0, 0.0), "pan1": (0.0, 0.0), "ease": "smooth"},
        },
    ],
}


# ---------------------------------------------------------------------------
# overlays
# ---------------------------------------------------------------------------
def make_title_layer(ver, seg):
    canvas = overlay()
    add_badge(canvas, THEMES[ver]["label"], ver)
    y = seg.get("head_y", 118)
    for item in seg["head"]:
        st = THEMES[ver]["styles"][item["style"]]
        size = item["size"]
        line, vw, vh, pad = make_text_layer(item["t"], size, st["font"], st["top"],
                                            st["bottom"], st["stroke"], st["sw"])
        if vw > 660:
            size = max(18, int(size * 660 / vw) - 1)
            line, vw, vh, pad = make_text_layer(item["t"], size, st["font"], st["top"],
                                                st["bottom"], st["stroke"], st["sw"])
        add_text_line(canvas, line, W // 2, y, shadow=st["shadow"], blur=6, shadow_y=5)
        y += vh + item.get("gap", 4)
    return canvas


def probe_duration(path):
    out = subprocess.run([FFMPEG, "-hide_banner", "-i", str(path)],
                         capture_output=True, text=True, encoding="utf-8", errors="ignore").stderr
    import re
    m = re.search(r"Duration: (\d+):(\d+):(\d+(?:\.\d+)?)", out)
    if not m:
        return 0.0
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def build_overlays():
    titles, subs, ctas = {}, {}, {}
    for ver, segs in SEGMENTS.items():
        for seg in segs:
            titles[seg["id"]] = make_title_layer(ver, seg)
            if seg.get("vo"):
                subs[seg["id"]] = make_subtitle_layer(ver, seg["vo"]["text"])
            if seg.get("cta"):
                ctas[seg["id"]] = make_cta_layer(ver, seg["cta"])
    return titles, subs, ctas


# ---------------------------------------------------------------------------
# particles
# ---------------------------------------------------------------------------
class Particles:
    def __init__(self, ver, seed=20260101):
        rng = random.Random(seed + {"A": 1, "B": 2, "C": 3}[ver])
        self.ver = ver
        self.dust, self.stars, self.confetti, self.bokeh = [], [], [], []
        if ver in ("A", "C"):
            n = 26 if ver == "A" else 20
            for _ in range(n):
                self.dust.append({
                    "x": rng.uniform(0, W), "y": rng.uniform(0, H), "v": rng.uniform(8, 26),
                    "sway": rng.uniform(8, 22), "freq": rng.uniform(0.5, 1.3),
                    "phase": rng.uniform(0, 6.28), "size": rng.uniform(1.6, 4.2),
                    "alpha": rng.uniform(65, 145),
                    "color": rng.choice([(255, 223, 150), (255, 243, 210), (245, 200, 120)]),
                })
            for _ in range(9 if ver == "A" else 6):
                self.stars.append({
                    "x": rng.uniform(40, W - 40), "y": rng.uniform(60, H - 80),
                    "size": rng.uniform(4, 10), "phase": rng.uniform(0, 6.28),
                    "speed": rng.uniform(0.8, 1.8),
                })
            if ver == "C":
                for _ in range(6):
                    self.bokeh.append({
                        "x": rng.uniform(40, W - 40), "y": rng.uniform(80, H - 80),
                        "r": rng.uniform(8, 16), "phase": rng.uniform(0, 6.28),
                        "speed": rng.uniform(0.2, 0.5), "alpha": rng.uniform(8, 16),
                    })
        if ver == "B":
            colors = [(255, 216, 110), (255, 246, 222), (255, 185, 70),
                      (255, 92, 92), (255, 235, 150)]
            for _ in range(28):
                self.confetti.append({
                    "x": rng.uniform(0, W), "y": rng.uniform(0, H), "v": rng.uniform(60, 135),
                    "sway": rng.uniform(12, 32), "freq": rng.uniform(0.7, 1.6),
                    "phase": rng.uniform(0, 6.28), "w": rng.uniform(4, 9),
                    "h": rng.uniform(9, 17), "rot": rng.uniform(0, 6.28),
                    "rspd": rng.uniform(0.8, 2.6), "alpha": rng.uniform(145, 210),
                    "color": rng.choice(colors),
                })
            for _ in range(10):
                self.stars.append({
                    "x": rng.uniform(40, W - 40), "y": rng.uniform(60, H - 80),
                    "size": rng.uniform(5, 11), "phase": rng.uniform(0, 6.28),
                    "speed": rng.uniform(1.0, 2.2),
                })

    @staticmethod
    def _star(cx, cy, r, rot=-math.pi / 2, inner=0.28):
        pts = []
        for i in range(8):
            ang = rot + i * math.pi / 4
            rr = r if i % 2 == 0 else r * inner
            pts.append((cx + rr * math.cos(ang), cy + rr * math.sin(ang)))
        return pts

    @staticmethod
    def _rect(cx, cy, w, h, ang):
        c, s = math.cos(ang), math.sin(ang)
        pts = [(-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2)]
        return [(cx + x * c - y * s, cy + x * s + y * c) for x, y in pts]

    def draw(self, frame, t, local_t=0.0):
        d = ImageDraw.Draw(frame, "RGBA")
        if self.ver == "B":
            for p in self.confetti:
                y = (p["y"] + p["v"] * t) % (H + 80) - 40
                x = p["x"] + p["sway"] * math.sin(p["freq"] * t + p["phase"])
                ang = p["rot"] + p["rspd"] * t
                d.polygon(self._rect(x, y, p["w"], p["h"], ang),
                          fill=p["color"] + (int(p["alpha"]),))
        else:
            if self.ver == "C":
                for p in self.bokeh:
                    x = p["x"] + 12 * math.sin(p["speed"] * t + p["phase"])
                    y = p["y"] + 12 * math.cos(p["speed"] * 0.8 * t + p["phase"])
                    a = int(p["alpha"] * (0.6 + 0.4 * math.sin(p["speed"] * t + p["phase"])))
                    r = p["r"]
                    d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 221, 155, max(0, a)))
            for p in self.dust:
                y = (p["y"] - p["v"] * t) % (H + 40) - 20
                x = p["x"] + p["sway"] * math.sin(p["freq"] * t + p["phase"])
                tw = 0.55 + 0.45 * math.sin(1.8 * t + p["phase"])
                a = int(p["alpha"] * tw)
                r = p["size"] * (0.75 + 0.25 * tw)
                d.ellipse([x - r, y - r, x + r, y + r], fill=p["color"] + (max(0, a),))
        for p in self.stars:
            tw = max(0.0, math.sin(p["speed"] * t + p["phase"]))
            a = int(200 * (tw ** 1.5))
            if a < 6:
                continue
            cs = 0.7 + 0.3 * tw
            r = p["size"] * cs
            x = p["x"] + 4 * math.sin(0.5 * t + p["phase"])
            y = p["y"] + 3 * math.cos(0.6 * t + p["phase"])
            d.polygon(self._star(x, y, r), fill=(255, 236, 182, a))
            d.ellipse([x - 1.4, y - 1.4, x + 1.4, y + 1.4], fill=(255, 250, 230, min(255, a + 40)))


_PARTICLES = {}


def particles(ver):
    if ver not in _PARTICLES:
        _PARTICLES[ver] = Particles(ver)
    return _PARTICLES[ver]


# ---------------------------------------------------------------------------
# frame compose
# ---------------------------------------------------------------------------
class VersionRuntime:
    def __init__(self, ver, bases, titles, subs, ctas, vo_durations):
        self.ver = ver
        self.bases = bases
        self.titles = titles
        self.subs = subs
        self.ctas = ctas
        self.vo_dur = vo_durations
        self.segs = SEGMENTS[ver]
        self.particles = particles(ver)
        self.theme = THEMES[ver]

    def crop_zoom(self, base, m, p):
        e = {"smooth": smooth, "out": ease_out}.get(m.get("ease", "smooth"), smooth)(p)
        z = m["z0"] + (m["z1"] - m["z0"]) * e
        cw, ch = BW / z, BH / z
        max_dx, max_dy = (BW - cw) / 2, (BH - ch) / 2
        px = m["pan0"][0] * (1 - e) + m["pan1"][0] * e
        py = m["pan0"][1] * (1 - e) + m["pan1"][1] * e
        left = BW / 2 + px * max_dx - cw / 2
        top = BH / 2 + py * max_dy - ch / 2
        left = max(0, min(BW - cw, left))
        top = max(0, min(BH - ch, top))
        return base.crop((left, top, left + cw, top + ch)).resize((W, H), Image.LANCZOS)

    def frame_at(self, t):
        seg = None
        for s in self.segs:
            if s["start"] <= t < s["end"]:
                seg = s
                break
        if seg is None:
            seg = self.segs[-1]
            t = seg["end"] - 1e-4
        idx = self.segs.index(seg)
        local_t = t - seg["start"]
        dur = seg["end"] - seg["start"]
        p = max(0.0, min(1.0, local_t / dur))
        frame = self.crop_zoom(self.bases[seg["base"]], seg["motion"], p)
        self.particles.draw(frame, t, local_t)
        # title / badge
        tin = self.theme["title_in"]
        if local_t < tin:
            pp = local_t / tin
            op = ease_out(pp)
            dy = int(24 * (1 - ease_out(pp)))
        else:
            op, dy = 1.0, 0
        paste_overlay(frame, self.titles[seg["id"]], opacity=op, dy=dy)
        # CTA on end card
        if seg.get("cta") and seg["id"] in self.ctas:
            a = 0.35
            if local_t >= a:
                pp = (local_t - a) / 0.26
                op = ease_out(pp)
                dy = int(12 * (1 - ease_out(pp)))
                paste_overlay(frame, self.ctas[seg["id"]], opacity=op, dy=dy)
        # subtitle
        vo = seg.get("vo")
        if vo and not seg.get("endcard"):
            vd = self.vo_dur.get(vo["file"], 0.0)
            ss = vo["start"]
            se = min(seg["end"] - 0.02, vo["start"] + vd + 0.11)
            if ss - 0.02 <= t <= se + 0.10:
                pin = max(0.0, min(1.0, (t - (ss - 0.02)) / 0.11))
                pout = max(0.0, min(1.0, ((se + 0.10) - t) / 0.11))
                op = min(ease_out(pin), pout)
                dy = int(-9 * (1 - ease_out(pin)))
                paste_overlay(frame, self.subs[seg["id"]], opacity=op, dy=dy)
        # cut flash
        if idx > 0 and local_t < 0.16:
            ff = 1 - local_t / 0.16
            alpha = int(self.theme["flash"] * ff * ff)
            if alpha > 0:
                blend = alpha / 255.0
                flash_img = Image.new("RGB", (W, H), self.theme["flash_color"])
                frame = Image.blend(frame, flash_img, blend)
        return frame


def load_vo_durations():
    d = {}
    for key, fn in VOICE_FILES.items():
        d[key] = probe_duration(AUDIO / fn)
    return d


def build_runtime():
    bases = build_bases()
    titles, subs, ctas = build_overlays()
    vo_dur = load_vo_durations()
    return {ver: VersionRuntime(ver, bases, titles, subs, ctas, vo_dur) for ver in ("A", "B", "C")}


def make_preview(runtimes):
    times = {
        "A": [1.2, 4.5, 7.4, 10.2, 13.6],
        "B": [1.5, 5.2, 8.2, 11.2, 13.8],
        "C": [1.6, 5.5, 9.0, 11.75, 13.75],
    }
    rows = []
    for ver in ("A", "B", "C"):
        imgs = [runtimes[ver].frame_at(t).resize((360, 640), Image.LANCZOS) for t in times[ver]]
        row = Image.new("RGB", (360 * 5, 640), (0, 0, 0))
        for i, im in enumerate(imgs):
            row.paste(im, (i * 360, 0))
        rows.append(row)
    board = Image.new("RGB", (360 * 5, 640 * 3), (0, 0, 0))
    for i, row in enumerate(rows):
        board.paste(row, (0, i * 640))
    board.save(WORK / "preview_all.jpg", quality=92)
    for ver, row in zip(("A", "B", "C"), rows):
        row.save(WORK / f"preview_{ver}.jpg", quality=92)
    print("preview saved:", WORK / "preview_all.jpg")


def save_bases_preview(bases):
    # small 3x5 contact sheet of raw bases for QA
    keys = [["A1", "A2", "A3", "A4", "A5"],
            ["B1", "B2", "B3", "B4", "B5"],
            ["C1", "C2", "C3", "C4", "C5"]]
    board = Image.new("RGB", (180 * 5, 320 * 3), (0, 0, 0))
    for r, row in enumerate(keys):
        for c, k in enumerate(row):
            im = bases[k].resize((180, 320), Image.LANCZOS)
            board.paste(im, (c * 180, r * 320))
    board.save(WORK / "bases_contact.jpg", quality=92)
    print("bases saved:", WORK / "bases_contact.jpg")


# ---------------------------------------------------------------------------
# original BGM synthesis (numpy, no external music assets)
# ---------------------------------------------------------------------------
NOTE = {
    "C2": 65.41, "D2": 73.42, "E2": 82.41, "G2": 98.00, "A2": 110.00, "B2": 123.47,
    "C3": 130.81, "D3": 146.83, "E3": 164.81, "F3": 174.61, "F#3": 185.00,
    "G3": 196.00, "A3": 220.00, "B3": 246.94,
    "C4": 261.63, "D4": 293.66, "E4": 329.63, "F4": 349.23, "F#4": 369.99,
    "G4": 392.00, "A4": 440.00, "B4": 493.88,
    "C5": 523.25, "D5": 587.33, "E5": 659.25, "F#5": 739.99, "G5": 783.99,
    "A5": 880.00, "B5": 987.77,
    "C6": 1046.50, "D6": 1174.66, "E6": 1318.51, "G6": 1567.98, "A6": 1760.00,
}


def F(n):
    return NOTE[n] if isinstance(n, str) else float(n)


def _note_wave(kind, f, dur, rng):
    n = max(1, int(dur * SR))
    t = np.arange(n, dtype=np.float64) / SR
    if kind == "pluck":
        w = (np.sin(2 * np.pi * f * t) + 0.42 * np.sin(2 * np.pi * 2 * f * t) +
             0.18 * np.sin(2 * np.pi * 3 * f * t) + 0.08 * np.sin(2 * np.pi * 4 * f * t))
        env = np.minimum(t / 0.004, 1.0) * np.exp(-t * 3.4)
    elif kind == "marimba":
        w = (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * 4 * f * t + 0.2) +
             0.07 * np.sin(2 * np.pi * 10 * f * t))
        env = np.minimum(t / 0.003, 1.0) * np.exp(-t * 7.5)
    elif kind == "piano":
        w = (np.sin(2 * np.pi * f * t) + 0.48 * np.sin(2 * np.pi * 2 * f * t) +
             0.22 * np.sin(2 * np.pi * 3 * f * t) + 0.10 * np.sin(2 * np.pi * 4 * f * t) +
             0.05 * np.sin(2 * np.pi * 5 * f * t))
        env = np.minimum(t / 0.006, 1.0) * np.exp(-t * 2.0)
    elif kind == "bell":
        w = (np.sin(2 * np.pi * f * t) + 0.32 * np.sin(2 * np.pi * 2.01 * f * t) +
             0.18 * np.sin(2 * np.pi * 3.02 * f * t) + 0.06 * np.sin(2 * np.pi * 4.2 * f * t))
        env = np.minimum(t / 0.002, 1.0) * np.exp(-t * 4.8) * (0.9 + 0.1 * np.sin(2 * np.pi * 4.5 * t))
    elif kind == "bass":
        w = (np.sin(2 * np.pi * f * t) + 0.25 * np.sin(2 * np.pi * 2 * f * t) +
             0.08 * np.sin(2 * np.pi * 3 * f * t))
        env = np.minimum(t / 0.02, 1.0) * np.exp(-t * 1.35)
    elif kind == "pad":
        a, r = 0.55, 1.15
        env = np.minimum(t / a, 1.0) * np.minimum(np.maximum(dur - t, 0) / r, 1.0)
        ph = 2 * np.pi * f * t + 0.16 * np.sin(2 * np.pi * 0.27 * t)
        w = 0.65 * np.sin(ph) + 0.25 * np.sin(2 * ph) + 0.10 * np.sin(3 * ph)
    elif kind == "kick":
        ph = 2 * np.pi * (45 * t + 2.0 * (1 - np.exp(-18 * t)))
        w = np.sin(ph) * np.exp(-t * 26) * np.minimum(t / 0.002, 1.0)
        env = np.ones_like(t)
    elif kind == "shaker":
        noise = rng.standard_normal(n)
        w = np.diff(noise, prepend=0.0)
        env = np.minimum(t / 0.002, 1.0) * np.exp(-t * 52)
    elif kind == "clap":
        noise = np.diff(rng.standard_normal(n), prepend=0.0)
        env = np.zeros(n)
        for d, g in ((0.0, 1.0), (0.012, 0.55), (0.025, 0.85)):
            td = t - d
            env += g * np.where(td >= 0, np.exp(-np.maximum(td, 0) * 45), 0.0)
        env *= np.minimum(t / 0.002, 1.0)
        w = noise
    elif kind == "pop":
        # short upward chirp, used as a cartoon transition
        ph = 2 * np.pi * (320 * t + 520 * (1 - np.exp(-32 * t)) / 32)
        w = np.sin(ph)
        env = np.minimum(t / 0.001, 1.0) * np.exp(-t * 45)
    else:
        raise ValueError(kind)
    return (w * env).astype(np.float32)


def _add(bufL, bufR, rng, start, kind, note=None, dur=1.0, amp=0.1, pan=0.0):
    if start >= DUR or start < 0:
        return
    w = _note_wave(kind, F(note) if note is not None else 0.0, dur, rng)
    s0 = int(round(start * SR))
    n = min(len(w), len(bufL) - s0)
    if n <= 0:
        return
    ang = (pan + 1) * math.pi / 4
    gl, gr = math.cos(ang), math.sin(ang)
    bufL[s0:s0 + n] += w[:n] * amp * gl
    bufR[s0:s0 + n] += w[:n] * amp * gr


def _reverb(L, R, echoes, wet=1.0):
    outL, outR = L.copy(), R.copy()
    for delay, gain in echoes:
        d = int(delay * SR)
        outL[d:] += L[:-d] * gain * wet
        outR[d:] += R[:-d] * gain * wet
    return outL, outR


def _fade_buf(L, R, fade_in=0.08, fade_out=0.15):
    n = len(L)
    ni = min(n, int(fade_in * SR))
    no = min(n, int(fade_out * SR))
    if ni:
        ramp = np.linspace(0, 1, ni)
        L[:ni] *= ramp
        R[:ni] *= ramp
    if no:
        ramp = np.linspace(1, 0, no)
        L[-no:] *= ramp
        R[-no:] *= ramp
    return L, R


def _norm_rms(L, R, target=0.045):
    rms = math.sqrt((np.mean(L ** 2) + np.mean(R ** 2)) / 2)
    if rms < 1e-9:
        return L, R
    scale = target / rms
    peak = max(np.max(np.abs(L)), np.max(np.abs(R))) * scale
    if peak > 0.75:
        scale *= 0.75 / peak
    return L * scale, R * scale


def bgm_A():
    rng = np.random.default_rng(101)
    N = int(DUR * SR)
    L, R = np.zeros(N, dtype=np.float32), np.zeros(N, dtype=np.float32)
    beat = 0.6
    bar = 4 * beat
    mel = [["G4", "D5", "E5", "D5"], ["B4", "A4", "G4", "A4"],
           ["G4", "D5", "E5", "G5"], ["E5", "D5", "B4", "A4"],
           ["G5", "E5", "D5", "E5"], ["D5", "B4", "A4", "G4"]]
    roots = ["G3", "D3", "E3", "C3", "G3", "D3"]
    chords = [["G3", "B3", "D4"], ["D3", "F#3", "A3"], ["E3", "G3", "B3"],
              ["C3", "E3", "G3"], ["G3", "B3", "D4"], ["D3", "F#3", "A3"]]
    for bi in range(6):
        t = bi * bar
        for i, nn in enumerate(mel[bi]):
            _add(L, R, rng, t + i * beat, "pluck", nn, 1.25, 0.17 if bi < 4 else 0.19,
                 pan=0.18 * math.sin(i * 1.7 + bi))
        _add(L, R, rng, t, "bass", roots[bi], 1.55, 0.17, pan=0.0)
        _add(L, R, rng, t + 2 * beat, "bass", roots[bi], 1.15, 0.11, pan=0.0)
        pans = [-0.25, 0.0, 0.25]
        for k, nn in enumerate(chords[bi]):
            _add(L, R, rng, t, "pad", nn, bar + 0.6, 0.032, pan=pans[k])
        if bi >= 1:
            for j in range(1, 8, 2):
                _add(L, R, rng, t + j * beat / 2, "shaker", None, 0.07, 0.042, pan=0.25)
        if bi >= 2:
            _add(L, R, rng, t, "kick", None, 0.18, 0.19, pan=0.0)
            _add(L, R, rng, t + 2 * beat, "kick", None, 0.18, 0.14, pan=0.0)
        # soft bell sparkle at the start of bars
        if bi in (0, 2, 4):
            _add(L, R, rng, t + 0.02, "bell", "G5" if bi != 2 else "D6", 1.1, 0.055, pan=0.2)
    # ending roll
    for i, nn in enumerate(["G4", "B4", "D5", "G5"]):
        _add(L, R, rng, 14.4 + i * 0.11, "pluck", nn, 1.3, 0.10, pan=(i - 1.5) * 0.15)
    _add(L, R, rng, 14.4, "pad", "G3", 1.8, 0.035, pan=-0.2)
    _add(L, R, rng, 14.4, "pad", "B3", 1.8, 0.03, pan=0.0)
    _add(L, R, rng, 14.4, "pad", "D4", 1.8, 0.03, pan=0.2)
    _add(L, R, rng, 14.45, "bell", "G5", 1.0, 0.06, pan=0.1)
    # soft cut chimes
    for t, nn in ((2.8, "G5"), (6.15, "D6"), (8.8, "G5"), (12.0, "C6")):
        _add(L, R, rng, t, "bell", nn, 0.7, 0.05, pan=0.3 if nn != "D6" else -0.3)
    L, R = _reverb(L, R, [(0.11, 0.16), (0.23, 0.10), (0.37, 0.06)])
    L, R = _fade_buf(L, R, 0.06, 0.2)
    return _norm_rms(L, R, 0.045)


def bgm_B():
    rng = np.random.default_rng(202)
    N = int(DUR * SR)
    L, R = np.zeros(N, dtype=np.float32), np.zeros(N, dtype=np.float32)
    beat = 0.5
    bar = 2.0
    mel = [
        ["C5", "E5", "G5", "E5", "D5", "E5", "C5", None],
        ["D5", "E5", "G5", "A5", "G5", "E5", "D5", None],
        ["E5", "G5", "A5", "G5", "E5", "D5", "C5", None],
        ["D5", "E5", "D5", "C5", "A4", "C5", "D5", None],
        ["C5", "E5", "G5", "C6", "A5", "G5", "E5", None],
        ["D5", "G5", "E5", "D5", "C5", "E5", "G5", None],
        ["A5", "G5", "E5", "D5", "C5", "D5", "E5", None],
    ]
    chords = [["C4", "E4", "G4"], ["G3", "B3", "D4"], ["A3", "C4", "E4"],
              ["F3", "A3", "C4"], ["C4", "E4", "G4"], ["G3", "B3", "D4"],
              ["F3", "A3", "C4"]]
    bass_pairs = [("C3", "G2"), ("G3", "D3"), ("A3", "E3"), ("F3", "C3"),
                  ("C3", "G2"), ("G3", "D3"), ("F3", "C3")]
    for bi in range(7):
        t = bi * bar
        for j, nn in enumerate(mel[bi]):
            if nn:
                _add(L, R, rng, t + j * beat / 2, "marimba", nn, 0.55, 0.135,
                     pan=0.22 * math.sin(j * 0.9 + bi))
        root, fifth = bass_pairs[bi]
        for j in range(4):
            nname = root if j % 2 == 0 else fifth
            _add(L, R, rng, t + j * beat, "bass", nname, 0.55, 0.135, pan=0.0)
        for k, nn in enumerate(chords[bi]):
            _add(L, R, rng, t, "pad", nn, bar + 0.6, 0.025, pan=[-0.25, 0.0, 0.25][k])
        # bouncy percussion
        for j in range(2):
            _add(L, R, rng, t + j * 2 * beat, "kick", None, 0.18, 0.17, pan=0.0)
        if bi >= 2:
            _add(L, R, rng, t + beat, "clap", None, 0.2, 0.065, pan=0.15)
            _add(L, R, rng, t + 3 * beat, "clap", None, 0.2, 0.065, pan=-0.15)
        for j in range(1, 8, 2):
            _add(L, R, rng, t + j * beat / 2, "shaker", None, 0.07, 0.035, pan=0.25)
        if bi in (0, 2, 4):
            _add(L, R, rng, t + 0.02, "bell", "C6" if bi else "G5", 0.8, 0.06, pan=-0.2)
    # final tag
    for i, nn in enumerate(["C5", "E5", "G5", "C6"]):
        _add(L, R, rng, 14.0 + i * 0.12, "marimba", nn, 0.6, 0.12, pan=(i - 1.5) * 0.15)
    _add(L, R, rng, 14.0, "kick", None, 0.18, 0.14)
    _add(L, R, rng, 14.05, "bell", "C6", 1.0, 0.07, pan=0.1)
    _add(L, R, rng, 14.25, "bell", "G6", 0.9, 0.045, pan=-0.1)
    # cartoon pops at cuts
    for t in (4.0, 6.9, 9.6, 12.6):
        _add(L, R, rng, t + 0.02, "pop", None, 0.12, 0.12, pan=0.1)
    L, R = _reverb(L, R, [(0.09, 0.12), (0.19, 0.07), (0.31, 0.04)])
    L, R = _fade_buf(L, R, 0.04, 0.18)
    return _norm_rms(L, R, 0.048)


def bgm_C():
    rng = np.random.default_rng(303)
    N = int(DUR * SR)
    L, R = np.zeros(N, dtype=np.float32), np.zeros(N, dtype=np.float32)
    beat = 0.625
    bar = 2.5
    mel = [["B4", "D5", "G5", "D5"], ["E5", "D5", "B4", "G4"],
           ["C5", "E5", "G5", "E5"], ["D5", "A4", "F#4", "A4"],
           ["C5", "E5", "D5", "C5"], ["B4", "D5", "G5", "G5"]]
    chords = [["G3", "B3", "D4"], ["E3", "G3", "B3"], ["C3", "E3", "G3"],
              ["D3", "F#3", "A3"], ["C3", "E3", "G3"], ["G3", "B3", "D4"]]
    for bi in range(6):
        t = bi * bar
        for i, nn in enumerate(mel[bi]):
            _add(L, R, rng, t + i * beat, "piano", nn, 2.1, 0.115,
                 pan=0.12 * math.sin(i * 1.4 + bi))
        # left hand gentle arpeggio
        c0, c1, c2 = [F(x) for x in chords[bi]]
        seq = [c0, c1, c0 * 2, c2 * 2, c1 * 2, c2 * 2, c0 * 2, c1 * 2]
        for j, fq in enumerate(seq):
            _add(L, R, rng, t + j * beat / 2, "piano", fq, 1.4, 0.040, pan=-0.28)
        _add(L, R, rng, t, "bass", chords[bi][0], 1.6, 0.095, pan=0.0)
        _add(L, R, rng, t + 2 * beat, "bass", chords[bi][0], 1.2, 0.065, pan=0.0)
        for k, nn in enumerate(chords[bi]):
            _add(L, R, rng, t, "pad", nn, bar + 0.8, 0.034, pan=[-0.25, 0.0, 0.25][k])
        if bi >= 2:
            _add(L, R, rng, t, "kick", None, 0.18, 0.085, pan=0.0)
            _add(L, R, rng, t + 2 * beat, "kick", None, 0.18, 0.065, pan=0.0)
    # emotional resolve in the last bar
    for i, nn in enumerate(["G4", "B4", "D5", "G5"]):
        _add(L, R, rng, 12.5 + i * 0.16, "piano", nn, 2.4, 0.075, pan=(i - 1.5) * 0.12)
    _add(L, R, rng, 12.5, "bell", "G5", 1.8, 0.075, pan=0.15)
    _add(L, R, rng, 12.62, "bell", "D6", 1.6, 0.05, pan=-0.15)
    _add(L, R, rng, 14.55, "bell", "G6", 1.3, 0.045, pan=0.1)
    # chimes at visual cuts
    for t, nn in ((3.7, "E5"), (7.35, "G5"), (11.0, "D5"), (12.5, "G5")):
        _add(L, R, rng, t, "bell", nn, 1.0, 0.045, pan=0.2)
    L, R = _reverb(L, R, [(0.13, 0.21), (0.27, 0.13), (0.43, 0.075), (0.61, 0.04)])
    L, R = _fade_buf(L, R, 0.10, 0.25)
    return _norm_rms(L, R, 0.042)


BGM_FUNCS = {"A": bgm_A, "B": bgm_B, "C": bgm_C}


def decode_audio(path):
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-f", "f32le",
                          "-acodec", "pcm_f32le", "-ac", "2", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype="<f4").reshape(-1, 2).astype(np.float32).copy()


_VOICE_CACHE = {}


def prep_voice(key):
    if key in _VOICE_CACHE:
        return _VOICE_CACHE[key]
    a = decode_audio(AUDIO / VOICE_FILES[key])
    active = np.abs(a) > 0.008
    rms = float(np.sqrt(np.mean(a[active] ** 2))) if active.any() else 0.05
    gain = 0.10 / max(rms, 1e-4)
    peak = float(np.max(np.abs(a)))
    if peak * gain > 0.94:
        gain = 0.94 / peak
    a = a * gain
    # light de-click fades
    ni = min(len(a), int(0.012 * SR))
    no = min(len(a), int(0.025 * SR))
    a[:ni] *= np.linspace(0, 1, ni, dtype=np.float32)[:, None]
    a[-no:] *= np.linspace(1, 0, no, dtype=np.float32)[:, None]
    _VOICE_CACHE[key] = a
    return a


def _smooth_env(x, w):
    c = np.cumsum(np.insert(x, 0, 0.0))
    out = (c[w:] - c[:-w]) / w
    left = np.full(w // 2, out[0])
    right = np.full(w - w // 2 - 1, out[-1])
    return np.concatenate([left, out, right])


def build_mix(ver, out_path=None):
    segs = SEGMENTS[ver]
    N = int(DUR * SR)
    voice_mix = np.zeros((N, 2), dtype=np.float32)
    duck = np.zeros(N, dtype=np.float32)
    events = []
    for seg in segs:
        vo = seg.get("vo")
        if not vo:
            continue
        a = prep_voice(vo["file"])
        s0 = int(round(vo["start"] * SR))
        n = min(len(a), N - s0)
        if n > 0:
            voice_mix[s0:s0 + n] += a[:n]
            events.append((vo["start"], n / SR))
    for start, dur in events:
        ss = max(0, int((start - 0.10) * SR))
        se = min(N, int((start + dur + 0.16) * SR))
        if se > ss:
            duck[ss:se] = 1.0
    duck = _smooth_env(duck, int(0.12 * SR))
    duck = np.clip(duck * 1.1, 0, 1)
    L, R = BGM_FUNCS[ver]()
    bgmL, bgmR = L * (1 - 0.36 * duck), R * (1 - 0.36 * duck)
    mixL = voice_mix[:, 0] + bgmL
    mixR = voice_mix[:, 1] + bgmR
    n = len(mixL)
    ni = min(n, int(0.015 * SR))
    no = min(n, int(0.06 * SR))
    mixL[:ni] *= np.linspace(0, 1, ni, dtype=np.float32)
    mixR[:ni] *= np.linspace(0, 1, ni, dtype=np.float32)
    mixL[-no:] *= np.linspace(1, 0, no, dtype=np.float32)
    mixR[-no:] *= np.linspace(1, 0, no, dtype=np.float32)
    peak = max(float(np.max(np.abs(mixL))), float(np.max(np.abs(mixR))))
    if peak > 0.94:
        sc = 0.94 / peak
        mixL *= sc
        mixR *= sc
    mix = np.stack([mixL, mixR], axis=1)
    rms = float(np.sqrt(np.mean(mix ** 2)))
    if out_path is not None:
        pcm = (np.clip(mix, -1, 1) * 32767).astype("<i2")
        with wave.open(str(out_path), "wb") as w:
            w.setnchannels(2)
            w.setsampwidth(2)
            w.setframerate(SR)
            w.writeframes(pcm.tobytes())
    print(f"[audio {ver}] peak={max(np.max(np.abs(mixL)), np.max(np.abs(mixR))):.3f} rms={rms:.4f} events={len(events)}")
    return mix


def build_all_audio():
    for ver in ("A", "B", "C"):
        build_mix(ver, AUDIO / f"mix_{ver}.wav")


# ---------------------------------------------------------------------------
# video render
# ---------------------------------------------------------------------------
OUT_NAMES = {
    "A": "国潮福气版_A.mp4",
    "B": "萌羊童趣版_B.mp4",
    "C": "三代同堂版_C.mp4",
}
COVER_TIME = {"A": 4.6, "B": 1.6, "C": 1.8}


def ensure_loudnorm(ver):
    mix = AUDIO / f"mix_{ver}.wav"
    ln = AUDIO / f"ln_{ver}.wav"
    if not ln.exists() or ln.stat().st_mtime < mix.stat().st_mtime:
        subprocess.run([FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
                        "-i", str(mix), "-af", "loudnorm=I=-15:TP=-1.5:LRA=11",
                        "-ar", str(SR), str(ln)], check=True)
    return ln


def render_video(ver, rt, out_name=None, render_frames=None):
    if isinstance(rt, dict):
        rt = rt[ver]
    out_path = OUT / (out_name or OUT_NAMES[ver])
    audio_in = ensure_loudnorm(ver)
    total_frames = int(round(DUR * FPS))
    if render_frames is not None:
        total_frames = min(total_frames, int(render_frames))
    cmd = [FFMPEG, "-y", "-hide_banner", "-loglevel", "error",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-",
           "-i", str(audio_in),
           "-map", "0:v:0", "-map", "1:a:0",
           "-c:v", "libx264", "-preset", "fast", "-crf", "18",
           "-profile:v", "high", "-level", "4.0", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-ar", "44100",
           "-movflags", "+faststart", "-shortest", str(out_path)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    import time
    t0 = time.time()
    try:
        for fi in range(total_frames):
            t = fi / FPS
            frame = rt.frame_at(t)
            try:
                proc.stdin.write(frame.tobytes())
            except BrokenPipeError:
                break
            if fi % 60 == 0:
                print(f"[{ver}] frame {fi}/{total_frames} t={t:.2f}s", flush=True)
    finally:
        try:
            proc.stdin.close()
        except Exception:
            pass
    err = proc.stderr.read().decode("utf-8", errors="ignore")
    ret = proc.wait()
    if ret != 0:
        print("ffmpeg failed:", ret, err[-2000:])
        raise SystemExit(1)
    print(f"[{ver}] done {out_path} in {time.time()-t0:.1f}s size={out_path.stat().st_size/1e6:.2f}MB", flush=True)
    return out_path


def save_covers(rt):
    for ver in ("A", "B", "C"):
        im = rt[ver].frame_at(COVER_TIME[ver])
        im.save(WORK / f"cover_{ver}.jpg", quality=95)
    # end-card covers
    for ver, t in (("A", 13.8), ("B", 14.0), ("C", 13.8)):
        im = rt[ver].frame_at(t)
        im.save(WORK / f"endcard_{ver}.jpg", quality=95)


def render_all(rt, only=None, render_frames=None):
    save_covers(rt)
    vers = [only] if only else ["A", "B", "C"]
    for ver in vers:
        render_video(ver, rt, render_frames=render_frames)
    return [OUT / OUT_NAMES[v] for v in vers]


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--bases", action="store_true")
    ap.add_argument("--audio", action="store_true")
    ap.add_argument("--cover", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--only", default=None, choices=["A", "B", "C"])
    ap.add_argument("--test-render", type=int, default=None, help="render only N frames for benchmark")
    args = ap.parse_args()
    if args.audio:
        build_all_audio()
    if args.bases:
        bases = build_bases()
        save_bases_preview(bases)
    if args.preview:
        rt = build_runtime()
        make_preview(rt)
    if args.cover:
        rt = build_runtime()
        save_covers(rt)
        print("covers saved")
    if args.render or args.test_render:
        rt = build_runtime()
        render_all(rt, only=args.only, render_frames=args.test_render)


if __name__ == "__main__":
    main()
