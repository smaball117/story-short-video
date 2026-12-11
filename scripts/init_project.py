#!/usr/bin/env python3
"""按固定结构初始化一个短片项目目录，避免每次手建文件夹、漏目录。

用法:
    python init_project.py "20261211-毛毡圣诞小猫" --root "F:/兵器库/03练习/2026" \
        --title "毛毡小白猫的圣诞蛋糕" --duration 60

生成的目录:
    00_项目说明.md
    01_提示词/            A/B 两段 + D 单条
    02_角色资产/          四视图等角色资产（png + txt 提示词）
    03_场景资产/
    04_参考图/
    05_视频/              原始素材与成片
    06_封面与标题/
    99_历史版本-勿用/
"""

import argparse
import datetime
import os
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

DIRS = [
    "01_提示词",
    "02_角色资产",
    "03_场景资产",
    "04_参考图",
    "05_视频",
    "06_封面与标题",
    "99_历史版本-勿用",
]

TEMPLATE = """# {title}

## 一、项目信息
- 项目名：{title}
- 类型：AI 生成短视频（Seedance 2.5，逐秒提示词 + 图片参考）
- 成片：{duration} 秒，9:16 竖屏（1080×1920）
- 创建日期：{date}
- 提示词约束：单条 ≤ 2000 字（含标点）

## 二、一句话故事
{story}

## 三、目录结构
```
00_项目说明.md               本文件
01_提示词/                   逐秒提示词（A 前半段 / B 后半段 / D 单条版）
02_角色资产/                 角色参考图 + 对应提示词
03_场景资产/                 场景参考图 + 对应提示词
04_参考图/                   原始参考素材
05_视频/                     素材与成片
06_封面与标题/               封面、透明标题、小红书文案
99_历史版本-勿用/            过期版本，仅留档
```

## 四、制作流程
1. 写故事 → 拆成 {duration} 个秒级区间（见 references/story-to-shotlist.md）
2. 出资产图：角色四视图 → 场景图（先图后片，锁住角色与材质）
3. 用资产图 + 逐秒提示词跑 Seedance，分 A/B 两段生成
4. `scripts/concat_edit.py` 拼接成片并检查接缝
5. GPT 出三分屏封面，Gemini 出透明标题，写小红书文案
6. 剪映/PR 里叠标题 → 导出发布

## 五、上传顺序（@图片N 对照）
| 编号 | 图片 | 职责 |
|---|---|---|
| @图片1 | 角色四视图 | 唯一角色外观依据 |
| @图片2..N | 场景图 | 各场景结构与家具方位 |

> 换顺序必须同步改提示词里的 @图片N，否则模型会把角色当场景。

## 六、版本记录
- {date} 初始化项目结构
"""


def main():
    ap = argparse.ArgumentParser(description="初始化短片项目目录")
    ap.add_argument("name", help="项目文件夹名，如 20261211-毛毡圣诞小猫")
    ap.add_argument("--root", default=".", help="项目上级目录")
    ap.add_argument("--title", help="项目中文标题，默认取 name")
    ap.add_argument("--duration", type=int, default=60)
    ap.add_argument("--story", default="（待填写：一句话故事）")
    args = ap.parse_args()

    base = os.path.join(args.root, args.name)
    if os.path.exists(base) and os.listdir(base):
        print(f"目录已存在且非空，不会覆盖: {base}")
        print("如需重建，请先自行重命名或删除。")
        return 1

    for d in DIRS:
        os.makedirs(os.path.join(base, d), exist_ok=True)
        print(f"  + {d}/")

    doc = TEMPLATE.format(
        title=args.title or args.name,
        duration=args.duration,
        date=datetime.date.today().isoformat(),
        story=args.story,
    )
    with open(os.path.join(base, "00_项目说明.md"), "w", encoding="utf-8") as fh:
        fh.write(doc)
    print(f"  + 00_项目说明.md")
    print(f"\n项目已创建: {base}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
