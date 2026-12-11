#!/usr/bin/env python3
"""探测视频素材参数，判断多段素材能否直接拼接。

用法:
    python video_probe.py 上.mp4 [下.mp4 ...]
    python video_probe.py 上.mp4 下.mp4 --json

输出: 每段的分辨率/帧率/时长/编码/音频参数，以及「能否直拼」的结论。
判断直拼的三个条件: 分辨率一致、帧率一致、音频声道与采样率一致。
"""

import argparse
import json
import os
import shutil
import subprocess
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def find_ffprobe():
    exe = shutil.which("ffprobe")
    if exe:
        return exe
    # Windows 常见安装位置兜底
    for cand in (
        r"D:\其他\ffmpeg-7.1.1-essentials_build\ffmpeg-7.1.1-essentials_build\bin\ffprobe.exe",
        r"C:\ffmpeg\bin\ffprobe.exe",
    ):
        if os.path.exists(cand):
            return cand
    raise SystemExit("找不到 ffprobe，请确认 ffmpeg 已安装并加入 PATH")


def probe(path):
    cmd = [
        find_ffprobe(), "-v", "error",
        "-show_entries",
        "stream=index,codec_type,codec_name,width,height,r_frame_rate,avg_frame_rate,"
        "duration,nb_frames,bit_rate,channels,sample_rate,channel_layout",
        "-show_entries", "format=duration,size,bit_rate",
        "-of", "json", path,
    ]
    raw = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8")
    if raw.returncode != 0:
        raise SystemExit(f"ffprobe 失败: {path}\n{raw.stderr}")
    data = json.loads(raw.stdout)

    info = {"path": path, "name": os.path.basename(path), "streams": {}}
    for s in data.get("streams", []):
        kind = s.get("codec_type")
        if kind == "video":
            num, _, den = (s.get("avg_frame_rate") or s.get("r_frame_rate") or "0/1").partition("/")
            try:
                fps = round(float(num) / float(den), 3) if float(den) else 0.0
            except (ValueError, ZeroDivisionError):
                fps = 0.0
            info["streams"]["video"] = {
                "codec": s.get("codec_name"),
                "width": s.get("width"),
                "height": s.get("height"),
                "fps": fps,
                "duration": round(float(s.get("duration") or 0), 3),
                "bit_rate": s.get("bit_rate"),
            }
        elif kind == "audio":
            info["streams"]["audio"] = {
                "codec": s.get("codec_name"),
                "channels": s.get("channels"),
                "sample_rate": s.get("sample_rate"),
                "layout": s.get("channel_layout"),
                "duration": round(float(s.get("duration") or 0), 3),
            }
    fmt = data.get("format", {})
    info["duration"] = round(float(fmt.get("duration") or 0), 3)
    info["size_mb"] = round(int(fmt.get("size") or 0) / 1048576, 2)
    return info


def fmt_line(i):
    v = i["streams"].get("video", {})
    a = i["streams"].get("audio", {})
    a_txt = (
        f"{a.get('codec')} {a.get('channels')}ch {a.get('sample_rate')}Hz"
        if a else "无音频"
    )
    return (
        f"{i['name']:<24} {v.get('width')}x{v.get('height'):<6} "
        f"{v.get('fps')}fps  {i['duration']}s  {v.get('codec')}/{a_txt}  {i['size_mb']}MB"
    )


def compare(items):
    """返回 (是否可直拼, 差异列表)"""
    if len(items) < 2:
        return True, []
    diffs = []
    base = items[0]
    bv = base["streams"].get("video", {})
    ba = base["streams"].get("audio", {})
    for other in items[1:]:
        ov = other["streams"].get("video", {})
        oa = other["streams"].get("audio", {})
        if (bv.get("width"), bv.get("height")) != (ov.get("width"), ov.get("height")):
            diffs.append(f"分辨率不同: {bv.get('width')}x{bv.get('height')} vs "
                         f"{ov.get('width')}x{ov.get('height')} → 需要 scale 统一")
        if bv.get("fps") != ov.get("fps"):
            diffs.append(f"帧率不同: {bv.get('fps')} vs {ov.get('fps')} → concat 后会有跳帧")
        if ba.get("sample_rate") != oa.get("sample_rate") or ba.get("channels") != oa.get("channels"):
            diffs.append(f"音频参数不同: {ba.get('sample_rate')}/{ba.get('channels')}ch vs "
                         f"{oa.get('sample_rate')}/{oa.get('channels')}ch → 需要 aresample")
        if base["streams"].get("video", {}).get("codec") != ov.get("codec"):
            diffs.append("视频编码不同 → 必须重编码，不能 stream copy")
    return (len(diffs) == 0), diffs


def main():
    ap = argparse.ArgumentParser(description="探测视频素材参数并判断能否直接拼接")
    ap.add_argument("files", nargs="+", help="视频文件路径")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    args = ap.parse_args()

    items = [probe(f) for f in args.files]
    ok, diffs = compare(items)

    if args.json:
        print(json.dumps({"items": items, "can_concat_directly": ok, "diffs": diffs},
                         ensure_ascii=False, indent=2))
        return 0 if ok else 1

    print("== 素材参数 ==")
    for i in items:
        print("  " + fmt_line(i))
    print()
    if ok:
        print("== 结论: 参数一致，可直接 concat（仍需检查内容衔接，见 SKILL.md 剪辑章节）==")
    else:
        print("== 结论: 参数不一致，需要重编码统一 ==")
        for d in diffs:
            print("  - " + d)
    print()
    print("提示: 参数一致 ≠ 内容能接。务必再对比 A 段尾帧与 B 段首帧的主体状态"
          "（道具造型、服装、场景方位）；concat_edit.py 运行时会自动导出接缝对比图。")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
