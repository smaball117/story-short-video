#!/usr/bin/env python3
"""小红书封面三件套：抽帧 → 三分屏拼版 → 叠标题。

为什么需要三个子命令而不是一键：三分屏的每一格是 1080x480（2.25:1），
而素材是 9:16（0.56:1），直接裁切一定切掉帽子/脚/道具。正确顺序是
先把 9:16 帧交给图像模型做左右扩图，拿回扩好的图再 compose。

    # 1) 从成片抽 3 张参考帧（720x1280，便于上传）
    python make_cover.py frames --video 成片.mp4 --times 45,29,54.5 --outdir ./封面素材

    # 2) 用扩图后的三张拼版；没有扩图时用 --fit blur 兜底
    python make_cover.py compose --images 上.png 中.png 下.png --out 封面_1080x1440.png

    # 3) 叠透明标题（自动防溢出，超出就缩）
    python make_cover.py overlay --cover 封面_1080x1440.png \
        --title title-white.png --out 封面_带标题.jpg --width 0.6 --y 0.67
"""

import argparse
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

try:
    from PIL import Image, ImageDraw, ImageFilter
except ImportError:
    raise SystemExit("需要 Pillow：python -m pip install pillow")


def load_rgba(path):
    with open(path, "rb") as fh:
        return Image.open(fh).convert("RGBA")


def parse_pair(s):
    w, h = s.lower().split("x")
    return int(w), int(h)


def cmd_frames(args):
    import shutil
    import subprocess
    ff = shutil.which("ffmpeg")
    if not ff:
        raise SystemExit("找不到 ffmpeg")
    os.makedirs(args.outdir, exist_ok=True)
    times = [float(t) for t in args.times.split(",") if t.strip()]
    outs = []
    for t in times:
        dst = os.path.join(args.outdir, f"帧_{t:05.1f}s.jpg")
        subprocess.run([ff, "-v", "error", "-y", "-ss", f"{t:.2f}", "-i", args.video,
                        "-frames:v", "1", "-vf", f"scale={args.width}:{args.height}",
                        "-q:v", "3", dst], check=False)
        if os.path.exists(dst):
            outs.append(dst)
            print(f"  {t:5.1f}s → {dst}")
    if not outs:
        raise SystemExit("没有抽到任何帧，检查时间点是否超出视频时长")
    print()
    print("把这些帧交给图像模型做左右扩图，提示词见 references/cover-and-copy.md。")
    print("每格目标 1080x480，主体必须完整，不要裁头、裁脚、裁道具。")
    return 0


def fit_to_slot(img, w, h, fit, focus, pad_color=(14, 16, 22, 255), fg_ratio=0.62):
    """把任意图塞进 w×h 的格子"""
    if fit == "crop":
        # 填满宽度，纵向按 focus 取景（focus=0 顶对齐，1 底对齐）
        scale = w / img.width
        nw, nh = w, max(h, int(img.height * scale))
        img = img.resize((nw, nh), Image.LANCZOS)
        top = int((nh - h) * focus)
        return img.crop((0, top, w, top + h))

    if fit == "blur":
        # 整图两侧用自身放大模糊填充，前景按 fg_ratio 占宽，纵向居中
        bg = img.resize((w, h), Image.LANCZOS).filter(ImageFilter.GaussianBlur(w / 45))
        shade = Image.new("RGBA", (w, h), (0, 0, 0, 60))
        bg.alpha_composite(shade)

        fg_w = max(1, int(w * fg_ratio)) if fg_ratio > 0 else 0
        if fg_ratio <= 0:
            # fg-width=0：按高度完整装入整张图，主体 100% 不被切（两侧留宽模糊）
            fg_h = h
            fg_w = max(1, int(img.width * h / img.height))
        else:
            fg_h = int(img.height * fg_w / img.width)
            if fg_h < h:
                # 原图比格子更"扁"，改按高度铺满再横向取中间
                fg_h = h
                fg_w = max(1, int(img.width * h / img.height))
        fg = img.resize((fg_w, fg_h), Image.LANCZOS)
        top = int((fg_h - h) * focus)
        fg = fg.crop((0, top, fg_w, top + h))
        if fg.width > w:
            left = (fg.width - w) // 2
            fg = fg.crop((left, 0, left + w, h))
        bg.alpha_composite(fg, ((w - fg.width) // 2, 0))
        return bg

    # pad
    canvas = Image.new("RGBA", (w, h), pad_color)
    fg = img.resize((h * img.width // img.height, h), Image.LANCZOS)
    if fg.width > w:
        fg = fit_to_slot(fg, w, h, "crop", 0.5)
    canvas.alpha_composite(fg, ((w - fg.width) // 2, 0))
    return canvas


def cmd_compose(args):
    cw, ch = parse_pair(args.size)
    slot_h = ch // 3
    imgs = []
    for p in args.images:
        if not os.path.exists(p):
            raise SystemExit(f"找不到图片: {p}")
        imgs.append(load_rgba(p))
    if len(imgs) != 3:
        raise SystemExit("需要正好 3 张图（上/中/下）")

    focuses = [float(v) for v in args.focus.split(",")] if args.focus else [0.5] * 3
    if len(focuses) != 3:
        raise SystemExit("--focus 需要 3 个值，如 0.35,0.5,0.6")

    canvas = Image.new("RGBA", (cw, ch), (10, 12, 18, 255))
    for i, (img, f) in enumerate(zip(imgs, focuses)):
        # 预估纵向裁切比例，超过 25% 会明显切掉头顶或脚下，必须提醒
        if args.fit == "blur":
            fg_h = int(img.height * (cw * args.fg_width) / img.width)
        else:
            fg_h = int(img.height * cw / img.width)
        if fg_h > slot_h:
            cut = (fg_h - slot_h) / fg_h
            if cut > 0.25:
                top_cut = cut * f
                print(f"  ⚠️  第{i+1}格纵向只保留 {1 - cut:.0%}，上方切掉 {top_cut:.0%}、"
                      f"下方切掉 {cut - top_cut:.0%}。若主体顶部有帽子/耳朵，"
                      f"把 --focus 第 {i+1} 个值调小（如 "
                      f"{max(0.0, round(f - 0.2, 2))}）")
        slot = fit_to_slot(img, cw, slot_h, args.fit, f, fg_ratio=args.fg_width)
        canvas.alpha_composite(slot, (0, i * slot_h))
        print(f"  第{i+1}格 {slot_h}px 高，fit={args.fit} focus={f}")

    if args.divider > 0:
        d = ImageDraw.Draw(canvas)
        for i in (1, 2):
            y = i * slot_h
            d.line([(0, y), (cw, y)], fill=(255, 255, 255, args.divider), width=2)

    os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
    canvas.save(args.out)
    print(f"\n封面: {args.out}  {cw}x{ch}（三分屏，每格 {cw}x{slot_h}）")
    if args.fit != "blur":
        print("⚠️  fit=crop 时注意抽查每格主体是否被切断；主体贴边的格改用 --fit blur 或先扩图")
    return 0


def cmd_overlay(args):
    cover = load_rgba(args.cover)
    title = load_rgba(args.title)
    cw, ch = cover.size

    target_w = int(cw * args.width)
    # 防溢出：字底不能超出画面底部安全区
    max_bottom = int(ch * (1 - args.bottom_margin))
    y = int(ch * args.y)
    th = max(1, int(title.height * target_w / title.width))
    if y + th > max_bottom:
        allowed = max_bottom - y
        if allowed <= 0:
            y = max(0, max_bottom - int(target_w * title.height / title.width))
            allowed = max_bottom - y
        target_w = int(allowed * title.width / title.height)
        th = max(1, int(title.height * target_w / title.width))
        print(f"⚠️  标题会压出画面底部，已自动缩放：字宽 {target_w}px 高 {th}px "
              f"（原计划 {int(cw * args.width)}px）")

    scaled = title.resize((target_w, th), Image.LANCZOS)
    x = (cw - target_w) // 2

    shadow_alpha = scaled.split()[3].filter(ImageFilter.GaussianBlur(max(2, cw // 110)))
    shadow = Image.new("RGBA", scaled.size, (10, 16, 32, 0))
    shadow.putalpha(shadow_alpha.point(lambda v: int(v * 0.62)))

    out = cover.copy()
    out.alpha_composite(shadow, (x + 4, y + 9))
    out.alpha_composite(scaled, (x, y))

    os.makedirs(os.path.dirname(os.path.abspath(args.out)) or ".", exist_ok=True)
    if args.out.lower().endswith(".png"):
        out.save(args.out)
    else:
        out.convert("RGB").save(args.out, quality=95, subsampling=0)
    print(f"带标题封面: {args.out}  字位于 x={x} y={y} 宽={target_w} 高={th}")
    print(f"字底 y={y + th}，画面高 {ch}，剩余 {ch - (y + th)}px")
    return 0


def main():
    ap = argparse.ArgumentParser(description="小红书三分屏封面制作")
    sub = ap.add_subparsers(dest="cmd", required=True)

    f = sub.add_parser("frames", help="从成片抽参考帧")
    f.add_argument("--video", required=True)
    f.add_argument("--times", default="45,29,54.5", help="逗号分隔的秒数")
    f.add_argument("--outdir", default="./封面素材")
    f.add_argument("--width", type=int, default=720)
    f.add_argument("--height", type=int, default=1280)
    f.set_defaults(func=cmd_frames)

    c = sub.add_parser("compose", help="三张图拼成 3:4 三分屏")
    c.add_argument("--images", nargs=3, required=True, help="上 中 下")
    c.add_argument("--out", default="封面_三分屏.png")
    c.add_argument("--size", default="1080x1440")
    c.add_argument("--fit", choices=["crop", "blur", "pad"], default="crop")
    c.add_argument("--fg-width", type=float, default=0.62,
                   help="fit=blur 时前景占格子宽度的比例，越大主体越大、模糊区越窄")
    c.add_argument("--focus", help="三格的纵向取景，0顶 1底，如 0.35,0.5,0.6")
    c.add_argument("--divider", type=int, default=0, help="分隔线透明度 0-255，0 不画")
    c.set_defaults(func=cmd_compose)

    o = sub.add_parser("overlay", help="叠透明标题")
    o.add_argument("--cover", required=True)
    o.add_argument("--title", required=True, help="透明 PNG 标题")
    o.add_argument("--out", default="封面_带标题.jpg")
    o.add_argument("--width", type=float, default=0.6, help="字宽占封面宽的比例")
    o.add_argument("--y", type=float, default=0.67, help="字顶占封面高的比例")
    o.add_argument("--bottom-margin", type=float, default=0.03, help="底部安全边距比例")
    o.set_defaults(func=cmd_overlay)

    args = ap.parse_args()
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
