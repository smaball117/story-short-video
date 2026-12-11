#!/usr/bin/env python3
"""小红书文案体检：标题字数、正文字数、emoji 密度。

规则来自实操约束：
  - 标题格式「AIGC | 标题文字」，整行 ≤ 20 字符（含前缀）
  - 正文 120 字左右（100-150 之间不报错）
  - 感叹号和 emoji 不能泛滥，温柔调性的片尤其忌讳

用法:
    python check_copy.py 小红书文案.txt
"""

import argparse
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

EMOJI = re.compile(
    "[\U0001F300-\U0001FAFF\U00002600-\U000027BF\U0001F000-\U0001F2FF\u2b00-\u2bff]"
)

STOP_KEYS = ("话题", "备选", "标签", "tags", "Tags")


def section_after(lines, key):
    """取「## 标题」或「标题：」这种小节下的内容，遇到下一个标题或话题段停下"""
    for i, line in enumerate(lines):
        hit = re.match(rf"^#{{0,3}}\s*{key}", line) or line.startswith(key + "：") \
            or line.startswith(key + ":")
        if not hit:
            continue
        if "：" in line or ":" in line:
            inline = re.split(r"[:：]", line, maxsplit=1)[1].strip()
            if inline:
                return inline
        buf = []
        for nl in lines[i + 1:]:
            if re.match(r"^#{1,3}\s", nl) or any(nl.startswith(k) for k in STOP_KEYS):
                break
            buf.append(nl)
        text = "\n".join(buf).strip()
        if text:
            return text
    return None


def analyze(text):
    problems, passes, warns = [], [], []

    lines = [l.strip() for l in text.splitlines() if l.strip()]

    title = section_after(lines, "标题")
    if title:
        title = title.splitlines()[0].strip("「」\"' ")
    if not title:
        # 降级：整份文件里找带 AIGC 前缀的那一行
        for l in lines:
            if re.match(r"^AIGC\s*[|｜]", l, re.I):
                title = l.strip("「」\"' ")
                break

    if title:
        n = len(title)
        expect = title.upper().startswith("AIGC")
        if n <= 20:
            passes.append(f"标题 {n} 字符 ≤ 20：「{title}」")
        else:
            problems.append(f"标题 {n} 字符超过 20（超 {n - 20}）：「{title}」")
        if expect:
            passes.append("标题以 AIGC 前缀开头")
        else:
            warns.append("标题建议以「AIGC | 」开头，便于平台归类")
        if not re.match(r"^AIGC\s*[|｜]", title, re.I):
            warns.append("AIGC 后面建议接「| 」再接标题文字")

    body = section_after(lines, "正文")
    if not body:
        # 降级：找最长的一段中文（应是正文）
        cands = [l for l in lines if sum(1 for c in l if "\u4e00" <= c <= "\u9fff") > 40]
        body = max(cands, key=len) if cands else None
    if body:
        cn = sum(1 for c in body if "\u4e00" <= c <= "\u9fff")
        total = len(re.sub(r"\s", "", body))
        if 100 <= cn <= 150:
            passes.append(f"正文 {cn} 个汉字（目标 120 左右）")
        elif cn < 100:
            problems.append(f"正文只有 {cn} 个汉字，偏短（目标 120 左右）")
        else:
            problems.append(f"正文 {cn} 个汉字，偏长（目标 120 左右）")
        emo = EMOJI.findall(body)
        if len(emo) <= 3:
            passes.append(f"emoji {len(emo)} 个，克制")
        else:
            warns.append(f"emoji {len(emo)} 个偏多，建议压到 3 个以内")
        if body.count("！") + body.count("!") > 2:
            warns.append("感叹号超过 2 个，温柔调性的片子建议降低语气强度")
        if "。" not in body:
            warns.append("正文没有句号，检查是否为完整句子")
        if total > 0:
            passes.append(f"正文含空白共 {total} 字符")
    else:
        warns.append("没找到「正文：」段落，跳过正文字数检查")

    # 只算真正的话题标签，排除 markdown 的 ## 标题符
    tags = [t for t in re.findall(r"(?<!#)#[^\s#]+", text) if len(t) > 1]
    if not tags:
        warns.append("没有话题标签，建议补 3-6 个（#AIGC #羊毛毡动画 等）")
    else:
        passes.append(f"话题标签 {len(tags)} 个")

    return problems, warns, passes


def main():
    ap = argparse.ArgumentParser(description="小红书文案体检")
    ap.add_argument("file")
    args = ap.parse_args()

    text = open(args.file, encoding="utf-8").read()
    problems, warns, passes = analyze(text)
    print(f"== {args.file.split('/')[-1].split(chr(92))[-1]} ==")
    for p in passes:
        print("  ✅ " + p)
    for w in warns:
        print("  ⚠️  " + w)
    for p in problems:
        print("  ❌ " + p)
    print()
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
