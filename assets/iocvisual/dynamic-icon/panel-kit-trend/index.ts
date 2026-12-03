import { defineComponent, h, render, type PropType } from 'vue'
import * as echarts from 'echarts'

interface PanelCache {
  htmlView: HTMLElement
  panelEngine?: typeof echarts
  panelSurface?: HTMLElement | null
  unmountPanel?: () => void
}

// The symbol owns the option, instance, and HT lifecycle in both rendering modes.
const component = defineComponent({
  name: 'PanelKitTrendSurface',
  inheritAttrs: false,
  props: {
    cache: { type: Object as PropType<PanelCache>, required: true },
  },
  setup({ cache }) {
    cache.panelEngine = echarts
    cache.unmountPanel = () => render(null, cache.htmlView)
    return () => h('div', {
      style: { width: '100%', height: '100%' },
      ref: element => { cache.panelSurface = element as HTMLElement | null },
    })
  },
})

export default {
  key: 'panel-kit-trend',
  component,
  dataBindingList: [
    'categories', 'series', 'chartType', 'colors', 'unit',
    'showLegend', 'axisColor', 'gridColor', 'fontSize',
  ].map(key => ({ key })),
}
