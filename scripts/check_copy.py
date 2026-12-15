#!/usr/bin/env python3
"""小红书文案体检：机械项（字数/emoji/标签）＋ 观众审查（钩子/流水账/自评/形容词堆砌）。

机械项保证"能发"，观众审查保证"有人想点"。两部分都要过。

规则来自实操：
  - 标题格式「AIGC | 标题文字」，整行 ≤ 20 字符（含前缀）
  - 正文 120 字左右（100-150 之间不报错）
  - 感叹号和 emoji 不能泛滥，温柔调性的片尤其忌讳
  - 标题必须有钩子：数字/疑问/第二人称/转折/极值，全无就是"给图片配说明"
  - 正文不许是分镜表：然后用/接着/最后这类连接词一多，就是按视频顺序复述
  - 正文不许有作者自评：「用…定格动画」「记录一个温暖的…」这类句子要删

用法:
    python check_copy.py 小红书文案.txt            # 机械项 + 观众审查
    python check_copy.py 小红书文案.txt --no-review  # 只查机械项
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

# —— 观众审查用的词表 ——
# 作者视角：观众不关心你用了什么技术、也不接受你替他说"这很暖"
AUTHOR_VOICE = [
    r"(用|通过).{0,12}(定格|动画|技术|AI|模型|软件|镜头语言)",
    r"(记录|展现|呈现|讲述)了?.{0,12}(温暖|美好|治愈|童话|冬日|冬天)",
    r"(本片|这支|这段|这次)(视频|短片|动画)",
    r"(希望|想让你|愿)(你|大家)?(喜欢|感到|感受)",
]
# 分镜式连接词：多了就是在按视频顺序复述
CONNECTORS = ["然后", "接着", "之后", "最后", "随后", "紧接着", "再后来"]
# 空转形容词：暖要长在动作上，不是堆在形容词上
VAGUE_ADJ = ["温暖", "柔软", "治愈", "美好", "温柔", "缓缓", "慢慢",
             "安静", "惬意", "舒适", "唯美", "暖意", "温馨"]
# 标题钩子：命中任一类才算有缺口
HOOKS = {
    "数字/量词": r"[0-9０-９]|[一二三四五六七八九十百半两]",
    "疑问": r"[?？]|怎么|为什么|到底|是不是|谁|哪",
    "第二人称": r"你|咱",
    "转折反差": r"却|但|原来|竟然|其实|没想到",
    "极值": r"最|只剩|只有|唯一|再也|第一次|最后一次|整整",
}
# 具体细节：数字量词出现，说明画面被"看见"了，不是概括
CONCRETE = r"[0-9０-９]|[一二两三四五六七八九十半]+[个只颗块杯层圈把袋片场夜秒分]|一[整小大]"



# 小节标题的多种合法写法：
#   ## 标题 / ## 正文            —— 纯 markdown
#   ## 二、标题 / ## 三、正文     —— 中文序号
#   ## 2、标题 / 2. 正文          —— 阿拉伯序号
#   ## 标题（定稿） / 正文(200字)  —— 标题后带括号说明
# 兼容写法，不让"换一种编号就叫不响"变成误报。
SECTION_RE = re.compile(
    r"^#{0,3}\s*"                                 # 可选 # 前缀
    r"(?:[一二三四五六七八九十]+、|[0-9]+[、.．])?\s*"  # 可选中文/阿拉伯序号
    r"{key}"                                      # 关键词
    r"(?:[（(].*?[）)])?"                         # 可选括号说明（标题（定稿））
    r"\s*[:：]?\s*$"
)


def section_after(lines, key):
    """取「## 标题」或「标题：」这类小节下的内容，遇到下一个标题或话题段停下。

    兼容中文序号（## 二、正文）、阿拉伯序号（## 2. 正文）、标题后括号说明（## 标题（定稿））。
    取不到时返回 None，由调用方决定 warn 跳过——绝不猜一段最长文本补位。
    """
    rx = re.compile(SECTION_RE.pattern.replace("{key}", re.escape(key)))
    for i, line in enumerate(lines):
        if rx.match(line):
            # 同段内联：## 标题：xxx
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
        # 兼容「标题：xxx」「标题: xxx」整行内联写法（不带 # 前缀）
        m2 = re.match(rf"^{re.escape(key)}\s*[:：]\s*(.+)$", line)
        if m2:
            return m2.group(1).strip()
    return None


def analyze(text, style="realistic"):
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
        # 取不到「正文」小节：warn 跳过，不猜最长中文段。
        # 猜最长段落会把标题/话题/备注误当正文，产生"偏短""没量词"的假报错。
        warns.append("没找到「正文」小节（支持「## 正文」「## 三、正文」「正文：」等写法），跳过正文字数检查")
    if body:
        cn = sum(1 for c in body if "\u4e00" <= c <= "\u9fff")
        total = len(re.sub(r"\s", "", body))
        # 文体分档：写实路线目标 120 字（100-150），散文诗允许更短（60-140），
        # 抒情留白的稿子不该被"偏短"误伤。下限/上限按文体，不搞一刀切。
        if style == "prose":
            lo, hi, goal = 60, 140, 90
        else:
            lo, hi, goal = 100, 150, 120
        if lo <= cn <= hi:
            passes.append(f"正文 {cn} 个汉字（{style} 目标 {goal} 左右）")
        elif cn < lo:
            problems.append(f"正文只有 {cn} 个汉字，偏短（{style} 目标 {goal} 左右）")
        else:
            problems.append(f"正文 {cn} 个汉字，偏长（{style} 目标 {goal} 左右）")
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

    # 只算真正的话题标签，排除 markdown 的 ## 标题符
    tags = [t for t in re.findall(r"(?<!#)#[^\s#]+", text) if len(t) > 1]
    if not tags:
        warns.append("没有话题标签，建议补 3-6 个（#AIGC #羊毛毡动画 等）")
    else:
        passes.append(f"话题标签 {len(tags)} 个")

    return problems, warns, passes, title, body


def review(title, body, style="realistic"):
    """观众审查：不看语法，只看"我为什么要点进去""这段话像不像人写的" """
    fails, warns, passes = [], [], []

    # 1) 标题有没有钩子
    if title:
        text = re.sub(r"^AIGC\s*[|｜]\s*", "", title, flags=re.I)
        hits = [k for k, pat in HOOKS.items() if re.search(pat, text)]
        if hits:
            passes.append(f"标题有钩子（{('、'.join(hits))}）")
        else:
            fails.append(
                f"标题「{text}」是平铺陈述，没有任何钩子——观众在信息流里没有点开的理由。"
                "补一个数字/疑问/第二人称/转折/极值"
            )
        # 与技术无关的"标题复述封面"人工项只提示
        warns.append("人工核对：标题是否只是复述封面已有的信息（复述＝浪费一次开口机会）")
    else:
        warns.append("没取到标题，跳过钩子审查")

    if not body:
        warns.append("没取到正文，跳过观众审查")
        return fails, warns, passes

    # 2) 作者自评 / 技术视角
    hit = []
    for pat in AUTHOR_VOICE:
        hit += [m.group(0) for m in re.finditer(pat, body)]
    if hit:
        snippet = "；".join(f"「{h}」" for h in hit[:3])
        fails.append(
            f"正文有作者自评/技术视角：{snippet}——观众不关心用了什么技术，也不接受被告诉"
            "\"这很暖\"，删掉这层，把话说回画面里"
        )
    else:
        passes.append("没有作者自评句，视角在画面内")

    # 3) 分镜式流水账
    conn = [c for c in CONNECTORS if c in body]
    n_conn = sum(body.count(c) for c in CONNECTORS)
    if n_conn >= 2:
        fails.append(
            f"连接词 {n_conn} 次（{'、'.join(conn)}）——这是按视频顺序复述流程，等于把分镜表抄了一遍。"
            "改成按\"一个瞬间\"展开，不要按时间顺序铺"
        )
    elif n_conn == 1:
        warns.append(f"有 1 个流程连接词（{conn[0]}），可换成并列或直接切镜")
    else:
        passes.append("没有流程连接词，不是分镜复述")

    # 4) 空转形容词
    adj = [w for w in VAGUE_ADJ if w in body]
    n_adj = sum(body.count(w) for w in VAGUE_ADJ)
    if n_adj >= 3:
        fails.append(
            f"抽象形容词 {n_adj} 次（{'、'.join(adj)}）——暖是长在动作上的，不是形容出来的。"
            "把形容词换成能看见的细节（多高、几颗、有没有冒气）"
        )
    elif n_adj == 2:
        warns.append(f"抽象形容词 {n_adj} 次（{'、'.join(adj)}），建议至少换掉一个具体动作")
    else:
        passes.append("形容词克制")

    # 5) 具体细节
    # 写实路线靠"半个头高、一小把浆果"这类量词建立体感；散文诗靠意象与节奏，
    # 不要求量词。按文体决定这是硬检查还是仅提示。
    if re.search(CONCRETE, body):
        passes.append("有具体数量/尺度细节")
    elif style == "prose":
        passes.append("散文诗文体：不要求量词，意象与节奏优先")
    else:
        warns.append("通篇没有数字或量词，画面是概括的，读者摸不到体积和温度")

    # 6) 观众的位置
    if re.search(r"你|我们|自己|一个人|如果|都", body):
        passes.append("正文给读者留了位置")
    else:
        warns.append("全篇没有和读者发生关系（你/我们/一个人/如果），只能旁观，无法代入")

    return fails, warns, passes



def main():
    ap = argparse.ArgumentParser(description="小红书文案体检")
    ap.add_argument("file")
    ap.add_argument("--no-review", action="store_true",
                    help="只查机械项（字数/emoji/标签），跳过观众审查")
    ap.add_argument("--style", choices=["realistic", "prose"], default="realistic",
                    help="正文文体：realistic 写实（默认，120 字+量词）/ prose 散文诗（60 字起，不要求量词）")
    args = ap.parse_args()

    text = open(args.file, encoding="utf-8").read()
    problems, warns, passes, title, body = analyze(text, style=args.style)
    print(f"== {args.file.split('/')[-1].split(chr(92))[-1]} ==")
    print("-- 机械项 --")
    for p in passes:
        print("  ✅ " + p)
    for w in warns:
        print("  ⚠️  " + w)
    for p in problems:
        print("  ❌ " + p)

    rfails = []
    if not args.no_review:
        rfails, rwarns, rpasses = review(title, body, style=args.style)
        print("-- 观众审查 --")
        for p in rpasses:
            print("  ✅ " + p)
        for w in rwarns:
            print("  ⚠️  " + w)
        for p in rfails:
            print("  ❌ " + p)
        if rfails:
            print("\n  观众审查未通过：能发，但没人想点。")
    print()
    return 1 if (problems or rfails) else 0


if __name__ == "__main__":
    sys.exit(main())
