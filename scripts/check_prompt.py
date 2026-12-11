#!/usr/bin/env python3
"""Seedance 风格逐秒提示词体检器。生成完提示词先跑它，不要靠肉眼数。

检查项:
  1. 字数上限（默认 2000 字含标点，Seedance 输入框硬限制）
  2. 秒级区间是否连续覆盖 0..总时长，无跳秒/重秒
  3. @图片N 编号是否从 1 开始连续
  4. 四段结构是否齐全（素材绑定/概述/时间轴/全局约束）
  5. 关键禁止项是否声明（无文字/无水印/禁分屏）
  6. 是否残留横屏写法（9:16 项目里出现 16:9、横幅、左右并排）

用法:
    python check_prompt.py A.txt
    python check_prompt.py A.txt B.txt --seconds 30 --max-chars 2000
"""

import argparse
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

RANGE = re.compile(r"^\s*(\d+)\s*[–\-~]\s*(\d+)\s*s\s*[｜|]")
IMGREF = re.compile(r"@图片\s*(\d+)")
REQUIRED_BLOCKS = ["素材绑定", "概述", "时间轴", "全局约束"]
FORBIDDEN_DECL = ["无文字", "无水印"]
HORIZONTAL_HINTS = ["16:9", "横版", "横幅", "左右并排", "横向构图"]


def analyze(path, expect_seconds, max_chars, start=0):
    text = open(path, encoding="utf-8").read()
    body = text.strip()
    chars = len(body)
    cn = sum(1 for c in body if "\u4e00" <= c <= "\u9fff")

    ranges = []
    for line in body.splitlines():
        m = RANGE.match(line)
        if m:
            ranges.append((int(m.group(1)), int(m.group(2))))

    imgs = sorted({int(n) for n in IMGREF.findall(body)})

    problems, warns, passes = [], [], []

    # 1 字数
    if chars <= max_chars:
        passes.append(f"字数 {chars}（中文 {cn}）≤ {max_chars}")
    else:
        problems.append(f"字数 {chars} 超过上限 {max_chars}，需压缩 {chars - max_chars} 字")

    # 2 时间轴（下半段时间轴从 start 秒起，不是从 0）
    end_at = start + expect_seconds
    if not ranges:
        problems.append("没有识别到秒级区间，检查格式是否为「0–1s｜内容」")
    else:
        expected = [(i, i + 1) for i in range(start, end_at)]
        got = ranges[:expect_seconds]
        if got == expected:
            passes.append(f"时间轴 {len(ranges)} 个区间，{start}–{end_at}s 连续无缺口")
        else:
            missing = [f"{s}–{e}s" for s, e in expected if (s, e) not in ranges]
            dup = [f"{s}–{e}s" for s, e in ranges if ranges.count((s, e)) > 1]
            if missing:
                problems.append(f"缺少区间: {', '.join(missing[:6])}"
                                + (" ..." if len(missing) > 6 else ""))
            if dup:
                problems.append(f"重复区间: {', '.join(sorted(set(dup)))}")
            covered = max((e for _, e in ranges), default=0)
            if covered < end_at:
                problems.append(f"时间轴只覆盖到 {covered}s，目标覆盖到 {end_at}s")
            if min((s for s, _ in ranges), default=start) > start:
                problems.append(f"时间轴从 {min(s for s, _ in ranges)}s 开始，"
                                f"应为 {start}s（下半段用 --start 指定起点）")

    # 3 图片编号
    if imgs:
        if imgs == list(range(1, imgs[-1] + 1)):
            passes.append(f"@图片编号连续: 1-{imgs[-1]}，共 {len(imgs)} 张")
        else:
            gaps = [n for n in range(1, imgs[-1] + 1) if n not in imgs]
            problems.append(f"@图片编号不连续，缺 {gaps}（上传顺序与编号必须一一对应）")
    else:
        warns.append("没有 @图片N 引用，纯文本生成可忽略；有参考图时务必写上")

    # 4 结构
    missing_blocks = [b for b in REQUIRED_BLOCKS if b not in body]
    if not missing_blocks:
        passes.append("四段结构齐全（素材绑定/概述/时间轴/全局约束）")
    else:
        warns.append(f"缺少结构段: {', '.join(missing_blocks)}")

    # 5 禁止项
    for d in FORBIDDEN_DECL:
        if d not in body:
            warns.append(f"未声明「{d}」，成片可能出现字幕或水印")

    # 6 画幅残留
    hits = [h for h in HORIZONTAL_HINTS if h in body]
    if hits:
        warns.append(f"出现横屏写法 {hits}，竖屏项目应统一为 9:16")

    return {
        "file": path, "chars": chars, "chinese": cn, "ranges": len(ranges),
        "images": imgs, "problems": problems, "warns": warns, "passes": passes,
    }


def main():
    ap = argparse.ArgumentParser(description="逐秒提示词体检")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--seconds", type=int, default=30, help="该段应为多少秒")
    ap.add_argument("--start", type=int, default=0,
                    help="时间轴起点秒。前半段 0，下半段填 30")
    ap.add_argument("--max-chars", type=int, default=2000)
    args = ap.parse_args()

    failed = False
    for f in args.files:
        r = analyze(f, args.seconds, args.max_chars, args.start)
        print(f"== {f.split('/')[-1].split(chr(92))[-1]} ==")
        for p in r["passes"]:
            print("  ✅ " + p)
        for w in r["warns"]:
            print("  ⚠️  " + w)
        for p in r["problems"]:
            print("  ❌ " + p)
            failed = True
        print()
    if failed:
        print("有硬性问题，先修再提交生成。")
        return 1
    print("体检通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
