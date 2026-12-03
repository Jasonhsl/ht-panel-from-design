/* Install on an already loaded test preview and pass its real GraphView. */
window.createPanelProbe = function (view, adapters = {}) {
  const model = view.getDataModel();
  const frame = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  function node(tag) {
    const data = model.getDataByTag(tag);
    if (!data) throw Error('Unknown HT tag: ' + tag);
    return data;
  }
  async function settle() {
    view.validate();
    await frame();
    await document.fonts.ready;
  }
  function point(tag) {
    const data = node(tag), rect = data.getRect();
    if (!view.isVisible(data)) throw Error('Hidden node: ' + tag);
    const host = view.getView(), bounds = host.getBoundingClientRect();
    const scaleX = bounds.width / host.offsetWidth, scaleY = bounds.height / host.offsetHeight;
    for (const fy of [.5, .25, .75, .1, .9]) {
      for (const fx of [.5, .25, .75, .1, .9]) {
        const p = {x: rect.x + fx * rect.width, y: rect.y + fy * rect.height};
        if (view.getDataAt(p) !== data) continue;
        const screen = view.getScreenPoint(p), x = bounds.x + screen.x * scaleX, y = bounds.y + screen.y * scaleY;
        const element = document.elementFromPoint(x, y);
        if (element && host.contains(element)) return {x, y};
      }
    }
    throw Error('No reachable test point on node ' + tag + '. Inspect overlapping HT or HTML layers.');
  }
  return {
    node, point, settle,
    selected: tag => view.getSelectionModel().contains(node(tag)),
    visibility: tags => Object.fromEntries(tags.map(tag => [tag, view.isVisible(node(tag))])),
    set: async (tag, key, value) => { node(tag).a(key, value); await settle(); },
    chart(tag) {
      const chart = adapters.chart?.(tag, node(tag));
      if (!chart || chart.isDisposed() || !chart.getDom().isConnected) throw Error('No live ECharts instance for ' + tag);
      const opt = chart.getOption();
      return {width: chart.getWidth(), height: chart.getHeight(),
        axes: (opt.xAxis || []).map(axis => axis.data || []),
        series: (opt.series || []).map(series => ({name: series.name, type: series.type, data: series.data || []}))};
    },
    rows(tag) {
      const rows = adapters.rows?.(tag, node(tag));
      if (!Array.isArray(rows)) throw Error('Provide an adapter that reads the displayed rows for ' + tag);
      return rows;
    }
  };
};
