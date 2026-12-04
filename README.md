# 从设计稿生成可绑定的 HT 面板

`ht-panel-from-design` 是一份使用 [Agent Skills 格式](https://agentskills.io/specification) 的技能，可供 WorkBuddy、Codex、Claude Code 等 AI 助手使用。给助手一张高保真设计稿和可选的 SVG，它会生成可导入 HT for Web / IOCVisual 的图纸 ZIP。标题使用 CSS，数值和表格可绑定，页签按 tag 切换，每张趋势图由一个 ECharts 节点绘制。

[下载通用 Skill 安装包](https://github.com/Jasonhsl/ht-panel-from-design/releases/latest/download/ht-panel-from-design.zip) · [下载 IOCVisual 示例面板](https://github.com/Jasonhsl/ht-panel-from-design/releases/latest/download/iocvisual-panel-example.zip)

## 在 WorkBuddy 使用

1. 下载上方的 **通用 Skill 安装包** `ht-panel-from-design.zip`。
2. 在 WorkBuddy 打开「技能」，选择「添加技能 → 上传技能」，选中下载的 ZIP。在「已安装」中确认 `ht-panel-from-design` 已启用。[WorkBuddy 官方操作说明](https://www.codebuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Skills-Market)
3. 新建任务，附上设计稿并描述要绑定的数据。可以直接复制这句，也可以用包内的[冷站练习原稿](assets/example/冷站运行@2x.png)试跑。

> 请使用 ht-panel-from-design，根据附件生成可直接导入 IOCVisual 的面板 ZIP。设备负载百分比和进度条绑定同一个字段，改值后两处同步更新。请附预览和原稿对比结果。

## 通过 Git 安装和更新

将整个仓库克隆成名为 `ht-panel-from-design` 的目录，保证 `SKILL.md` 就在该目录的第一层。选择自己使用的助手。

| 工具 | 安装位置或方式 |
| --- | --- |
| WorkBuddy | 项目开发使用 `.codebuddy/skills/ht-panel-from-design/`。桌面版也可通过上文的上传入口安装。[WorkBuddy 项目配置](https://www.codebuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/Function-Description/Project) |
| Codex | 用户目录 `~/.codex/skills/ht-panel-from-design/`。设置了 `CODEX_HOME` 时用该目录下的 `skills/ht-panel-from-design/`。 |
| Claude Code | 个人技能放 `~/.claude/skills/ht-panel-from-design/`，项目共享技能放 `.claude/skills/ht-panel-from-design/`。[Claude Code 官方说明](https://code.claude.com/docs/en/skills) |
| 其他助手 | 支持 Agent Skills 的工具使用其技能目录或导入入口。能读取项目文件、运行 Python 的助手也可打开克隆目录，让它先读根目录的 `SKILL.md`，再处理附件。 |

在 WorkBuddy 项目根目录执行第一行安装。以后在同一位置执行第二行更新：

```sh
git clone https://github.com/Jasonhsl/ht-panel-from-design.git .codebuddy/skills/ht-panel-from-design
git -C .codebuddy/skills/ht-panel-from-design pull --ff-only
```

在 Windows PowerShell 为 Codex 安装：

```powershell
$codexRoot = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $env:USERPROFILE '.codex' }
git clone https://github.com/Jasonhsl/ht-panel-from-design.git (Join-Path $codexRoot 'skills/ht-panel-from-design')
```

Git 安装后，在克隆目录执行 `git pull --ff-only` 即可更新。通过界面上传安装的同事可从上方固定下载链接获取新版，再在宿主中导入。Codex 界面元数据位于 `agents/openai.yaml`，所有助手共用根目录的 [SKILL.md](SKILL.md) 和相同的模板与脚本。

## 运行条件

- **还原设计稿**时，请上传原始导出的 PNG 和可用的原 SVG 素材，保留透明画布。先用原稿锁定尺寸、倍率和 SHA-256，再将真实 HT 截图按整图及业务区域与它对照。助手会给出仍可见的差异。若只有聊天截图，可以按该图制作，并说明缺少的原始画布或透明信息。[还原与节点映射](references/design-to-nodes.md)
- **生成 ZIP** 需要助手能读取设计稿、写入任务目录并运行 Python 3.9 或以上版本。构建与打包只用 Python 标准库。也可以从[面板规格示例](assets/example/panel.json)开始。[构建和打包](references/package.md)
- **复用系统图标**时，按名称或绑定字段查询随包索引。图纸引用 `symbols/系统库/...` 等逻辑路径，实际图标由目标项目加载。[系统图标检索](references/system-icons.md)
- **核对还原效果**需要项目已授权的 HT 运行时、设计字体和所用图表的 ECharts 环境。自动截图和原稿比对还使用 Chromium、Playwright、Pillow 和 NumPy。[预览与验收](references/verification.md) · [图表与表格绑定](references/dynamic-icons.md)

## 许可

本仓库的原创代码、模板和文档使用 [MIT 许可证](LICENSE)。系统库索引记录资源名称、路径与属性。HT、IOCVisual 和目标项目提供的图标、字体及运行时依各自许可使用。
