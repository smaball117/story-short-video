# story-short-video

把一句叙事做成可发布的短视频交付物：分镜提示词 → 视觉资产 → 素材剪辑 → 封面 → 标题字 → 配文，一条流水线。

底层逻辑与题材、风格、模型、平台无关。具体参数以可插拔参考包挂载 —— 换模型、换风格、换平台只加一个文件，不动主干。

> 这是一个 [WorkBuddy](https://www.workbuddy.cn) / Claude Skills 格式的技能包。
> 你也可以只用它的脚本和方法论，不装技能。

## 它解决什么问题

用 AI 做「一句话 → 短视频」，无论拍什么，最后都会撞上同样四堵墙。本仓库把解法固化成脚本或规则：

| 墙 | 表现 | 底层逻辑 | 解法 |
|---|---|---|---|
| **实体漂移** | 第 1 秒的主角和第 40 秒不是同一个 | 静态锚定先于动态生成；单一权威源 | 先出主体多视图 + 宽幅场景图；主体参考图只给一张，宫格图/多张主体图必出事 |
| **约束超限** | 提示词写到 2300 字，输入框塞不进去 | 确定性下沉 | `check_prompt.py` 拆开数字数和秒级区间，超了立刻报 |
| **接缝穿帮** | 30 秒硬接，物体从成品变回半成品 | 状态单调 | `concat_edit.py` 导出接缝对比图，逼你看帧定切点，宁可丢时长 |
| **封面切主体** | 竖屏截图塞进横条三分屏，头脚被裁 | 生产态与消费态解耦 | 每格向外扩图；本地兜底三档并报裁切量 |

想看完整推导，读 `SKILL.md` 第 1 节的五条第一性原理。

## 安装

作为 WorkBuddy 技能：

```bash
git clone https://github.com/smaball117/story-short-video.git \
    ~/.workbuddy/skills/story-short-video
```

Windows 安装路径示例（可替换成自己的磁盘和目录）：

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

下面的命令是一次**具体项目**的示例（Seedance 2.5 / 60 秒拆两段 / 小红书）。
换项目时参数会变，流程不变。四个变量开工前一次问清，见 `SKILL.md` 阶段 0。

```bash
# 1. 建项目骨架
python scripts/init_project.py "YYYYMMDD-项目简称" --root "项目根目录" \
    --title "标题" --duration 60 --story "一句话故事…"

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
| `init_project.py` | 建标准项目目录 + 参数快照模板 | `--root --duration --story` |
| `video_probe.py` | 探测分辨率/帧率/时长/音频，判断能否直拼 | 多个文件路径 |
| `concat_edit.py` | 拼接、统一规格、响度归一、音画校验、接缝出帧（`--no-audio` 出无声母版） | `--a-end --b-start --strip-watermark --dry-run` |
| `check_prompt.py` | 提示词体检：字数、时间轴、@图片编号、固定结构 | `--start --seconds --max-chars` |
| `check_copy.py` | 配文体检：标题长度、正文字数、emoji 密度、受众审查 | — |
| `make_cover.py` | `frames` 抽帧 / `compose` 三分屏 / `overlay` 叠字 | `--fit --focus --fg-width` |
| `make_transparent_title.py` | 白底黑字 / 黑底金字 → 透明 PNG（`--invert --keep-color`） | `--width --y --preview` |

全部支持 `--help`。每个脚本**何时跑、跑什么、报错怎么办**见 `scripts/COMMAND-GUIDE.md`（真正的操作手册，不只是参数表）。

## 文档结构：四层，各司其职

| 文件 | 回答什么问题 |
|---|---|
| `START-HERE.md` | 我第一次用从哪开始？ |
| `walkthroughs/01-first-video.md` | 从零到成片具体怎么操作？ |
| `walkthroughs/02-advanced-production.md` | 复杂情况和故障怎么处理？ |
| `SKILL.md` | agent 应遵循什么工作逻辑？（含贯穿七阶段的毛毡小熊示例） |
| `references/cases/` | 真实项目从头到尾怎么做成的？ |
| `references/` 其余 | 某模型/风格/平台的具体规范 |
| `scripts/COMMAND-GUIDE.md` | 某条命令什么时候跑、报错怎么办 |

**第一次用请从 `START-HERE.md` 开始**，不要直接读 SKILL.md——后者是心智模型，不是操作手册。

细节按「逻辑分层」放在 `references/`，每份文件开头声明自己属于哪一层：

| 层 | 换什么才换 | 文件 |
|---|---|---|
| model | 换视频模型 | `seedance-prompting.md`、`brief-prompt.md` |
| style | 换视觉风格 | `felt-stopmotion-style.md` |
| platform | 换分发平台 | `brief-cover.md`、`cover-and-copy.md`、`copy-audience-review.md` |
| workflow | 一般不换 | `story-to-shotlist.md`、`asset-generation.md` |
| cases | 每项目新增 | `cases/`（模板 `_TEMPLATE.md`） |
| tooling | 换机器 | `tooling.md` |

**只要其中一件**：`brief-prompt.md`（只要分镜）和 `brief-cover.md`（只要封面文案）自带全部约束，可整段粘贴给任何 agent，互不依赖。

## 案例库

`references/cases/` 存完整教学案例，按 `_TEMPLATE.md` 的 10 模块记录：项目需求 → 参数对齐 → 叙事拆解 → 视觉资产 → 视频提示词 → 生成过程 → 迭代记录 → 剪辑 → 发布包装 → 经验总结。一个好案例不只给成功答案，还展示为什么第一版不对、怎么改。

目前两张，都是治愈毛毡定格动画：

- `20261211-毛毡圣诞小猫.md` —— 角色/材质一致性、生活流故事、切点取舍
- `20261211-毛毡小羊秋游.md` —— 结尾死亡联想、宽幅场景图、字标明度反相

**反哺规则**：同一个坑在 2 个以上不同项目（不同主角/场景）重复出现，才允许抽象成规则写回主干或门禁脚本。
这条规则是主干保持通用的唯一防线。

## 适用范围

这个 skill 专注**治愈系毛毡定格动画**：羊毛毡角色、手工场景、温暖叙事，9:16 竖屏发小红书。

当前参考包覆盖（来自已验证案例）：

- ✅ 治愈毛毡定格动画：生活流小故事、节日主题、美食/手工场景
- ✅ 视频模型 / 风格 / 平台参数以参考包形式挂载，换配置只加文件不动主干
- ⚠️ 真人对白、口型同步、写实广告等题材不在本 skill 范围内
- ⚠️ 单个镜头内有复杂物理交互（流体、布料解算）不适用

底层逻辑本身可迁移，但本 skill 不提供非毛毡题材的参考包，也不往里加。

## License

MIT
