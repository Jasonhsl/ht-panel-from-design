# 查询 HT 系统图标

使用 Python 3.9 或以上版本。在本次任务目录中运行以下命令，把 `<SKILL_DIR>` 换成含 `SKILL.md` 的绝对路径，并保留引号。查询脚本通过自身位置读取内置索引。

```sh
python "<SKILL_DIR>/scripts/system_icons.py" search 折线图 --kind symbol --usable
python "<SKILL_DIR>/scripts/system_icons.py" search 进度条 pb.value --kind symbol --usable
python "<SKILL_DIR>/scripts/system_icons.py" search 阀门 --usable --limit 20 --offset 0 --json
python "<SKILL_DIR>/scripts/system_icons.py" show "symbols/系统库/progressBar/hProgressBar.json"
python "<SKILL_DIR>/scripts/system_icons.py" stats
```

搜索匹配完整 URI、字段键、中文显示名和字段类型。多个关键词取交集，英文忽略大小写，支持折线图、柱状图、报警、风机、阀门等常见中文词。需要更多结果时，从 JSON 返回的 `nextOffset` 继续查询。同一索引以 URI 固定排序。同名但不同目录的图标各占一条。

## 在图纸中使用

| 类型 | 使用位置 | 可查询内容 |
| --- | --- | --- |
| `symbol` | HT 图元 `p.image` 或 `node.setImage(uri)` | 矢量图标的逻辑 URI、宽高、`dataBindings` 声明、使用的系统组件及已有缩略图 |
| `image` | HT 图元 `p.image` 或矢量图标中 image 图元的 `name` | 独立 SVG、位图或动画图的 URI 与图像尺寸。assets 中也有贴图、地图和背景纹理 |
| `component` | 矢量图标的 `comps[].type` | 组件可配属性以及哪些正式图标使用它。用 `show` 查看 `usedBy`，可从中选图标设置为 `p.image` |

例如，`symbols/系统库/progressBar/hProgressBar.json` 的声明尺寸为 100 × 30，字段 `pb.value` 的类型为 `Percentage`，显示名为“进度值”。在 HT 代码中可这样创建节点，业务更新可继续写同一字段。

```javascript
const progress = new ht.Node();
progress.setTag('equipmentAvailability');
progress.setImage('symbols/系统库/progressBar/hProgressBar.json');
dataModel.add(progress);
progress.a('pb.value', 0.65);
```

也可以只引用原始图像，例如 `assets/系统库/声音.svg`。使用 URI 时保留原始大小写、中文、空格与目录层级。IOCVisual 的资源树与 `checkPaths` 服务将 `<类型>/系统库/<相对路径>` 映射到本地系统库根目录中的 `<类型>/<相对路径>`。运行页按目标项目的资源加载配置解析 URI。技能中附的是目录元数据，运行时从目标环境的系统库加载图形本体。

在新环境快速验证系统库时，可用 `symbols/系统库/popup/button.json` 创建一个 300 × 40 的节点。把 `btnText` 从“运行”改为“告警”，`currBackground` 从绿色改为红色，再改回。既检查读取的属性，也检查画布上按钮边界、文字和颜色是否一起更新。若资源请求已经成功，但预览只重绘了局部或显示初始图案，用目标项目预览相同图纸，并核对宿主加载的 HT 插件及 GraphView 的缩放、平移和重绘行为。

`show` 返回的 `size` 是图标声明宽高或图像参考尺寸。若返回 `dynamicSize`，列出的轴可以在运行时变化，`size` 给出文件中的初始值。SVG 带有寸、毫米等单位时按 96 CSS 像素/英寸换算，只有 viewBox 时采用其参考尺寸。`preview` 指向编辑器缩略图。`dataBindings` 和组件 `properties` 只收录字段键、显示名和原声明类型。无绑定声明时返回空数组。

## 内置清单与本地更新

内置清单收录 2,363 个正式矢量图标、205 张归入图像目录的文件、47 个矢量组件，共 2,615 条。254 个矢量图标声明了绑定字段。205 张图像中，110 个文件位于 symbols，95 个位于 assets。图纸、场景、材质、模型及其预览按各自用途识别，图标旁同名 PNG 可通过 `preview` 查到。

原库中有 26 个扩展名为 SVG 的文件实际包含 PNG 数据，另有 1 个 SVG 带重复的 XML 声明。以 SVG MIME 在 Chromium 中读取时，这 27 个文件均未能解码。完整查询保留其原始 URI、`issue` 和可用的同名 JSON 替代项，只有 `45 angle 8.SVG` 没有同名定义。`symbols/系统库/chart/verticalBar.json` 引用的唯一组件在本版系统库中缺失。用 `--usable` 可筛选 2,540 个可用于节点且未发现上述异常的资源。这个数字描述快照，目标环境以本地版本为准。

将 `<SYSTEM_LIBRARY>` 换成直接包含 `symbols` 和 `assets` 的系统库目录。第一条命令实时扫描本机版本。第二条在任务的 `work/` 下生成 UTF-8 索引，第三条读取该索引。维护者若要更新技能包内置的 `references/system-icons.json`，可在可写的技能源码副本上执行 `rebuild` 并省略 `--output`。

```sh
python "<SKILL_DIR>/scripts/system_icons.py" search 水泵 --usable --root "<SYSTEM_LIBRARY>"
python "<SKILL_DIR>/scripts/system_icons.py" rebuild --root "<SYSTEM_LIBRARY>" --output "work/team-system-icons.json"
python "<SKILL_DIR>/scripts/system_icons.py" show "symbols/系统库/basic/alarm.json" --index "work/team-system-icons.json"
```

脚本逐项读取标准 HT 资源根目录内的 JSON 定义，在 symbols 与 assets 中识别独立图像文件。索引保存实际存在的逻辑 URI、声明尺寸、字段摘要与组件引用，不包含绘制数据、函数体或绑定默认值。[机器可读清单](system-icons.json)
