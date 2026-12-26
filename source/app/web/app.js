'use strict';
const $ = id => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
const tabs = new Map();          // id -> tab
let bridge, cur = null, prefs = {}, found = [];
let THEME = { background: '#000000', foreground: '#d9dce3', cursor: '#d97757', selectionBackground: '#3c4658' };

// ── tabs ────────────────────────────────────────────────────────────────────────────────────────────────────────
// A tab is either "box" (blocks and conversation in one scroll, commands typed in the box below) or a plain terminal
// (agents, shells other than bash, and /classic), where the terminal fills the tab and the shell shows its own prompt.
function openTab(agent, o = {}) {
  if (o.layout) return openLayout(o);
  const pane = el('div', 'pane'), wrap = el('div', 'terms'), still = el('div', 'still'), g = o.g || newGroup(o); still.hidden = true; pane.append(wrap, still);
  if (o.slot) { pane.style.flex = o.slot.style.flex; o.slot.replaceWith(pane); } else g.root.append(pane);
  const box = el('div', 'term'), scroll = el('div', 'scroll'), feed = el('div', 'feed'), live = el('div', 'live idle'), screen = el('div', 'screen');
  live.append(screen); feed.append(live); scroll.append(feed); box.append(scroll); wrap.append(box);
  const term = new Terminal({ allowProposedApi: true, ...termLook() });
  const fit = new FitAddon.FitAddon();
  screen.style.height = Math.max(100, pane.clientHeight - 60) + 'px';
  term.loadAddon(fit); term.open(screen); fit.fit();
  const t = { pane, wrap, still, g, head: g.head, label: g.label, log: [], chat: null, session: null, term, fit, box, scroll, feed, live, screen, agent, blocks: [], state: 'busy', typed: false, line: '', names: new Set(), turns: [], open: false,
    history: [], attached: new Set(), draft: '', lock: null, place: {}, model: agent ? agent.key : (cur ? cur.model : prefs.model), title: agent ? agent.provider : 'shell', first: o.run || '', plan: false, ag: null, project: o.project || '' };
  pane.t = t; for (const k of ['name', 'color']) Object.defineProperty(t, k, { get: () => g[k], set: v => { g[k] = v; } });
  bridge.openTab(JSON.stringify({ cols: term.cols, rows: term.rows, from: opt('newDir') === 'same' ? cur && cur.id : null, cwd: o.cwd || '', agent, classic: o.classic || opt('classic') }), r => {
    r = JSON.parse(r);
    if (r.error) { term.dispose(); if (panesOf(g).length) unsplit(pane); else { g.root.remove(); g.head.remove(); } showError(r.error); if (o.done) o.done(); return; }
    t.id = r.id; t.nonce = r.nonce; t.inBox = r.box; box.classList.toggle('raw', !r.box);
    tabs.set(t.id, t);
    pane.addEventListener('mousedown', () => { if (cur !== t && !setOpen) show(t); }, true); pane.addEventListener('mouseenter', () => { if (opt('focusMouse') && cur && cur !== t && cur.g === g && !document.querySelector('.dragging') && mayFocus()) show(t); });
    if (t.head.isConnected) ; else if (cur && cur.head && opt('newPlace') === 'next' && !o.restored) cur.head.after(t.head); else $('tabs').append(t.head);
    tint(t); wire(t); show(t); if (agent) agentPlace(t); if (o.done) o.done();
    t.watch = new ResizeObserver(() => requestAnimationFrame(() => { if (!tabs.has(t.id)) return; layout(t); const s = pane.clientWidth + 'x' + pane.clientHeight; if (s !== t.was) { t.was = s; if (t === cur) refresh(); size(t); } })); t.watch.observe(feed); t.watch.observe(pane);
    if (o.chat) bringBack(t, o.chat);
    for (const b of (early.get(t.id) || [])) feed_(t, b);
    early.delete(t.id);
  });
}
function closeTab(t) { if (t.dead) return drop(t); t.closing = true; bridge.closeTab(t.id); }
function drop(t) {
  const g = t.g, mates = panesOf(g).filter(o => o !== t), list = heads().map(h => h.tab).filter(Boolean), i = list.indexOf(g.active), n = mates[0] || list[i + 1] || list[i - 1];
  agentClose(t); if (!t.agent && t.place.cwd) closed.push({ cwd: t.place.cwd, name: mates.length ? '' : t.name, color: mates.length ? '' : t.color }); saveTabs();
  if (t === cur) park();
  tabs.delete(t.id); if (t.watch) t.watch.disconnect(); t.term.dispose(); if (mates.length) { unzoom(g); steady(g, () => unsplit(t.pane)); if (g.active === t) { g.active = mates[0]; title(g.active, g.active.auto || g.active.title); } } else { g.root.remove(); t.head.remove(); }
  if (cur === t) { cur = null; if (n) { if (setOpen) cur = n; else show(n); } else openTab(); }
  dot();
}
const early = new Map();         // output that arrives before openTab has answered

let dragging = null;
function show(t) {
  if (setOpen) leaveSettings();
  const was = cur !== t ? cur : null; if (was) was.draft = $('ask').value;
  if (cur !== t) $('ask').value = t.draft;
  cur = t; t.unseen = false; const g = t.g; g.active = t;
  if (g.root.classList.contains('zoomed') && !t.pane.classList.contains('big')) { unzoom(g); g.root.classList.add('zoomed'); t.pane.classList.add('big'); }
  for (const o of tabs.values()) { const on = o.g === g; o.box.classList.toggle('on', on); o.g.root.classList.toggle('on', on); o.pane.classList.toggle('active', o === t); }
  g.root.classList.toggle('several', panesOf(g).length > 1); if (document.querySelector('footer').parentElement !== t.pane) { t.pane.append(...movers()); t.wrap.append($('jump')); if (vim.mode !== 'insert') vim.mode = 'insert'; }
  t.still.hidden = true; if (was && tabs.has(was.id)) drawStill(was); title(t, t.auto || t.title);
  for (const h of heads()) h.classList.toggle('on', h === t.head);
  dot(t);
  pickModel(t.model); drawAnswer(); refresh(); for (const o of panesOf(g)) size(o); focusRight(); if (was) panelsSoon();
}
const fullScreen = t => t.inBox && t.term.buffer.active.type === 'alternate';
// Don't take the keyboard away from a menu, the settings or a command being edited.
const mayFocus = () => !setOpen && !pal && !document.querySelector('.popup') && !(document.activeElement && document.activeElement.closest('.tool,.tab,#settings,#side,#view') && /^(INPUT|TEXTAREA)$/.test(document.activeElement.tagName));
const focusRight = () => { if (cur && !setOpen) cur.inBox && cur.state === 'prompt' ? $('ask').focus() : cur.term.focus(); };
function size(t) {
  if (setOpen || !t.box.classList.contains('on')) return;
  const end = atEnd(t);
  layout(t);
  t.screen.style.height = t.inBox && !fullScreen(t) ? Math.max(100, room(t) - 16) + 'px' : '';
  if (fullScreen(t)) t.live.style.height = '';         // first make room, then measure: the program asks for its size only once
  t.fit.fit(); grow(t); if (end) toEnd(t);
}
// The input follows the last block down the window and stops at the bottom edge, where the blocks start to scroll.
const room = t => t.pane.clientHeight - (t === cur ? document.querySelector('footer').offsetHeight + ($('answer').offsetHeight || 0) : t.still.offsetHeight);
function layout(t = cur) {
  if (!t || setOpen || !t.box.classList.contains('on')) return;
  const flows = t.inBox && !fullScreen(t) && opt('inputAt') !== 'bottom', end = atEnd(t);
  t.wrap.style.flex = flows ? '0 0 ' + Math.min(room(t), t.feed.offsetHeight + 1) + 'px' : '1 1 0';
  if (t !== cur) { if (end) toEnd(t); return; }
  $('hints').hidden = !flows; $('hints').classList.toggle('show', opt('hints') && flows && !t.blocks.length && !t.turns.length && t.state !== 'busy');
  if (end) toEnd(t);
  drawJump(t);
}
// Where the scroll sits when you follow what's new. With the input at the top the newest thing is the top one: show it, down to its last line.
function endOf(t) {
  const s = t.scroll, most = s.scrollHeight - s.clientHeight; if (!t.inBox || fullScreen(t) || opt('inputAt') !== 'top') return most;
  let n = t.pending ? t.pending.el : t.state === 'busy' ? t.live : t.feed.lastElementChild; while (n && !n.offsetHeight) n = n.previousElementSibling;
  return n ? Math.max(0, Math.min(most, Math.ceil(n.getBoundingClientRect().bottom - t.feed.getBoundingClientRect().top - s.clientHeight))) : 0;
}
const atEnd = t => opt('inputAt') === 'top' && t.inBox ? Math.abs(endOf(t) - t.scroll.scrollTop) < 60 : endOf(t) - t.scroll.scrollTop < 60;
const toEnd = t => { t.scroll.scrollTop = endOf(t); };
function drawJump(t) { $('jump').hidden = !(t.inBox && opt('jump') && !fullScreen(t) && !atEnd(t)); $('jump').textContent = (t.scroll.scrollTop > endOf(t) ? '↑' : '↓') + ' Newest'; }
// The running program's terminal is as tall as what it has printed so far.
function grow(t) {
  if (!t.inBox || t.state !== 'busy') return;
  const b = t.term.buffer.active, cell = t.screen.clientHeight / t.term.rows, used = b.baseY ? t.term.rows : Math.max(t.used || 1, b.cursorY + 1);
  t.used = used; t.live.style.height = fullScreen(t) ? '' : Math.ceil(used * cell) + 'px';
}
function title(t, s) { t.auto = s; if (t.g.active && t.g.active !== t) return; s = t.project ? s + ' · ' + base(t.project) + (t.agent && t.agent.provider !== 'claude' ? ' · Not managed' : '') : s; t.label.textContent = t.name || s; t.head.title = s; }
// A program that hides what you type and shows something like "Password:" waits for one. Then it's said on its pane, and the input box sends nothing.
function secretLook(t) {
  const b = t.term.buffer.active, line = b.getLine(b.baseY + b.cursorY), on = !!(t.hush && t.state !== 'prompt' && line && /[:?>]\s*$/.test(line.translateToString(true)));
  if (on === !!t.secret) return; t.secret = on;
  if (on && (t.g !== cur.g || !document.hasFocus()) && opt('notifySecret')) bridge.notify('A password is needed', t.run && t.run.command || t.title);
  if (t === cur) { refresh(); if (on && !box.value && mayFocus()) t.term.focus(); } else drawStill(t);
  dot(t);
}
function feed_(t, b64) {
  const s = atob(b64), a = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) a[i] = s.charCodeAt(i);
  const end = t.inBox && atEnd(t); if (t.tail || s.includes('://')) findServers(t, s);
  t.term.write(a, () => { bridge.ack(t.id, a.length); if (t.hush) secretLook(t); if (t.inBox) { grow(t); background(t); if (end) toEnd(t); } });
}
function wire(t) {
  const { term } = t;
  term.onData(d => { if (t.state === 'prompt' && !t.inBox) { if (sentence(t, d)) return; t.typed = d !== '\x03' && d !== '\x0c'; } bridge.write(t.id, d); });
  term.onBinary(d => bridge.writeBinary(t.id, d));
  term.onResize(() => bridge.resize(t.id, term.cols, term.rows));
  term.attachCustomKeyEventHandler(e => {
    if (e.type !== 'keydown') return true;
    if (e.key === '#' && !e.ctrlKey && !e.altKey && t.state === 'prompt' && !t.inBox && !t.typed) { e.preventDefault(); $('ask').focus(); return false; }
    return !shortcut(e, true);
  });
  term.onBell(() => { if (opt('bell')) bridge.beep(); });
  t.scroll.addEventListener('scroll', () => { if (t === cur) drawJump(t); });
  term.parser.registerOscHandler(133, data => { const p = data.split(';'); if (p[p.length - 1] === 'k=' + t.nonce) (t.inBox ? boxMark : mark)(t, p); return true; });
  term.buffer.onBufferChange(() => { t.box.classList.toggle('full', fullScreen(t)); if (t === cur) refresh(); else drawStill(t); size(t); if (t === cur) focusRight(); });
  t.feed.addEventListener('mouseup', () => { if (t.inBox && t.state === 'prompt' && getSelection().isCollapsed) $('ask').focus(); });
}

// ── box tabs: every finished command becomes a block in the scroll ──────────────────────────────────────────────
// Marks from shell/integration.bash and .zsh: B ready for a command, C it starts (on a clean screen), D it ended, Q bash wants more.
function boxMark(t, p) {
  const buf = t.term.buffer.active;
  if (p[0] === 'N') t.names = new Set(atob(p[1]).split('\n'));
  else if (p[0] === 'B') {
    if (t.state === 'prompt') return;                  // zsh prints its prompt again when the size changes: nothing new
    t.state = 'prompt'; t.live.classList.add('idle');
    bridge.place(t.id, r => { t.place = JSON.parse(r); saveTabs(); if (t.state === 'prompt') title(t, t.place.cwd.split('/').pop() || '/'); if (t === cur) { refresh(); panelsSoon(); } else drawStill(t); });
    if (t === cur) { refresh(); if (mayFocus() && !$('model').matches(':focus')) $('ask').focus(); }
    else drawStill(t);
    if (t.first) { const c = t.first; t.first = ''; runCommand(t, c); }
  } else if (p[0] === 'C') {
    if (t.state === 'busy') return;                    // several pasted lines run as one block
    t.run = addBlock(t, t.sent || ''); t.sent = null; t.state = 'busy'; t.used = 1; t.bg = null;
    t.feed.append(t.live); t.live.classList.remove('idle'); toEnd(t);
    title(t, t.run.command.split('\n')[0].slice(0, 60) || t.title);
    if (t === cur) { refresh(); if (mayFocus()) t.term.focus(); } else drawStill(t);
  } else if (p[0] === 'D') {
    let b = t.run; t.run = null;
    const y = buf.baseY + buf.cursorY, upTo = y + (buf.cursorX ? 1 : 0);
    if (!b) {                                          // no C: the shell's first words, or a line bash refused
      const out = t.sent ? read(t, t.done ? t.done.line : 0, upTo, t.doneX).replace(t.sent, '').trim() : read(t, 0, upTo);
      if (t.sent) { b = addBlock(t, t.sent); b.pre.textContent = out; } else if (!t.done && out) { b = addBlock(t, ''); b.pre.append(...paint(t, upTo)); }
      t.sent = null;
    } else b.pre.append(...paint(t, upTo));
    t.venv = (p[2] || '').slice(2); t.done = t.term.registerMarker(0); t.doneX = buf.cursorX; t.bg = null; t.cancelled = false; t.state = 'between';
    if (b) endBlock(t, b, Number(p[1]));
  } else if (p[0] === 'Q' && t.sent) {                 // an open quote or bracket: nothing has run, give the text back
    const text = t.sent; t.sent = null; t.cancelled = true; bridge.write(t.id, '\x03');
    t.draft = text; t.lock = 'cmd'; if (t === cur) { $('ask').value = text; }
    note(t, 'That command isn’t finished: a quote or bracket is still open.');
  }
}
function promptParts(t) {
  const p = t.place, out = [], who = opt('promptWho'), dir = opt('promptDir');
  if (t.venv) out.push(el('span', 'p-env', `(${t.venv}) `));
  if (who) out.push(el('span', 'p-who', p.who || '')); if (who && dir) out.push(':'); if (dir) out.push(el('span', 'p-dir', p.short || '~'));
  if (p.branch && opt('promptGit')) out.push(el('span', 'p-git', ` (${p.branch})`));
  out.push('$ '); return out;
}
function addBlock(t, command) {
  const b = { command, el: el('div', 'block running'), pre: el('pre', 'out'), at: Date.now() };
  const head = el('div', 'head');
  b.info = el('span', 'info'); b.acts = el('span', 'acts2');
  const line = el('pre', 'command'); line.append(...promptParts(t), command);
  const side = el('span', 'side'); side.append(b.info, b.acts); head.append(side, line);
  if (command) b.el.append(head);
  b.el.append(b.pre); t.feed.append(b.el, t.live);
  while (t.feed.children.length > 400) t.feed.firstChild.remove();
  return b;
}
function endBlock(t, b, code) {
  if (/^(clear|reset)$/.test(b.command.trim())) return clearFeed(t);
  b.exit = code; b.bad = code !== 0 && code !== 130;
  const secs = (Date.now() - b.at) / 1000;
  if (opt('notifyLong') && secs >= opt('notifySecs') && b.command && (t !== cur || !document.hasFocus())) { bridge.notify(b.bad ? 'Command failed' : 'Command finished', b.command); t.unseen = true; t.failed = b.bad; dot(t); }
  b.el.classList.remove('running'); b.el.classList.toggle('bad', b.bad);
  b.info.textContent = [b.bad ? 'exit ' + code : '', secs >= 1 ? (secs < 60 ? secs.toFixed(1) + ' s' : Math.floor(secs / 60) + ' min ' + Math.round(secs % 60) + ' s') : ''].filter(Boolean).join(' · ');
  const btn = (text, tip, fn) => { const x = el('button', '', text); x.title = tip; x.onclick = () => fn(x); b.acts.append(x); };
  if (b.bad) {
    btn('Explain', 'Sends this command and its output to the AI', () => about(t, b, 'Explain why this failed.'));
    btn('Fix', 'Sends this command and its output to the AI', () => about(t, b, 'Fix this: give the corrected command.'));
  }
  b.pick = on => { on ? t.attached.add(b) : t.attached.delete(b); b.el.classList.toggle('picked', on); refresh(); };
  btn('Attach', 'Send this command and its output with your next question', () => { b.pick(!t.attached.has(b)); $('ask').focus(); });
  btn('Again', 'Puts the command back in the box', () => fill(b.command, 'cmd'));
  btn('Copy', 'Copy the output', () => bridge.copy(b.pre.textContent));
  t.blocks.push(b); if (t.blocks.length > 400) t.blocks.shift();
}
function clearFeed(t) { t.turns = t.ask ? t.turns : []; for (const c of [...t.feed.children]) if (c !== t.live && !(t.ask && t.answer && c === t.answer.el)) c.remove(); t.blocks = []; t.attached.clear(); if (t === cur) refresh(); }
// Something in the background printed while the shell was waiting: show it instead of losing it.
function background(t) {
  if (t.state !== 'prompt' || t.sent || t.cancelled || !t.done || t.done.isDisposed) return;
  const buf = t.term.buffer.active, text = read(t, t.done.line, buf.baseY + buf.cursorY + (buf.cursorX ? 1 : 0), t.doneX);
  if (!text) return;
  if (!t.bg) { t.bg = el('pre', 'out note'); t.feed.append(t.bg, t.live); }
  t.bg.textContent = text;
}
function note(t, text) { if (t.inBox) { t.feed.append(el('p', 'note', text), t.live); toEnd(t); } else showError(text); }

const color = n => n < 16 ? `var(--c${n})` : n > 231 ? `rgb(${Array(3).fill((n - 232) * 10 + 8)})` : `rgb(${[36, 6, 1].map(d => Math.floor((n - 16) / d) % 6).map(v => v && v * 40 + 55)})`;
const rgb = n => '#' + n.toString(16).padStart(6, '0');
// The terminal's first `upTo` lines as text with its colours. Wrapped lines are joined, so they follow the window's width.
function paint(t, upTo) {
  const buf = t.term.buffer.normal, cell = buf.getNullCell(), out = []; let run = '', css = '';
  const flush = () => { if (run) { if (css) { const s = el('span', '', run); s.style.cssText = css; out.push(s); } else out.push(document.createTextNode(run)); run = ''; } };
  while (upTo > 0 && !(buf.getLine(upTo - 1) || { translateToString: () => '' }).translateToString(true).trim()) upTo--;
  for (let y = 0; y < upTo; y++) {
    const line = buf.getLine(y); if (!line) break;
    const next = buf.getLine(y + 1), wraps = next && next.isWrapped; let end = line.length;
    if (!wraps) while (end > 0 && line.getCell(end - 1, cell) && !cell.getChars().trim() && cell.isBgDefault() && !cell.isInverse()) end--;
    for (let x = 0; x < end; x++) {
      line.getCell(x, cell); if (!cell.getWidth()) continue;          // second half of a wide character
      let c = '';
      if (!cell.isAttributeDefault()) {
        let fg = cell.isFgDefault() ? '' : cell.isFgRGB() ? rgb(cell.getFgColor()) : color(cell.getFgColor());
        let bg = cell.isBgDefault() ? '' : cell.isBgRGB() ? rgb(cell.getBgColor()) : color(cell.getBgColor());
        if (cell.isInverse()) [fg, bg] = [bg || 'var(--bg)', fg || 'var(--text)'];
        c = (fg && `color:${fg};`) + (bg && `background:${bg};`) + (cell.isBold() ? 'font-weight:700;' : '') + (cell.isDim() ? 'opacity:.65;' : '')
          + (cell.isItalic() ? 'font-style:italic;' : '') + (cell.isUnderline() ? 'text-decoration:underline;' : '');
      }
      if (c !== css) { flush(); css = c; }
      run += cell.getChars() || ' ';
    }
    if (!wraps && y < upTo - 1) run += '\n';
  }
  flush(); return out;
}

// ── plain tabs: marks around the shell's own prompt ─────────────────────────────────────────────────────────────
function mark(t, p) {
  const buf = t.term.buffer.active, here = () => t.term.registerMarker(0);
  if (p[0] === 'N') t.names = new Set(atob(p[1]).split('\n'));
  else if (p[0] === 'A') t.at = here();
  else if (p[0] === 'B') { t.state = 'prompt'; t.typed = false; t.line = ''; t.input = { mark: here(), x: buf.cursorX }; if (cur === t) refreshInsert(); }
  else if (p[0] === 'C' && t.input && t.state === 'prompt') {      // several pasted lines run as one block
    const start = t.input.mark.line, end = buf.baseY + buf.cursorY;
    t.state = 'busy';
    t.block = { at: t.at, from: here(), command: p[1].startsWith('c=') ? new TextDecoder().decode(Uint8Array.from(atob(p[1].slice(2)), c => c.charCodeAt(0))).trim() : read(t, start, end, t.input.x) };      // zsh says what the command is: it breaks long lines itself
    title(t, t.block.command.split('\n')[0].slice(0, 60) || t.title);
    if (cur === t) refreshInsert();
  } else if (p[0] === 'D') {
    const b = t.block; t.block = null;
    bridge.cwd(t.id, d => { if (t.state !== 'busy' || !t.block) title(t, d.split('/').pop() || '/'); });
    if (!b || !b.command) return;
    b.exit = Number(p[1]); b.to = here(); b.lastX = buf.cursorX;
    t.blocks.push(b); if (t.blocks.length > 500) t.blocks.shift();
    decorate(t, b);
  }
}
function read(t, from, to, x = 0) {
  const buf = t.term.buffer.normal; let out = '';
  if (from < 0) return '';
  for (let i = from; i < to; i++) {
    const line = buf.getLine(i); if (!line) break;
    const next = buf.getLine(i + 1), wraps = next && next.isWrapped;
    out += line.translateToString(!wraps, i === from ? x : 0) + (wraps ? '' : '\n');
  }
  return out.trim();
}
const outputOf = (t, b) => b.pre ? b.pre.textContent : read(t, Math.max(0, b.from.line), b.to.line + (b.lastX ? 1 : 0));
function decorate(t, b) {
  if (!b.at || b.at.isDisposed) return;
  const bad = b.exit !== 0 && b.exit !== 130;       // 130: you pressed Ctrl+C
  const bar = t.term.registerDecoration({ marker: b.at, width: 1, height: Math.max(1, b.to.line - b.at.line) });
  if (bar) bar.onRender(e => e.classList.add('mark', ...(bad ? ['bad'] : [])));
  const acts = t.term.registerDecoration({ marker: b.at, anchor: 'right', width: 34, layer: 'top' });
  if (acts) acts.onRender(e => {
    if (e.dataset.done) return;
    e.dataset.done = 1; e.classList.add('acts'); if (bad) e.classList.add('bad');
    const btn = (text, tip, fn) => { const x = el('button', '', text); x.title = tip; x.onmousedown = v => { v.preventDefault(); v.stopPropagation(); }; x.onclick = v => { v.stopPropagation(); fn(); }; e.append(x); };
    if (bad) {
      e.append(el('span', 'code', 'exit ' + b.exit));
      btn('Explain', 'Sends this command and its output to the AI', () => about(t, b, 'Explain why this failed.'));
      btn('Fix', 'Sends this command and its output to the AI', () => about(t, b, 'Fix this: give the corrected command.'));
    }
    btn('Copy', 'Copy the output', () => bridge.copy(outputOf(t, b)));
  });
}
const packed = (t, b) => ({ command: b.command, output: outputOf(t, b), exit: b.exit });
function about(t, b, question) { b.asked = true; ask(question, { blocks: [packed(t, b)] }); refresh(); }

// ── sentence or command? Typing a sentence at the prompt moves it down into the conversation ──────────────────────
// Keeps track of what has been typed on this line; anything but plain typing (Tab, arrows, a paste) makes it unknown.
function sentence(t, d) {
  if (!opt('autoChat') || t.line === null) { if (d === '\x03' || d === '\x15') t.line = ''; return false; }
  const enter = d === '\r';
  if (d === '\x7f') t.line = t.line.slice(0, -1);
  else if (d === '\x03' || d === '\x15') t.line = '';
  else if (!enter && (d < ' ' || [...d].length !== 1)) t.line = null;
  if (!enter && d !== ' ' || !t.line) { if (t.line !== null && d >= ' ' && d !== '\x7f') t.line += d; return false; }
  if (!isSentence(t, t.line, enter)) { t.line += enter ? '' : d; return false; }
  bridge.write(t.id, '\x05\x15');                          // take it off the prompt: it never runs
  t.moved = true; t.typed = false;
  $('ask').value = t.line + (enter ? '' : ' '); t.line = '';
  $('ask').focus();
  if (enter && !t.ask) submit();
  return true;
}
function backToPrompt() {                                    // Esc: it was a command after all
  const t = cur, text = $('ask').value.trim();
  if (t && t.moved && text && t.state === 'prompt') { $('ask').value = ''; insert(text); t.line = null; }
  if (t) { t.moved = false; t.term.focus(); }
}

// ── asking ──────────────────────────────────────────────────────────────────────────────────────────────────────
function modelOf(key) { const i = (key || '').indexOf(':'); return i < 0 ? null : { provider: key.slice(0, i), model: key.slice(i + 1), key }; }
function ask(question, context = {}) {
  if (cur && agentful(cur)) return agentAsk(question, context);
  const t = cur, m = modelOf(t && t.model);
  if (!t || !question.trim()) return;
  if (!m) return showError('Pick a model first.');
  if (t.ask) return;                                   // one question at a time per tab
  const history = t.history.slice();
  t.history.push({ role: 'user', text: question });
  t.answer = { who: m, question, text: '', error: '', busy: true };
  t.turns.push(t.answer); if (t.turns.length > 50) t.turns.shift();
  t.open = true; t.moved = false;
  if (t.inBox) { t.answer.el = el('div', 'turnbox'); t.feed.append(t.answer.el); if (t.state !== 'busy') t.feed.append(t.live); toEnd(t); }
  t.ask = -1; if (t.inBox) drawInFeed(t, t.answer); drawAnswer(); refresh();
  bridge.cwd(t.id, cwd => bridge.ask(JSON.stringify({ ...m, question, history, context: { ...context, cwd } }), id => {
    t.ask = id;
    if (t.stopSoon) { t.stopSoon = false; bridge.stopAsk(id); }
    for (const [kind, text] of (earlyAi.get(id) || [])) onAi(id, kind, text);
    earlyAi.delete(id);
  }));
}
const earlyAi = new Map();
function onAi(id, kind, text) {
  const t = [...tabs.values()].find(x => x.ask === id);
  if (!t) { if (!earlyAi.has(id)) earlyAi.set(id, []); earlyAi.get(id).push([kind, text]); return; }
  const a = t.answer;
  if (!a) { if (kind === 'done') { t.ask = null; t.history.pop(); if (t === cur) drawAnswer(); } return; }   // closed while answering
  if (kind === 'text') a.text += text;
  else if (kind === 'error') a.error = text;
  else {
    a.busy = false; t.ask = null;
    if (text === 'stopped') a.error = 'Stopped.';
    else if (!a.text && !a.error) a.error = 'The model gave no answer.';
    if (a.text) t.history.push({ role: 'assistant', text: a.text }); else t.history.pop();
  }
  if (t.inBox) drawInFeed(t, a);
  if (kind === 'done' && t.inBox) { t.log.push(a); saveChat(t); }
  if (t === cur) drawAnswer();
}
function drawInFeed(t, a) { const end = atEnd(t); a.el.replaceChildren(drawTurn(a)); if (end) toEnd(t); if (t === cur) refreshInsert(); }
function split(text) {           // plain text and ``` blocks; an unfinished block counts as one while it streams
  return text.replace(/<think>[\s\S]*?(<\/think>|$)/g, '').split(/^```/m).map((s, i) => i % 2 ? { lang: /^[^\n]*/.exec(s)[0].trim().toLowerCase(), code: s.replace(/^[^\n]*\n?/, '').trimEnd() } : { text: s.trim() }).filter(p => p.code || p.text);
}
const RISKY = [[/\brm\s+(-\w*\s+)*-\w*[rf]/, 'deletes files'], [/\b(mkfs|wipefs|fdisk|parted)\b|\bdd\b.*\bof=/, 'can erase a disk'], [/(curl|wget)[^\n|]*\|\s*(sudo\s+)?(ba|z)?sh/, 'runs a script from the internet'],
  [/\bfind\b.*-delete|\bshred\b|\btruncate\b/, 'deletes files'], [/\bgit\s+(reset\s+--hard|clean\s+-\w*f|push\s+.*(-f\b|--force))/, 'discards work in git'], [/\bsudo\b/, 'runs as administrator']];
function drawAnswer() {
  const t = cur, a = t && t.answer, box = $('text'), open = !!(t && !t.inBox && t.open && t.turns.length);
  $('answer').hidden = !open;
  if (open) {
    const down = box.scrollHeight - box.scrollTop - box.clientHeight < 40 || t.turns.length !== t.drawn;
    t.drawn = t.turns.length;
    box.replaceChildren(...t.turns.map(drawTurn));
    if (down) box.scrollTop = box.scrollHeight;
    refreshInsert();
  }
  refresh(); requestAnimationFrame(() => { if (cur) size(cur); });
}
function drawTurn(a) {
  const turn = el('div', 'turn');
  if (a.question) turn.append(el('p', 'you', a.question));
  turn.append(el('div', 'who', a.who.provider + (a.who.model ? ' · ' + a.who.model : '')));
  turn.append(...drawText(a.text, a.busy));
  if (a.busy && !a.text) turn.append(el('p', '', 'Thinking…'));
  if (a.error) turn.append(el('p', 'err', a.error));
  return turn;
}
function canInsert(t, code) { return t.state === 'prompt' && !t.agent && (t.term.modes.bracketedPasteMode || !code.includes('\n')); }
function refreshInsert() {
  for (const b of document.querySelectorAll('[data-insert]')) b.disabled = !cur || !cur.inBox && cur.state !== 'prompt';
}
// Types a suggestion at the prompt, never Enter: control characters are removed, and several lines only go in as one paste.
function insert(code) {
  if (cur.inBox) return fill(code, 'cmd');
  const t = cur, safe = code.replace(/\r\n?/g, '\n').replace(/[\x00-\x08\x0b-\x1f\x7f-\x9f]/g, '').trim();
  if (!canInsert(t, safe)) return showError(t.state === 'prompt' ? 'This shell can’t take several lines safely. Use Copy.' : 'Wait until the running command is done.');
  if (t.typed) bridge.write(t.id, '\x05\x15');         // clear what was typed there
  t.typed = true;
  if (t.term.modes.bracketedPasteMode) bridge.write(t.id, '\x1b[200~' + safe + '\x1b[201~'); else bridge.write(t.id, safe);
  t.term.focus();
}
function showError(text) {
  if (!cur) return alert(text);
  if (cur.inBox) return note(cur, text);
  if (cur.answer && !cur.answer.busy) cur.answer.error = text;
  else if (!cur.answer) cur.turns.push(cur.answer = { who: { provider: 'Claude Terminal', model: '' }, question: '', text: '', error: text, busy: false });
  cur.open = true; drawAnswer();
}
function stop() { if (!cur || !cur.ask) return; if (cur.ask === 'agent') { if (cur.ag) bridge.agentStop(cur.ag.id); else cur.stopSoon = true; } else if (cur.ask === -1) cur.stopSoon = true; else bridge.stopAsk(cur.ask); }

// ── models ──────────────────────────────────────────────────────────────────────────────────────────────────────
function pickModel(key) {
  const s = $('model'); s.replaceChildren();
  for (const p of found.filter(p => !p.own)) {
    const g = document.createElement('optgroup'); g.label = p.label + (p.note ? ' (' + p.note + ')' : '');
    const names = p.models.concat((prefs.extra || []).filter(k => k.startsWith(p.provider + ':')).map(k => k.slice(p.provider.length + 1)).filter(n => !p.models.includes(n)));
    for (const m of names) { const o = new Option(`${p.label}: ${m}`, p.provider + ':' + m); o.disabled = !!p.note && !(p.provider === 'ollama' && m); g.append(o); }
    if (p.note !== 'not installed') g.append(new Option(`${p.label}: other model…`, '+' + p.provider));
    s.append(g);
  }
  if (!found.length) s.append(new Option('Looking for models…', ''));
  if (key) s.value = key;
  if (s.selectedIndex < 0 || !s.value) { const o = [...s.options].find(x => !x.disabled && x.value && x.value[0] !== '+'); if (o) s.value = o.value; }
  if (cur && s.value && s.value[0] !== '+') cur.model = s.value;
  
}
$('model').onchange = () => {
  const v = $('model').value;
  const set = key => { cur.model = prefs.model = key; save(); pickModel(key); $('ask').focus(); };
  if (v[0] !== '+') return set(v);
  bridge.askModelName(v.slice(1), n => { if (!n) return pickModel(cur.model); prefs.extra = [...new Set([...(prefs.extra || []), v.slice(1) + ':' + n])]; set(v.slice(1) + ':' + n); });
};
const save = () => bridge.saveSettings(JSON.stringify(prefs));

// ── keys and buttons ────────────────────────────────────────────────────────────────────────────────────────────
document.addEventListener('keydown', e => {
  if (e.target.closest('.screen')) return;
  if (pal || document.querySelector('.popup')) return;
  if (shortcut(e, !!e.target.closest('#side,#view'))) return;
  if (setOpen && e.key === 'Escape') return closeSettings();
  if (!setOpen && cur && cur.inBox && e.target === document.body && e.key.length === 1 && !e.ctrlKey && !e.altKey && !e.metaKey) $('ask').focus();   // typing always lands in the box
});
$('new').onclick = () => openTab();
$('more').onclick = () => under($('more'), newMenu());
$('me').onclick = () => under($('me'), meMenu(), true);
$('jump').onclick = () => cur && toEnd(cur);
$('setq').oninput = () => drawSettings();
document.querySelector('header').addEventListener('mouseup', e => { if (e.button === 2 && !e.target.closest('.tab')) popup(e.clientX, e.clientY, [act('newTab'), { ...act('reopen'), off: !closed.length }, null, { text: 'Change the header bar', run: () => openSettings('header') }, { text: opt('vertical') ? 'Tabs along the top' : 'Tabs down the side', run: () => put('vertical', !opt('vertical')) }, act('settings')]); });
document.addEventListener('mousemove', e => {                 // drag a tab to its new place
  if (!dragging) return; if (!(e.buttons & 1)) { dragging = null; return; }
  const h = document.elementFromPoint(e.clientX, e.clientY), o = h && h.closest('.tab'); if (!o || o === dragging) return;
  const l = heads(); if (l.indexOf(o) > l.indexOf(dragging)) o.after(dragging); else o.before(dragging); saveTabs();
});
document.addEventListener('mouseup', () => { dragging = null; });
document.addEventListener('contextmenu', e => e.preventDefault());
$('terms').addEventListener('mouseup', e => {
  if (!cur || fullScreen(cur)) return;
  if (e.button === 2) { if (opt('rightClick') === 'paste') pasteIn(); else popup(e.clientX, e.clientY, feedMenu(e)); }
  else if (e.button === 0 && opt('copySelect')) setTimeout(copySel, 10);
});
for (const b of document.querySelectorAll('[data-w]')) b.onclick = () => bridge.windowDo(b.dataset.w);
$('drag').onmousedown = e => { if (!info.mac) e.preventDefault(); if (e.button === 0 && e.detail === 1) bridge.windowDo('move'); };
$('drag').ondblclick = () => bridge.windowDo('max');
function edges() {                                           // without a system title bar, the window's edges are ours too
  $('win').hidden = opt('frame'); if (opt('frame')) return;
  for (const s of ['n', 's', 'e', 'w', 'ne', 'nw', 'se', 'sw']) { const d = el('div', 'edge ' + s); d.onmousedown = e => { e.preventDefault(); bridge.windowDo('size-' + s); }; document.body.append(d); }
}

// ── command palette (Ctrl+Shift+P) ──────────────────────────────────────────────────────────────────────────────
let pal = null;
// A list to choose from, in the same place as the palette. more(text): extra lines for what you typed. left(): closed without choosing.
function openList(title, all, more, left) { pal = { at: 0, all, more, left }; $('palette').hidden = false; $('pq').placeholder = title; $('pq').value = ''; drawPalette(); $('pq').focus(); }
function openPalette() {
  if (!cur) return;
  const it = (text, hint, run) => ({ text, hint, run }), t = cur;
  pal = { at: 0, all: [...ACTIONS.filter(a => a.id !== 'palette' && a.id !== 'approve').map(a => it(a.name, keyOf(a.id), a.run)), it('New conversation', '/new', () => slash(t, 'new', '')), it('Plan only, on or off', '/plan', () => slash(t, 'plan', '')),
    ...opt('saved').map(s => it(s.name, 'saved command', () => useSaved(s))), ...PAGES.map(([id, name]) => it('Settings: ' + name, '', () => openSettings(id))), ...Object.keys(THEMES).map(k => it('Theme: ' + THEMES[k][0], '', () => put('theme', k))),
    it('Claude Code in its own tab', '/cli', () => startAgent('')), it('Rename tab', '', () => rename(t)), it('Help', '/help', () => slash(t, 'help', '')),
    ...[...$('model').options].filter(o => !o.disabled && o.value && o.value[0] !== '+').map(o => it('Use ' + o.text, 'model', () => slash(t, 'model', o.value)))] };
  $('palette').hidden = false; $('pq').placeholder = 'Search actions, models and earlier commands'; $('pq').value = ''; drawPalette(); $('pq').focus();
}
function closePalette(chosen = false) { const p = pal; pal = null; $('palette').hidden = true; focusRight(); if (p && p.left && chosen !== true) p.left(); }
function drawPalette() {
  const words = $('pq').value.toLowerCase().split(/\s+/).filter(Boolean), fits = s => words.every(w => s.toLowerCase().includes(w));
  pal.now = pal.all.filter(a => fits(a.text + ' ' + a.hint));
  if (pal.more) pal.now.push(...pal.more($('pq').value.trim())); else if (words.length && cur.inBox) pal.now.push(...[...cmds].reverse().filter(fits).slice(0, 30).map(c => ({ text: c, hint: 'earlier command', run: () => fill(c, 'cmd') })));
  pal.at = Math.min(pal.at, Math.max(0, pal.now.length - 1));
  $('plist').replaceChildren(...pal.now.map((a, i) => { const r = el('div', i === pal.at ? 'on' : ''); r.append(el('span', '', a.text), el('small', '', a.hint)); r.onmousedown = e => { e.preventDefault(); pal.at = i; runPalette(); }; return r; }));
  if (!pal.now.length) $('plist').append(el('p', '', 'Nothing matches.')); else $('plist').children[pal.at].scrollIntoView({ block: 'nearest' });
}
function runPalette() { const a = pal.now[pal.at]; if (!a) return; closePalette(true); a.run(); }
$('pq').oninput = () => { pal.at = 0; drawPalette(); };
$('pq').onkeydown = e => {
  const n = pal.now.length, k = e.key;
  if (k === 'Escape') closePalette(); else if (k === 'Enter') runPalette();
  else if ((k === 'ArrowDown' || k === 'ArrowUp') && n) { pal.at = (pal.at + (k === 'ArrowUp' ? n - 1 : 1)) % n; drawPalette(); } else return;
  e.preventDefault(); e.stopPropagation();
};
$('palette').onmousedown = e => { if (e.target === $('palette')) closePalette(); };

// ── the box ─────────────────────────────────────────────────────────────────────────────────────────────────────
const box = $('ask'); box.addEventListener('scroll', () => { $('ghost').scrollTop = box.scrollTop; });
let menu = null, past = null, cmds = [];
const SLASH = { new: 'Start a new conversation', clear: 'Clear the screen', model: 'Switch model: /model sonnet', agent: 'Hand a job to the agent: /agent fix the tests', note: 'Save a note: /note call the bank',
  plan: 'Plan only: the agent looks and plans, and changes nothing until you start it', compact: 'Shorten a long conversation (Claude)', cli: 'Open Claude Code or Codex itself in a new tab', settings: 'Open the settings',
  autochat: 'Turn sentence detection on or off',
  classic: 'Turn the shell’s own prompt on or off for new tabs', help: 'What you can do here' };
const slashOf = v => { const m = /^\/([a-z]+)(?:\s+([\s\S]*))?$/.exec(v.trim()); return m && m[1] in SLASH ? { name: m[1], rest: (m[2] || '').trim() } : null; };
function modeOf(t, v) {
  if (!t || !t.inBox) return 'chat';
  const s = v.trim();
  if (slashOf(s)) return 'slash';
  if (s[0] === '!') return 'cmd';
  if (s[0] === '#') return 'chat';
  if (t.lock) return t.lock;
  if (!s) return 'cmd';
  const last = t.live.previousElementSibling;
  return opt('autoChat') && isSentence(t, s, true, !!(t.pending || last && last.classList.contains('turnbox'))) ? 'chat' : 'cmd';
}
// What goes with the next question: the blocks you attached, and the last command if it failed and you haven't asked about it.
function going(t) {
  const list = [...t.attached], last = t.blocks[t.blocks.length - 1];
  if (opt('sendFailed') && last && last.bad && !last.asked && !list.includes(last)) list.push(last);
  return list;
}
function refresh() {
  const t = cur; if (!t) return;
  const v = box.value, mode = modeOf(t, v), full = fullScreen(t), files = mode === 'chat' ? filesIn(v) : [];
  document.querySelector('footer').hidden = full;
  $('mode').textContent = { cmd: 'Command', chat: agentful(t) ? 'Agent' : 'Chat', slash: 'Slash' }[mode]; $('mode').className = 'm-' + mode + (t.lock ? ' locked' : ''); $('mode').hidden = !t.inBox;
  $('go').textContent = t.ask ? 'Stop' : mode === 'chat' ? 'Ask' : 'Run';
  $('agent').hidden = t.inBox && !agentful(t); $('agent').textContent = !t.inBox ? 'Agent' : t.plan ? 'Plan only' : opt('agentCommands') === 'allow' ? 'Runs freely' : opt('agentEdits') === 'allow' ? 'Edits freely' : 'Asks first';
  box.placeholder = t.pending ? `${keyOf('approve')} says yes, Esc says no. Or type what to do instead.` : !t.inBox ? (t.open && t.turns.length ? 'Reply. Esc goes back to the terminal.' : 'Ask here, or just type a sentence at the prompt.')
    : t.secret ? 'Waiting for your password. Click below, then type it there.' : t.state === 'busy' ? 'A command is running. You can still ask a question.' : 'Type a command, or just say what you want';
  const chips = [];
  if (t.inBox) {
    const list = mode === 'chat' ? going(t) : [...t.attached];
    for (const b of list) {
      const c = el('button', 'chip send', 'sends: ' + b.command.split('\n')[0].slice(0, 40) + '  ×'); c.title = 'Goes with your question. Click to leave it out.';
      c.onclick = () => { b.asked = true; b.pick(false); box.focus(); }; chips.push(c);
    }
    for (const f of files) chips.push(el('span', 'chip send', 'sends: ' + f));
  }
  $('prompt').hidden = !t.inBox; $('prompt').className = 'p-' + mode;
  $('prompt').replaceChildren(...(mode === 'chat' ? [el('span', 'p-ask', 'ask ')] : promptParts(t, true)));
  $('go').hidden = t.inBox && !t.ask;
  $('line').classList.toggle('long', t.inBox && (opt('promptOwnLine') || $('prompt').textContent.length * opt('fontSize') * .6 > $('line').clientWidth * .4));   // long folder: type on the next line
  $('chips').replaceChildren(...chips); $('chips').hidden = !chips.length;
  box.style.height = 'auto'; box.style.height = Math.min(box.scrollHeight, 190) + 'px';
  const hint = opt('suggest') && !(vimOn() && vim.mode !== 'insert') && t.inBox && mode === 'cmd' && !menu && v.length > 1 && !v.includes('\n') && box.selectionStart === v.length ? [...cmds].reverse().find(c => c.startsWith(v) && c !== v && !c.includes('\n')) : null;
  t.hint = hint || ''; drawInput(t, v, mode, hint);
  layout();
}
const filesIn = v => [...v.matchAll(/(?:^|\s)@((?:\\.|[^\s\\])+)/g)].map(m => m[1].replace(/\\(.)/g, '$1'));
function fill(text, lock = null) { if (!cur) return; box.value = text; cur.lock = lock; past = null; closeMenu(); refresh(); box.focus(); box.setSelectionRange(text.length, text.length); }
const cleaned = s => s.replace(/\r\n?/g, '\n').replace(/[\x00-\x08\x0b-\x1f\x7f-\x9f]/g, '');

function runCommand(t, text) {
  text = cleaned(text).trim(); if (!text) return true;
  if (t.state !== 'prompt' || t.sent) { note(t, 'Wait until the running command is done, or stop it with Ctrl+C.'); return false; }
  if (text.includes('\n') && !t.term.modes.bracketedPasteMode) { note(t, 'This shell can’t take several lines at once.'); return false; }
  t.sent = text; t.bg = null; remember(text);
  bridge.write(t.id, (t.term.modes.bracketedPasteMode ? '\x1b[200~' + text + '\x1b[201~' : text) + '\r');
  return true;
}
const remember = text => { cmds = cmds.filter(c => c !== text); cmds.push(text); };
function submit() {
  const t = cur, v = box.value; if (!t) return;
  const mode = modeOf(t, v), s = v.trim(), waits = s && panesOf(t.g).find(o => o.secret);
  if (waits) return note(t, `Nothing was sent: ${waits === t ? 'the command here' : 'the other pane'} is waiting for a password. Click there to type it. If you typed it here, clear this line.`);
  if (!s) { const b = [...t.feed.querySelectorAll('.turnbox:nth-last-child(2) [data-insert]')][0] || document.querySelector('#text .turn:last-child [data-insert]'); if (b && !b.disabled) b.click(); return; }
  if (mode === 'slash') { const c = slashOf(s); fill(''); return slash(t, c.name, c.rest); }
  if (mode === 'cmd') { if (runCommand(t, s[0] === '!' ? s.slice(1) : v)) fill(''); return; }
  if (t.pending) { fill(''); return void decide(t, false, false, s.replace(/^#\s*/, '')); }
  if (t.ask) return note(t, 'Still answering. Stop it, or wait for it to finish.');
  const q = t.inBox ? s.replace(/^#\s*/, '') : s; if (!q) return;
  const list = t.inBox ? going(t) : [], ctx = { blocks: list.map(b => packed(t, b)), files: filesIn(q) };
  for (const b of list) { b.asked = true; b.pick(false); }
  fill(''); ask(q, ctx);
}
function slash(t, name, rest) {
  if (name === 'clear') clearFeed(t);
  else if (name === 'new') { stop(); if (t.ask === 'agent') agentEnd(t, t.answer, { stopped: true }); agentClose(t); t.plan = false; forgetChat(t); t.history = []; t.turns = []; t.answer = t.ask ? t.answer : null; note(t, 'New conversation. Earlier questions are forgotten.'); }
  else if (name === 'agent') { if (!agentful(t)) startAgent(rest); else if (rest) agentAsk(rest, { blocks: [], files: filesIn(rest) }); else { t.lock = 'chat'; refresh(); box.focus(); } }
  else if (name === 'note') { if (rest) quickNote(rest); else openNote(''); }
  else if (name === 'cli') startAgent(rest);
  else if (name === 'settings') openSettings();
  else if (name === 'plan') { if (!agentful(t)) return note(t, 'Plan only needs the agent. Turn it on in Settings → Agent.'); setPlan(t, !t.plan); if (rest) agentAsk(rest, { files: filesIn(rest) }); }
  else if (name === 'compact') { if (t.ag && t.ag.provider === 'claude') agentAsk('/compact', {}, true); else note(t, 'There is no Claude conversation to shorten yet.'); }
  else if (name === 'autochat') { put('autoChat', !opt('autoChat')); note(t, opt('autoChat') ? 'Sentences are treated as chat.' : 'Everything is a command, unless you press Ctrl+I or start with #.'); }
  else if (name === 'classic') { put('classic', !opt('classic')); note(t, opt('classic') ? 'New tabs use the shell’s own prompt.' : 'New tabs use this box.'); }
  else if (name === 'help') note(t, Object.entries(SLASH).map(([k, d]) => `/${k}   ${d}`).join('\n') + '\n\n!  always a command      #  always chat      @file  send a file with your question\nTab  complete      →  take the grey suggestion      ↑ ↓  earlier commands      Ctrl+R  search them\nCtrl+I  switch Command/Chat      Shift+Enter  new line      Ctrl+C  stop or clear');
  else if (name === 'model') {
    const all = [...$('model').options].filter(o => !o.disabled && o.value && o.value[0] !== '+').map(o => o.value), hit = all.find(k => k === rest || k.split(':').slice(1).join(':') === rest) || all.find(k => rest && k.includes(rest));
    if (hit) { cur.model = prefs.model = hit; save(); pickModel(hit); note(t, 'Now using ' + hit); } else note(t, 'Models: ' + all.join(', '));
  }
}
function setPlan(t, on) { t.plan = on; if (t.ag) bridge.agentSet(t.ag.id, 'plan', on ? 'on' : 'off'); refresh(); note(t, on ? 'Plan only: the agent changes nothing until you press Start on its plan.' : 'The agent can work again. It asks first, unless your settings say otherwise.'); }
function permMenu() {
  const t = cur, set = (c, e) => () => { if (t.plan) setPlan(t, false); put('agentCommands', c); put('agentEdits', e); }, c = opt('agentCommands'), e = opt('agentEdits');
  under($('agent'), [{ text: 'Plan only', hint: 'this tab', on: t.plan, run: () => setPlan(t, true) }, { text: 'Ask first', on: !t.plan && c === 'ask' && e === 'ask', run: set('ask', 'ask') }, { text: 'Change files freely, ask for commands', on: !t.plan && c === 'ask' && e === 'allow', run: set('ask', 'allow') },
    { text: 'Run commands and change files freely', hint: 'risky', on: !t.plan && c === 'allow', run: set('allow', 'allow') }, null, { text: 'More permissions', run: () => openSettings('perms') }], true);
}
function startAgent(prompt) { const m = modelOf(cur && cur.model); if (!m || m.provider === 'ollama') return showError('Agent mode needs Claude or Codex.'); launch(m.provider, m.model, prompt); }

// the pop-up list: Tab completion, slash commands, history search
function openMenu(items, pick, kind, at = 0) { menu = items.length ? { items, pick, kind, at } : null; drawMenu(); }
function closeMenu() { if (menu) { menu = null; drawMenu(); } }
function drawMenu() {
  const m = $('menu'); m.hidden = !menu; if (!menu) return m.replaceChildren();
  m.replaceChildren(...menu.items.map((it, i) => {
    const r = el('div', i === menu.at ? 'on' : ''); r.setAttribute('role', 'option'); r.append(el('span', '', it.text)); if (it.hint) r.append(el('small', '', it.hint));
    r.onmousedown = e => { e.preventDefault(); menu.at = i; choose(); }; return r;
  }));
  m.classList.toggle('up', innerHeight - document.querySelector('footer').getBoundingClientRect().bottom < 250);
  m.children[menu.at].scrollIntoView({ block: 'nearest' });
}
function choose() { const m = menu; closeMenu(); m.pick(m.items[m.at].text); }
function slashMenu() {
  const m = /^\/([a-z]*)$/.exec(box.value); if (!cur || !cur.inBox || !m) { if (menu && menu.kind === 'slash') closeMenu(); return; }
  openMenu(Object.entries(SLASH).filter(([k]) => k.startsWith(m[1])).map(([k, hint]) => ({ text: '/' + k, hint })), s => fill(s + ' '), 'slash');
}
function searchHistory() {
  const q = box.value.toLowerCase(), hits = [...cmds].reverse().filter(c => c.toLowerCase().includes(q)).slice(0, 100);
  openMenu(hits.map(text => ({ text })), s => fill(s, 'cmd'), 'history');
}
function tab() {
  const upTo = box.value.slice(0, box.selectionStart);
  if (upTo.trim()) bridge.complete(cur.id, upTo, JSON.stringify([...programs, ...cur.names]));
}
function onCompleted(id, line, found) {
  if (!cur || cur.id !== id || box.value.slice(0, box.selectionStart) !== line) return;       // you typed on: too late
  const { start, items } = JSON.parse(found), word = line.slice(start);
  if (!items.length) return;
  const put = (s, last) => { const add = last && !/[\/=]$/.test(s) ? ' ' : ''; box.setRangeText(s + add, start, box.selectionStart, 'end'); refresh(); };
  if (items.length === 1) return put(items[0], true);
  let same = items[0]; for (const x of items) while (!x.startsWith(same)) same = same.slice(0, -1);
  if (same.length > word.length) put(same, false);
  openMenu(items.map(text => ({ text })), s => put(s, true), 'tab');
}
function older(d) {                                          // Up and Down: earlier commands that start with what you typed
  if (!past) past = { typed: box.value, list: cmds.filter(c => c.startsWith(box.value)), i: null };
  const n = past.list.length, i = (past.i === null ? n : past.i) + d;
  if (i < 0 || i > n) return;
  past.i = i; const keep = past; box.value = i === n ? past.typed : past.list[i]; cur.lock = i === n ? null : 'cmd';
  refresh(); past = keep; box.setSelectionRange(box.value.length, box.value.length);
}
function switchMode() { if (!cur || !cur.inBox) return; cur.lock = modeOf(cur, box.value) === 'chat' ? 'cmd' : 'chat'; refresh(); box.focus(); }
box.oninput = () => { past = null; if (cur && !box.value) cur.lock = null; if (menu && menu.kind === 'tab') closeMenu(); slashMenu(); if (menu && menu.kind === 'history') searchHistory(); refresh(); };
box.onkeyup = box.onclick = () => refresh();
box.onkeydown = e => {
  const t = cur; if (!t || e.isComposing) return;
  const stopIt = () => { e.preventDefault(); e.stopPropagation(); }, none = box.selectionStart === box.selectionEnd, k = e.key;
  if (menu) {
    if (k === 'ArrowDown' || k === 'ArrowUp' || k === 'Tab') { stopIt(); const n = menu.items.length; if (k === 'Tab' && n === 1) return choose(); menu.at = (menu.at + (k === 'ArrowUp' || k === 'Tab' && e.shiftKey ? n - 1 : 1)) % n; return drawMenu(); }
    if (k === 'Enter') { stopIt(); return choose(); }
    if (k === 'Escape') { stopIt(); return closeMenu(); }
  }
  if (e.altKey && k.startsWith('Arrow')) return;      // moves between panes
  if (vimKey(e)) return stopIt();
  if (k === 'Enter' && !e.shiftKey && !e.ctrlKey && !e.altKey) { stopIt(); submit(); if (!box.value && vim.mode !== 'insert') { vim.mode = 'insert'; refresh(); } }
  else if (k === 'Escape') { stopIt(); if (t.pending && !box.value) decide(t, false); else if (t.inBox) { t.lock = null; refresh(); if (t.state === 'busy') t.term.focus(); } else backToPrompt(); }
  else if (!t.inBox) { if (k === '#' && !box.value) { stopIt(); t.typed = true; bridge.write(t.id, '#'); t.term.focus(); } }
  else if (k === 'Tab') { stopIt(); tab(); }
  else if (k === 'ArrowRight' && t.hint && box.selectionStart === box.value.length) { stopIt(); box.value = t.hint; refresh(); }
  else if (k === 'ArrowUp' && none && !box.value.slice(0, box.selectionStart).includes('\n')) { stopIt(); older(-1); }
  else if (k === 'ArrowDown' && none && past) { stopIt(); older(1); }
  else if (e.ctrlKey && !e.shiftKey && !e.altKey) {
    if (k === 'c' && none) { stopIt(); if (t.state === 'busy') bridge.write(t.id, '\x03'); else if (t.ask && !box.value) stop(); else fill(''); }
    else if (k === 'd' && !box.value && t.state === 'prompt') { stopIt(); bridge.write(t.id, '\x04'); }
    else if (k === 'u') { stopIt(); fill(''); }
  }
};
$('mode').onclick = switchMode;
$('go').onclick = () => { if (cur && cur.ask) return stop(); submit(); };
$('agent').onclick = () => { if (cur && cur.inBox) return permMenu(); const p = box.value.trim(); fill(''); startAgent(p); };
$('hide').onclick = () => { stop(); if (cur) { cur.open = false; drawAnswer(); cur.term.focus(); } };
$('forget').onclick = () => { stop(); if (cur) { cur.history.length = 0; cur.turns = []; cur.answer = null; } $('hide').onclick(); };
window.addEventListener('resize', () => cur && size(cur));

