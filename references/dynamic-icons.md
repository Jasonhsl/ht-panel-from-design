# 单节点 ECharts 和数据表

## 把模板放进图纸

把 [trend.json](../assets/symbols/panel-kit/trend.json) 和 [data-table.json](../assets/symbols/panel-kit/data-table.json) 复制到导入包的 `symbols/<项目>/panel-kit/`。每张图表、每个表格各放一个 `ht.Node`。让节点的 `p.image` 等于对应文件在包内的相对路径，设置唯一 `p.tag`、位置和尺寸。组件按当前节点读取自己的图标定义，可以改名或换目录。

图标的 `dataBindings[].attr` 定义属性面板中的字段，图纸节点的 `a` 保存实例值。使用有业务含义的节点 tag。两个节点共用图标时，各自保留自己的图表实例、数据和样式。图标内 `__ht__function` 是 HT JSON 的函数序列化格式，反序列化后对应 `renderHTML(data, gv, cache)`。

## 图表的两条运行路径

**独立 HT 图纸**使用宿主的 `window.echarts`。通过项目现有本地依赖将 ECharts 发布到该入口，并在图纸载入前完成。需要可运行 `renderHTML` 的二维 GraphView。HT 8.1.1 的本地实测页面使用 `ht.js` 和 `ht-vector.js`。工作环境的 SDK 授权、资源路径、模块入口应沿用已有配置。缺少 ECharts 时图表框内显示加载提示，下一次节点刷新可重新初始化。

**有 IOCVisual 源码并使用其动态图标注册器**时，可将 [可选注册项](../assets/iocvisual/dynamic-icon/panel-kit-trend/index.ts) 复制到应用的 `src/views/dynamic-icon/panel-kit-trend/index.ts`，使用该项目已有的 Vue 3 和 ECharts 依赖，然后重新构建应用。项目的 `initDynamicIcon()` 在编辑器、预览及运行端入口安装 helper。图标实际调用的形式如下。

```js
window.createDynamicIcon('panel-kit-trend', { data, gv, cache: registry })
```

注册项使用同名 key 和同步 Vue 组件，返回可用于初始化 ECharts 的 DOM，公开宿主导入的 ECharts 模块，支持 Vue 卸载。helper 每次渲染将已声明字段从 `data.a(key)` 同步到 `registry.dataBinding.value`。图标调用 `setOption`，两条路径共用布局、配色和系列转换。项目 helper 在找不到 key 时也会返回一个空 div，所以模板检查注册项提供的表面与引擎，缺少注册时自动改用独立 HT 路径。只导入面板 ZIP 时，使用该独立路径即可；可选的 TypeScript 注册项属于应用源码。

## 图表绑定与变化

| 字段 | 用途 |
| --- | --- |
| `categories`、`series` | 分类数组和系列数组，系列项为 `{name, data}`。数值 `0` 保留，单点 `null` 表示断点，空系列数组清除所有系列。 |
| `chartType` | `line` 或 `bar`。同一个节点可切换图形。需要不同图形同时显示时可以使用两个实例。 |
| `colors`、`unit`、`showLegend` | 系列颜色数组、纵轴单位、图例显隐。 |
| `axisColor`、`gridColor`、`fontSize` | 坐标文字颜色、网格颜色、逻辑像素字号。 |

```js
const trend = gv.getDataModel().getDataByTag('energy.trend')
trend.a('categories', ['08 时', '09 时', '10 时'])
trend.a('series', [{ name: '用电量', data: [0, 16, null] }])
trend.a('chartType', 'line')
trend.a('showLegend', true)
```

更新数组或嵌套对象时给 `a(key, value)` 传新值，触发 HT 的属性变更事件。首次无实例值时读取图标的 `defaultValue`。接口明确返回空数据时，写 `[]`，可同时清除 `categories` 和 `series`。模板按完整配置替换旧系列，避免减少系列个数后留下上次的数据。坐标轴、网格、图例、曲线和柱体都由这一个 ECharts 实例生成。

给原稿定制时，在模板的 `dataBindings` 修改可编辑字段的默认值，按原图调整 `renderHTML` 中的 `grid`、轴标签、线宽、图例位置和柱宽。原稿有面积填充、渐变或圆点时，应使用 ECharts 的对应 option。不要用重叠的原稿截图覆盖实际图表。

## 表格绑定与变化

| 字段 | 用途 |
| --- | --- |
| `columns` | 列定义数组。每项包含字段 `key`、标题 `title`，可选 `width` 为正数权重。两列分别写 2 和 1 时，宽度约为 2∶1。 |
| `rows` | 记录对象数组，按列的 key 读取值。数字 0、布尔值 false、空字符串保持各自语义。 |
| `headerTextColor`、`rowTextColor`、`headerBackground`、`rowBackground`、`alternateBackground`、`ruleColor` | 表头和数据行的文字、背景、分隔线。 |
| `rowHeight`、`headerHeight`、`fontSize`、`emptyText` | 行高、表头行高、字号及空表提示。将提示设为空字符串可显示仅表头的空表。 |

```js
const table = gv.getDataModel().getDataByTag('device.table')
table.a('columns', [{ key: 'name', title: '设备', width: 2 }, { key: 'count', title: '数量' }])
table.a('rows', [{ name: '一层照明', count: 0 }])
table.a('rows', [])  // 清空数据行
```

表格在一个 HT 图元内使用原生 DOM table。表头和数据均用 `textContent` 写入，包含尖括号的设备名会原样显示。需要告警色、状态标签或日期格式时，在创建单元格时按字段补充显示规则，保持 `rows` 为结构化数据。

## 缩放、释放与预览

`trend.json` 优先让 ECharts 使用 SVG renderer。轴标签、图例和数据线随 HT 视图放大后仍由浏览器绘制为矢量。按需引入 ECharts 的项目可以从 `echarts/renderers` 引入 `SVGRenderer` 并通过 `echarts.use([SVGRenderer])` 注册。仅使用 Canvas renderer 的宿主沿用 Canvas，同一节点保留一个活动实例。Canvas 的初始像素比取设备像素比乘以当前 HT 缩放倍数，向上取整且至少为 2。继续放大超出当前画布分辨率时，先释放原实例，再按新像素比恢复当前图表配置。

`layoutHTML` 委托给 `gv.layoutHTML(data, host)`，节点位置、旋转与 GraphView 缩放跟随 HT。图元显式改宽高时，图表按逻辑宽高调用 `resize`，表格按列权重重排。HT 8.1.1 切换 `2d.visible` 时可保留宿主 DOM 并将其设置为 `display:none`。两个模板观察宿主显示状态，隐藏时释放 ECharts 实例、卸载已注册 Vue 组件并清理子 DOM。实际移除宿主时，`onHTMLRemoved` 同时断开观察器。再次显示时使用当前属性重建。

验收时同时摆放折线图、柱图或同图标的两个实例，修改其中一个实例的绑定。清空系列和表格行后重新写入含 0 的业务数据，切换页签、缩放视图与改变图元尺寸。用浏览器检查 ECharts 实例计数与可见图表数一致。HTML 图元叠加在图纸 Canvas 上，纯 Canvas 导出的缩略图可能缺少图表或表格，应检查编辑器预览与实际图纸截图。

## 核实入口

HT 图形引擎知识库《SDK 基础与类型（3-4）》的“矢量渲染元素”说明了 renderHTML、缓存、增删回调与 GraphView 布局。《Editor 编辑器（1-2）》的缩略图说明记录了纯 Canvas 快照对 DOM 的限制。IOCVisual 仓库中的 `frontend/packages/iocvisual/src/ioc-visual/utils/create-dynamic-icon/index.ts`、同目录的 `type.d.ts` 和 `README.md` 定义了 helper 签名、扫描规则和字段同步。其他宿主可按各自拥有的版本核对。
