'use strict';
// ── settings: defaults, themes, shortcuts, header menus and the settings page ───────────────────────────────────
const ALWAYS_ASK = ['rm', 'sudo', 'dd', 'mkfs', 'shred', 'shutdown', 'reboot', 'git push', 'git reset', 'git clean', 'chmod', 'chown', 'curl', 'wget', 'ssh', 'scp'];   // same list in agent.py
const DEF = {
  theme: 'midnight', custom: { bg: '#101418', text: '#e6e6e6', accent: '#5aa9e6' }, opacity: 100, zoom: 100, font: '', fontSize: 14, lineHeight: 1.35, inputAt: 'top', promptWho: true, promptDir: true, promptGit: true,
  promptOwnLine: false, compact: false, dividers: true, jump: true, hints: true, cursor: 'block', blink: true, vertical: false, closeSide: 'right', dots: true,
  head: { files: 'left', agents: 'left', notes: 'left', search: 'right', cart: 'right', manager: 'right', changes: 'right', themes: 'off' }, restore: true, warnClose: true, newDir: 'same', newPlace: 'end', suggest: true, copySelect: false, rightClick: 'menu', scrollback: 10000, bell: false,
  notifyLong: true, notifySecs: 20, notifyAsk: true, notifySecret: true, notifyAgent: true, saved: [], keys: {}, redact: true, redactPatterns: [], autoChat: true, neverChat: [], agentMode: true, rules: [], sendFailed: true,
  vim: false, colors: true, keepChats: true, dimPanes: true, focusMouse: false, notePin: true, ghPicture: true, updCheck: true, photo: '', photoShow: 35, photoBlur: 0, photoFit: 'cover',
  agentCommands: 'ask', agentEdits: 'ask', agentWeb: 'ask', allowCommands: [], alwaysAsk: ALWAYS_ASK, claudeSettings: false, mcp: {}, classic: false, frame: false, workspace: '', manager: '', managerBy: {}, approved: {}, managerAllow: false, agentCart: true };
const opt = k => prefs[k] === undefined ? DEF[k] : prefs[k];
let info = {};
const home = () => info.home || '';
function put(k, v) { if (JSON.stringify(v) === JSON.stringify(DEF[k])) delete prefs[k]; else prefs[k] = v; save(); apply(); }

// name, background, text, accent, then black red green yellow blue magenta cyan white, and the same eight bright
const THEMES = {
  midnight: ['Midnight', '#000000', '#d9dce3', '#d97757', '#2a2e37 #e5646b #5fb37c #d9a860 #6ca0dc #b98cd9 #5bb5b8 #c5c9d3 #6d7484 #f08a8f #83cf9c #eec585 #93bdee #d0abea #82d2d4 #f3f5f9'],
  graphite: ['Graphite', '#1b1d22', '#dcdfe6', '#e0a458', '#30343c #e06c70 #7dbb7a #dcb362 #6fa8dc #b792d6 #62b6b5 #c9cdd6 #7a8190 #f09a9d #9ed49b #edcb8b #9bc5ee #cfb2e8 #8fd1d0 #ffffff'],
  harbor: ['Harbor', '#0c1a26', '#cfe0ec', '#4db6d1', '#1d3040 #e5737a #69c08f #e0b566 #5ea5e0 #a996dc #4fc1c0 #c3d5e2 #62798c #f29ba0 #92d9b0 #f0cd8f #92c5f0 #c7b9ec #86dcda #f2f8fc'],
  pine: ['Pine', '#101a15', '#d5e2d8', '#7ec28a', '#24332b #dd7168 #76b983 #d3b45f #70a4c4 #b492bf #66b8a3 #c6d3c9 #6d8174 #ee9a92 #a0d6a9 #e6cd89 #9dc6de #d0b5d8 #94d5c4 #f3f8f4'],
  plum: ['Plum', '#1a1222', '#e3d9ec', '#d67fc0', '#32263d #ea6f83 #7cc08c #e2b36c #8a9df0 #c58ae0 #6bbdc6 #d2c6dc #857694 #f59aa8 #a6dab1 #f1cf98 #b1bef8 #dcb2ef #99d8de #faf5fd'],
  ember: ['Ember', '#1c1310', '#ecdcd2', '#f08a4b', '#38271f #e8685c #93b567 #e8ae55 #7ba6c9 #c78fae #76b5a5 #dccbc0 #8d7467 #f69a8f #b7d291 #f4cb8a #a6c7e1 #deb4ca #a1d3c6 #fff6f0'],
  paper: ['Paper', '#fbfaf6', '#2b2d33', '#b4522d', '#2b2d33 #b93039 #2f7d4a #8f6400 #2b66ad #8546a6 #1d7a80 #c9c7be #6c6f78 #cf4650 #3a9159 #a67708 #3b7ccb #9c5cbd #2a9198 #55585f'],
  mist: ['Mist', '#eef1f5', '#28313d', '#2f6fb0', '#28313d #b5333d #2c7a4c #855f07 #2862a8 #7d47a0 #1a757c #bcc4cf #65707f #cb4853 #378f5b #9b7210 #3877c2 #9459b8 #278c94 #4d5866'],
  contrast: ['High contrast', '#000000', '#ffffff', '#ffd400', '#3a3a3a #ff6b6b #5dff8f #ffe066 #7ab8ff #ff9cf5 #6ff5ff #ffffff #a0a0a0 #ff9a9a #9dffba #fff0a0 #abd2ff #ffc4f9 #a8f9ff #ffffff'] };
const dark = c => { const n = parseInt(c.slice(1), 16); return (n >> 16) * .3 + (n >> 8 & 255) * .59 + (n & 255) * .11 < 128; };
function themeOf(key) {
  if (key !== 'custom' && THEMES[key]) { const [name, bg, text, accent, pal] = THEMES[key]; return { name, bg, text, accent, pal: pal.split(' ') }; }
  if (key !== 'custom') return themeOf('midnight');
  const c = { ...DEF.custom, ...opt('custom') }; return { name: 'Custom', ...c, pal: themeOf(dark(c.bg) ? 'midnight' : 'paper').pal };
}
const MONO = '"JetBrains Mono","Fira Code","DejaVu Sans Mono",monospace';
let inputWas = '';
function apply() {
  const th = themeOf(opt('theme')), s = document.documentElement.style, b = document.body.classList;
  s.setProperty('--bg', th.bg); s.setProperty('--win', th.bg + (opt('opacity') < 100 ? Math.round(opt('opacity') * 2.55).toString(16).padStart(2, '0') : '')); s.setProperty('--text', th.text); s.setProperty('--accent', th.accent); s.colorScheme = dark(th.bg) ? 'dark' : 'light';
  th.pal.forEach((c, i) => s.setProperty('--c' + i, c));
  THEME = { background: th.bg + '00', foreground: th.text, cursor: th.accent, cursorAccent: th.bg, selectionBackground: th.accent + '55' };
  ['black', 'red', 'green', 'yellow', 'blue', 'magenta', 'cyan', 'white'].forEach((n, i) => { THEME[n] = th.pal[i]; THEME['bright' + n[0].toUpperCase() + n.slice(1)] = th.pal[i + 8]; });
  const font = opt('font') ? `"${opt('font').replace(/["\\]/g, '')}",${MONO}` : MONO;
  s.setProperty('--mono', font); s.setProperty('--fs', opt('fontSize') + 'px'); s.setProperty('--lh', opt('lineHeight'));
  b.toggle('top', opt('inputAt') === 'top'); b.toggle('bottom', opt('inputAt') === 'bottom'); b.toggle('compact', opt('compact')); b.toggle('nolines', !opt('dividers')); b.toggle('vertical', opt('vertical')); b.toggle('closeleft', opt('closeSide') === 'left'); b.toggle('nodots', !opt('dots')); b.toggle('dimpanes', opt('dimPanes'));
  for (const t of tabs.values()) Object.assign(t.term.options, termLook());
  const hint = (n, k) => { const d = el('div'); d.append(el('span', '', n), ...(k ? k.split(/\+(?!$)/) : ['–']).map(x => el('kbd', '', x))); return d; };
  $('hints').replaceChildren(hint('Command palette', keyOf('palette')), hint('Search commands', keyOf('search')), hint('Switch to the agent', keyOf('mode')), hint('Settings', keyOf('settings')), hint('Slash commands', '/'));
  const ph = /^[\w-]+\.(png|jpg)$/.test(opt('photo')) && info.photos; b.toggle('photo', !!ph); b.toggle('tile', opt('photoFit') === 'tile'); s.setProperty('--photo', ph ? `url("${(info.photos + '/' + opt('photo')).replace(/["\\\n]/g, encodeURIComponent)}")` : 'none'); s.setProperty('--photo-show', opt('photoShow') / 100); s.setProperty('--photo-blur', opt('photoBlur') + 'px'); s.setProperty('--photo-fit', opt('photoFit') === 'tile' ? 'auto' : opt('photoFit'));
  bridge.look(opt('opacity') / 100, opt('zoom') / 100); header();
  if (cur) { refresh(); for (const t of panesOf(cur.g)) { drawStill(t); size(t); } }
  if (inputWas !== opt('inputAt')) { inputWas = opt('inputAt'); for (const t of tabs.values()) toEnd(t); }
}
const termLook = () => ({ theme: THEME, fontSize: opt('fontSize'), fontFamily: getComputedStyle(document.documentElement).getPropertyValue('--mono') || MONO, cursorStyle: opt('cursor'), cursorBlink: opt('blink'), scrollback: opt('scrollback') });

// ── shortcuts: id, name, keys, action. box: only while you're not inside a running program ───────────────────────
const inBox = f => () => { if (cur && cur.inBox) f(); };
const ACTIONS = [
  ['newTab', 'New tab', 'Ctrl+Shift+T', () => openTab()], ['closeTab', 'Close pane or tab', 'Ctrl+Shift+W', () => setOpen ? closeSettings() : cur && closeTab(cur)],
  ['reopen', 'Reopen closed tab', 'Ctrl+Shift+Z', () => reopen()], ['nextTab', 'Next tab', 'Ctrl+Tab', () => step(1)], ['prevTab', 'Previous tab', 'Ctrl+Shift+Tab', () => step(-1)],
  ['splitRight', 'Split to the right', 'Ctrl+Shift+D', () => splitPane(cur, 'row')], ['splitDown', 'Split downward', 'Ctrl+Shift+E', () => splitPane(cur, 'col')], ['zoomPane', 'Make this pane big, and back', 'Ctrl+Shift+Enter', () => zoomPane()],
  ...['Left', 'Right', 'Up', 'Down'].map(d => ['go' + d, `Go to the pane ${{ Left: 'on the left', Right: 'on the right', Up: 'above', Down: 'below' }[d]}`, 'Alt+Arrow' + d, () => goPane(d.toLowerCase())]),
  ['files', 'Files', 'Ctrl+Shift+F', () => !setOpen && toggleLeft('files')], ['chats', 'Conversations', 'Ctrl+Shift+H', () => !setOpen && toggleLeft('agents')], ['notes', 'Notes', 'Ctrl+Shift+N', () => !setOpen && toggleLeft('notes')], ['changes', 'Git changes', 'Ctrl+Shift+G', () => !setOpen && toggleRight('changes')], ['manager', 'Manager', '', () => !setOpen && toggleRight('manager')], ['cart', 'Side cart: web apps', 'Ctrl+Shift+B', () => !setOpen && toggleRight('cart')],
  ['github', 'GitHub', 'Ctrl+Shift+Y', () => !setOpen && toggleRight('github')], ['palette', 'Command palette', 'Ctrl+Shift+P', () => openPalette()], ['settings', 'Settings', 'Ctrl+,', () => openSettings()], ['keysPage', 'Keyboard shortcuts', 'Ctrl+/', () => openSettings('keys'), 'box'],
  ['search', 'Search earlier commands', 'Ctrl+R', inBox(() => searchHistory()), 'box'], ['mode', 'Switch between command and agent', 'Ctrl+I', () => switchMode(), 'box'],
  ['approve', 'Say yes to the agent', 'Ctrl+Enter', () => { if (cur && !decide(cur, true)) submit(); }, 'box'], ['clear', 'Clear the screen', 'Ctrl+L', inBox(() => clearFeed(cur)), 'box'],
  ['focus', 'Go to the input', 'Ctrl+Shift+A', () => $('ask').focus()], ['copy', 'Copy', 'Ctrl+Shift+C', () => copySel()], ['paste', 'Paste', 'Ctrl+Shift+V', () => pasteIn()],
  ['bigger', 'Bigger text', 'Ctrl++', () => zoom(1)], ['smaller', 'Smaller text', 'Ctrl+-', () => zoom(-1)], ['normal', 'Normal text size', 'Ctrl+0', () => zoom(0)]].map(([id, name, keys, run, box]) => ({ id, name, keys, run, box }));
const keyOf = id => { const k = opt('keys')[id]; return k === undefined ? ACTIONS.find(a => a.id === id).keys : k; };
function combo(e) {
  let k = e.key; if (['Control', 'Shift', 'Alt', 'Meta', 'Dead'].includes(k)) return '';
  if (k === '=') k = '+'; if (k === '_') k = '-'; if (k === ' ') k = 'Space'; if (k.length === 1) k = k.toUpperCase();
  return (e.ctrlKey ? 'Ctrl+' : '') + (e.altKey ? 'Alt+' : '') + (e.shiftKey && (k.length > 1 || /[A-Z]/.test(k)) ? 'Shift+' : '') + k;
}
// On a Mac the Cmd keys people expect work too, next to the ones above. Copy, paste and the like in a text field are left to the system.
const CMD = { t: 'newTab', w: 'closeTab', c: 'copy', v: 'paste', ',': 'settings', '+': 'bigger', '=': 'bigger', '-': 'smaller', '0': 'normal', k: 'clear' };
function cmdKey(e, inProgram) {
  const id = CMD[e.key.toLowerCase()], f = document.activeElement, field = f && /^(INPUT|TEXTAREA)$/.test(f.tagName) && !f.closest('.screen');
  if (!id || e.shiftKey) return false;
  if (id === 'paste' && field || id === 'copy' && field && f.selectionStart !== f.selectionEnd) return false;
  const a = ACTIONS.find(x => x.id === id); if (inProgram && a.box) return false;
  e.preventDefault(); e.stopPropagation(); a.run(); return true;
}
function shortcut(e, inProgram = false) {
  if (info.mac && e.metaKey && !e.ctrlKey && !e.altKey) return cmdKey(e, inProgram);
  if (!e.ctrlKey && !e.altKey && !/^F\d+$/.test(e.key)) return false;
  const c = combo(e), a = c && ACTIONS.find(x => keyOf(x.id) === c);
  if (!a || inProgram && a.box || setOpen && a.box && a.id !== 'keysPage') return false;
  e.preventDefault(); e.stopPropagation(); a.run(); return true;
}
function zoom(d) { put('fontSize', d ? Math.min(28, Math.max(8, opt('fontSize') + d)) : 14); }
const selected = () => cur && cur.term.hasSelection() ? cur.term.getSelection() : getSelection().toString() || box.value.slice(box.selectionStart, box.selectionEnd);
function copySel() { const s = selected(); if (s) bridge.copy(s); }
function pasteIn() {
  bridge.paste(s => { if (!s || !cur) return; const f = document.activeElement; if (f && f !== box && /^(INPUT|TEXTAREA)$/.test(f.tagName) && !f.closest('.screen')) return f.setRangeText(s, f.selectionStart, f.selectionEnd, 'end');
    if (cur.inBox && cur.state === 'prompt' || f === box) { box.focus(); box.setRangeText(s, box.selectionStart, box.selectionEnd, 'end'); box.oninput(); } else cur.term.paste(s); });
}
const heads = () => [...$('tabs').children];
function step(d) { const l = heads(), i = l.findIndex(h => h.classList.contains('on')), h = l[(i + d + l.length) % l.length]; if (h) h.tab ? show(h.tab) : openSettings(); }

// ── pop-up menus ────────────────────────────────────────────────────────────────────────────────────────────────
function popup(x, y, items, right = false) {
  closePopup(); const m = el('div', 'popup'); m.setAttribute('role', 'menu');
  for (const it of items) {
    if (!it) { m.append(el('hr')); continue; }
    if (!it.run) { m.append(el('p', '', it.text)); continue; }
    const b = el('button', it.on ? 'on' : ''); b.setAttribute('role', 'menuitem'); b.append(el('span', '', it.text)); if (it.hint) b.append(el('small', '', it.hint)); b.disabled = !!it.off;
    b.onclick = () => { closePopup(); it.run(); }; m.append(b);
  }
  document.body.append(m); const r = m.getBoundingClientRect();
  m.style.left = Math.max(6, Math.min(innerWidth - r.width - 6, right ? x - r.width : x)) + 'px'; m.style.top = Math.max(6, Math.min(innerHeight - r.height - 6, y)) + 'px';
  const f = m.querySelector('button:not(:disabled)'); if (f) f.focus();
  m.onkeydown = e => {
    const l = [...m.querySelectorAll('button:not(:disabled)')], i = l.indexOf(document.activeElement);
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') l[(i + (e.key === 'ArrowDown' ? 1 : -1) + l.length) % l.length].focus(); else if (e.key === 'Escape') { closePopup(); focusRight(); } else return;
    e.preventDefault(); e.stopPropagation();
  };
}
function closePopup() { const p = document.querySelector('.popup'); if (p) p.remove(); return !!p; }
addEventListener('mousedown', e => { if (!e.target.closest('.popup')) closePopup(); }, true);
addEventListener('blur', closePopup);
const under = (b, items, right) => { const r = b.getBoundingClientRect(); popup(right ? r.right : r.left, r.bottom + 5, items, right); };
const act = (id, text) => { const a = ACTIONS.find(x => x.id === id); return { text: text || a.name, hint: keyOf(id), run: a.run }; };

// ── the header bar ──────────────────────────────────────────────────────────────────────────────────────────────
const HEAD = { files: ['Files', 'M2.5 4h4l1.5 1.8h5.5v6.7h-11z', () => toggleLeft('files')], changes: ['Git changes', 'M5 3v10M5 9.5c4 0 6-1 6-4M5 3m-1.4 0a1.4 1.4 0 1 0 2.8 0 1.4 1.4 0 1 0-2.8 0M3.6 13a1.4 1.4 0 1 0 2.8 0 1.4 1.4 0 1 0-2.8 0M9.6 4.2a1.4 1.4 0 1 0 2.8 0 1.4 1.4 0 1 0-2.8 0', () => toggleRight('changes')],
  search: ['Search', 'M10.5 10.5 14 14M11.5 7a4.5 4.5 0 1 1-9 0 4.5 4.5 0 0 1 9 0Z', b => openPalette()],
  agents: ['Conversations', 'M3 3.5h10v7H7.5L4.5 13v-2.5H3z', () => toggleLeft('agents')],
  manager: ['Manager', 'M8 2 13 4v4c0 3-2 5-5 6-3-1-5-3-5-6V4zM5.8 8l1.6 1.6L10.4 6.4', () => toggleRight('manager')],
  cart: ['Side cart', 'M2.5 3.5h11v9h-11zM9 3.5v9M10.8 6h1.2M10.8 8h1.2', () => toggleRight('cart')],
  notes: ['Notes', 'M4 2.5h5.5L12.5 5.5v8H4zM9.5 2.5v3h3M6 8h4.5M6 10.5h3', () => toggleLeft('notes')],
  themes: ['Themes', 'M8 2.5a5.5 5.5 0 1 0 0 11zM8 2.5a5.5 5.5 0 0 1 0 11', b => under(b, Object.keys(THEMES).concat('custom').map(k => ({ text: themeOf(k).name, on: opt('theme') === k, run: () => put('theme', k) })), true)] };
function header() {
  const at = opt('head'); $('hl').replaceChildren(); $('hr').replaceChildren();
  for (const [k, [name, d, run]] of Object.entries(HEAD)) {
    const side = at[k] || DEF.head[k]; if (side === 'off') continue;
    const b = el('button', 'ic'), svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    svg.setAttribute('viewBox', '0 0 16 16'); p.setAttribute('d', d); svg.append(p); b.append(svg); b.title = name; b.id = 'h-' + k; b.onclick = () => run(b); $(side === 'left' ? 'hl' : 'hr').append(b);
  }
  for (const [k, on] of [['files', left === 'files'], ['agents', left === 'agents'], ['notes', left === 'notes'], ['changes', right === 'changes'], ['manager', right === 'manager'], ['cart', right === 'cart']]) if ($('h-' + k)) $('h-' + k).classList.toggle('on', on);
  drawMe(); dot();
}
function dot(t) {                       // on the tab and the conversations button: orange needs you, moving works, red failed
  for (const g of new Set((t ? [t] : [...tabs.values()]).map(o => o.g))) { const l = panesOf(g), n = l.find(o => o.unseen); g.head.dataset.dot = l.some(o => o.pending || o.secret) ? 'needs' : l.some(o => o.ask) ? 'works' : n ? (n.failed ? 'bad' : 'new') : ''; }
  const b = $('h-agents'); if (b) b.dataset.dot = [...tabs.values()].some(o => o.pending) ? 'needs' : [...tabs.values()].some(o => o.ask) ? 'works' : '';
}
function newMenu() {
  const cli = p => { const f = found.find(x => x.provider === p); return { text: PROGRAMS[p] + ' in its own tab', hint: f && f.note, off: !f || !!f.note, run: () => launch(p) }; };
  return [act('newTab', 'Terminal'), { text: 'Terminal with the shell’s own prompt', run: () => openTab(null, { classic: true }) }, null, cli('claude'), cli('codex'), cli('grok'), null, { ...act('reopen'), off: !closed.length }, ...(opt('saved').length ? [null, { text: 'Saved commands' }, ...opt('saved').slice(0, 8).map(s => ({ text: s.name, run: () => useSaved(s) }))] : [])];
}
const meMenu = () => [...updMenu(), { text: `${info.user}@${info.host}` }, { text: signedIn() ? '@' + gha.login + ' on GitHub' : 'Sign in to GitHub', hint: keyOf('github'), run: openGithub }, null, act('settings'), act('keysPage'), { text: 'Themes', run: () => openSettings('look') }, { text: 'Header bar', run: () => openSettings('header') }, act('palette'), null,
  { text: 'Help', run: () => cur && slash(cur, 'help', '') }, { text: 'About', run: () => openSettings('about') }, null, { text: 'Quit', run: () => bridge.windowDo('close') }];
function tabMenu(t) {
  const name = v => { t.name = v; title(t, t.auto || t.title); saveTabs(); };
  return [{ text: 'Rename', run: () => rename(t) }, { text: 'Use automatic name', off: !t.name, run: () => name('') }, { text: 'Duplicate', off: !!t.agent, run: () => openTab(null, { cwd: t.place.cwd }) }, { ...act('splitRight'), run: () => { show(t); splitPane(t, 'row'); } }, { ...act('splitDown'), run: () => { show(t); splitPane(t, 'col'); } }, null,
    ...[['', 'No color'], ['1', 'Red'], ['2', 'Green'], ['3', 'Yellow'], ['4', 'Blue'], ['5', 'Purple']].map(([c, n]) => ({ text: n, on: (t.color || '') === c, run: () => { t.color = c; tint(t); saveTabs(); } })), null,
    { text: 'Close', run: () => closeGroup(t.g) }, { text: 'Close the others', off: heads().filter(h => h.g).length < 2, run: () => { for (const h of heads()) if (h.g && h.g !== t.g) closeGroup(h.g); } }];
}
const tint = t => { t.head.style.setProperty('--tint', t.color ? `var(--c${t.color})` : 'transparent'); };
function rename(t) {
  const i = el('input'); i.value = t.label.textContent; t.label.replaceWith(i); i.focus(); i.select();
  const end = ok => { if (!i.isConnected) return; if (ok) t.name = i.value.trim(); i.onblur = null; i.replaceWith(t.label); title(t, t.auto || t.title); saveTabs(); focusRight(); };
  i.onblur = () => end(true); i.onkeydown = e => { e.stopPropagation(); if (e.key === 'Enter') end(true); if (e.key === 'Escape') end(false); }; i.onmousedown = e => e.stopPropagation();
}
function feedMenu(e) {                   // right click
  const t = cur, s = selected(), node = e.target.closest('.block'), b = t.blocks.find(x => x.el && x.el === node);
  return [{ text: 'Copy', hint: keyOf('copy'), off: !s, run: () => bridge.copy(s) }, { ...act('paste') }, { text: 'Ask about the selection', off: !s || !t.inBox, run: () => { fill('What does this mean?\n' + s.slice(0, 4000), 'chat'); box.setSelectionRange(0, 20); } }, { text: 'Save the selection as a note', off: !s, run: () => quickNote(s) },
    ...(b ? [null, { text: 'Copy command', run: () => bridge.copy(b.command) }, { text: 'Copy output', run: () => bridge.copy(outputOf(t, b)) }, { text: t.attached.has(b) ? 'Don’t attach' : 'Attach to your next question', run: () => b.pick(!t.attached.has(b)) },
      { text: 'Run again', hint: 'fills the input', run: () => fill(b.command, 'cmd') }, { text: 'Save this command', run: () => { put('saved', [...opt('saved'), { name: b.command.split('\n')[0].slice(0, 50), command: b.command }]); openSettings('saved'); } }] : []),
    null, act('splitRight'), act('splitDown'), ...(panesOf(t.g).length > 1 ? [act('zoomPane'), act('closeTab', 'Close this pane')] : []), null, act('clear'), act('settings')];
}
function useSaved(s) { if (!cur || !cur.inBox) return; if (setOpen) closeSettings(); fill(s.command, 'cmd'); const m = /\{\{.*?\}\}/.exec(s.command); if (m) box.setSelectionRange(m.index, m.index + m[0].length); }

// ── saved and closed tabs ───────────────────────────────────────────────────────────────────────────────────────
const closed = []; let saveSoon = 0;
function saveTabs() { clearTimeout(saveSoon); saveSoon = setTimeout(() => bridge.saveTabs(JSON.stringify(heads().filter(h => h.g).map(h => [h.g, treeOf(h.g.root.firstElementChild)]).filter(x => x[1]).map(([g, n]) => ({ ...(n.kids ? { layout: n } : n), name: g.name || '', color: g.color || '' })))), 300); }
function reopen() { const s = closed.pop(); if (s) openTab(null, s); }

// ── the settings page ───────────────────────────────────────────────────────────────────────────────────────────
let setOpen = false, setAt = 'look', recording = null;
const sel = (k, label, opts, hint) => ({ k, label, opts, hint }), num = (k, label, min, max, step, hint, unit = '') => ({ k, label, min, max, step, hint, unit }), yes = (k, label, hint) => ({ k, label, hint, bool: true }), lines = (k, label, hint, ph = '') => ({ k, label, hint, lines: true, ph });
const own = (label, draw, hint) => ({ label, draw, hint });
const PAGES = [
  ['look', 'Appearance', '', () => [
    'Size', num('zoom', 'Text and icon size', 70, 200, 5, 'Makes the whole app bigger or smaller: text, icons, buttons and menus. Changes when you let go.', '%'), num('fontSize', 'Terminal text only', 8, 28, 1, 'Commands and their output. Also Ctrl + and Ctrl -.', 'px'),
    'Theme', own('Theme', themeCards), ...(opt('theme') === 'custom' ? [own('Custom colors', customColors)] : []),
    'Background photo', own('Photo', photoButtons, 'The app keeps its own copy, on this computer only.'), ...(opt('photo') ? [num('photoShow', 'How strongly it shows', 5, 100, 5, 'Lower is easier to read.', '%'), num('photoBlur', 'Blur', 0, 40, 1, '', 'px'), sel('photoFit', 'Size', { cover: 'Fill the window', contain: 'Show all of it', tile: 'Repeat it' })] : []),
    'Window', num('opacity', 'Background opacity', 20, 100, 5, 'Lower lets your desktop show through. Text stays solid.', '%'), yes('frame', 'Use the system’s title bar', 'Changes the next time you start the app.'),
    'Input', sel('inputAt', 'Input position', { top: 'Always at the top, newest first', flow: 'Follows the output down', bottom: 'Always at the bottom' }), yes('promptWho', 'Show user and computer name'), yes('promptDir', 'Show the folder'), yes('promptGit', 'Show the git branch'), yes('promptOwnLine', 'Type on the line below the prompt'),
    'Panes', yes('dimPanes', 'Dim the panes you’re not using'), yes('focusMouse', 'Pane under the mouse gets the keyboard'),
    'Blocks', yes('compact', 'Compact mode', 'Less space between commands.'), yes('dividers', 'Lines between blocks'), yes('jump', 'Button to jump to the newest output'), yes('hints', 'Shortcut hints in an empty tab'),
    'Text', sel('font', 'Terminal font', { '': 'Default', ...Object.fromEntries((info.fonts || []).map(f => [f, f])) }), num('lineHeight', 'Line height of finished output', 1, 2, .05),
    'Cursor', sel('cursor', 'Cursor in running programs', { block: 'Block', bar: 'Bar', underline: 'Underline' }), yes('blink', 'Blinking cursor'),
    'Tabs', yes('vertical', 'Vertical tabs', 'Tabs in a column on the left.'), sel('closeSide', 'Close button', { right: 'On the right', left: 'On the left' }), yes('dots', 'Show activity on tabs', 'Orange: the agent needs you. Moving: working. Red: failed.')]],
  ['header', 'Header bar', '', () => ['Buttons', ...Object.entries(HEAD).map(([k, [n]]) => own(n, () => choice({ left: 'Left', right: 'Right', off: 'Hidden' }, (opt('head')[k] || DEF.head[k]), v => put('head', { ...DEF.head, ...opt('head'), [k]: v })))),
    'Menu button', yes('ghPicture', 'Show my GitHub picture', 'When you’re signed in to GitHub. Otherwise it shows your initial. The button is always there, so you can always reach the settings.')]],
  ['features', 'Features', '', () => [
    'Session', yes('restore', 'Reopen your tabs when the app starts', 'Folders, names and colors. Not the output.'), sel('newDir', 'New tabs start in', { same: 'The current tab’s folder', home: 'Your home folder' }), sel('newPlace', 'New tabs open', { end: 'At the end', next: 'Next to the current tab' }), yes('warnClose', 'Ask before closing something that’s still running'),
    'Input', yes('colors', 'Color commands while you type', 'Red means the program wasn’t found.'), yes('vim', 'Vim keys in the input', 'Esc for normal mode. With an empty input, j and k walk through earlier commands.'), yes('suggest', 'Grey suggestions from your history'), yes('classic', 'New tabs use the shell’s own prompt', 'Turns off blocks in one scroll and the agent for those tabs.'), yes('copySelect', 'Copy when you select text'), sel('rightClick', 'Right click', { menu: 'Opens a menu', paste: 'Pastes' }),
    'Terminal', sel('scrollback', 'Lines kept per command', { 1000: '1,000', 10000: '10,000', 50000: '50,000', 100000: '100,000' }, 'More lines use more memory.'), yes('bell', 'Play the terminal bell'),
    'Notes', yes('notePin', 'Pin new notes to the folder you’re in', 'They show up first when you’re in that folder again. You can unpin each one.'),
    'Notifications', yes('notifyLong', 'When a long command finishes', 'Only when you’re looking at something else.'), num('notifySecs', 'Long means at least', 5, 600, 5, '', 's'), yes('notifyAsk', 'When the agent needs your OK'), yes('notifySecret', 'When a command waits for a password'), yes('notifyAgent', 'When the agent is done')]],
  ['keys', 'Keyboard shortcuts', '', () => ['Click a shortcut to change it', ...ACTIONS.map(a => own(a.name, () => keyButton(a), a.box ? 'Not while a program is running' : ''))]],
  ['saved', 'Saved commands', '', () => ['Also in the command palette and the + menu', own('', savedList)]],
  ['agent', 'Agent', 'Agents', () => [
    'Models', own('Model for new tabs', modelChoice), yes('agentMode', 'Let the AI use tools', 'It can run commands and edit files, and asks first. Off: it only answers.'),
    'Natural language', yes('autoChat', 'Notice sentences typed as commands'), lines('neverChat', 'Never treat as a sentence', 'Lines that start with these words are always commands. One per line.', 'note\nremind'),
    'Context', yes('sendFailed', 'Send the last failed command with your question', 'You always see it as a “sends:” label first.')]],
  ['perms', 'Permissions', 'Agents', () => [
    'What the agent may do', sel('agentCommands', 'Run commands', { ask: 'Ask first', allow: 'Run without asking' }, 'Harmless reading, like ls or cat inside the folder, never asks.'),
    sel('agentEdits', 'Change files', { ask: 'Ask first', allow: 'Change without asking' }, 'Only inside the current folder. Hidden files and anything outside always ask.'), sel('agentWeb', 'Use the web', { ask: 'Ask first', allow: 'Use without asking' }),
    'Commands', lines('allowCommands', 'Run without asking', 'One per line, * matches anything. Commands with ; | & > or $ in them still ask.', 'npm test*\ngit status'), lines('alwaysAsk', 'Always ask', 'Asks whenever a command contains one of these. A safety net, not a guarantee.'),
    'Claude Code', yes('claudeSettings', 'Also use my Claude Code settings', 'Your CLAUDE.md files, MCP servers, hooks and allow rules. Those rules can let things run without asking here. Applies to new conversations.')]],
  ['manager', 'Manager', 'Agents', () => ['An AI that checks what agents want to do in your projects', own('Manager', () => managerChoice(opt('manager'), v => put('manager', v), 'No manager'), 'For every project in the workspace. A project can have its own: open the Manager panel there. Every check uses some of your plan.'),
    yes('managerAllow', 'Let it approve ordinary work in the project', 'Off: it only blocks or warns, and you are asked as usual. On: what it calls fine runs without asking. Never for the list below.'),
    'Fixed rules, which no AI can overrule', own('', () => prosebox('**Blocked:** changing files outside the project.\n\n**Always asks you:** deleting, sudo, git push, publishing, downloads, keys and hidden files, and your own list under Permissions.\n\nThey work in projects of your workspace. They read the command, so a script it starts can still do more. Codex and Grok in their own tab, and what you type yourself, are not checked.'))]],
  ['soul', 'Soul', 'Agents', () => ['What every agent started in this app is told', own('', soulEditor), 'Tools', yes('agentCart', 'Agents may use the side cart', 'With the cart command: they can show the web app they build, read it, click and type. Apps on this computer open right away; any other website asks you first.')]],
  ['mcp', 'MCP servers', 'Agents', () => ['Extra tools for Claude', own('', mcpEditor)]],
  ['rules', 'Rules', 'Agents', () => ['What the agent should always know', lines('rules', 'Your rules', 'One per line. They go along with every new conversation.', 'Use pnpm, not npm\nExplain things simply')]],
  ['cli', 'AI programs', 'Agents', () => ['Found on this computer', ...found.map(p => own(p.label, () => program(p), p.note || (p.provider === 'ollama' ? p.models.length + ' models' : p.own ? 'Installed' : 'Logged in'))), own('', () => button('Check again', () => { bridge.findModels(); }))]],
  ['privacy', 'Privacy', '', () => ['What leaves this computer', own('', () => prosebox('Claude and Codex questions go to Anthropic and OpenAI through your own logins. Ollama models run on this computer, except ones with “cloud” in the name.\n\nThe agent can also read files and command output in your folders while it works; the secret filter below does not cover those.\n\nGitHub: if its program (gh) is signed in, the app asks GitHub for your name and picture about once a day. Turn that off under Header bar. The installed copy also looks for a new version there once a day; that is on the About page. Everything else there happens when you click.\n\nAPI keys are never used: they are removed before any AI program starts. This app has no accounts of its own and collects nothing.')),
    'Conversations', yes('keepChats', 'Save conversations', 'On this computer, with the command output in them, so you can go on later. Claude Code and Codex keep their own copy to continue from.'), own('Delete all saved conversations', () => { const b = button('Delete all', () => { if (b.dataset.sure) call('chatClear').then(() => { b.textContent = 'Deleted'; b.disabled = true; if (left === 'agents') drawChats(); }); else { b.dataset.sure = 1; b.textContent = 'Click again to delete'; } }); return b; }, 'The copies here. Not the ones Claude Code and Codex keep.'),
    'Secrets', yes('redact', 'Take out secrets before sending', 'Keys, tokens and passwords of well-known shapes, in attached commands and @files.'), lines('redactPatterns', 'Also take out', 'Regular expressions, one per line.', 'ACME-\\d{6}')]],
  ['about', 'About', '', () => ['Claude Terminal ' + (info.version || ''), own('', updRow), yes('updCheck', 'Look for updates once a day', 'Only the installed copy does this, on GitHub. Nothing is installed until you click.'), own('', () => prosebox(`A terminal with your own AI subscriptions.\n\nSettings file: ${info.config}\nApp folder: ${info.app}`)), own('', () => { const d = el('div', 'btns'); d.append(button('Open settings file', () => bridge.openFile('settings')), button('Open app folder', () => bridge.openFile('app')), button('Reset all settings', e => { if (e.target.dataset.sure) { for (const k of Object.keys(prefs)) if (!['saved', 'model', 'extra'].includes(k)) delete prefs[k]; save(); apply(); drawSettings(); } else { e.target.dataset.sure = 1; e.target.textContent = 'Click again to reset (keeps saved commands)'; } })); return d; })]]];

function button(text, fn, cls = '') { const b = el('button', cls, text); b.onclick = fn; return b; }
let photoNews = '';
async function usePhoto(path) { photoNews = 'Getting it ready…'; drawSettings(); try { const name = await call('photoUse', path); photoNews = ''; put('photo', name); } catch (e) { photoNews = e.message; } drawSettings(); }
function photoButtons() {
  const d = el('div', 'btns'); if (photoNews) d.append(el('span', 'dim', photoNews)); d.append(button(opt('photo') ? 'Choose another…' : 'Choose a photo…', () => bridge.pickPhoto()));
  if (opt('photo')) d.append(button('Remove', () => { photoNews = ''; put('photo', ''); call('photoDrop').catch(() => {}); drawSettings(); })); return d;
}
const prosebox = s => { const d = el('div', 'prosebox'); d.append(...prose(s)); return d; };
function choice(opts, value, fn) { const s = el('select'); for (const [v, n] of Object.entries(opts)) s.append(new Option(n, v)); s.value = String(value); s.onchange = () => fn(s.value); return s; }
function control(r) {
  if (r.draw) return r.draw(r);
  const v = opt(r.k);
  if (r.bool) { const b = el('button', 'switch'); b.setAttribute('role', 'switch'); b.setAttribute('aria-checked', !!v); b.setAttribute('aria-label', r.label); b.onclick = () => { put(r.k, !opt(r.k)); b.setAttribute('aria-checked', !!opt(r.k)); }; return b; }
  if (r.opts) return choice(r.opts, v, x => put(r.k, typeof DEF[r.k] === 'number' ? Number(x) : x));
  if (r.lines) { const a = el('textarea'); a.value = v.join('\n'); a.placeholder = r.ph; a.rows = Math.min(10, Math.max(3, v.length + 1)); a.spellcheck = false; a.setAttribute('aria-label', r.label);
    const warn = el('p', 'err'); warn.hidden = true; a.onchange = () => { const l = a.value.split('\n').map(s => s.trim()).filter(Boolean); if (r.k === 'redactPatterns') { const bad = l.find(p => { try { new RegExp(p); } catch { return true; } }); warn.hidden = !bad; warn.textContent = 'This isn’t a valid pattern, so it is skipped: ' + bad; } put(r.k, l); };
    const d = el('div', 'wide'); d.append(a, warn); return d; }
  const d = el('div', 'num'), i = el('input'), out = el('output', '', v + r.unit); i.type = 'range'; Object.assign(i, { min: r.min, max: r.max, step: r.step }); i.value = v; i.setAttribute('aria-label', r.label);
  i.oninput = () => { out.textContent = i.value + r.unit; }; i.onchange = () => put(r.k, Number(i.value)); d.append(i, out); return d;
}
function themeCards() {
  const d = el('div', 'themes');
  for (const k of [...Object.keys(THEMES), 'custom']) {
    const th = themeOf(k), b = el('button', opt('theme') === k ? 'on' : ''), p = el('span', 'pre'); p.style.background = th.bg; p.style.color = th.text;
    const l1 = el('span'), l2 = el('span'), part = (box, c, s) => { const x = el('span', '', s); x.style.color = c; box.append(x); };
    part(l1, th.pal[10], 'you'); part(l1, th.pal[12], ' ~/code'); l1.append(' $ ls'); part(l2, th.pal[4], 'src '); part(l2, th.pal[2], 'run.sh '); part(l2, th.pal[1], 'err '); part(l2, th.accent, '●');
    p.append(l1, l2); b.append(p, el('span', 'tname', th.name)); b.onclick = () => { put('theme', k); drawSettings(); }; d.append(b);
  }
  return d;
}
function customColors() {
  const d = el('div', 'btns');
  for (const [k, n] of [['bg', 'Background'], ['text', 'Text'], ['accent', 'Accent']]) { const l = el('label', '', n), i = el('input'); i.type = 'color'; i.value = { ...DEF.custom, ...opt('custom') }[k]; i.onchange = () => put('custom', { ...DEF.custom, ...opt('custom'), [k]: i.value }); l.prepend(i); d.append(l); }
  return d;
}
function keyButton(a) {
  const d = el('div', 'btns'), b = el('button', 'key', keyOf(a.id) || 'None');
  b.onclick = () => { if (recording) recording(); b.textContent = 'Press the keys…  Esc cancels, Backspace removes'; b.classList.add('rec'); const stop = () => { removeEventListener('keydown', on, true); recording = null; drawSettings(); };
    const on = e => { e.preventDefault(); e.stopPropagation(); const c = combo(e); if (!c) return; if (c === 'Escape') return stop(); const keys = { ...opt('keys') };
      if (c === 'Backspace') keys[a.id] = ''; else { if (!/^(Ctrl|Alt)\+|^F\d+$/.test(c)) { b.textContent = 'Use Ctrl, Alt or an F key'; return; } const other = ACTIONS.find(x => x !== a && keyOf(x.id) === c); if (other) keys[other.id] = ''; keys[a.id] = c; }
      if (keys[a.id] === a.keys) delete keys[a.id]; put('keys', keys); stop(); };
    recording = stop; addEventListener('keydown', on, true); };
  d.append(b); if (opt('keys')[a.id] !== undefined) d.append(button('Reset', () => { const k = { ...opt('keys') }; delete k[a.id]; put('keys', k); drawSettings(); }));
  return d;
}
function savedList() {
  const d = el('div', 'wide'), list = opt('saved').map(x => ({ ...x })), keep = () => put('saved', list.filter(x => x.command.trim()).map(x => ({ name: x.name.trim() || x.command.split('\n')[0].slice(0, 50), command: x.command })));
  list.forEach((s, i) => { const r = el('div', 'saved'), n = el('input'), c = el('textarea'); n.value = s.name; n.placeholder = 'Name'; c.value = s.command; c.placeholder = 'Command. {{name}} marks a part to fill in.'; c.rows = Math.min(8, s.command.split('\n').length); c.spellcheck = false;
    n.onchange = () => { s.name = n.value; keep(); }; c.onchange = () => { s.command = c.value; keep(); }; r.append(n, c, button('Use', () => useSaved(s)), button('Delete', () => { list.splice(i, 1); keep(); drawSettings(); })); d.append(r); });
  if (!list.length) d.append(el('p', 'dim', 'Nothing saved yet. Right-click any command to save it, or add one here.'));
  d.append(button('Add a command', () => { const r = { name: 'New command', command: 'echo {{text}}' }; list.push(r); keep(); drawSettings(); })); return d;
}
function soulEditor() {
  const d = el('div', 'wide'), a = el('textarea'), say = el('p', 'dim', 'Loading…'), row = el('div', 'btns'); a.id = 'soultext'; a.rows = 20; a.spellcheck = false; a.setAttribute('aria-label', 'soul.md'); say.id = 'soulnews'; let at = {};
  const fail = e => { say.className = 'err'; say.textContent = e.message; }, take = (r, text) => { at = r; a.value = r.text; say.className = 'dim'; say.textContent = text || 'Goes along with every agent you start from now on. {tools} is the folder with the app’s tools and their READMEs. File: ' + short(r.file); };
  a.onchange = () => call('soulSave', a.value).then(r => take(r, 'Saved. New agents get this; ones already running keep what they had.'), fail);
  const back = button('Back to the original', () => { if (back.dataset.sure) call('soulReset').then(r => { delete back.dataset.sure; back.textContent = 'Back to the original'; take(r, 'This is the original again. Your version is kept as soul.before-reset.md.'); }, fail); else { back.dataset.sure = 1; back.textContent = 'Sure? Click again'; } }); back.id = 'soulreset';
  row.append(back, button('Open the tools folder', () => bridge.openPath(at.tools))); d.append(a, say, row); call('soulLoad').then(r => take(r), fail); return d;
}
function mcpEditor() {
  const d = el('div', 'wide'), a = el('textarea'), msg = el('p', 'dim', 'Same format as Claude Code’s .mcp.json. These programs start with each new conversation, so only add ones you trust. Every use asks you first.');
  a.rows = 10; a.spellcheck = false; a.value = Object.keys(opt('mcp')).length ? JSON.stringify(opt('mcp'), null, 2) : ''; a.placeholder = '{\n  "files": { "command": "npx", "args": ["-y", "some-mcp-server"] }\n}';
  d.append(msg, a, button('Save', () => { try { let v = a.value.trim() ? JSON.parse(a.value) : {}; v = v.mcpServers || v; const bad = Object.entries(v).find(([, s]) => !s || typeof s !== 'object' || !s.command && !s.url); if (Array.isArray(v) || bad) throw new Error(bad ? `“${bad[0]}” needs a command or a url.` : 'Use { "name": { … } }.'); put('mcp', v); msg.className = 'dim'; msg.textContent = `Saved ${Object.keys(v).length}. Used from the next new conversation.`; } catch (e) { msg.className = 'err'; msg.textContent = 'Not saved: ' + e.message; } })); return d;
}
function modelChoice() { const s = $('model').cloneNode(true); s.removeAttribute('id'); for (const o of [...s.options]) if (o.value[0] === '+') o.remove(); s.value = prefs.model || (cur && cur.model) || ''; s.onchange = () => { prefs.model = s.value; save(); }; return s; }
function program(p) { const d = el('div', 'btns'); if (p.note.startsWith('not logged in')) d.append(button('Log in', () => { closeSettings(); openTab(null, { run: p.note.split(': run ')[1] }); }, 'main')); else if (!p.note && p.provider !== 'ollama') d.append(button('Open in its own tab', () => { closeSettings(); launch(p.provider); })); d.append(el('span', p.note ? 'warn' : 'good', p.note ? '●' : '● Ready')); return d; }

function openSettings(page) {
  if (typeof page === 'string') setAt = page;
  if (!setOpen) {
    if (cur) cur.draft = box.value; setOpen = true; document.body.classList.add('setting');
    const h = el('div', 'tab'), x = el('button', '', '×'); h.id = 'settab'; x.onclick = e => { e.stopPropagation(); closeSettings(); }; h.append(el('span', '', 'Settings'), x); h.onmousedown = () => openSettings(); if (!$('settab')) $('tabs').append(h);
  }
  for (const h of heads()) h.classList.toggle('on', h.id === 'settab');
  $('setq').value = ''; drawSettings(); $('setq').focus();
}
function leaveSettings() { setOpen = false; document.body.classList.remove('setting'); if (recording) recording(); }
function closeSettings() { leaveSettings(); if ($('settab')) $('settab').remove(); if (cur) show(cur); }
function drawSettings() {
  if (!setOpen) return;
  const q = $('setq').value.trim().toLowerCase(), nav = $('setnav'), out = $('setrows'), top = out.scrollTop, was = out.dataset.at; nav.replaceChildren(); let group = '';
  for (const [id, name, g] of [...PAGES].sort((a, b) => ORDER.indexOf(a[0]) - ORDER.indexOf(b[0]))) {
    if (g !== group) { if (g) nav.append(el('p', '', g)); group = g; }
    const b = button(name, () => { setAt = id; $('setq').value = ''; drawSettings(); }, (g ? 'sub ' : '') + (!q && id === setAt ? 'on' : '')); nav.append(b);
  }
  out.replaceChildren(); let any = false;
  for (const [id, name, , rows] of PAGES) {
    if (!q && id !== setAt) continue;
    const list = rows(), hit = r => typeof r !== 'string' && (r.label + ' ' + (r.hint || '')).toLowerCase().includes(q), shown = q ? list.filter(r => name.toLowerCase().includes(q) || hit(r)) : list;
    if (!shown.some(r => typeof r !== 'string')) continue; any = true; out.append(el('h2', '', name));
    for (const r of shown) {
      if (typeof r === 'string') { out.append(el('h3', '', r)); continue; }
      const row = el('div', 'row' + (r.lines || !r.label || r.label === 'Theme' ? ' tall' : '')), text = el('div', 'rtext'); text.append(el('span', '', r.label)); if (r.hint) text.append(el('small', '', r.hint)); if (r.label && r.label !== 'Theme') row.append(text); row.append(control(r)); out.append(row);
    }
  }
  if (!any) out.append(el('p', 'dim', 'Nothing matches.'));
  out.dataset.at = q || setAt; out.scrollTop = was === (q || setAt) ? top : 0;
}
const ORDER = ['look', 'header', 'features', 'keys', 'saved', 'agent', 'perms', 'manager', 'soul', 'mcp', 'rules', 'cli', 'privacy', 'about'];
