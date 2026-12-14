# story-short-video

把一句小故事，做成一条可发布的竖屏短片 —— 逐秒分镜提示词、角色资产、成片剪辑、
封面、文案，一条流水线。

> 这是一个 [WorkBuddy](https://www.workbuddy.cn) / Claude Skills 格式的技能包。
> 你也可以只用它的脚本和提示词方法论，不装技能。

## 它解决什么问题

用 AI 做「小故事 → 短视频」的人，最后都会撞上同样四堵墙：

| 墙 | 表现 | 本仓库的解法 |
|---|---|---|
| **角色漂移** | 第 1 秒的猫和第 40 秒的猫不是同一只 | 铁律：**只上传 1 张角色四视图**。两张角色参考图必冲突，宫格图会让模型输出分屏 |
| **字数超限** | 提示词写到 2300 字，输入框塞不进去 | `check_prompt.py` 拆开数字数和秒级区间，超了立刻报 |
| **两段接不上** | 30 秒处硬接，蛋糕从成品变回半成品 | `concat_edit.py` 导出接缝对比图，逼你看帧定切点 |
| **封面切主体** | 9:16 截图塞进 3:4 三分屏，帽子被裁掉 | 三分屏每格必须**扩图**；本地兜底三档，带裁切量警告 |

## 安装

作为 WorkBuddy 技能：

```bash
git clone https://github.com/smaball117/story-short-video.git \
    ~/.workbuddy/skills/story-short-video
```

Windows 想放 D 盘、C 盘只留入口：

```powershell
git clone https://github.com/smaball117/story-short-video.git D:\skills\story-short-video
New-Item -ItemType Junction -Path "$env:USERPROFILE\.workbuddy\skills\story-short-video" `
  -Target "D:\skills\story-short-video"
```

只想要脚本：把 `scripts/` 和 `references/` 拷走就行，没有额外依赖。

### 依赖

- Python 3.9+
- `ffmpeg` / `ffprobe` 在 PATH（脚本也会在常见安装路径兜底查找）
- `pip install pillow`（只有封面和标题脚本需要）

## 快速开始

```bash
# 1. 建项目骨架
python scripts/init_project.py "20261211-毛毡圣诞小猫" --root "F:/projects" \
    --title "毛毡小白猫的圣诞蛋糕" --duration 60 --story "下雪的小村，小猫做圣诞蛋糕…"

# 2. 写逐秒提示词后体检（A 段从 0s 起，B 段从 30s 起）
python scripts/check_prompt.py 01_提示词/A.txt --start 0  --seconds 30
python scripts/check_prompt.py 01_提示词/B.txt --start 30 --seconds 30

# 3. 拿到两段素材，先看能不能直拼
python scripts/video_probe.py 05_视频/上.mp4 05_视频/下.mp4

# 4. 定好切点再拼（会顺带导出接缝对比图）
python scripts/concat_edit.py --a 05_视频/上.mp4 --b 05_视频/下.mp4 \
    --a-end 27.6 --b-start 2.0 --out 05_视频/成片.mp4

# 5. 封面三件套
python scripts/make_cover.py frames --video 05_视频/成片.mp4 --times 45,29,54.5
python scripts/make_cover.py compose --images 上.png 中.png 下.png --out 封面.png \
    --fit crop --focus 0.45,0.5,0.5
python scripts/make_transparent_title.py --input 白底黑字.png --outdir ./标题 \
    --canvas 1080x1920 --width 900 --y 380 --preview 首帧.jpg
python scripts/make_cover.py overlay --cover 封面.png --title 标题/title-white.png \
    --out 封面_带标题.jpg --width 0.6 --y 0.67

# 6. 文案体检
python scripts/check_copy.py 小红书文案.txt
```

## 脚本

| 脚本 | 作用 | 关键参数 |
|---|---|---|
| `init_project.py` | 建标准项目目录 + 项目说明模板 | `--root --duration --story` |
| `video_probe.py` | 探测分辨率/帧率/时长/音频，判断能否直拼 | 多个文件路径 |
| `concat_edit.py` | 拼接、统一分辨率、响度归一、音画对齐校验、接缝出帧 | `--a-end --b-start --strip-watermark --dry-run` |
| `check_prompt.py` | 提示词体检：字数、时间轴连续性、@图片编号、四段结构 | `--start --seconds --max-chars` |
| `check_copy.py` | 小红书文案体检：标题 20 字符、正文 120 字、emoji 密度 | — |
| `make_cover.py` | `frames` 抽帧 / `compose` 三分屏 / `overlay` 叠标题 | `--fit --focus --fg-width` |
| `make_transparent_title.py` | 白底黑字 / 黑底金字 → 透明 PNG + 画布版 + 预览 | `--invert --keep-color --width --y --preview` |

全部支持 `--help`。

## 文档

| 文件 | 内容 |
|---|---|
| `references/story-to-shotlist.md` | 一句故事 → 四幕节奏表 → 逐秒分镜。含镜头密度、去流水账、结尾升华三模板 |
| `references/seedance-prompting.md` | Seedance 2.5 提示词结构、字数预算、竖屏写法、7 种失败模式对症改法 |
| `references/felt-stopmotion-style.md` | 毛毡定格风格锚点（可直接粘贴），道具材质化命名表，迁移到黏土/纸艺的方法 |
| `references/asset-generation.md` | 先图后片、四视图怎么写、哪三种图不能上传、**参考图要用宽幅而非竖幅** |
| `references/cover-and-copy.md` | 成片抽帧选格、GPT 一次出三分屏、装饰字标两套配色、小红书六型钩子与三种正文 |
| `references/copy-audience-review.md` | **观众审查** —— 文案为什么没人点：观众三问、五类硬伤、改前改后对照 |
| `references/brief-prompt.md` | **只做提示词时的交接标准** —— 秒级四段式、字数预算、竖屏写法，可整段粘贴 |
| `references/brief-cover.md` | **只做封面时的交接标准** —— 三分屏扩图、透明标题、标题字数、正文四句 |

## 三条最容易忽视的规则

1. **一个秒级区间只写一个主要动作**，连续机位写「延续机位」而不是重复描述，
   否则模型会把每一秒都当成新镜头。
2. **参考图 = 1 张角色四视图 + 3~5 张宽幅场景图**。六格表情表、道具平铺图会让成片出现分屏；
   第二张角色图会让模型两边各取一半，直接导致漂移。场景图用 16:9 而不是 9:16 ——
   竖图把横向空间切掉，结尾大全景就没东西可拉。
3. **结尾后拉单独给 4–6 秒，并明确「一镜到底、禁止切镜、禁止数字变焦」**。
   只给 1–2 秒的话，模型会用切镜假装后拉。

## 实战记录

本仓库的方法论和脚本来自一条实际发布的片子：羊毛毡定格风格的
《小白猫的圣诞蛋糕》（60 秒拆两段，9:16，Seedance 2.5 生成）。

真实踩到的坑，都已固化成脚本或文档里的硬规则：

- 两段素材的蛋糕造型不一致：A 段第 28 秒后侧面被奶油盖满，B 段却是露胚分层。
  最终切点定在 **A 27.6s → B 2.0s**，牺牲 2.4 秒换掉穿帮，成片 55.6 秒。
- `loudnorm` 会把音频采样率抬到 192kHz，后面必须跟 `aresample=48000`。
- 滤镜链里 `tpad` 没能延长视频轨，导致音画差 1.5 秒 —— 现在 `concat_edit.py`
  会强制校验时长差，超过 0.3 秒直接报错。
- 封面叠字第一版字号算大了，`Christmas` 整行被切；现在 `overlay` 会自动防溢出并报告剩余边距。
- 原始素材只有 480×854，成片是 lanczos 放大 + 轻锐化，不是真高清。
- 第二条片子（毛毡小羊秋游）补了三条：结尾"睡着＋叶落脸＋后拉到消失"会像去世，
  改成"醒着抬头＋镜头垂直升高＋角色始终在画内"；场景参考图重出为宽幅 16:9，
  竖版归档；金色字标压暖黄银杏叶整段糊掉，字色必须与背景反相，白字最通用。
- 封面三格从**成片抽帧**选，不按分镜稿时间——分镜写风筝 45–47s，成片实际 42.5–43.5s。

## 适用范围

- ✅ 生活流小故事、手工/美食/治愈类、节日主题、产品微缩场景
- ✅ 毛毡定格、黏土定格、纸艺、微缩实景
- ⚠️ 需要真人对白、口型同步的片子不适用
- ⚠️ 单个镜头内有复杂物理交互（流体、布料解算）不适用

## License

MIT
