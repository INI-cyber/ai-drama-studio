#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Create comparison boards from the finished 15s samples."""
import random
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_compare import build_runtime, OUT, SIMKAI, MSYHBD, MSYH, WORK

W_BOARD, H_BOARD = 2400, 1690
W_SHEET, H_SHEET = 2000, 2160

GOLD = (235, 195, 118)
CREAM = (250, 238, 216)
DIM = (205, 178, 148)
DARK = (22, 5, 7)
BGC = (54, 10, 12)

STYLES = {
    "A": {
        "label": "A · 国潮福气版",
        "accent": (233, 192, 112),
        "tagline": "主打：体面、厚重、礼盒感",
        "bullets": ["老字号审美，长辈一眼就信", "红底烫金金框，显贵不显土", "语速稳、气质正，适合视频号"],
        "eval": "创意评估｜吸睛 4.5 / 信任 5.0",
        "fit": "适合：年货礼盒 · 视频号 · 长辈礼赠",
        "row_name": "国潮\n福气版",
        "row_desc": "稳 / 礼",
    },
    "B": {
        "label": "B · 萌羊童趣版",
        "accent": (255, 208, 82),
        "tagline": "主打：可爱、快乐、想转发",
        "bullets": ["小羊 IP＋亮色大字，孩子停得住", "节奏最快，前 3 秒直接抓眼球", "弹跳字＋彩纸，评论区更爱玩"],
        "eval": "创意评估｜吸睛 5.0 / 转发 5.0",
        "fit": "适合：抖音 / 快手 · 亲子互动 · 冲播放",
        "row_name": "萌羊\n童趣版",
        "row_desc": "萌 / 嗨",
    },
    "C": {
        "label": "C · 三代同堂版",
        "accent": (245, 184, 136),
        "tagline": "主打：亲情、年味、全家都爱",
        "bullets": ["奶奶＋孙子，老人孩子都有代入", "先讲亲情，再亮产品，好感更强", "温暖收尾，适合朋友圈和视频号"],
        "eval": "创意评估｜共鸣 5.0 / 覆盖 5.0",
        "fit": "适合：朋友圈 · 家庭群 · 品牌好感",
        "row_name": "三代\n同堂版",
        "row_desc": "暖 / 爱",
    },
}

COVER_TIME = {"A": 4.6, "B": 1.6, "C": 1.8}
MID_TIMES = {
    "A": [1.4, 4.4, 7.4, 10.4, 13.6],
    "B": [1.6, 5.4, 8.2, 11.2, 13.8],
    "C": [1.7, 5.4, 9.0, 11.75, 13.75],
}


def font(path, size):
    return ImageFont.truetype(path, size)


def make_bg(w, h, glow=(0.5, 0.30)):
    yy = np.linspace(0, 1, h)[:, None, None]
    top = np.array([17, 3, 5], dtype=np.float32)[None, None, :]
    bot = np.array([55, 9, 12], dtype=np.float32)[None, None, :]
    arr = top * (1 - yy) + bot * yy
    arr = np.broadcast_to(arr, (h, w, 3)).astype(np.float32).copy()
    gx, gy = np.meshgrid(np.linspace(0, 1, w), np.linspace(0, 1, h))
    g = np.exp(-((gx - glow[0]) / 0.70) ** 2 - ((gy - glow[1]) / 0.65) ** 2)
    arr += g[..., None] * np.array([34, 15, 4], dtype=np.float32)
    vig = ((gx - 0.5) ** 2 + (gy - 0.5) ** 2)
    arr *= (1 - 0.35 * vig[..., None])
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    bg = Image.fromarray(arr, "RGB").convert("RGBA")
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(overlay)
    rng = random.Random(20270101)
    for _ in range(int(w * h / 16000)):
        x = rng.uniform(0, w)
        y = rng.uniform(0, h)
        r = rng.choice([1, 1, 1, 2])
        alpha = rng.randint(20, 70)
        d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 220, 150, alpha))
    bg = Image.alpha_composite(bg, overlay).convert("RGB")
    d = ImageDraw.Draw(bg)
    d.rectangle((28, 28, w - 28, h - 28), outline=(135, 90, 45), width=2)
    # corner motifs
    ln = 90
    for (x0, y0, dx, dy) in ((28, 28, 1, 1), (w - 28, 28, -1, 1), (28, h - 28, 1, -1), (w - 28, h - 28, -1, -1)):
        d.line((x0, y0, x0 + dx * ln, y0), fill=(205, 160, 90), width=3)
        d.line((x0, y0, x0, y0 + dy * ln), fill=(205, 160, 90), width=3)
    return bg


def paste_round(base, im, xy, radius):
    w, h = im.size
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, w - 1, h - 1), radius=radius, fill=255)
    base.paste(im, xy, mask)


def text_shadow(d, xy, text, fnt, fill, anchor="la", offset=(4, 5), shadow=(0, 0, 0)):
    x, y = xy
    d.text((x + offset[0], y + offset[1]), text, font=fnt, fill=shadow, anchor=anchor)
    d.text((x, y), text, font=fnt, fill=fill, anchor=anchor)


def short(text, fnt, max_w, d):
    b = d.textbbox((0, 0), text, font=fnt)
    if b[2] - b[0] <= max_w:
        return text
    out = text
    while len(out) > 2 and d.textbbox((0, 0), out + "…", font=fnt)[2] > max_w:
        out = out[:-1]
    return out + "…"


def build_board(rt):
    bg = make_bg(W_BOARD, H_BOARD, glow=(0.5, 0.34))
    d = ImageDraw.Draw(bg)
    f_top = font(MSYHBD, 23)
    f_title = font(SIMKAI, 92)
    f_sub = font(MSYH, 27)
    f_small = font(MSYH, 23)

    d.text((W_BOARD // 2, 64), "2027 新春红包企划  ·  THREE CREATIVE DIRECTIONS", font=f_top, fill=GOLD, anchor="ma")
    text_shadow(d, (W_BOARD // 2, 96), "新年红包 · 三版爆款对比", f_title, (255, 223, 156), anchor="ma", offset=(4, 6))
    d.text((W_BOARD // 2, 200), "同一份产品，三种情绪钩子｜15 秒竖屏｜720×1280｜30fps", font=f_sub, fill=(242, 226, 205), anchor="ma")
    d.line((120, 246, W_BOARD - 120, 246), fill=(112, 73, 38), width=2)

    col_w = 670
    col_xs = [95, 865, 1635]
    image_y = 276
    iw, ih = 400, 711
    for i, ver in enumerate(["A", "B", "C"]):
        info = STYLES[ver]
        accent = info["accent"]
        x = col_xs[i]
        # frame
        frame = rt[ver].frame_at(COVER_TIME[ver])
        frame = ImageOps.fit(frame.convert("RGB"), (iw, ih), method=Image.LANCZOS)
        ix = x + (col_w - iw) // 2
        d.rounded_rectangle((ix - 10, image_y - 8, ix + iw + 10, image_y + ih + 14), radius=34, fill=(8, 1, 2))
        paste_round(bg, frame, (ix, image_y), 24)
        d.rounded_rectangle((ix - 3, image_y - 3, ix + iw + 2, image_y + ih + 2), radius=24, outline=accent, width=4)
        d.rounded_rectangle((ix - 10, image_y - 8, ix + iw + 10, image_y + ih + 14), radius=34, outline=(116, 77, 39), width=2)

        # text block
        tx = x + 38
        chip_f = font(MSYHBD, 29)
        label = info["label"]
        tw = d.textbbox((0, 0), label, font=chip_f)[2]
        cy = 1018
        d.rounded_rectangle((tx, cy, tx + tw + 40, cy + 50), radius=25, fill=accent)
        d.text((tx + 20, cy + 24), label, font=chip_f, fill=(45, 6, 8), anchor="lm")
        d.text((tx + col_w - 76, cy + 25), "15s", font=font(MSYHBD, 25), fill=(185, 153, 110), anchor="rm")

        d.text((tx, cy + 68), info["tagline"], font=font(MSYHBD, 31), fill=accent, anchor="la")
        by = cy + 122
        for b in info["bullets"]:
            d.ellipse((tx + 2, by + 13, tx + 13, by + 24), fill=accent)
            d.text((tx + 26, by + 2), b, font=font(MSYH, 27), fill=CREAM, anchor="la")
            by += 49
        d.text((tx, by + 13), info["eval"], font=font(MSYHBD, 25), fill=(242, 218, 180), anchor="la")
        d.text((tx, by + 52), info["fit"], font=font(MSYH, 25), fill=DIM, anchor="la")

    # footer conclusion
    fx0, fy0, fx1, fy1 = 95, 1475, W_BOARD - 95, 1628
    d.rounded_rectangle((fx0, fy0, fx1, fy1), radius=22, fill=(15, 3, 4), outline=(124, 81, 42), width=2)
    d.text(((fx0 + fx1) // 2, fy0 + 44), "优先结论：冲播放先发 B ｜ 打动家庭主推 C ｜ 礼盒 / 长辈线用 A", font=font(MSYHBD, 35), fill=(255, 216, 146), anchor="ma")
    d.text(((fx0 + fx1) // 2, fy0 + 100), "三条同产品、同 15 秒时长、同规格，可直接做 A/B/C 对比投放；评分为创意判断，非平台实测数据。", font=font(MSYH, 24), fill=DIM, anchor="ma")
    d.text((W_BOARD // 2, 1650), "DELIVERABLE  ·  01 / 02", font=font(MSYHBD, 18), fill=(132, 95, 58), anchor="ma")
    out = OUT / "三版对比看板.jpg"
    bg.save(out, quality=95)
    print("saved", out)


def build_sheet(rt):
    bg = make_bg(W_SHEET, H_SHEET, glow=(0.5, 0.26))
    d = ImageDraw.Draw(bg)
    d.text((W_SHEET // 2, 42), "2027 新春红包企划  ·  STORYBOARD COMPARISON", font=font(MSYHBD, 21), fill=GOLD, anchor="ma")
    text_shadow(d, (W_SHEET // 2, 70), "三版分镜对比 · 看节奏", font(SIMKAI, 56), (255, 223, 156), anchor="ma", offset=(3, 4))
    d.text((W_SHEET // 2, 146), "每格为对应时间点的真实成片画面｜左→右：开场钩子 → 产品/场景 → 记忆点 → 转化 → 尾卡", font=font(MSYH, 23), fill=(236, 217, 195), anchor="ma")

    tw, th = 320, 569
    gap = 16
    label_w = 190
    label_x = 72
    thumb_x0 = label_x + label_w + 22
    row_h = th
    gap_rows = 30
    top = 196
    for i, ver in enumerate(["A", "B", "C"]):
        info = STYLES[ver]
        accent = info["accent"]
        ry = top + i * (row_h + gap_rows)
        # label panel
        d.rounded_rectangle((label_x, ry, label_x + label_w, ry + th), radius=22, fill=(26, 5, 7), outline=(112, 74, 38), width=2)
        d.ellipse((label_x + 20, ry + 22, label_x + 68, ry + 70), fill=accent)
        d.text((label_x + 44, ry + 45), ver, font=font(MSYHBD, 30), fill=(45, 6, 8), anchor="mm")
        d.text((label_x + label_w // 2, ry + 140), info["row_name"], font=font(MSYHBD, 38), fill=CREAM, anchor="ma", spacing=16)
        d.line((label_x + 34, ry + 370, label_x + label_w - 34, ry + 370), fill=(105, 68, 36), width=2)
        d.text((label_x + label_w // 2, ry + 402), info["row_desc"], font=font(MSYHBD, 28), fill=accent, anchor="ma")
        d.text((label_x + label_w // 2, ry + 476), f"15s · {len(MID_TIMES[ver])} 镜", font=font(MSYH, 20), fill=DIM, anchor="ma")

        for j, t in enumerate(MID_TIMES[ver]):
            x = thumb_x0 + j * (tw + gap)
            fr = rt[ver].frame_at(t)
            fr = ImageOps.fit(fr.convert("RGB"), (tw, th), method=Image.LANCZOS)
            d.rounded_rectangle((x - 7, ry - 6, x + tw + 7, ry + th + 8), radius=24, fill=(8, 1, 2))
            paste_round(bg, fr, (x, ry), 18)
            d.rounded_rectangle((x - 2, ry - 2, x + tw + 1, ry + th + 1), radius=18, outline=(206, 160, 94), width=3)
            tag = f"{t:.2f}s"
            tf = font(MSYHBD, 19)
            twd = d.textbbox((0, 0), tag, font=tf)[2]
            d.rounded_rectangle((x + 10, ry + 10, x + 10 + twd + 20, ry + 42), radius=14, fill=(26, 5, 7), outline=accent, width=1)
            d.text((x + 10 + (twd + 20) // 2, ry + 26), tag, font=tf, fill=CREAM, anchor="mm")

    d.line((120, 2014, W_SHEET - 120, 2014), fill=(112, 73, 38), width=2)
    d.text((W_SHEET // 2, 2040), "A 稳 · B 嗨 · C 暖 —— 三种情绪钩子，同一份产品，同一套 15 秒时长。", font=font(MSYHBD, 27), fill=(254, 219, 154), anchor="ma")
    d.text((W_SHEET // 2, 2090), "成片规格：15.00s · 30fps · 720×1280 · H.264 + AAC  |  配音：晓晓 / 晓伊 / 云希  |  原创合成 BGM", font=font(MSYH, 20), fill=DIM, anchor="ma")
    out = OUT / "三版分镜对比.jpg"
    bg.save(out, quality=95)
    print("saved", out)


def main():
    rt = build_runtime()
    build_board(rt)
    build_sheet(rt)


if __name__ == "__main__":
    main()
