# 工具链与个人环境

> 这一层是**作者本机配置**，不是方法论。换人或换机器直接替换，不写入主干。
> 主干只说「有浏览器自动化就直接出图，没有就降级为交付提示词包」，具体怎么做在这里。

## 出图工具分工（实测）

| 任务 | 工具 | 原因 |
|---|---|---|
| 多图对齐（三分屏封面、角色跨图一致性） | GPT | 上传多张参考帧后一次出整张，对齐最稳 |
| 装饰字标、中文标题 | Gemini（Nano Banana 系列） | 中文字准确率高 |
| 纯视频素材生成 | 视频模型（如 Seedance 2.5） | 见 `seedance-prompting.md` |

**Google Flow 只用来生图**，不当分析、写文案、查资料的工具。

## 浏览器自动化选择器（ego-browser，Windows）

```
ChatGPT 新对话：role:button[name="新聊天"]
ChatGPT 输入框：role:textbox[name="询问 ChatGPT"]
ChatGPT 多图上传：input[type="file"][multiple][accept="image/*"]，setInputFiles(paths)
Gemini 输入框：div[role="textbox"]（aria-label "为 Gemini 输入提示"）
Flow 输入框：role:textbox[name="您希望创作什么？"]
Flow 生成按钮：css:button[aria-label="开始生成"]
Flow 素材菜单：css:button[aria-label="在提示框中添加素材"]
Flow 上传：role:button[name="上传媒体"] → 添加到提示
```

出图后用 `fetch(blob) → base64` 分块取回存盘。

## 路径约定

- 产出统一放 D 盘：`D:\WorkBuddy\projects\<任务名>-<YYYYMMDD>\`
- 临时素材：`D:\WorkBuddy\inbox\`
- skill 本体：`D:\skills\`（C 盘 `~/.workbuddy/skills/` 放目录联接）
- 用户项目库按用户实际约定，开工前问清，不写默认路径

## 为什么这些不进主干

这些是「此刻这台机器、这几个账号」的事实。写进主干会让换环境的读者以为必须用 GPT/Gemini/Flow
才能跑通这条流水线 —— 实际上原理一~五与工具无关，浏览器能力缺失时降级为交付提示词包即可。
