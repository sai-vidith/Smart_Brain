// Measures the whole page. No AI here: every finding is a number anyone can check again.
(phone) => {
  const clean = (t) => (t || '').replace(/\s+/g, ' ').trim();
  const found = {};
  const add = (rule, el, measured) => {
    const hit = (found[rule] ??= { rule, count: 0, examples: [] });
    hit.count++;
    if (hit.examples.length < 3) {
      hit.examples.push({ what: clean(el?.innerText).slice(0, 60) || (el ? `<${el.tagName.toLowerCase()}>` : ''), measured });
    }
  };
  const shown = (el) => {
    const r = el.getBoundingClientRect();
    return r.width > 1 && r.height > 1 && el.checkVisibility({ opacityProperty: true, visibilityProperty: true });
  };

  const ctx = Object.assign(document.createElement('canvas'), { width: 1, height: 1 }).getContext('2d', { willReadFrequently: true });
  const colours = new Map();
  const rgba = (css) => {
    if (!colours.has(css)) {
      ctx.clearRect(0, 0, 1, 1);
      ctx.fillStyle = css;
      ctx.fillRect(0, 0, 1, 1);
      const [r, g, b, a] = ctx.getImageData(0, 0, 1, 1).data;
      colours.set(css, [r, g, b, a / 255]);
    }
    return colours.get(css);
  };
  const over = (top, under) => top.slice(0, 3).map((c, i) => c * top[3] + under[i] * (1 - top[3]));
  // The colour behind an element, or null when a picture, gradient or fade makes it unknowable.
  const background = (el) => {
    const layers = [];
    for (let e = el; e; e = e.parentElement) {
      const s = getComputedStyle(e);
      if (s.backgroundImage !== 'none' || +s.opacity < 1 || s.backgroundClip === 'text') return null;
      if (/fixed|absolute|sticky/.test(s.position) && rgba(s.backgroundColor)[3] < 1) return null;
      const c = rgba(s.backgroundColor);
      if (c[3] > 0) layers.push(c);
      if (c[3] === 1) break;
    }
    return layers.reverse().reduce((under, c) => over(c, under), [255, 255, 255]);
  };
  const light = (rgb) => {
    const [r, g, b] = rgb.map((v) => ((v /= 255) <= 0.04045 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4));
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };

  const texts = new Set();
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (walker.nextNode() && texts.size < 1500) {
    const el = walker.currentNode.parentElement;
    if (el && clean(walker.currentNode.data) && !/^(SCRIPT|STYLE|NOSCRIPT|OPTION)$/.test(el.tagName) && shown(el)) texts.add(el);
  }
  for (const el of texts) {
    const s = getComputedStyle(el), size = parseFloat(s.fontSize);
    if (size < 12) add('small-text', el, `${size.toFixed(1)} px`);
    const bg = background(el);
    if (!bg || el.closest(':disabled,[aria-disabled=true]')) continue;
    const a = light(over(rgba(s.color), bg)), b = light(bg);
    const ratio = (Math.max(a, b) + 0.05) / (Math.min(a, b) + 0.05);
    const large = size >= 24 || (size >= 18.66 && +s.fontWeight >= 700);
    if (ratio < (large ? 3 : 4.5)) add('low-contrast', el, `${ratio.toFixed(1)} to 1, needs ${large ? 3 : 4.5} to 1`);
  }

  const controls = [...document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,[role=button]')].filter(shown);
  for (const el of controls) {
    const r = el.getBoundingClientRect();
    const inSentence = el.tagName === 'A' && getComputedStyle(el).display === 'inline';
    if (phone && !inSentence && (r.width < 24 || r.height < 24)) add('small-target', el, `${Math.round(r.width)} by ${Math.round(r.height)} px`);
    const ids = (el.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean);
    const name = clean(el.getAttribute('aria-label')) || clean(ids.map((i) => document.getElementById(i)?.innerText).join(' ')) ||
      clean(el.labels?.[0]?.innerText) || clean(el.innerText) || clean(el.title) || clean(el.placeholder) ||
      (/^(submit|reset|button)$/.test(el.type) ? clean(el.value) || (el.type !== 'button' && el.tagName === 'INPUT' ? el.type : '') : '') ||
      clean([...el.querySelectorAll('img[alt],svg title,[aria-label]')].map((e) => e.alt || e.getAttribute('aria-label') || e.textContent).join(' ')) ||
      clean(el.alt);
    if (!name) add('no-name', el, el.outerHTML.slice(0, 90));
  }
  for (const el of document.querySelectorAll('[onclick]')) {
    if (shown(el) && el.tabIndex < 0 && !el.closest('a[href],button,label') && !el.querySelector('a[href],button,input'))
      add('mouse-only', el, 'the Tab key never reaches it');
  }
  if (phone) {
    const extra = document.documentElement.scrollWidth - document.documentElement.clientWidth;
    if (extra > 4) add('sideways-scroll', null, `${extra} px wider than the screen`);
  }
  if (!document.documentElement.lang) add('no-language', null, 'the <html> tag has no lang');
  return Object.values(found);
}
