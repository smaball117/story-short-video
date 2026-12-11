#!/usr/bin/env python3
"""把两段（或多段）AI 生成的视频拼成一条成片，并做参数校验。

它是本项目剪辑环节踩过的所有坑的固化版本：
  1. 两段参数一致也要重编码 —— 不同次生成必有细微差异
  2. loudnorm 会把采样率抬到 192kHz，必须跟 aresample=48000
  3. 硬切点两侧各加 0.2-0.25s 音频淡入淡出，否则有「咔」声
  4. 必须校验输出视频轨与音频轨时长差，>0.3s 说明滤镜链出错
  5. 必须导出切点前后帧人工确认主体状态

用法:
    # 最简：整段 A 接整段 B
    python concat_edit.py --a 上.mp4 --b 下.mp4 --out 成片.mp4

    # 指定切点（A 只取 0-27.6s，B 从 2.0s 接入）
    python concat_edit.py --a 上.mp4 --b 下.mp4 --a-end 27.6 --b-start 2.0 --out 成片.mp4

    # 去右下角水印（裁掉底部 44px 再放大回 9:16，左右各损约 3%）
    python concat_edit.py --a 上.mp4 --b 下.mp4 --strip-watermark 44 --out 成片.mp4

    # 出无声母版（要另配 BGM/旁白时用，成片不带任何原始音轨）
    python concat_edit.py --a 上.mp4 --b 下.mp4 --no-audio --out 无声母版.mp4

    # 只看滤镜不渲染
    python concat_edit.py --a 上.mp4 --b 下.mp4 --dry-run
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def find_ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    for cand in (
        r"D:\其他\ffmpeg-7.1.1-essentials_build\ffmpeg-7.1.1-essentials_build\bin\ffmpeg.exe",
        r"C:\ffmpeg\bin\ffmpeg.exe",
    ):
        if os.path.exists(cand):
            return cand
    raise SystemExit("找不到 ffmpeg，请确认已安装并加入 PATH")


def find_ffprobe():
    exe = shutil.which("ffprobe")
    if exe:
        return exe
    d = os.path.dirname(find_ffmpeg())
    for name in ("ffprobe.exe", "ffprobe"):
        cand = os.path.join(d, name)
        if os.path.exists(cand):
            return cand
    raise SystemExit("找不到 ffprobe")


def duration_of(path):
    out = subprocess.run(
        [find_ffprobe(), "-v", "error", "-show_entries", "format=duration",
         "-of", "default=nw=1:nk=1", path],
        capture_output=True, text=True, encoding="utf-8")
    try:
        return float(out.stdout.strip())
    except ValueError:
        raise SystemExit(f"读不到时长: {path}\n{out.stderr}")


def stream_report(path):
    out = subprocess.run(
        [find_ffprobe(), "-v", "error",
         "-show_entries", "stream=codec_type,width,height,duration",
         "-of", "json", path],
        capture_output=True, text=True, encoding="utf-8")
    data = json.loads(out.stdout or "{}")
    rep = {}
    for s in data.get("streams", []):
        rep[s.get("codec_type")] = {
            "w": s.get("width"), "h": s.get("height"),
            "dur": float(s.get("duration") or 0),
        }
    return rep


def build_filter(args, a_dur, b_dur):
    W, H = args.width, args.height
    a0 = args.a_start
    a1 = min(args.a_end, a_dur) if args.a_end else a_dur
    b0 = args.b_start
    b1 = min(args.b_end, b_dur) if args.b_end else b_dur
    if a1 <= a0:
        raise SystemExit(f"A 段区间无效: {a0}-{a1}（素材时长 {a_dur}）")
    if b1 <= b0:
        raise SystemExit(f"B 段区间无效: {b0}-{b1}（素材时长 {b_dur}）")

    # 画面：统一分辨率 → 同步进（关键：AI 生成素材常带极小的时间基准差）
    def vchain(idx, t0, t1):
        parts = [f"trim={t0}:{t1}", "setpts=PTS-STARTPTS"]
        if args.strip_watermark:
            parts.append(f"crop=iw:ih-{args.strip_watermark}:0:0")
        if args.pad:
            parts.append(f"scale={W}:{H}:force_original_aspect_ratio=decrease:flags=lanczos")
            parts.append(f"pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:color=black")
        else:
            # 填满后居中裁切，保证不出现黑边与变形
            parts.append(f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos")
            parts.append(f"crop={W}:{H}")
        if args.sharpen > 0:
            parts.append(f"unsharp=5:5:{args.sharpen}:5:5:0.0")
        parts.append("setsar=1")
        return f"[{idx}:v]" + ",".join(parts) + f"[v{idx}]"

    f = [vchain(0, a0, a1), vchain(1, b0, b1)]
    f.append("[v0][v1]concat=n=2:v=1:a=0,format=yuv420p[vout]")

    total = (a1 - a0) + (b1 - b0)

    if args.no_audio:
        # 无声母版：原始音轨整体丢弃，后续另配音乐/音效
        return ";\n".join(f), total, (a0, a1, b0, b1)

    # 声音：切点两侧短淡化，避免硬切的爆音
    fade = args.fade
    if fade > 0:
        f.append(f"[0:a]atrim={a0}:{a1},asetpts=PTS-STARTPTS,"
                 f"afade=t=out:st={max(0, a1 - a0 - fade)}:d={fade}[a0]")
        f.append(f"[1:a]atrim={b0}:{b1},asetpts=PTS-STARTPTS,"
                 f"afade=t=in:st=0:d={fade}[a1]")
    else:
        f.append(f"[0:a]atrim={a0}:{a1},asetpts=PTS-STARTPTS[a0]")
        f.append(f"[1:a]atrim={b0}:{b1},asetpts=PTS-STARTPTS[a1]")

    chain = ("[a0][a1]concat=n=2:v=0:a=1,"
             f"loudnorm=I={args.lufs}:TP={args.tp}:LRA=11,"
             "aresample=48000")  # 关键：loudnorm 会把采样率抬到 192k
    if args.tail_fade > 0:
        chain += f",afade=t=out:st={max(0, total - args.tail_fade)}:d={args.tail_fade}"
    f.append(chain + "[aout]")
    return ";\n".join(f), total, (a0, a1, b0, b1)


def export_seam(out_file, seam_t, workdir):
    """导出切点前后帧拼图，供人工确认主体状态是否连续"""
    ff = find_ffmpeg()
    before = os.path.join(workdir, "_cut_before.png")
    after = os.path.join(workdir, "_cut_after.png")
    pair = os.path.join(workdir, "接缝对比.png")
    for t, dst in ((max(0, seam_t - 0.06), before), (seam_t + 0.06, after)):
        subprocess.run([ff, "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", out_file,
                        "-frames:v", "1", dst], check=False)
    if os.path.exists(before) and os.path.exists(after):
        subprocess.run(
            [ff, "-v", "error", "-y", "-i", before, "-i", after, "-filter_complex",
             "[0]scale=420:-1[a];[1]scale=420:-1[b];[a][b]hstack=2", pair], check=False)
        return pair
    return None


def main():
    ap = argparse.ArgumentParser(description="拼接 AI 视频素材成片，含参数校验与接缝检查")
    ap.add_argument("--a", required=True, help="A 段视频")
    ap.add_argument("--b", required=True, help="B 段视频")
    ap.add_argument("--out", help="输出文件（默认与 A 同目录，命名成片_merged.mp4）")
    ap.add_argument("--a-start", type=float, default=0.0)
    ap.add_argument("--a-end", type=float, default=0.0, help="0 表示到素材结尾")
    ap.add_argument("--b-start", type=float, default=0.0)
    ap.add_argument("--b-end", type=float, default=0.0, help="0 表示到素材结尾")
    ap.add_argument("--width", type=int, default=1080)
    ap.add_argument("--height", type=int, default=1920)
    ap.add_argument("--lufs", type=float, default=-16.0, help="目标响度，短视频用 -16 到 -14")
    ap.add_argument("--tp", type=float, default=-1.5, help="真峰值上限")
    ap.add_argument("--fade", type=float, default=0.25, help="切点音频淡入淡出秒数")
    ap.add_argument("--tail-fade", type=float, default=2.0, help="片尾音频淡出秒数")
    ap.add_argument("--sharpen", type=float, default=0.3, help="放大后的轻锐化，0 关闭")
    ap.add_argument("--strip-watermark", type=int, default=0,
                    help="裁掉底部多少像素去水印（如 44）")
    ap.add_argument("--pad", action="store_true", help="用黑边补齐而不是裁切")
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--preset", default="slow")
    ap.add_argument("--no-audio", action="store_true",
                    help="出无声母版：丢弃全部原始音轨，供另配 BGM/旁白")
    ap.add_argument("--dry-run", action="store_true", help="只打印滤镜，不渲染")
    ap.add_argument("--no-seam", action="store_true", help="不导出接缝对比图")
    args = ap.parse_args()

    a_dur = duration_of(args.a)
    b_dur = duration_of(args.b)
    filt, total, (a0, a1, b0, b1) = build_filter(args, a_dur, b_dur)

    out = args.out or os.path.join(os.path.dirname(os.path.abspath(args.a)),
                                   "成片_merged.mp4")
    print("== 剪辑方案 ==")
    print(f"  A: {os.path.basename(args.a)}  {a0:.2f}-{a1:.2f}s  (原长 {a_dur:.2f}s)")
    print(f"  B: {os.path.basename(args.b)}  {b0:.2f}-{b1:.2f}s  (原长 {b_dur:.2f}s)")
    print(f"  输出: {args.width}x{args.height}  预计 {total:.2f}s  响度 {args.lufs} LUFS")
    if args.no_audio:
        print("  音轨: 无声（--no-audio，原始音轨全部丢弃）")
    if args.strip_watermark:
        print(f"  去水印: 裁掉底部 {args.strip_watermark}px（左右各损约 "
              f"{args.strip_watermark / max(1, args.height) * 100 * 1.8:.0f}%）")
    print()
    print("== 滤镜 ==")
    print(filt)
    print()

    if args.dry_run:
        print("--dry-run，未渲染")
        return 0

    workdir = os.path.dirname(os.path.abspath(out))
    os.makedirs(workdir, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".filter", delete=False,
                                     encoding="utf-8") as fh:
        fh.write(filt)
        filter_path = fh.name

    cmd = [find_ffmpeg(), "-hide_banner", "-y", "-i", args.a, "-i", args.b,
           "-filter_complex_script", filter_path, "-map", "[vout]"]
    if not args.no_audio:
        cmd += ["-map", "[aout]", "-c:a", "aac", "-b:a", "192k"]
    cmd += ["-c:v", "libx264", "-preset", args.preset, "-crf", str(args.crf),
            "-profile:v", "high", "-pix_fmt", "yuv420p",
            "-movflags", "+faststart", out]
    print("== 渲染中 ==")
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    os.unlink(filter_path)
    if r.returncode != 0:
        print(r.stderr[-3000:])
        raise SystemExit("ffmpeg 渲染失败")

    # 校验：视频轨与音频轨时长必须对齐（无声母版只校验视频轨时长）
    rep = stream_report(out)
    vd = rep.get("video", {}).get("dur", 0)
    ad = rep.get("audio", {}).get("dur", 0)
    gap = abs(vd - ad)
    print("== 校验 ==")
    print(f"  分辨率: {rep.get('video', {}).get('w')}x{rep.get('video', {}).get('h')}")
    if args.no_audio:
        drift = abs(vd - total)
        print(f"  视频轨 {vd:.2f}s / 目标 {total:.2f}s  差 {drift:.2f}s（无声母版）")
        if drift > 0.3:
            print("  ⚠️ 输出时长与预期差超过 0.3s：trim 区间或素材时长可能不符")
            gap = drift
        else:
            print("  ✅ 时长与预期一致")
    else:
        print(f"  视频轨 {vd:.2f}s / 音频轨 {ad:.2f}s  差 {gap:.2f}s")
        if gap > 0.3:
            print("  ⚠️ 音画时长差超过 0.3s：滤镜链里可能有片段被 pad/trim 拉伸，"
                  "或用了 tpad 但没同步音频。建议检查滤镜。")
        else:
            print("  ✅ 音画对齐")

    seam_t = a1 - a0
    if not args.no_seam:
        pair = export_seam(out, seam_t, workdir)
        if pair:
            print(f"  接缝对比图: {pair}  ← 必须打开确认主体状态延续")

    size_mb = os.path.getsize(out) / 1048576
    print(f"  输出: {out}  {size_mb:.1f}MB  {vd:.2f}s")
    print()
    print("下一步（人工确认，脚本无法替你判断）:")
    print("  1. 打开接缝对比图，左右两张的主体造型/服装/道具状态是否一致")
    print("  2. 用 0.5fps 抽帧拼网格看全片叙事有没有跳回或重复")
    print("  3. 抽查首尾帧，确认没有突然黑场或水印")
    return 0 if gap <= 0.3 else 1


if __name__ == "__main__":
    sys.exit(main())
