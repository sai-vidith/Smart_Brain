// Runs inside the page. Returns what is on the screen right now.
() => {
  const vw = innerWidth, vh = innerHeight;
  const shown = (el) => {
    const s = getComputedStyle(el);
    return s.visibility === 'visible' && s.display !== 'none' && +s.opacity > 0.05;
  };
  const inView = (r) => r.width > 1 && r.height > 1 && r.bottom > 0 && r.right > 0 && r.top < vh && r.left < vw;
  const clean = (t) => (t || '').replace(/\s+/g, ' ').trim();
  // The point we would press. If something else is on top, the control is covered.
  const pressPoint = (r) => ({
    x: (Math.max(r.left, 0) + Math.min(r.right, vw)) / 2,
    y: (Math.max(r.top, 0) + Math.min(r.bottom, vh)) / 2,
  });

  const selector = 'a[href],button,input:not([type=hidden]),select,textarea,summary,label[for],[role=button],[role=link],' +
    '[role=tab],[role=menuitem],[role=checkbox],[role=radio],[role=switch],[role=option],[onclick],[contenteditable=true]';
  window.__axon = [];
  const controls = [];
  for (const el of document.querySelectorAll(selector)) {
    const r = el.getBoundingClientRect();
    if (!inView(r) || !shown(el) || controls.length >= 80) continue;
    const p = pressPoint(r);
    const top = document.elementFromPoint(p.x, p.y);
    if (!top || !(el.contains(top) || top.contains(el))) continue;
    const visible = clean(el.innerText) || clean(el.placeholder) || (el.type === 'submit' ? clean(el.value) : '');
    const label = clean(el.labels?.[0]?.innerText);
    const spoken = clean(el.getAttribute('aria-label')) || clean(el.title) || clean(el.querySelector('img')?.alt);
    window.__axon.push(el);
    controls.push({
      id: controls.length, tag: el.tagName.toLowerCase(), type: el.type || '',
      text: (visible || label).slice(0, 120), label: label.slice(0, 120), spoken: spoken.slice(0, 120),
      value: el.type === 'password' ? '' : clean(el.value).slice(0, 60),
      options: el.tagName === 'SELECT' ? [...el.options].slice(0, 20).map((o) => clean(o.text)) : [],
      size: parseFloat(getComputedStyle(el).fontSize), focusable: el.tabIndex >= 0 && !el.disabled,
      disabled: !!el.disabled, x: p.x, y: p.y,
      box: [r.left, r.top, r.width, r.height].map(Math.round),
    });
  }

  const text = [];
  const seen = new Set();
  const walker = document.createTreeWalker(document.body || document.documentElement, NodeFilter.SHOW_TEXT);
  while (walker.nextNode() && text.length < 150) {
    const el = walker.currentNode.parentElement;
    if (!el || seen.has(el) || /^(SCRIPT|STYLE|NOSCRIPT|OPTION)$/.test(el.tagName) || !clean(walker.currentNode.data)) continue;
    seen.add(el);
    if (el.closest(selector) || !inView(el.getBoundingClientRect()) || !shown(el)) continue;
    text.push({ text: clean(el.innerText).slice(0, 400), size: parseFloat(getComputedStyle(el).fontSize) });
  }
  const root = document.scrollingElement || document.documentElement;
  return {
    url: location.href, title: document.title, view: [vw, vh], controls, text,
    above: Math.round(root.scrollTop), below: Math.round(root.scrollHeight - root.scrollTop - vh),
  };
}
