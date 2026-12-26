'use strict';
// ── split panes: a tab is a group of panes. The input line lives in the pane you're using; the others show theirs. ──
const panesOf = g => [...tabs.values()].filter(t => t.g === g);
const movers = () => [$('answer'), document.querySelector('footer'), $('hints')];
const park = () => { $('park').append(...movers(), $('jump')); };
const KIDS = s => [...s.children].filter(c => !c.classList.contains('divider'));

function newGroup(o) {
  const g = { root: el('div', 'group'), name: o.name || '', color: o.color || '', active: null, head: el('div', 'tab') };
  g.label = el('span', '', g.name || 'shell'); Object.defineProperty(g.head, 'tab', { get: () => g.active }); g.head.g = g;
  const x = el('button', '', '×'); x.title = 'Close tab'; x.onclick = e => { e.stopPropagation(); closeGroup(g); };
  g.head.append(g.label, x);
  g.head.onmousedown = e => { if (!g.active || e.target.closest('input')) return; if (e.button === 1) { e.preventDefault(); closeGroup(g); } else if (e.button === 0) { show(g.active); dragging = g.head; } };
  g.head.onmouseup = e => { if (e.button === 2 && g.active) popup(e.clientX, e.clientY, tabMenu(g.active)); }; g.head.ondblclick = () => g.active && rename(g.active);
  $('terms').append(g.root);
  return g;
}
function closeGroup(g) { for (const t of panesOf(g)) closeTab(t); }
function divider(dir) {
  const d = el('div', 'divider s-' + dir);
  d.onmousedown = e => {
    e.preventDefault(); const a = d.previousElementSibling, b = d.nextElementSibling, k = dir === 'row' ? ['clientX', 'width'] : ['clientY', 'height'], from = e[k[0]];
    for (const c of KIDS(d.parentElement)) c.style.flex = c.getBoundingClientRect()[k[1]] + ' 1 0px';
    const x = a.getBoundingClientRect()[k[1]], y = b.getBoundingClientRect()[k[1]];
    drag(m => { const by = Math.max(80 - x, Math.min(y - 80, m[k[0]] - from)); a.style.flex = x + by + ' 1 0px'; b.style.flex = y - by + ' 1 0px'; }, saveTabs);
  };
  d.ondblclick = () => { for (const c of KIDS(d.parentElement)) c.style.flex = ''; saveTabs(); };
  return d;
}
function drag(move, end) {
  const up = () => { removeEventListener('mousemove', on, true); removeEventListener('mouseup', up, true); document.body.classList.remove('dragging'); if (end) end(); }, on = m => m.buttons & 1 ? move(m) : up();
  document.body.classList.add('dragging'); addEventListener('mousemove', on, true); addEventListener('mouseup', up, true);
}
// Moving a pane in the page resets its scroll position: put it back.
function steady(g, f) { const l = panesOf(g).map(t => [t, t.scroll.scrollTop, atEnd(t)]); f(); for (const [t, y, end] of l) { if (end) toEnd(t); else t.scroll.scrollTop = y; } }
function splitPane(t, dir) {
  if (!t || setOpen) return; unzoom(t.g); const slot = el('div', 'pane');
  steady(t.g, () => {
    let p = t.pane.parentElement;
    if (!(p.classList.contains('split') && p.dataset.dir === dir)) { const s = el('div', 'split s-' + dir); s.dataset.dir = dir; s.style.flex = t.pane.style.flex; t.pane.style.flex = ''; t.pane.replaceWith(s); s.append(t.pane); p = s; }
    t.pane.after(divider(dir), slot); for (const c of KIDS(p)) c.style.flex = '';
  });
  openTab(null, { g: t.g, slot, cwd: t.place.cwd });
}
function unsplit(pane) {
  const p = pane.parentElement, d = [pane.previousElementSibling, pane.nextElementSibling].find(x => x && x.classList.contains('divider')); if (d) d.remove(); pane.remove();
  if (p && p.classList.contains('split')) { const k = KIDS(p); if (k.length === 1) { k[0].style.flex = p.style.flex; p.replaceWith(k[0]); } }
}
function unzoom(g) { g.root.classList.remove('zoomed'); for (const p of g.root.querySelectorAll('.big')) p.classList.remove('big'); }
function zoomPane() { if (!cur) return; const g = cur.g, on = !g.root.classList.contains('zoomed'); unzoom(g); if (on && panesOf(g).length > 1) { g.root.classList.add('zoomed'); cur.pane.classList.add('big'); } size(cur); }
function goPane(dir) {
  if (!cur || setOpen) return; const a = cur.pane.getBoundingClientRect(), mid = r => [r.left + r.width / 2, r.top + r.height / 2], m = mid(a);
  const l = panesOf(cur.g).filter(t => t !== cur).map(t => [t, t.pane.getBoundingClientRect()]).filter(([, r]) => ({ left: r.right <= a.left + 9, right: r.left >= a.right - 9, up: r.bottom <= a.top + 9, down: r.top >= a.bottom - 9 })[dir]);
  l.sort((x, y) => Math.hypot(mid(x[1])[0] - m[0], mid(x[1])[1] - m[1]) - Math.hypot(mid(y[1])[0] - m[0], mid(y[1])[1] - m[1])); if (l.length) show(l[0][0]);
}
const ago = ms => ms < 6e4 ? Math.floor(ms / 1000) + ' s' : ms < 36e5 ? Math.floor(ms / 6e4) + ' min' : Math.floor(ms / 36e5) + ' h ' + Math.floor(ms % 36e5 / 6e4) + ' min';
function drawStill(t) {                    // the input line of a pane you're not using
  if (t === cur || !t.still) return;
  const was = t.still.hidden, ready = t.state === 'prompt', run = t.state === 'busy' && t.run;
  t.still.hidden = !(t.secret || t.inBox && !fullScreen(t) && (ready || run)); t.still.classList.toggle('needs', !!t.secret); t.still.classList.toggle('runs', !t.secret && !ready);
  if (t.secret) t.still.replaceChildren('Waiting for your password: click here, then type it');
  else if (run) t.still.replaceChildren(`Running: ${run.command.split('\n')[0]} · ${ago(Date.now() - run.at)}`);
  else t.still.replaceChildren(...promptParts(t), t.draft || '');
  if (was !== t.still.hidden) size(t); else layout(t);
}
// saving and restoring a tab's layout
const treeOf = n => {
  if (!n) return null; if (!n.classList.contains('split')) return n.t && !n.t.agent && n.t.place.cwd ? { cwd: n.t.place.cwd } : null;
  const l = KIDS(n).map(c => [treeOf(c), parseFloat(c.style.flexGrow) || 1]).filter(x => x[0]); return l.length > 1 ? { dir: n.dataset.dir, kids: l.map(x => x[0]), sizes: l.map(x => x[1]) } : l.length ? l[0][0] : null;
};
function openLayout(o) {
  const g = newGroup(o), slots = [], build = n => {
    if (!n || !Array.isArray(n.kids)) { const s = el('div', 'pane'); slots.push([s, n && n.cwd]); return s; }
    const dir = n.dir === 'col' ? 'col' : 'row', s = el('div', 'split s-' + dir); s.dataset.dir = dir; n.kids.slice(0, 8).forEach((k, i) => { const c = build(k); if (i) s.append(divider(dir)); if (n.sizes && n.sizes[i] > 0) c.style.flex = Number(n.sizes[i]) + ' 1 0px'; s.append(c); }); return s;
  };
  g.root.append(build(o.layout)); const next = () => { const s = slots.shift(); if (s) openTab(null, { g, slot: s[0], cwd: s[1], restored: true, done: next }); else if (o.done) o.done(); }; next();
}
