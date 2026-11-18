// The Appearance flyout opened by the palette button in the title bar, and
// the theme editor inside it.
//
// It is drawn inside the page so it can use the active theme's own colours
// (Keychron's --card_1 / --text_4 / --brand_1 tokens inherit into it), and it
// lives in a shadow root so neither Keychron's CSS nor ours (layouts, App
// feel) can reach it. Python sends it the state; choices go back through
// window.pywebview.api.*, and Python pushes the new state.
//
// The theme editor turns four colours and three sliders into Keychron's
// ~40 colour tokens (themeCss below), previews them live on the page, and
// saves a .css file that remembers its settings so it can be edited again.
(() => {
  const KT = window.__kt || (window.__kt = {});
  if (KT.flyout) return;

  const MDL = '"Segoe Fluent Icons", "Segoe MDL2 Assets"';
  const CSS = `
:host { all: initial; position: fixed; top: 4px; z-index: 2147483647; }
* { box-sizing: border-box; }
[hidden] { display: none !important; }
.panel {
  width: 304px; max-height: calc(100vh - 8px); overflow: auto; padding: 6px 12px 10px;
  color: var(--text_4, #fff);
  background: var(--kt-menu-bg, var(--card_1, #1f1f1f));
  border: 1px solid var(--gray_5, rgba(255,255,255,.1)); border-radius: 8px;
  box-shadow: 0 10px 30px rgba(0,0,0,.45), 0 2px 8px rgba(0,0,0,.3);
  font: 400 12px/1.35 "Segoe UI Variable Text", "Segoe UI", system-ui, sans-serif;
  user-select: none; cursor: default;
  transform-origin: top right; animation: pop .12s cubic-bezier(.2,.8,.3,1);
}
.panel::-webkit-scrollbar { width: 8px; }
.panel::-webkit-scrollbar-thumb { background: var(--gray_5, rgba(255,255,255,.12)); border-radius: 4px; border: 2px solid transparent; background-clip: padding-box; }
@keyframes pop { from { opacity: 0; transform: translateY(-6px) scale(.98); } }
.label { margin: 12px 2px 7px; font-weight: 600; font-size: 11.5px; color: var(--text_5, rgba(255,255,255,.6)); }
button {
  all: unset; box-sizing: border-box; cursor: default;
  font: inherit; color: inherit; border-radius: 6px;
}
button:focus-visible, input:focus-visible { outline: 2px solid var(--brand_1, #e55f2e); outline-offset: 1px; }
.mdl { font-family: ${MDL}; font-size: 12px; line-height: 1; }

/* themes: swatch cards */
.grid { display: grid; gap: 6px; }
.themes { grid-template-columns: repeat(3, 1fr); }
.layouts { grid-template-columns: repeat(4, 1fr); }
.tw { position: relative; display: flex; }
.tile { flex: 1; min-width: 0; display: flex; flex-direction: column; gap: 5px; padding: 4px; text-align: center; }
.tile:hover { background: var(--control_7, rgba(255,255,255,.06)); }
.tile .name { font-size: 11.5px; color: var(--text_5, rgba(255,255,255,.6)); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.tile.on .name { color: var(--text_4, #fff); font-weight: 600; }
.tile.on .pic { box-shadow: 0 0 0 2px var(--brand_1, #e55f2e); }
.pic { position: relative; height: 38px; border-radius: 5px; overflow: hidden;
       box-shadow: inset 0 0 0 1px var(--gray_5, rgba(255,255,255,.1)); }
.sw .card { position: absolute; left: 6px; top: 6px; bottom: 6px; width: 38%; border-radius: 3px; }
.sw .line { position: absolute; left: 50%; height: 3px; border-radius: 2px; opacity: .85; }
.sw .dot { position: absolute; right: 6px; bottom: 6px; width: 16px; height: 8px; border-radius: 3px; }
.ly { background: var(--bg_1, #111); color: var(--text_5, rgba(255,255,255,.6)); }
.ly svg { position: absolute; inset: 0; width: 100%; height: 100%; }
.edit { position: absolute; top: 7px; right: 7px; width: 22px; height: 22px; border-radius: 4px;
        display: none; align-items: center; justify-content: center;
        background: var(--card_3, #3b3b3b); color: var(--text_4, #fff); box-shadow: 0 1px 4px rgba(0,0,0,.35); }
.tw:hover .edit, .edit:focus-visible { display: flex; }
.edit:hover { background: var(--brand_1, #e55f2e); color: var(--bg_1, #111); }
.new .pic { display: flex; align-items: center; justify-content: center; font-size: 14px;
            color: var(--text_5, rgba(255,255,255,.6)); box-shadow: inset 0 0 0 1px var(--gray_5, rgba(255,255,255,.1));
            background: repeating-linear-gradient(135deg, transparent 0 6px, var(--gray_6, rgba(255,255,255,.04)) 6px 12px); }
.new:hover .pic { color: var(--text_4, #fff); }

/* UI size: a segmented control */
.seg { display: flex; padding: 2px; gap: 2px; border-radius: 7px; background: var(--control_7, rgba(255,255,255,.06)); }
.seg button { flex: 1; height: 26px; text-align: center; line-height: 26px; font-size: 12px; color: var(--text_5, rgba(255,255,255,.6)); }
.seg button:hover { color: var(--text_4, #fff); }
.seg button.on { background: var(--card_3, #3b3b3b); color: var(--text_4, #fff); font-weight: 600; box-shadow: 0 1px 3px rgba(0,0,0,.25); }

hr { border: 0; height: 1px; margin: 12px -12px 6px; background: var(--gray_5, rgba(255,255,255,.1)); }

/* App feel: a toggle row */
.row { display: flex; align-items: center; gap: 12px; width: 100%; padding: 7px 6px; }
.row:hover { background: var(--control_7, rgba(255,255,255,.06)); }
.row .txt { flex: 1; }
.row .t1 { font-size: 12.5px; }
.row .t2 { font-size: 11px; color: var(--text_5, rgba(255,255,255,.6)); margin-top: 1px; }
.switch { position: relative; flex: none; width: 36px; height: 18px; border-radius: 9px;
          border: 1px solid var(--text_5, rgba(255,255,255,.6)); transition: background .12s, border-color .12s; }
.switch::after { content: ""; position: absolute; top: 3px; left: 3px; width: 10px; height: 10px; border-radius: 50%;
                 background: var(--text_5, rgba(255,255,255,.6)); transition: transform .12s, background .12s; }
.on > .switch { background: var(--brand_1, #e55f2e); border-color: var(--brand_1, #e55f2e); }
.on > .switch::after { transform: translateX(18px); background: var(--bg_1, #111); }

.links { display: flex; gap: 2px; margin-top: 2px; }
.links button { padding: 5px 6px; font-size: 11.5px; color: var(--text_5, rgba(255,255,255,.6)); }
.opts { display: flex; flex-direction: column; gap: 1px; }
.opt { display: flex; align-items: center; gap: 10px; padding: 5px 6px; }
.opt:hover { background: var(--control_7, rgba(255,255,255,.06)); }
.opt .dot { flex: none; width: 14px; height: 14px; border-radius: 50%; border: 1px solid var(--text_5, rgba(255,255,255,.6)); }
.opt.on .dot { border: 4px solid var(--brand_1, #e55f2e); }
.opt .otxt { font-size: 12.5px; }
.opt .osub { margin-left: 6px; font-size: 11px; color: var(--text_5, rgba(255,255,255,.6)); }
.opts + .sdesc { margin: 4px 6px 2px; }
.ver { margin: 6px 6px 0; font-size: 10.5px; color: var(--text_6, rgba(255,255,255,.4)); }
.links button:hover { color: var(--text_4, #fff); background: var(--control_7, rgba(255,255,255,.06)); }

/* ---- theme editor ---- */
.head { display: flex; align-items: center; gap: 6px; margin: 2px -4px 4px; }
.head .title { font-size: 13px; font-weight: 600; }
.iconbtn { width: 28px; height: 28px; display: flex; align-items: center; justify-content: center; }
.iconbtn:hover { background: var(--control_7, rgba(255,255,255,.06)); }
input.txt {
  all: unset; box-sizing: border-box; width: 100%; height: 30px; padding: 0 9px; border-radius: 6px;
  background: var(--control_7, rgba(255,255,255,.06)); box-shadow: inset 0 -1px 0 var(--gray_5, rgba(255,255,255,.1));
  font: inherit; font-size: 12.5px; color: var(--text_4, #fff); cursor: text; user-select: text;
}
input.txt:focus { box-shadow: inset 0 -2px 0 var(--brand_1, #e55f2e); }
.starts { display: flex; flex-wrap: wrap; gap: 6px; }
.start { width: 26px; height: 26px; border-radius: 50%; box-shadow: inset 0 0 0 1px var(--gray_5, rgba(255,255,255,.15)); }
.start:hover { transform: scale(1.1); }
.crow { display: flex; align-items: center; gap: 10px; padding: 4px 0; }
.chip { flex: none; width: 30px; height: 30px; border-radius: 6px; box-shadow: inset 0 0 0 1px rgba(127,127,127,.45); }
.chip.open { box-shadow: 0 0 0 2px var(--brand_1, #e55f2e); }
.cname { flex: 1; font-size: 12.5px; }
.hint { font-size: 10.5px; color: var(--function_5, #ffd12e); }
input.hex { width: 82px; font-family: Consolas, "Cascadia Mono", monospace; font-size: 12px; text-transform: lowercase; }
.picker { margin: 4px 0 8px; }
.sv { position: relative; height: 120px; border-radius: 6px; touch-action: none;
      background-image: linear-gradient(to top, #000, transparent), linear-gradient(to right, #fff, transparent); }
.knob { position: absolute; width: 14px; height: 14px; margin: -7px 0 0 -7px; border-radius: 50%;
        border: 2px solid #fff; box-shadow: 0 0 0 1px rgba(0,0,0,.5), 0 1px 4px rgba(0,0,0,.5); pointer-events: none; }
input[type=range] { -webkit-appearance: none; appearance: none; display: block; width: 100%; height: 18px; margin: 0; background: transparent; }
input[type=range]::-webkit-slider-runnable-track { height: 4px; border-radius: 2px; background: var(--control_8, rgba(255,255,255,.12)); }
input[type=range]::-webkit-slider-thumb { -webkit-appearance: none; width: 14px; height: 14px; margin-top: -5px; border-radius: 50%;
  background: var(--brand_1, #e55f2e); border: 2px solid var(--card_1, #1f1f1f); box-shadow: 0 0 0 1px var(--gray_5, rgba(255,255,255,.2)); }
input.hue { margin-top: 8px; height: 14px; }
input.hue::-webkit-slider-runnable-track { height: 12px; border-radius: 6px;
  background: linear-gradient(to right, #f00, #ff0, #0f0, #0ff, #00f, #f0f, #f00); }
input.hue::-webkit-slider-thumb { margin-top: -1px; background: #fff; border: 0; box-shadow: 0 0 0 1px rgba(0,0,0,.4), 0 1px 3px rgba(0,0,0,.4); }
.srow { display: flex; justify-content: space-between; margin: 8px 0 3px; font-size: 12.5px; }
.srow output { color: var(--text_5, rgba(255,255,255,.6)); font-variant-numeric: tabular-nums; }
.sdesc { font-size: 10.5px; color: var(--text_5, rgba(255,255,255,.6)); margin-top: 1px; }
.fonts { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; }
.fonts button { padding: 6px 4px; text-align: center; font-size: 12px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
                background: var(--control_7, rgba(255,255,255,.06)); }
.fonts button:hover { background: var(--control_8, rgba(255,255,255,.1)); }
.fonts button.on { box-shadow: inset 0 0 0 2px var(--brand_1, #e55f2e); }
.actions { display: flex; gap: 6px; align-items: center; margin-top: 14px; }
.actions .grow { flex: 1; }
.btn { height: 30px; padding: 0 14px; display: flex; align-items: center; font-size: 12.5px;
       background: var(--control_7, rgba(255,255,255,.06)); }
.btn:hover { background: var(--control_8, rgba(255,255,255,.1)); }
.btn.primary { background: var(--brand_1, #e55f2e); color: var(--bg_1, #111); font-weight: 600; }
.btn.primary:hover { filter: brightness(1.08); }
.btn.danger { padding: 0 10px; color: var(--function_7, #f54242); background: transparent; }
.btn.danger:hover, .btn.danger.armed { background: var(--function_7, #f54242); color: #fff; }
.err { margin-top: 8px; font-size: 11px; color: var(--function_7, #f54242); }
`;

  // little schematics of each layout (sidebar / content)
  const LAYOUT_PICS = {
    default: '<rect x="4" y="4" width="16" height="30" rx="3" fill="currentColor" opacity=".35"/><rect x="23" y="4" width="37" height="30" rx="3" fill="currentColor" opacity=".18"/>',
    native: '<rect x="0" y="0" width="18" height="38" fill="currentColor" opacity=".22"/><rect x="18" y="0" width="1" height="38" fill="currentColor" opacity=".5"/><rect x="3" y="9" width="2" height="5" rx="1" fill="var(--brand_1,#e55f2e)"/><rect x="6" y="10" width="9" height="3" rx="1" fill="currentColor" opacity=".8"/><rect x="6" y="17" width="9" height="3" rx="1" fill="currentColor" opacity=".45"/><rect x="22" y="4" width="38" height="30" rx="3" fill="currentColor" opacity=".18"/>',
    'compact-rail': '<rect x="0" y="0" width="8" height="38" fill="currentColor" opacity=".22"/><rect x="8" y="0" width="1" height="38" fill="currentColor" opacity=".5"/><rect x="2" y="8" width="4" height="4" rx="1" fill="var(--brand_1,#e55f2e)"/><rect x="2" y="15" width="4" height="4" rx="1" fill="currentColor" opacity=".6"/><rect x="2" y="22" width="4" height="4" rx="1" fill="currentColor" opacity=".6"/><rect x="12" y="4" width="48" height="30" rx="3" fill="currentColor" opacity=".18"/>',
    'top-tabs': '<rect x="0" y="0" width="64" height="9" fill="currentColor" opacity=".22"/><rect x="0" y="9" width="64" height="1" fill="currentColor" opacity=".5"/><rect x="5" y="3" width="8" height="3" rx="1" fill="currentColor" opacity=".8"/><rect x="5" y="7" width="8" height="1.5" fill="var(--brand_1,#e55f2e)"/><rect x="16" y="3" width="8" height="3" rx="1" fill="currentColor" opacity=".45"/><rect x="27" y="3" width="8" height="3" rx="1" fill="currentColor" opacity=".45"/><rect x="4" y="13" width="56" height="22" rx="3" fill="currentColor" opacity=".18"/>',
    custom: '<rect x="4" y="4" width="56" height="30" rx="3" fill="none" stroke="currentColor" stroke-dasharray="3 2" opacity=".5"/><path d="M28 19h8M32 15v8" stroke="currentColor" opacity=".7"/>',
  };

  // ---- colour maths ----------------------------------------------------
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const hex2rgb = (h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16));
  const rgb2hex = (c) => '#' + c.map((v) => Math.round(clamp(v, 0, 255)).toString(16).padStart(2, '0')).join('');
  const mix = (a, b, t) => { const x = hex2rgb(a), y = hex2rgb(b); return rgb2hex(x.map((v, i) => v + (y[i] - v) * t)); };
  const rgba = (h, a) => `rgba(${hex2rgb(h).join(', ')}, ${+a.toFixed(3)})`;
  const lum = (h) => {
    const [r, g, b] = hex2rgb(h).map((v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const hex2hsv = (hex) => {
    const [r, g, b] = hex2rgb(hex).map((v) => v / 255);
    const mx = Math.max(r, g, b), d = mx - Math.min(r, g, b);
    let h = 0;
    if (d) {
      h = mx === r ? ((g - b) / d) % 6 : mx === g ? (b - r) / d + 2 : (r - g) / d + 4;
      h *= 60; if (h < 0) h += 360;
    }
    return { h, s: mx ? d / mx : 0, v: mx };
  };
  const hsv2hex = ({ h, s, v }) => {
    const f = (n) => { const k = (n + h / 60) % 6; return v - v * s * Math.max(0, Math.min(k, 4 - k, 1)); };
    return rgb2hex([f(5), f(3), f(1)].map((x) => x * 255));
  };
  const isHex = (v) => /^#[0-9a-f]{6}$/i.test(v);
  const toHex = (c) => {  // any CSS colour -> #rrggbb
    c = String(c || '').trim();
    if (isHex(c)) return c.toLowerCase();
    if (/^#[0-9a-f]{3}$/i.test(c)) return '#' + [...c.slice(1)].map((x) => x + x).join('').toLowerCase();
    const i = document.createElement('i');
    i.style.color = c; document.documentElement.appendChild(i);
    const m = getComputedStyle(i).color.match(/[\d.]+/g); i.remove();
    return m ? rgb2hex(m.slice(0, 3).map(Number)) : '#808080';
  };

  // Four colours + three sliders -> Keychron's dark-mode tokens. At the
  // default sliders a near-black background and white text reproduce
  // Keychron's own steps (#1F1F1F -> #2B2B2B -> #333 -> #3B3B3B -> #4E4E4E).
  // Keychron's text all inherits the body's font (its --font_family token is
  // unused), so a font is set on everything except the two icon fonts.
  const KEYCHRON_FONT = '-apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, "Helvetica Neue", Arial, "Noto Sans", sans-serif';
  const fontCss = (font) => `
/* font */
body, body *:not(.iconfont):not([class^="picon-"]):not([class*=" picon-"]) {
  font-family: ${font ? `"${font}", ${KEYCHRON_FONT}` : KEYCHRON_FONT} !important;
}
`;

  // forceFont: the live preview always sets one, so "Default" can override
  // the font of the theme being edited
  function themeCss(p, sel, forceFont) {
    const t = p.tint / 100 * 0.22;                     // accent mixed into surfaces
    const bg = mix(p.bg, p.accent, t * 0.5), card = mix(p.surface, p.accent, t);
    const k = 0.35 + p.contrast / 100 * 1.3;          // 50 -> Keychron's spacing
    const step = (x) => mix(card, p.text, Math.min(0.9, x * k));
    const m = p.muted / 100, tx = p.text, ac = p.accent;
    const dark = mix(ac, p.bg, 0.35), light = mix(ac, '#ffffff', 0.55);
    return `${sel} {
  /* surfaces */
  --bg_1: ${bg};
  --card_1: ${card};
  --control_11: ${card};
  --control_6: ${step(0.054)};
  --card_4: ${step(0.09)};
  --card_3: ${step(0.125)};
  --control_14: ${step(0.21)};
  --card_2: ${rgba(tx, 0.06)};

  /* accent */
  --brand_1: ${ac};
  --text_1: ${ac};
  --control_1: ${ac};
  --brand_2: ${dark};
  --control_15: ${rgba(ac, 0.14)};
  --shadow_3: 0.0938rem 0.0938rem 0.125rem 0 ${light} inset,
              -0.1875rem -0.1875rem 0.5rem 0 ${dark} inset,
              0.125rem 0.125rem 0.25rem 0 rgba(0, 0, 0, 0.30),
              0.25rem 0.25rem 0.75rem 0 rgba(0, 0, 0, 0.25);

  /* text */
  --text_2: ${tx};
  --text_4: ${tx};
  --gray_1: ${tx};
  --control_9: ${tx};
  --text_5: ${rgba(tx, m)};
  --text_9: ${rgba(tx, m)};
  --gray_7: ${rgba(tx, m)};
  --text_6: ${rgba(tx, m * 0.67)};
  --text_7: ${rgba(tx, m * 0.5)};
  --text_8: ${rgba(tx, m * 0.33)};
  --gray_2: ${rgba(tx, 0.8)};
  --gray_9: ${rgba(tx, 0.3)};

  /* lines, hovers, inactive controls (white-on-dark in Keychron's own theme) */
  --gray_5: ${rgba(tx, 0.1)};
  --gray_6: ${rgba(tx, 0.04)};
  --control_7: ${rgba(tx, 0.06)};
  --control_8: ${rgba(tx, 0.1)};
  --control_3: ${rgba(tx, 0.3)};
  --control_4: ${rgba(tx, 0.3)};
  --control_5: ${rgba(tx, 0.2)};
}
${p.font || forceFont ? fontCss(p.font) : ''}`;
  }

  // ---- state -------------------------------------------------------------
  let host = null, root = null, panel = null, state = null, anchorRight = 0;
  let view = 'main', ed = null, picking = null, hsv = {}, dropPreviewOnTheme = false, armTimer = 0;
  const COLORS = [['bg', 'Background'], ['surface', 'Surface', 'Sidebar, cards'], ['accent', 'Accent'], ['text', 'Text']];
  const SLIDERS = [
    ['contrast', 'Surface contrast', 0, 100, 'How far panels and keys stand out', (v) => v],
    ['tint', 'Accent tint', 0, 100, 'Colour the surfaces with the accent', (v) => v],
    ['muted', 'Secondary text', 30, 90, 'Brightness of hints and labels', (v) => v + '%'],
  ];

  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const api = () => (window.pywebview && window.pywebview.api) || {};
  const $ = (sel) => root.querySelector(sel);

  // ---- main view -----------------------------------------------------------
  function renderMain() {
    const themes = state.themes.map((t, i) => {
      const c = t.colors;
      return `<div class="tw"><button class="tile ${t.id === state.theme ? 'on' : ''}" data-k="theme" data-i="${i}" title="${esc(t.name)}">
        <div class="pic sw" style="background:${c.bg}">
          <div class="card" style="background:${c.card}"></div>
          <div class="line" style="top:9px;width:30%;background:${c.text}"></div>
          <div class="line" style="top:16px;width:20%;background:${c.text};opacity:.45"></div>
          <div class="dot" style="background:${c.accent}"></div>
        </div><div class="name">${esc(t.name)}</div></button>
        <button class="edit mdl" data-act="edit" data-i="${i}" title="${t.params ? 'Edit' : 'Customize (makes a copy)'}">&#xE70F;</button></div>`;
    }).join('') + `<button class="tile new" data-act="new" title="Create a theme">
        <div class="pic"><span class="mdl">&#xE710;</span></div><div class="name">New theme</div></button>`;
    const layouts = state.layouts.map((l, i) => `
      <button class="tile ${l.id === state.layout ? 'on' : ''}" data-k="layout" data-i="${i}" title="${esc(l.name)}">
        <div class="pic ly"><svg viewBox="0 0 64 38" preserveAspectRatio="none">${LAYOUT_PICS[l.pic] || LAYOUT_PICS.custom}</svg></div>
        <div class="name">${esc(l.name)}</div></button>`).join('');
    const sizes = state.sizes.map((s, i) => `
      <button class="${s.id === state.ui_size ? 'on' : ''}" data-k="ui_size" data-i="${i}" title="${esc(s.title)}">${esc(s.short)}</button>`).join('');
    panel.innerHTML = `
      <div class="label">Theme</div><div class="grid themes">${themes}</div>
      <div class="label">Layout</div><div class="grid layouts">${layouts}</div>
      <div class="label">UI size</div><div class="seg">${sizes}</div>
      <hr>
      <button class="row ${state.app_feel ? 'on' : ''}" data-k="app_feel">
        <div class="txt"><div class="t1">App feel</div><div class="t2">Arrow cursor, no text selection or tours</div></div>
        <div class="switch"></div></button>
      ${keychronSection()}
      <div class="links"><button data-open="themes">Open themes folder</button><button data-open="layouts">Open layouts folder</button></div>
      <div class="ver">${esc(versions())}</div>`;
  }

  // which saved Keychron version to use (offline copies, kept per version)
  function keychronSection() {
    const k = state.keychron;
    if (!k) return '';
    if (!k.versions.length) {
      return `<div class="label">Keychron version</div>
        <div class="sdesc">An offline copy of Keychron's launcher is saved the first time it loads with internet.</div>`;
    }
    const opt = (id, i, title, sub, on) => `<button class="opt ${on ? 'on' : ''}" data-k="pin" data-i="${i}">
        <span class="dot"></span><span class="otxt">${esc(title)}<span class="osub">${esc(sub)}</span></span></button>`;
    const latest = k.versions[0];
    const rows = [opt(null, -1, 'Always the latest', latest.label ? `now ${latest.label}` : '', !k.pin)]
      .concat(k.versions.map((v, i) => opt(v.id, i, v.label ? `Keep ${v.label}` : `Keep version of ${v.date}`,
        v.latest ? 'current' : `saved ${v.date}`, k.pin === v.id)));
    return `<div class="label">Keychron version</div><div class="opts">${rows.join('')}</div>
      <div class="sdesc">If a Keychron update breaks something, keep an older version. Switching reloads the
        launcher (click Connect again). Offline copy saved ${esc(k.saved || '')}.</div>`;
  }

  // this app's version, and Keychron's (its sidebar says "Launcher - V1.5.3")
  function versions() {
    const m = (document.querySelector('.aside-container > .version')?.textContent || '').match(/\d+(\.\d+)+/);
    return `App ${state.version || '?'}` + (m ? ` · Keychron Launcher ${m[0]}` : '');
  }

  function choose(btn) {
    const k = btn.dataset.k;
    if (btn.dataset.open) { api().open_folder && api().open_folder(btn.dataset.open); close(true); return; }
    if (!k) return;
    const i = +btn.dataset.i;
    if (k === 'pin') {
      const id = i < 0 ? null : state.keychron.versions[i].id;
      if (id !== state.keychron.pin) api().keychron_version && api().keychron_version(id);
      return;
    }
    const value = k === 'theme' ? state.themes[i].id : k === 'layout' ? state.layouts[i].id
      : k === 'ui_size' ? state.sizes[i].id : !state.app_feel;
    state[k] = value;  // instant feedback; Python confirms with update()
    renderMain();
    root.querySelector(`[data-k="${k}"]${k === 'app_feel' ? '' : `[data-i="${i}"]`}`)?.focus({ preventScroll: true });
    api().appearance && api().appearance(k, value);
  }

  // ---- theme editor --------------------------------------------------------
  function seedFrom(t) {
    if (t && t.params) return { ...t.params };
    const c = (t && t.colors) || {};
    return { bg: toHex(c.bg || '#111111'), surface: toHex(c.card || '#1f1f1f'), accent: toHex(c.accent || '#e55f2e'),
             text: toHex(c.text || '#ffffff'), contrast: 50, tint: 0, muted: 60, font: '' };
  }

  function openEditor(i) {  // i: a theme to edit, or undefined for a new one
    const t = i === undefined ? null : state.themes[i];
    const base = t || state.themes.find((x) => x.id === state.theme) || state.themes[0];
    ed = { ...seedFrom(base),
           file: t && t.params ? t.id : null,
           name: t ? (t.params ? t.name : `${t.name} custom`) : 'My theme' };
    hsv = {}; picking = null; view = 'editor';
    renderEditor(); preview();
    $('input.name').focus(); $('input.name').select();
  }

  function renderEditor() {
    const starts = state.themes.map((t, i) => `<button class="start" data-act="seed" data-i="${i}" title="${esc(t.name)}"
        style="background: linear-gradient(135deg, ${t.colors.bg} 0 50%, ${t.colors.accent} 50% 100%)"></button>`).join('');
    const colors = COLORS.map(([key, label, sub]) => `
      <div class="crow">
        <button class="chip" data-act="pick" data-c="${key}" title="Pick a colour"></button>
        <div class="cname">${label}${sub ? `<div class="sdesc">${sub}</div>` : ''}<div class="hint" data-hint="${key}"></div></div>
        <input class="txt hex" data-c="${key}" maxlength="7" spellcheck="false">
      </div>
      <div class="picker" data-c="${key}" hidden><div class="sv"><div class="knob"></div></div>
        <input type="range" class="hue" min="0" max="360" step="1"></div>`).join('');
    const sliders = SLIDERS.map(([key, label, lo, hi, desc, fmt]) => `
      <div class="srow"><span>${label}</span><output data-o="${key}">${fmt(ed[key])}</output></div>
      <input type="range" data-s="${key}" min="${lo}" max="${hi}" step="1" value="${ed[key]}">
      <div class="sdesc">${desc}</div>`).join('');
    const fonts = state.fonts.map((f) => `<button data-act="font" data-f="${esc(f)}" class="${f === ed.font ? 'on' : ''}"
        style="font-family:${f ? `'${esc(f)}', ` : ''}'Segoe UI', sans-serif">${f ? esc(f) : 'Default'}</button>`).join('');
    panel.innerHTML = `
      <div class="head"><button class="iconbtn mdl" data-act="cancel" title="Back (discard changes)">&#xE72B;</button>
        <div class="title">${ed.file ? 'Edit theme' : 'New theme'}</div></div>
      <input class="txt name" maxlength="40" spellcheck="false" placeholder="Theme name" value="${esc(ed.name)}">
      <div class="label">Start from</div><div class="starts">${starts}</div>
      <div class="label">Colours</div>${colors}
      <div class="label">Adjust</div>${sliders}
      <div class="label">Font</div><div class="fonts">${fonts}</div>
      <div class="actions">
        ${ed.file ? '<button class="btn danger" data-act="delete" title="Delete this theme">Delete</button>' : ''}
        <div class="grow"></div>
        <button class="btn" data-act="cancel">Cancel</button>
        <button class="btn primary" data-act="save">Save</button></div>
      <div class="err" hidden></div>`;
    COLORS.forEach(([key]) => syncColor(key));
  }

  // update one colour's chip, hex field, picker and hints (no re-render, so
  // drags and typing aren't interrupted)
  function syncColor(key, fromInput) {
    const v = ed[key];
    root.querySelector(`.chip[data-c="${key}"]`).style.background = v;
    const inp = root.querySelector(`input.hex[data-c="${key}"]`);
    if (!fromInput) inp.value = v;
    if (picking === key) {
      const h = hsv[key] || (hsv[key] = hex2hsv(v));
      const pk = root.querySelector(`.picker[data-c="${key}"]`);
      pk.querySelector('.sv').style.backgroundColor = hsv2hex({ h: h.h, s: 1, v: 1 });
      const kn = pk.querySelector('.knob');
      kn.style.left = h.s * 100 + '%'; kn.style.top = (1 - h.v) * 100 + '%'; kn.style.background = v;
      pk.querySelector('.hue').value = Math.round(h.h);
    }
    // readability hints
    const set = (k, msg) => { const el = root.querySelector(`[data-hint="${k}"]`); if (el) el.textContent = msg || ''; };
    const worst = Math.min(ratio(ed.text, ed.bg), ratio(ed.text, ed.surface));
    set('text', worst < 4.5 ? `Low contrast (${worst.toFixed(1)}:1), may be hard to read` : '');
    set('accent', ratio(ed.accent, ed.bg) < 2.2 ? 'Hard to see on the background' : '');
  }

  function setColor(key, hex, fromInput) {
    ed[key] = hex.toLowerCase();
    if (!fromPicker) hsv[key] = hex2hsv(ed[key]);
    syncColor(key, fromInput);
    COLORS.forEach(([k]) => k !== key && syncColor(k));  // hints depend on the others
    preview();
  }
  let fromPicker = false;

  function togglePicker(key) {
    picking = picking === key ? null : key;
    root.querySelectorAll('.picker').forEach((p) => { p.hidden = p.dataset.c !== picking; });
    root.querySelectorAll('.chip').forEach((c) => c.classList.toggle('open', c.dataset.c === picking));
    if (picking) { hsv[key] = hex2hsv(ed[key]); syncColor(key); }
  }

  function svDrag(e) {
    const sv = e.target.closest('.sv');
    if (!sv || !picking) return;
    const key = picking;
    const move = (ev) => {
      const r = sv.getBoundingClientRect();
      const h = hsv[key];
      h.s = clamp((ev.clientX - r.left) / r.width, 0, 1);
      h.v = clamp(1 - (ev.clientY - r.top) / r.height, 0, 1);
      fromPicker = true; setColor(key, hsv2hex(h)); fromPicker = false;
    };
    sv.setPointerCapture(e.pointerId);
    move(e);
    sv.onpointermove = move;
    sv.onpointerup = sv.onpointercancel = () => { sv.onpointermove = sv.onpointerup = null; };
    e.preventDefault();
  }

  let rafId = 0;
  function preview() {  // live, on top of whatever theme is active
    if (rafId) return;
    rafId = requestAnimationFrame(() => {
      rafId = 0;
      if (!ed) return;
      let s = document.getElementById('kt-theme-preview');
      if (!s) { s = document.createElement('style'); s.id = 'kt-theme-preview'; }
      (document.head || document.documentElement).appendChild(s);
      // :root:root out-ranks the saved themes' html:root.dark-theme
      s.textContent = themeCss(ed, 'html:root:root.dark-theme', true);
      KT.report && KT.report();  // title bar + icon follow along
    });
  }
  function removePreview() {
    const s = document.getElementById('kt-theme-preview');
    if (s) { s.remove(); KT.report && KT.report(); }
  }
  // after a save, drop the preview the moment the saved theme is applied
  const origSetTheme = KT.setTheme;
  if (origSetTheme) {
    KT.setTheme = (c) => { origSetTheme(c); if (dropPreviewOnTheme) { dropPreviewOnTheme = false; removePreview(); } };
  }

  function params() {
    return { bg: ed.bg, surface: ed.surface, accent: ed.accent, text: ed.text,
             contrast: ed.contrast, tint: ed.tint, muted: ed.muted, font: ed.font };
  }

  function leaveEditor() {
    ed = null; picking = null; view = 'main';
    removePreview();
    if (panel) renderMain();
  }

  function showError(msg) { const e = $('.err'); if (e) { e.textContent = msg; e.hidden = false; } }

  function editorClick(b) {
    const act = b.dataset.act;
    if (act === 'pick') togglePicker(b.dataset.c);
    else if (act === 'seed') {
      const keep = { file: ed.file, name: ed.name };
      ed = { ...seedFrom(state.themes[+b.dataset.i]), ...keep };
      hsv = {}; const p = picking; picking = null; renderEditor(); if (p) togglePicker(p); preview();
    } else if (act === 'font') {
      ed.font = b.dataset.f;
      root.querySelectorAll('.fonts button').forEach((x) => x.classList.toggle('on', x === b));
      preview();
    } else if (act === 'cancel') leaveEditor();
    else if (act === 'save') {
      const save = api().save_theme;
      if (!save) { showError('Not connected to the app.'); return; }
      ed.name = ($('input.name').value || '').trim() || 'My theme';
      dropPreviewOnTheme = true;
      save(ed.name, params(), themeCss(ed, 'html:root.dark-theme'), ed.file).then((file) => {
        if (!file) { dropPreviewOnTheme = false; showError('Could not save the theme.'); return; }
        ed = null; picking = null; view = 'main';
        if (panel) renderMain();
        // normally the saved theme has already replaced the preview
        setTimeout(() => { if (dropPreviewOnTheme) { dropPreviewOnTheme = false; removePreview(); } }, 1500);
      });
    } else if (act === 'delete') {
      if (!b.classList.contains('armed')) {
        b.classList.add('armed'); b.textContent = 'Delete?';
        clearTimeout(armTimer);
        armTimer = setTimeout(() => { b.classList.remove('armed'); b.textContent = 'Delete'; }, 3000);
        return;
      }
      const file = ed.file;
      api().delete_theme && api().delete_theme(file);
      leaveEditor();
    }
  }

  function editorInput(e) {
    const t = e.target;
    if (t.classList.contains('name')) ed.name = t.value;
    else if (t.classList.contains('hex')) {
      let v = t.value.trim(); if (v && v[0] !== '#') v = '#' + v;
      if (isHex(v)) setColor(t.dataset.c, v, true);
    } else if (t.classList.contains('hue')) {
      const key = t.closest('.picker').dataset.c;
      hsv[key].h = +t.value;
      fromPicker = true; setColor(key, hsv2hex(hsv[key])); fromPicker = false;
    } else if (t.dataset.s) {
      const key = t.dataset.s;
      ed[key] = +t.value;
      const s = SLIDERS.find((x) => x[0] === key);
      root.querySelector(`[data-o="${key}"]`).textContent = s[5](ed[key]);
      preview();
    }
  }

  // ---- open / close ----------------------------------------------------------
  function render() {
    if (!panel || !state) return;
    view === 'editor' ? renderEditor() : renderMain();
  }

  function onKey(e) {
    if (e.key !== 'Escape') return;
    e.preventDefault(); e.stopPropagation();
    if (view === 'editor') { picking ? togglePicker(picking) : leaveEditor(); }
    else close(true);
  }
  function onOutside(e) {
    // while editing, clicking around the page is how you preview it
    if (host && view !== 'editor' && !e.composedPath().includes(host)) close(true);
  }

  function open(s, rightPx) {
    state = s;
    anchorRight = rightPx || 0;
    if (!host) {
      host = document.createElement('kt-flyout');
      root = host.attachShadow({ mode: 'open' });
      root.innerHTML = `<style>${CSS}</style><div class="panel" role="dialog" aria-label="Appearance"></div>`;
      panel = $('.panel');
      root.addEventListener('click', (e) => {
        const b = e.target.closest('button');
        if (!b) return;
        if (view === 'editor') editorClick(b);
        else if (b.dataset.act === 'edit') openEditor(+b.dataset.i);
        else if (b.dataset.act === 'new') openEditor();
        else choose(b);
      });
      root.addEventListener('input', (e) => view === 'editor' && editorInput(e));
      root.addEventListener('pointerdown', (e) => view === 'editor' && svDrag(e));
      // typing in the editor must not reach Keychron's keyboard shortcuts
      ['keydown', 'keyup', 'keypress'].forEach((t) => host.addEventListener(t, (e) => e.stopPropagation()));
    }
    // device pixels from Python -> CSS pixels (DPI and page zoom)
    host.style.right = Math.max(4, Math.round(anchorRight / (window.devicePixelRatio || 1))) + 'px';
    view = 'main'; ed = null;
    document.documentElement.appendChild(host);
    renderMain();
    window.addEventListener('keydown', onKey, true);
    window.addEventListener('mousedown', onOutside, true);
  }

  // hard: always close (Esc in the menu, the palette button, hiding the
  // window). Soft (title-bar clicks, switching apps) leaves an open editor be.
  function close(hard) {
    if (!host || !host.isConnected) return;
    if (view === 'editor' && !hard) return;
    if (view === 'editor') leaveEditor();
    host.remove();
    window.removeEventListener('keydown', onKey, true);
    window.removeEventListener('mousedown', onOutside, true);
  }

  KT.flyout = {
    toggle: (s, rightPx) => (host && host.isConnected ? close(true) : open(s, rightPx)),
    update: (s) => { state = s; if (host && host.isConnected && view === 'main') renderMain(); },
    close,
    isOpen: () => !!(host && host.isConnected),
    isEditing: () => view === 'editor',
    themeCss,  // for tests and tinkering
  };
})();
