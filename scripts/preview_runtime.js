/* Loaded after the authorized project's own HT scripts. No runtime libraries are bundled. */
(() => {
  const dm = new ht.DataModel();
  const view = new ht.graph.GraphView(dm);
  view.addToDOM();
  view.setScrollBarVisible?.(false);
  const pause = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  const nodes = () => {
    const result = [];
    dm.each(data => result.push(data));
    return result;
  };
  function fit([x, y, width, height], zoom) {
    view.setZoom(zoom, false);
    view.setTranslate(-x * zoom, -y * zoom);
    view.validate();
  }
  function rect(data) {
    const r = data.getRect?.();
    return r ? [r.x, r.y, r.width, r.height] : null;
  }
  async function ready() {
    await pause();
    await document.fonts.ready;
    await Promise.all([...document.querySelectorAll('img, svg image')].map(async el => {
      const url = el.currentSrc || el.getAttribute('href') || el.getAttribute('xlink:href') || el.getAttribute('src');
      if (!url || url.startsWith('#')) return;
      const image = new Image();
      image.src = url;
      await image.decode();
    }));
    await pause();
  }
  window.panelPreview = {
    view, dm, fit, ready,
    load: url => new Promise(resolve => view.deserialize(url, () => resolve(true))),
    inventory: () => nodes().map((d, index) => ({index, tag: d.getTag(), image: d.getImage?.(),
      visible: view.isVisible(d), rect: rect(d)})).filter(d => typeof d.image === 'string' && d.rect),
    isolate(index) {
      const target = nodes()[index];
      if (!target) throw Error('Missing representative node ' + index);
      dm.setBackground(null);
      target.s('2d.visible', true);
      view.setVisibleFunc(d => d === target);
      view.validate();
      return rect(target);
    },
    orphan({path, width, height, attributes}) {
      const data = new ht.Node();
      data.setImage(path);
      data.setSize(width, height);
      for (const [k, v] of Object.entries(attributes)) data.a(k, v);
      dm.add(data);
      return this.isolate(nodes().indexOf(data));
    }
  };
})();

