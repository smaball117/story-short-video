#!/usr/bin/env python3
"""把「纯白底 + 纯黑手绘字」的标题图抠成透明 PNG。

为什么不直接用生成模型出透明底：模型的透明背景不可靠，常见边缘白边、
整块灰底、伪透明棋盘格。可靠做法是让它画白底黑字，再用亮度反算 alpha。

导出：白字 / 黑字透明版（裁到内容边界）、透明画布版、叠加预览。
加 --keep-color 时额外导出彩色透明版：保留原图 RGB，alpha 仍按亮度算，
适用于「纯黑底 + 金色/米白装饰字标」（配 --invert 使用）。

字色必须与背景反相：白字最通用，黑字压浅底，金/米白只压深色夜空。
金色字标压暖黄银杏叶会整段糊掉，拿不准就用白字版。

用法:
    python make_transparent_title.py --input 白底黑字.png --outdir ./标题
    python make_transparent_title.py --input x.png --outdir out \
        --canvas 1080x1440 --width 900 --y 1070 --preview 下格帧.jpg
    python make_transparent_title.py --input 黑底金字.png --outdir ./标题金 \
        --invert --keep-color --canvas 1080x1440 --width 900 --y 1070
"""

import argparse
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

try:
    from PIL import Image, ImageFilter, ImageOps
except ImportError:
    raise SystemExit("需要 Pillow：python -m pip install pillow")


def load(path):
    with open(path, "rb") as fh:
        return Image.open(fh).convert("RGB")


def build_alpha(img, invert, floor):
    """白底黑字 → alpha = 255 - 亮度；invert 用于黑底白字"""
    lum = ImageOps.grayscale(img)
    if invert:
        alpha = lum
    else:
        alpha = ImageOps.invert(lum)
    # 去掉白底的微弱噪点，保留抗锯齿的柔和过渡
    alpha = alpha.point(lambda v: 0 if v < floor else min(255, int((v - floor) * 255 / (255 - floor))))
    return alpha


def make_solid(alpha, color, pad_ratio=0.02):
    """把 RGB 统一为纯色，只保留 alpha —— 这样边缘永远不会出现白边/黑边"""
    w, h = alpha.size
    out = Image.new("RGBA", (w, h), color + (0,))
    out.putalpha(alpha)
    bbox = alpha.getbbox()
    if not bbox:
        raise SystemExit("抠图后为空：图里可能不是白底黑字，试试 --invert")
    l, t, r, b = bbox
    pad = int(max(w, h) * pad_ratio)
    l, t = max(0, l - pad), max(0, t - pad)
    r, b = min(w, r + pad), min(h, b + pad)
    return out.crop((l, t, r, b))


def place_on_canvas(title, canvas_w, canvas_h, width, y):
    w = min(width, canvas_w)
    h = max(1, int(title.height * w / title.width))
    scaled = title.resize((w, h), Image.LANCZOS)
    canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    x = (canvas_w - w) // 2
    canvas.alpha_composite(scaled, (x, min(y, canvas_h - h)))
    return canvas, (x, min(y, canvas_h - h), w, h)


def make_preview(canvas, bg_path, out_path):
    """把带标题的透明画布叠到真实画面上，检查可读性"""
    with open(bg_path, "rb") as fh:
        bg = Image.open(fh).convert("RGBA")
    bg = bg.resize(canvas.size, Image.LANCZOS)
    # 标题加一层柔和投影，保证压在任何画面上都能读
    shadow_alpha = canvas.split()[3].filter(ImageFilter.GaussianBlur(max(2, canvas.width // 120)))
    shadow = Image.new("RGBA", canvas.size, (10, 16, 32, 0))
    shadow.putalpha(shadow_alpha.point(lambda v: int(v * 0.65)))
    flat = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    flat.alpha_composite(shadow, (5, 9))
    flat.alpha_composite(canvas)
    bg.alpha_composite(flat)
    bg.convert("RGB").save(out_path, quality=92)


def main():
    ap = argparse.ArgumentParser(description="白底黑字标题图 → 透明 PNG")
    ap.add_argument("--input", required=True, help="白底黑字（或黑底白字）标题图")
    ap.add_argument("--outdir", required=True)
    ap.add_argument("--invert", action="store_true", help="输入是黑底白字时加这个")
    ap.add_argument("--name", default="title", help="输出文件名前缀")
    ap.add_argument("--canvas", default="1080x1920", help="画布尺寸，如 1080x1920")
    ap.add_argument("--width", type=int, default=900, help="画布版里字的宽度")
    ap.add_argument("--y", type=int, default=380, help="画布版里字的上边距")
    ap.add_argument("--floor", type=int, default=10, help="低于此亮度值视为背景")
    ap.add_argument("--keep-color", action="store_true",
                    help="保留原图颜色（配 --invert 用于『黑底彩色/金色字标』）")
    ap.add_argument("--preview", help="预览用的背景图（推荐取成片首帧）")
    args = ap.parse_args()

    os.makedirs(args.outdir, exist_ok=True)
    img = load(args.input)
    alpha = build_alpha(img, args.invert, args.floor)

    white = make_solid(alpha, (255, 255, 255))
    black = make_solid(alpha, (18, 18, 18))

    p_white = os.path.join(args.outdir, f"{args.name}-white.png")
    p_black = os.path.join(args.outdir, f"{args.name}-black.png")
    white.save(p_white)
    black.save(p_black)
    print(f"白字透明: {p_white}  {white.size[0]}x{white.size[1]}")
    print(f"黑字透明: {p_black}")

    # 彩色版：alpha 用亮度算，RGB 保留原图 —— 适用于「黑底 + 金色/米白装饰字标」
    color_title = None
    if args.keep_color:
        colored = img.convert("RGBA")
        colored.putalpha(alpha)
        bbox = alpha.getbbox()
        if bbox:
            pad = int(max(colored.size) * 0.02)
            l, t, r, b = bbox
            colored = colored.crop((max(0, l - pad), max(0, t - pad),
                                    min(colored.width, r + pad), min(colored.height, b + pad)))
            p_color = os.path.join(args.outdir, f"{args.name}-color.png")
            colored.save(p_color)
            color_title = colored
            print(f"彩色透明: {p_color}  {colored.size[0]}x{colored.size[1]}")

    cw, ch = (int(v) for v in args.canvas.lower().split("x"))
    canvas, box = place_on_canvas(white, cw, ch, args.width, args.y)
    p_canvas = os.path.join(args.outdir, f"{args.name}-{cw}x{ch}.png")
    canvas.save(p_canvas)
    print(f"画布版  : {p_canvas}  字位于 x={box[0]} y={box[1]} 宽={box[2]}")

    canvas_black, _ = place_on_canvas(black, cw, ch, args.width, args.y)
    canvas_black.save(os.path.join(args.outdir, f"{args.name}-black-{cw}x{ch}.png"))

    if color_title is not None:
        canvas_color, _ = place_on_canvas(color_title, cw, ch, args.width, args.y)
        canvas_color.save(os.path.join(args.outdir, f"{args.name}-color-{cw}x{ch}.png"))

    if args.preview and os.path.exists(args.preview):
        p = os.path.join(args.outdir, f"{args.name}-preview.jpg")
        make_preview(canvas, args.preview, p)
        print(f"叠加预览: {p}")
    print()
    print("用法：把 -1080x1920 那张拖进剪辑软件片头，位置已对齐，无需再缩放。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
