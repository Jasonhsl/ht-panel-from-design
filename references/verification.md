# 验证原稿还原与数据绑定

分别记录设计比对、图纸运行和编辑器导入的结果。将收到的原稿或经过确认的切图作为设计依据。只有效果示意图时可以核对布局和控件种类，缺少的字体、精确颜色、选中态和业务接口要标为待确认。用工具自身的截图比对自身只能检验流程的可重复性。

## 本地运行与缩略图

在已授权的本机环境使用 Python 3.9+、Pillow、NumPy、Playwright 1.48+ 和 Chromium。已有 Chrome 可用 `--chrome` 指定可执行文件。以下命令在独立任务目录中运行，将 `<SKILL_DIR>` 替换为包含 `SKILL.md` 的绝对路径。传入浏览器能够正常加载项目 HT、插件和 ECharts 的 HTML，工具只取其 `<head>`。脚本、字体和静态资源按项目 web 根目录解析。需要原工程专用鉴权时使用该工程已有、允许在本机回环域名运行的初始化方式。

```text
python "<SKILL_DIR>/scripts/capture_panel.py" work/staging --public-root "<PROJECT_PUBLIC>" --head "<LOCAL_RUNTIME.html>" --shots work/shots --scale 2
```

`work/staging` 是整理中的导入目录，包含 `displays`、`symbols`、`assets`。`--storage-root STORAGE` 可解析 `symbols/系统库/...` 对应的 `STORAGE/系统库/symbols/...`。授权头文件和运行时留在原位置。工具仅在回环地址临时提供资源，浏览器放行本次本地服务的 HTTP 请求。运行时需要外部宿主初始化时，可在用户已授权的应用中直接截取相同画布，然后运行图像比对。

只有一张设计稿时，从当前项目已能预览图纸的入口查找本机静态资源根目录和脚本加载顺序。若入口由应用打包生成，可以在工作目录新建一个临时 HTML，从该入口复用获授权的初始化、HT 核心和矢量插件，并让需要折线图的页面加载 ECharts。把这个文件传给 `--head`。先用实际运行页确认 `ht.graph.GraphView` 存在，并核对图表使用的 ECharts 入口。应用依赖页面挂载后才完成初始化时，直接在应用的预览页测量和截图。

每张图纸按 `contentRect` 定位，像素尺寸等于逻辑宽高乘 `--scale`。`work/shots/displays/.../*.png` 保存原分辨率，`work/shots/capture.json` 记录运行时与图标代表实例。`work/staging` 中每个图纸和自定义 symbol 旁生成同名 PNG，默认最长边 256 像素，可用 `--thumb-size` 调整。图纸采用实例属性，图标优先取可见实例，单独绘制时去除场景背景。未被引用的图标用声明的默认值。合法空状态在报告中标记 `transparent`。交付前查看透明资源是否确为预期。缩略图不能替代原分辨率比对。

## 像素与位置

在接收原稿时为每张图记录文件名、用途或状态、原始像素尺寸和文件 SHA-256。每个状态对应独立捕获的 HT 画面。正式比对时把先前记录的摘要传给 `--reference-sha256`。可以用 PowerShell 的 `(Get-FileHash -Algorithm SHA256 design.png).Hash` 或 macOS/Linux 的 `shasum -a 256 design.png` 取得摘要。先确认所选原稿与页面、左右栏及页签一致，同尺寸的两张设计也可能表示不同状态。

先统一画布区域、状态、示例数据、字体加载和颜色空间，例如两侧都导出 sRGB。HT 浮点逻辑坐标以 `contentRect` 左上为原点换算。内置示例规格为 960 × 600 像素、2 倍导出，对应图纸为 480 × 300 逻辑单位。浏览器设备像素比、GraphView 缩放及导出倍率共同决定最终尺寸。不要把它们重复乘入。

```text
python "<SKILL_DIR>/scripts/compare_render.py" design.png "work/shots/displays/设施面板示例/概览.png" --out work/diff --logical-size 480 300 --scale 2 --regions regions.json --reference-sha256 "<原稿登记的64位摘要>"
```

`regions.json` 可省略。示例 `{"标题":[20,10,235,34],"趋势图":[16,135,448,151]}` 使用逻辑 `[x,y,宽,高]`。工具保留实际位置与比例。任意尺寸不匹配或区域越界都会返回 `invalid-input`，请检查画布来源、缩放、截图裁边及原点。比较切页时先等待 HT 的自动适配、字体和图表完成，再将相机复位到同一 `contentRect`。HTML 视频、动态图表和有时间变化的控件可以在固定数据与同一时刻截图。

`difference.png` 在暗化的原稿上以红到黄色标出可见差异。`report.json` 始终包含全画布结果，命名区域用来定位异常，不会裁掉其余像素。透明 RGB 在黑底和白底上分别合成，并独立比较 alpha。透明背景带来的大片空白不会稀释可见区域分母。全屏单色遮罩或空图会标记 `insufficient-content`。

- `exact-rendered-pixels` 表示当前两张画布合成像素相同，退出码为 0。它只描述这次视觉结果。
- `review-differences` 或 `insufficient-content` 的退出码为 1。查看差异边界、区域可见像素、平均最大通道误差、超差像素占比和高差异分块。`--tolerance` 默认 8，作用于超差计数，任何可见差异仍进入复核。
- `invalid-input` 的退出码为 2。报告中的尺寸、图像来源和 alpha 信息可用于定位输入问题。

报告的 `reference.sha256` 和 `actual.sha256` 来自本次解码的两个文件。`inputEvidence` 记录原稿摘要核对结果和两个输入的关系。指定原稿摘要后，摘要不匹配或两个路径指向同一文件都会返回 `invalid-input`。省略摘要时可以拿同一个文件做工具自测，报告会标出 `same-file`。两个路径的字节完全一致时，报告标出 `identical-bytes`，需用实际捕获记录确认来源。文件摘要能核对身份，原稿选择和捕获过程需要另外留证。

按原稿分别圈出标题、业务数值、单位、状态标识、图表和按钮等需要验收的位置，在 `regions.json` 中给它们命名。比如在 1920 × 1080 页面中把 49 × 16 像素的告警标签向右移 20、向下移 8，整图超差可以仅占 0.053%，标签附近的 85 × 40 像素区域却有 32.471% 超差。逐项查看区域统计及差异图。`regionCoverage` 按所有矩形的并集统计覆盖范围，重叠区域只计一次。`outsideChangedAboveTolerancePx` 和 `outsideAboveToleranceBoundsPxXYXY` 能定位遗漏在区域之外的异常。`outsideChangedAnyPx` 同时统计低于或等于容差的非零差异。

`changedAnyPx` 与 `anyDifferenceBoundsPxXYXY` 给出任意可见差异的数量与整图边界。原有的 `changedAboveTolerancePx` 和 `differenceBoundsPxXYXY` 仍以严格大于容差为界。例如整幅图的一个颜色通道增加 8，在默认容差 8 下每个像素都发生变化，超差计数仍为 0。通过这些数字区分整体偏色和局部错位，再回到对应控件核对字号、位置或填色。

对照差异区域检查轮廓、字号、字重、单位对齐、图表刻度、标题光效和图标边界。若一侧已有不透明背景，先取得一致的底色条件，再说明透明边缘是否有独立证据。画布之外的真实场景背景或图纸缺失区域不能通过缩放或遮罩补证。

## 真实鼠标与绑定

在目标设备记录浏览器、HT 和 ECharts 的版本。文字发生偏差时，检查实际使用的字形，可用 Chromium 的 Rendered Fonts 或 `CSS.getPlatformFontsForNode`。即使 `document.fonts.ready` 已完成，缺少首选字体时浏览器也能以系统字体绘制。图表预览成功生成 PNG 后，还要用真实 ECharts 实例核对坐标轴、系列和可见图形。缺少 ECharts 的宿主也能生成带加载提示的截图。

在测试预览启用正常的 HT 交互。让浏览器按真实坐标点击。直接调用节点的回调、强制设置页签变量或手工绘制一张图，均无法检测遮挡。使用 `renderHTML` 加空 `comps` 的可点节点时，检查 `pixelPerfect:false` 和实际命中区域。检查隐藏装饰、标题大片透明边缘以及 `pointer-events` 是否挡住相邻节点。

`probe_bindings.js` 可装入已有测试页。调用 `createPanelProbe(实际GraphView, adapters)`，项目中取得 GraphView 的方式由宿主决定。`capture_panel.py` 的临时页面可用 `panelPreview.view`。以下为 Playwright Python 摘录，`page` 已打开相应场景。

```python
page.add_script_tag(path='<SKILL_DIR>/scripts/probe_bindings.js')
page.evaluate('window.probe = createPanelProbe(panelPreview.view)')
point = page.evaluate("probe.point('online')")
page.mouse.click(**point)
page.evaluate('probe.settle()')
assert page.evaluate("probe.selected('online')")
original = page.evaluate("probe.node('online').a('value')")
try:
    page.evaluate("probe.set('online','value',0)")
    assert page.get_by_text('0 台', exact=True).is_visible()
finally:
    page.evaluate("v=>probe.set('online','value',v)", original)
```

对重叠区域测多个真实位置。`point(tag)` 先确认 GraphView 命中目标，再检查浏览器顶层元素。`selected(tag)` 用真实选择模型做断言。单独测试在不可点击的表面放置遮罩会不会让探针失败。需要进行拖动的编辑任务还应记录图标位置、实际拖动单个节点并复原。共享通用 symbol 时，在一个实例改值，检查相邻实例的画面也仍正确。

- **页签**。验证默认组，物理点击下一页签后，利用 `probe.visibility([...])` 同时检查所有应显示和应隐藏的 tag，检查其他分组、按钮选中态及覆盖范围。再次点回验证恢复。隐藏内容在首次激活时可能延迟加载，等到实际 DOM 或图表实例就绪。
- **图表**。对每个业务图表定位唯一 ECharts 实例。在 `adapters.chart(tag,node)` 中按运行时登记或明确的容器标记取得实例，例如 `echarts.getInstanceByDom(surface)`。`probe.chart(tag)` 返回实际轴、系列、数据和实例宽高。选择图表只应选中一个 HT 节点。重绑新类别、系列、零值和空集，核对显示、尺寸和邻图，再还原。宿主使用 `window.createDynamicIcon` 时，还要在加载该注册项的实际宿主核对相同流程。
- **表格**。`adapters.rows(tag,node)` 从对应表格 DOM 的可见单元格或宿主的实际表格视图读取行。`probe.rows(tag)` 用于核对新数据、零值、空表文案及还原。HT 原生表格若使用 Canvas，可把实际绘制截取与该表格视图的行模型交叉验证。
- **按钮与视频**。检查按下、悬浮、离开和复位，实际点击后验证目标数据或播放器地址确实变化。测试画面或模拟地址只证明切换逻辑，现场流的连通性要独立记录。

交付记录写明已验证的宿主/SDK 版本、截图范围和未覆盖的状态。实际导入、浏览器渲染、原稿比对和现场接口各有独立结果，仅在相应步骤完成后标记通过。
