# 原生图元与绑定

在目标 IOCVisual 版本中先导出一个同类节点作为格式参考。静态素材只需入口路径。普通文字和形状用样式表达。可复用组合优先用矢量组件。运行时确实需要 DOM、CSS 或 ECharts 时才加渲染元素。

| 用途 | 图纸写法 | 数据更新 |
| --- | --- | --- |
| 固定 SVG、系统库图像或符号 | `ht.Node.p.image`；需要指定尺寸时写 `p.width`、`p.height` | 图片需要替换时，绑定宿主支持的原生属性 `p.image` 或用 `node.setImage(uri)` |
| 普通文字、单位、同样式数值 | `ht.Text`；`s.text`、`s["text.font"]`、`s["text.color"]`、`s["text.align"]`、`s["text.vAlign"]` | IOCVisual 数据绑定选择样式属性 `s.text`。引擎 API 为 `node.s("text", value)` |
| 单色、渐变底板、分隔线、简单边框 | `ht.Node`；采用 `s.shape`、`s["shape.background"]`、`s["shape.border.color"]`、`s["shape.gradient.pack"]` 等目标版本样式 | 绑定用到的原生样式 |
| 复用的图标内同时含图片和文字 | 矢量 JSON 的 `comps` 使用 `image` 与 `text`。标准组件属性可直接绑定 | 图标定义用 `dataBindings` 声明可编辑字段，图纸实例的 `a` 提供数据 |
| 指定 CSS 字形渐变或原生无法完成的混排、DOM 表格、ECharts | 采用适合的渲染元素，每个图表一个节点和一个 ECharts 实例 | 文本与数值由业务字段生成，既有数据映射随图纸保留 |

## 直接显示用户给的 SVG

```json
{
  "c": "ht.Node",
  "i": 1,
  "p": {
    "tag": "plate",
    "displayName": "面板底板",
    "image": "assets/demo/plate.svg",
    "position": {"x": 210, "y": 120},
    "width": 400,
    "height": 180
  },
  "s": {"image.stretch": "fill"}
}
```

上例的矩形与已适配的 SVG 比例一致。原图需保持比例时用 `uniform`，并在目标编辑器核对可见边界。渲染时额外的留白可能来自节点比例或 SVG 自身的 viewBox。用于可复用图标时，可用组件 `{"type":"image","name":"assets/demo/plate.svg","rect":[0,0,400,180]}`。直接引用的图纸资源放在 `assets/`，无需为它再生成一个 HTML 图标和图标缩略图。

## 原生文字与实时值

```json
{
  "c": "ht.Text",
  "i": 2,
  "p": {
    "tag": "electric.label",
    "displayName": "本月电碳排",
    "position": {"x": 220, "y": 100},
    "width": 120,
    "height": 30
  },
  "s": {
    "text": "本月电碳排",
    "text.font": "normal 16px Microsoft YaHei",
    "text.color": "#d9e7ff",
    "text.align": "left",
    "text.vAlign": "middle"
  }
}
```

调整字号用 `text.font`，文字框宽高控制布局。运行测试时，按 tag 找到节点，执行 `node.s('text', value == null ? '' : String(value))`，复核 0、空字符串和恢复。对接 IOCVisual 点位时沿用该版本编辑器实际保存的 `p.dataBindings` 格式，绑定目标选择样式 `text`。已有节点的外部写法是 `node.a('text', …)` 或 `node.a('value', …)` 时，先迁移调用方或保留属性绑定，用原生矢量 `text.func: "attr@text"`（实际 JSON 写成 `"text":{"func":"attr@text","value":"默认文本"}`）保持兼容。需要可复用的原生渐变文字时可核实 `text.gradient.pack`，项目要求 CSS 阴影和背景裁剪的标题按原样式验收。

## SVG 使用核对

对每个有对应位置的输入素材记下“原始归档及文件名 → 图纸 tag → 包内 URI → 直接复用、提取装饰或替代原因”。据图像轮廓和位置匹配，文件名只做检索。打包前从最终图纸和矢量组件反查这些 URI，确认它们确实被可见图元引用。可原样复用的文件用哈希核对。为提取装饰而移除业务字形时，复核引用的 `defs`、滤镜、蒙版与裁剪仍在。无对应位置的素材记录为未使用。复用相同素材时可共享一个资源路径。

在目标 2D 编辑器打开实际导入成品，核对原生图元在正常与放大比例下的位置、绘制顺序和选择区域。分别使用真实鼠标选中 SVG 与普通文字，修改一项文本并观察绘制。对 ECharts 记录实际绘图区宽高，测量坐标、图例和底板可见边缘。若临时截图页面与项目编辑器显示不同，优先用目标编辑器复验，并记录两个宿主的版本与差异。
