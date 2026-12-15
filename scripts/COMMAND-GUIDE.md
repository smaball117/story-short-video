# 脚本命令手册

> 每个脚本按统一结构写：**用途 → 什么时候跑 → 命令 → 输入 → 正常输出 → 常见报错怎么办**。
> 参数速查看 `README.md`；这里讲「实际怎么用」。全部脚本支持 `--help`。

**先明确一件事**：这 7 个脚本**不调用视频/图像模型**。它们只做确定性的活——建目录、校验文本、探测和拼接视频、抠图和拼封面。生成图片视频要另去 GPT/Gemini/Seedance 等工具。装了这个 skill 不等于一键出片。

---

## init_project.py — 建项目骨架

**什么时候跑**：阶段 0，参数问清之后、写任何东西之前。

```bash
python scripts/init_project.py "20261214-雪中小熊" \
  --root "D:/WorkBuddy/projects" --title "雪中小熊" \
  --duration 60 --story "毛毡小熊在初雪的早晨出门，给冬眠的朋友送去一颗浆果，回家喝热可可"
```

- **输入**：项目文件夹名（建议 `日期-简称`）、上级目录、标题、时长、一句话故事。
- **正常输出**：建好 `00_项目说明.md` + `01_提示词/ 02_角色资产/ 03_场景资产/ 05_视频/ 06_封面与标题/ 99_历史版本-勿用/`。
- **报错**：目录已存在会提示，换名字或先归档旧版本。**产出目录必须是用户确认过的路径**，别用默认目录。

---

## check_prompt.py — 分镜提示词体检

**什么时候跑**：阶段 3，每次写完一段提示词立刻跑，别靠肉眼数字数。

```bash
# A 段从 0 秒起
python scripts/check_prompt.py 01_提示词/A.txt --start 0  --seconds 30 --max-chars 2000
# B 段从 30 秒起（--start 是 key：不写会误报 B 段时间轴缺口）
python scripts/check_prompt.py 01_提示词/B.txt --start 30 --seconds 30 --max-chars 2000
```

- **输入**：逐秒提示词文本。`--seconds` 是这段应有多少秒，`--start` 是时间轴起点秒。
- **正常输出**：报总字数、区间数，以及字数/时间轴/@图片编号/结构的检查结果。
- **常见报错**：
  - 「字数超限」→ 按 `brief-prompt.md` 的压缩顺序：先砍素材绑定重复描述 → 合并全局约束近义句 → 删氛围词 → 最后才合并弱镜头。**不要动时间轴**。
  - 「时间轴有缺口」→ B 段忘了 `--start 30`。
  - 「结构段缺失」→ 固定段必须叫【全局约束】，写成【全局一致性约束】不认。

---

## video_probe.py — 素材参数探测

**什么时候跑**：阶段 4 第一步，拿到两段生成素材后、拼接前。

```bash
python scripts/video_probe.py 05_视频/上.mp4 05_视频/下.mp4
python scripts/video_probe.py 05_视频/上.mp4 --json   # 要结构化结果
```

- **输出**：分辨率、帧率、时长、有无音轨，并判断能否直接拼。
- **怎么用**：参数不一致不要硬拼，先记下差异，交给 `concat_edit.py` 统一。
- **报错**：找不到 ffprobe → 确认 ffmpeg 在 PATH，脚本也会在常见安装路径兜底找。

---

## concat_edit.py — 拼接成片

**什么时候跑**：阶段 4，看完帧、定好切点之后。

```bash
python scripts/concat_edit.py --a 05_视频/上.mp4 --b 05_视频/下.mp4 \
  --a-end 27.6 --b-start 2.0 --out 05_视频/成片.mp4
```

- **切点怎么定（脚本不替你判断）**：抽 A 段末尾和 B 段开头的帧逐帧对比主体状态。景别可以不同（时间省略观众能接受），但**同一物体不能从成品倒退回半成品**。宁可牺牲时长换逻辑连贯，并把代价告诉用户。
- **正常输出**：规格统一（默认 1080×1920）、响度归一、音画对齐的成片，外加接缝对比图。
- **常用变体**：
  - `--no-audio` 出无声母版（原片音乐不合适时用，配乐另做）
  - `--strip-watermark 44` 裁底部平台水印（左右各损约 3%，先问用户）
  - `--dry-run` 先预演不写出
- **常见报错**：
  - 「音画时长差 > 0.3s」→ 检查素材本身，别硬拼。脚本已强制拦截。
  - `loudnorm` 把采样率抬到 192kHz → 脚本内部已跟 `aresample=48000`，不用你管。

---

## make_cover.py — 抽帧 / 三分屏 / 叠字

**什么时候跑**：阶段 6。三个子命令按顺序用。

```bash
# 1) 从成片抽候选帧（先抽 12-15 张拼联系表，再看图定三格）
python scripts/make_cover.py frames --video 05_视频/成片.mp4 \
  --times 8,12,17,20,30,40,46,52,55 --outdir 06_封面与标题/_抽帧

# 2) 三张图拼 3:4 封面（有扩图能力就让 GPT 一次出整张，这个只是兜底）
python scripts/make_cover.py compose --images 上.png 中.png 下.png \
  --out 封面.png --fit crop --focus 0.45,0.5,0.5

# 3) 叠透明标题
python scripts/make_cover.py overlay --cover 封面.png --title 标题/title-white.png \
  --out 封面_带标题.jpg --width 0.6 --y 0.67
```

- **抽帧的关键**：按成片实际时间抽，**不要照抄分镜稿时间**——模型不会按分镜出画面（分镜写 45s 的东西可能在 42s）。
- **compose 的坑**：`--fit crop` 会裁切，9:16 塞进横条必掉头脚。真正能发的版本一定要用扩图（outpaint），这个 compose 只作兜底。
- **overlay 的坑**：字宽别超封面宽约 60%，脚本会自动防溢出并报剩余边距。字顶+字高要 ≤ 画面高 × 0.97。
- **报错**：「需要 Pillow」→ `python -m pip install pillow`。

---

## make_transparent_title.py — 透明标题字

**什么时候跑**：阶段 6，拿到图像模型画的标题字图之后。

```bash
# 最常用：模型画白底黑字 → 本地反算 alpha 出透明版
python scripts/make_transparent_title.py --input 白底黑字.png \
  --outdir 06_封面与标题/标题 --canvas 1080x1440 --width 900 --y 1070 --preview 下格帧.jpg

# 黑底金字：加 --invert；想保留金色原色再加 --keep-color
python scripts/make_transparent_title.py --input 黑底金字.png \
  --outdir 06_封面与标题/标题金 --invert --keep-color
```

- **为什么不直接让模型出透明底**：会得到白边和灰底。让模型画「纯白底 + 纯黑字」，本地按 `alpha = 255 − 亮度` 反算。
- **字色选择**：白字最通用；金/米白只压深色夜空——压暖黄背景会糊掉。拿不准用白字。
- **中文**：让模型逐字声明「一个字都不能错、不能多、不能少，不要英文和数字」。
- **报错**：抠出来有灰底 → 调 `--floor`（默认 10，低于此亮度视为背景）。

---

## check_copy.py — 配文体检

**什么时候跑**：阶段 6，文案写完之后。

```bash
python scripts/check_copy.py 06_封面与标题/小红书文案.txt
python scripts/check_copy.py 文案.txt --no-review   # 只查机械项，跳过观众审查
python scripts/check_copy.py 文案.txt --style prose # 散文诗文体（字数放宽到 60 字起，不要求量词）
```

- **机械项**：标题 `AIGC | xxx` ≤20 字符、正文字数按文体分档（realistic 100–150 / prose 60–140）、emoji ≤3、话题数量。
- **观众审查**（默认开）：标题有无钩子、有无作者自评、正文是否按流程复述、是否形容词堆砌。
- **小节写法兼容**：`## 正文`、`## 三、正文`、`## 2. 正文`、`## 正文（定稿）`、`正文：xxx` 都能识别；取不到正文会明确 warn 跳过，不再猜最长段落。
- **脚本报「没有读者位置」怎么办**：不要硬塞「你」，另出一版对读者说话的让用户选。
- **脚本抓不到的**：文艺腔的隐含逻辑（主角没说过话却写"没再说话"）——靠人工观众审查，见 `references/copy-audience-review.md`。
