# 图纸规格与直接导入包

在独立任务目录中打开终端，把命令里的 `<SKILL_DIR>` 替换为包含 `SKILL.md` 的实际绝对路径，并保留引号。脚本从技能包读取模板，生成的工作副本写入本次任务的 `work/staging`，成品写入 `outputs/`。使用 Python 3.9 及以上即可完成构建、打包与系统库检索。截图和图像比对的依赖见[验收方法](verification.md)。

```console
python "<SKILL_DIR>/scripts/panel.py" build "<SKILL_DIR>/assets/example/panel.json" work/staging
python "<SKILL_DIR>/scripts/panel.py" check work/staging
```

示例包含一个可改数值、一个进度条、一张 ECharts 折线图、一张数据表、两个真实切换页签和一个原创装饰 SVG。首次显示日趋势，点击周显示周表格。要修改示例，可将 `assets/example/` 复制到任务目录，编辑其中的 `panel.json` 并将其路径传给 `build`。规格里的 `status.svg` 始终相对于 `panel.json` 解析。

## 规格字段

| 字段 | 写法 |
|---|---|
| `bundle` | 业务资源命名空间，可包含相对目录。相同 bundle、页面名和 tag 生成稳定的节点 UUID。 |
| `designScale` | 设计像素除以此值即 HT 逻辑单位。1× 稿填 1，2× 稿填 2。字体和 ECharts 的字号使用逻辑 CSS px。 |
| `resources` | 键是包内路径，值是相对规格文件的输入路径。原稿 SVG、已获准嵌入的字体及自定义符号按需列入。 |
| `pages[]` | `name` 生成图纸文件名；`size:[宽,高]` 为原稿像素；`origin:[x,y]` 为可选的 HT 逻辑坐标；`background` 可透明。 |
| `nodes[]` | `kind,tag,label,rect,attrs`。rect 为原稿左上角起算的 `[x,y,宽,高]`。数组顺序是默认绘制顺序。 |
| `dataBindings`、`styles` | 节点可选，分别透传至图纸节点 `p.dataBindings`、`s`。使用目标编辑器真实导出的点位映射和事件格式。 |
| `tabs`、`node.tab` | 页面 `tabs:{"period":"day"}` 指定初态；按钮与所属内容都给 `tab:{"group":"period","key":"day"}`，并各有独立 tag。多个组可独立切换。 |

| 用途 | 规格 |
| --- | --- |
| 直接放置 SVG 或已有符号 | `kind: "symbol"`，顶层 `image: "assets/demo/plate.svg"` 或系统库 URI |
| 原生文字 | `kind: "native-text"`，在 `styles` 写 `text`、`text.font` 等样式，生成 `ht.Text` |
| 原生形状 | `kind: "native-shape"`，在 `styles` 写 `shape`、`shape.background` 等样式 |
| 定制组件 | `heading`、`metric`、`progress`、`tab`、`chart`、`table` 等。可编辑字段以 [图标模板](../assets/symbols/panel-kit/) 的 `dataBindings` 为准。业务默认值写入 `attrs`。 |

已有规格中的 `text`、`svg`、`box` 继续加载各自的渲染模板。新图纸里普通文字、固定图像和简单底板使用上表前三种写法。[原生图元与数据绑定](native-elements.md)

`build` 的模板适用于新绘制的页面。已有导入包可直接在副本中增改已有节点、保留其他数据与样式，再运行 `check`、捕获和 `pack`。若规格无法表达稿件中的组合，用 `symbol` 加上自定义文件；复杂图形也可按宿主导出的格式直接写入 staging。渲染 HTML、配置图元或写表格内容时，动态文字使用 textContent，样例数据不请求外部服务。

## 路径与产物

同一字段还要驱动进度条时，可让进度实例的 `currentSourceTag`、`currentSourceKey` 指向指标图元和属性。例如示例的 `capacity` 读取 `online.value`，把在线数从 128 改为 80，进度就从 80% 变为 50%。分母也可配置 `totalSourceTag`、`totalSourceKey`；无来源时使用本节点的 `current` 和 `total`。

```text
displays/<业务目录>/<页面>.json 及同名 .png
symbols/<业务目录>/…/*.json 及同名 .png
assets/<业务目录>/…             原创或可分发的私有素材
```

缩略图是资源库预览。图纸本身由数据模型构成。内置库由部署环境提供，一个资源可以在多张图纸复用，合包时相同路径应有相同内容。按[验收方法](verification.md)在任务的 staging 中生成缩略图后，运行下面的命令。

```console
python "<SKILL_DIR>/scripts/panel.py" check work/staging --system-library "<当前环境的系统库目录>"
python "<SKILL_DIR>/scripts/panel.py" pack work/staging outputs/面板.zip --require-previews
python "<SKILL_DIR>/scripts/panel.py" check outputs/面板.zip --require-previews
```

脚本检查相对资源路径、重复条目、JSON、节点 ID 和 tag、显式资源引用，以及打包前后文件的一致性。条件计算的 JavaScript 路径仍需在实际宿主验证。引用既有项目私有资源时，把它们放入包中以便跨项目使用；若交付专供当前项目，可用 `--project-root` 指向目标项目资源根目录做检查。通过 `--system-library` 指定本机任意位置的系统库，编译出的 JSON 只保留 HT 的逻辑路径。
