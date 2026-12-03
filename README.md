# 从设计稿生成可绑定的 HT 面板

`ht-panel-from-design` 把设计稿和可选的 SVG 素材做成 HT for Web / IOCVisual 可导入的图纸 ZIP。标题、指标、进度条可以绑定数据，页签按 tag 切换内容，每张折线图使用一个 ECharts 实例。

v1.0.0 提供两个独立下载。可直接导入的面板示例用于在 IOCVisual 里体验效果。离线安装时下载 Skill ZIP，把解压得到的 `ht-panel-from-design` 目录放进 Codex 的 `skills` 目录。[下载 v1.0.0 发布附件](https://github.com/Jasonhsl/ht-panel-from-design/releases/tag/v1.0.0)

## 在 Windows 安装或更新

先在 PowerShell 运行下面这段，确定安装目录。默认位置是 `%USERPROFILE%\.codex\skills`。如果当前 Codex 使用自定义的 `CODEX_HOME`，脚本会读取同名环境变量，若终端没有继承该设置，可先执行 `$env:CODEX_HOME = 'D:\CodexHome'`，将示例路径替换为你实际使用的目录。

```powershell
$codexRoot = if ($env:CODEX_HOME) { $env:CODEX_HOME } else { Join-Path $env:USERPROFILE '.codex' }
$skillsDir = Join-Path $codexRoot 'skills'
$skillDir = Join-Path $skillsDir 'ht-panel-from-design'
```

首次安装需要 Git。把仓库直接克隆到技能目录。

```powershell
New-Item -ItemType Directory -Force -Path $skillsDir | Out-Null
git clone https://github.com/Jasonhsl/ht-panel-from-design.git $skillDir
```

已有克隆时，先运行上面的目录设置，再拉取更新。

```powershell
git -C $skillDir pull --ff-only
```

## 在 Codex 中使用

新开一个对话，附上设计稿和已有素材。也可以用[冷站练习原稿](assets/example/冷站运行@2x.png)试用。

> 使用 $ht-panel-from-design 按附件生成可直接导入的 HT 面板 ZIP。设备负载百分比和进度条绑定同一个字段，改值后两处同步更新。

## 运行条件

- **构建和打包**使用 Python 3.9 或更高版本。可参照[示例规格](assets/example/panel.json)填写画布、节点和初始数据，再把生成的图纸 ZIP 导入 IOCVisual。
- **系统图标**通过仓库内置索引按名称、字段或路径查询。图纸引用 `symbols/系统库/...` 等逻辑路径，实际资源由目标项目的系统库加载。[系统图标检索](references/system-icons.md)
- **预览与绑定**需要可运行的 HT 项目。折线图还需宿主提供 ECharts。图标的 `dataBindings` 声明字段，节点的 `a` 保存实例值。对接业务接口时提供对应字段名和数据样例。自动截图与原稿对比另需 Chromium、Playwright、Pillow 和 NumPy。[预览与验收](references/verification.md) · [图表与表格绑定](references/dynamic-icons.md)

完整工作流程见 [SKILL.md](SKILL.md)。

## 许可

本仓库的原创代码、模板和文档使用 [MIT 许可证](LICENSE)。系统库索引记录资源名称、路径与属性。HT、IOCVisual 和目标项目提供的图标、字体及运行时依各自许可使用。
