'use strict';
const $ = id => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text !== undefined) e.textContent = text; return e; };
const tabs = new Map();          // id -> tab
let bridge, cur = null, prefs = {}, found = [];
const THEME = { background: '#15171c', foreground: '#d9dce3', cursor: '#d97757', selectionBackground: '#3c4658' };

// ── tabs ────────────────────────────────────────────────────────────────────────────────────────────────────────
function openTab(agent) {
  const box = el('div', 'term');
  $('terms').append(box);
  const term = new Terminal({ allowProposedApi: true, scrollback: 10000, fontSize: prefs.fontSize || 14, theme: THEME,
    fontFamily: '"JetBrains Mono","Fira Code","DejaVu Sans Mono",monospace', cursorBlink: true });
  const fit = new FitAddon.FitAddon();
  term.loadAddon(fit); term.open(box); fit.fit();
  const t = { term, fit, box, agent, blocks: [], state: 'busy', typed: false, line: '', names: new Set(), turns: [], open: false, history: [], model: agent ? agent.key : (cur ? cur.model : prefs.model), title: agent ? agent.provider : 'shell' };
  bridge.openTab(JSON.stringify({ cols: term.cols, rows: term.rows, from: cur && cur.id, agent }), r => {
    r = JSON.parse(r);
    if (r.error) { term.dispose(); box.remove(); return showError(r.error); }
    t.id = r.id; t.nonce = r.nonce;
    tabs.set(t.id, t);
    t.head = el('div', 'tab'); t.label = el('span', '', t.title);
    const x = el('button', '', '×'); x.title = 'Close tab (Ctrl+Shift+W)'; x.onclick = e => { e.stopPropagation(); closeTab(t); };
    t.head.append(t.label, x); t.head.onmousedown = () => show(t); $('tabs').append(t.head);
    wire(t); show(t); size(t);
    for (const b of (early.get(t.id) || [])) feed(t, b);
    early.delete(t.id);
  });
}
function closeTab(t) { if (t.dead) return drop(t); t.closing = true; bridge.closeTab(t.id); }
function drop(t) {
  const list = [...tabs.values()], i = list.indexOf(t), n = list[i + 1] || list[i - 1];
  tabs.delete(t.id); t.term.dispose(); t.box.remove(); t.head.remove();
  if (cur === t) { cur = null; if (n) show(n); else openTab(); }
}
const early = new Map();         // output that arrives before openTab has answered

function show(t) {
  cur = t;
  for (const o of tabs.values()) { o.box.classList.toggle('on', o === t); o.head.classList.toggle('on', o === t); }
  size(t); pickModel(t.model); drawAnswer(); t.term.focus();
}
function size(t) { t.fit.fit(); if (t.id) bridge.resize(t.id, t.term.cols, t.term.rows); }
function title(t, s) { t.label.textContent = s; t.head.title = s; }
function feed(t, b64) {
  const s = atob(b64), a = new Uint8Array(s.length);
  for (let i = 0; i < s.length; i++) a[i] = s.charCodeAt(i);
  t.term.write(a, () => bridge.ack(t.id, a.length));
}
function wire(t) {
  const { term } = t;
  term.onData(d => { if (t.state === 'prompt') { if (sentence(t, d)) return; t.typed = d !== '\x03' && d !== '\x0c'; } bridge.write(t.id, d); });
  term.onBinary(d => bridge.writeBinary(t.id, d));
  term.onResize(() => bridge.resize(t.id, term.cols, term.rows));
  term.attachCustomKeyEventHandler(e => {
    if (e.type !== 'keydown') return true;
    if (e.key === '#' && !e.ctrlKey && !e.altKey && t.state === 'prompt' && !t.typed) { e.preventDefault(); $('ask').focus(); return false; }
    return !shortcut(e);
  });
  term.parser.registerOscHandler(133, data => { mark(t, data.split(';')); return true; });
}

// ── blocks: the marks that shell/integration.bash puts around prompts and commands ──────────────────────────────
function mark(t, p) {
  if (p[p.length - 1] !== 'k=' + t.nonce) return;
  const buf = t.term.buffer.active, here = () => t.term.registerMarker(0);
  if (p[0] === 'N') t.names = new Set(atob(p[1]).split('\n'));
  else if (p[0] === 'A') t.at = here();
  else if (p[0] === 'B') { t.state = 'prompt'; t.typed = false; t.line = ''; t.input = { mark: here(), x: buf.cursorX }; if (cur === t) refreshInsert(); }
  else if (p[0] === 'C' && t.input && t.state === 'prompt') {      // several pasted lines run as one block
    const start = t.input.mark.line, end = buf.baseY + buf.cursorY;
    t.state = 'busy';
    t.block = { at: t.at, from: here(), command: read(t, start, end, t.input.x) };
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
const outputOf = (t, b) => read(t, Math.max(0, b.from.line), b.to.line + (b.lastX ? 1 : 0));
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
function about(t, b, question) { ask(question, { command: b.command, output: outputOf(t, b), exit: b.exit }); }

// ── sentence or command? Typing a sentence at the prompt moves it down into the conversation ──────────────────────
let programs = new Set();
const PROSE = new Set(('a an the this that these those my your me i im you we it its is are was were be do does did can could would should will have has '
  + 'how what whats why when where which who whos there than then with without from into about to of for on in and or but not dont all every some any please').split(' '));
const OPENERS = new Set('how what whats why when where which who whos can could would should is are do does did please hello hi hey thanks tell explain show help i im my the give write create'.split(' '));
const QUOTES_PROSE = new Set('for while until if case select function time echo printf git grep egrep rg sed awk notify-send espeak espeak-ng say man apropos claude codex ollama'.split(' '));
const plain = w => w.toLowerCase().replace(/['’]/g, '').replace(/[?.,!:]+$/, '');
function isSentence(t, line, enter) {
  if (/[|&;<>$`\\=*~{}()[\]"#]|(^|\s)(-|\.{0,2}\/)/.test(line.replace(/\?+$/, ''))) return false;    // looks like shell
  const words = line.trim().split(/\s+/).map(plain), first = line.trim().split(/\s+/)[0];
  const known = programs.has(first) || t.names.has(first), prose = words.slice(1).filter(w => PROSE.has(w)).length;
  if (known) return !QUOTES_PROSE.has(first) && words.length >= 3 && prose >= 2;
  if (!/^[a-z]+$/.test(words[0])) return false;
  const opens = OPENERS.has(words[0]);
  if (enter && opens) return true;                          // "hello", "why is it slow?"
  return words.length >= 3 && (prose >= 1 || opens);
}
// Keeps track of what has been typed on this line; anything but plain typing (Tab, arrows, a paste) makes it unknown.
function sentence(t, d) {
  if (prefs.autoChat === false || t.line === null) { if (d === '\x03' || d === '\x15') t.line = ''; return false; }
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
  const t = cur, m = modelOf(t && t.model);
  if (!t || !question.trim()) return;
  if (!m) return showError('Pick a model first.');
  if (t.ask) return;                                   // one question at a time per tab
  const history = t.history.slice();
  t.history.push({ role: 'user', text: question });
  t.answer = { who: m, question, text: '', error: '', busy: true };
  t.turns.push(t.answer); if (t.turns.length > 50) t.turns.shift();
  t.open = true; t.moved = false;
  t.ask = -1; drawAnswer();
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
  if (t === cur) drawAnswer();
}
function split(text) {           // plain text and ``` blocks; an unfinished block counts as one while it streams
  return text.replace(/<think>[\s\S]*?(<\/think>|$)/g, '').split(/^```/m).map((s, i) => i % 2 ? { code: s.replace(/^[^\n]*\n?/, '').trimEnd() } : { text: s.trim() }).filter(p => p.code || p.text);
}
const RISKY = [[/\brm\s+(-\w*\s+)*-\w*[rf]/, 'deletes files'], [/\b(mkfs|wipefs|fdisk|parted)\b|\bdd\b.*\bof=/, 'can erase a disk'], [/(curl|wget)[^\n|]*\|\s*(sudo\s+)?(ba|z)?sh/, 'runs a script from the internet'],
  [/\bfind\b.*-delete|\bshred\b|\btruncate\b/, 'deletes files'], [/\bgit\s+(reset\s+--hard|clean\s+-\w*f|push\s+.*(-f\b|--force))/, 'discards work in git'], [/\bsudo\b/, 'runs as administrator']];
function drawAnswer() {
  const t = cur, a = t && t.answer, box = $('text'), open = !!(t && t.open && t.turns.length);
  $('answer').hidden = !open; $('go').textContent = a && a.busy ? 'Stop' : 'Ask';
  $('ask').placeholder = open ? 'Reply. Esc goes back to the terminal.' : 'Ask here, or just type a sentence at the prompt.';
  if (open) {
    const down = box.scrollHeight - box.scrollTop - box.clientHeight < 40 || t.turns.length !== t.drawn;
    t.drawn = t.turns.length;
    box.replaceChildren(...t.turns.map(drawTurn));
    if (down) box.scrollTop = box.scrollHeight;
    refreshInsert();
  }
  requestAnimationFrame(() => { if (cur) size(cur); });
}
function drawTurn(a) {
  const turn = el('div', 'turn');
  if (a.question) turn.append(el('p', 'you', a.question));
  turn.append(el('div', 'who', a.who.provider + (a.who.model ? ' · ' + a.who.model : '')));
  for (const p of split(a.text)) {
    if (p.text) { const par = el('p'); p.text.replace(/\*\*(.+?)\*\*/g, '$1').split(/`([^`\n]+)`/).forEach((s, i) => par.append(i % 2 ? el('code', '', s) : s)); turn.append(par); continue; }
    const c = el('div', 'cmd'), row = el('div'), ins = el('button', 'main', 'Insert'), cp = el('button', '', 'Copy');
    ins.title = 'Puts it at the prompt. You press Enter to run it.'; ins.dataset.insert = 1;
    ins.onclick = () => insert(p.code); cp.onclick = () => bridge.copy(p.code);
    row.append(ins, cp);
    const w = [...new Set(RISKY.filter(r => r[0].test(p.code)).map(r => r[1]))];
    if (w.length) row.append(el('span', 'warn', '⚠ ' + w.join(', ')));
    c.append(el('pre', '', p.code)); if (!a.busy) c.append(row); turn.append(c);
  }
  if (a.busy && !a.text) turn.append(el('p', '', 'Thinking…'));
  if (a.error) turn.append(el('p', 'err', a.error));
  return turn;
}
function canInsert(t, code) { return t.state === 'prompt' && !t.agent && (t.term.modes.bracketedPasteMode || !code.includes('\n')); }
function refreshInsert() {
  for (const b of document.querySelectorAll('[data-insert]')) b.disabled = !cur || cur.state !== 'prompt';
}
// Types a suggestion at the prompt, never Enter: control characters are removed, and several lines only go in as one paste.
function insert(code) {
  const t = cur, safe = code.replace(/\r\n?/g, '\n').replace(/[\x00-\x08\x0b-\x1f\x7f-\x9f]/g, '').trim();
  if (!canInsert(t, safe)) return showError(t.state === 'prompt' ? 'This shell can’t take several lines safely. Use Copy.' : 'Wait until the running command is done.');
  if (t.typed) bridge.write(t.id, '\x05\x15');         // clear what was typed there
  t.typed = true;
  if (t.term.modes.bracketedPasteMode) bridge.write(t.id, '\x1b[200~' + safe + '\x1b[201~'); else bridge.write(t.id, safe);
  t.term.focus();
}
function showError(text) {
  if (!cur) return alert(text);
  if (cur.answer && !cur.answer.busy) cur.answer.error = text;
  else if (!cur.answer) cur.turns.push(cur.answer = { who: { provider: 'Claude Terminal', model: '' }, question: '', text: '', error: text, busy: false });
  cur.open = true; drawAnswer();
}
function stop() { if (!cur || !cur.ask) return; if (cur.ask === -1) cur.stopSoon = true; else bridge.stopAsk(cur.ask); }

// ── models ──────────────────────────────────────────────────────────────────────────────────────────────────────
function pickModel(key) {
  const s = $('model'); s.replaceChildren();
  for (const p of found) {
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
  const m = modelOf(cur && cur.model); $('agent').disabled = !m || m.provider === 'ollama';
}
$('model').onchange = () => {
  const v = $('model').value;
  const set = key => { cur.model = prefs.model = key; save(); pickModel(key); $('ask').focus(); };
  if (v[0] !== '+') return set(v);
  bridge.askModelName(v.slice(1), n => { if (!n) return pickModel(cur.model); prefs.extra = [...new Set([...(prefs.extra || []), v.slice(1) + ':' + n])]; set(v.slice(1) + ':' + n); });
};
const save = () => bridge.saveSettings(JSON.stringify(prefs));

// ── keys and buttons ────────────────────────────────────────────────────────────────────────────────────────────
function shortcut(e) {
  if (!e.ctrlKey || e.altKey) return false;
  const k = e.key.toLowerCase(), list = [...tabs.values()];
  const zoom = d => { prefs.fontSize = d ? Math.min(28, Math.max(8, (prefs.fontSize || 14) + d)) : 14; save(); for (const t of list) t.term.options.fontSize = prefs.fontSize; size(cur); };
  let f;
  if (k === 'tab' && list.length) f = () => show(list[(list.indexOf(cur) + (e.shiftKey ? -1 : 1) + list.length) % list.length]);
  else if (k === '=' || k === '+') f = () => zoom(1);
  else if (k === '-' ) f = () => zoom(-1);
  else if (k === '0') f = () => zoom(0);
  else if (e.shiftKey) f = { t: () => openTab(), w: () => cur && closeTab(cur), a: () => $('ask').focus(),
    c: () => cur && cur.term.hasSelection() && bridge.copy(cur.term.getSelection()), v: () => bridge.paste(s => s && cur && cur.term.paste(s)) }[k];
  if (!f) return false;
  e.preventDefault(); e.stopPropagation(); f(); return true;
}
document.addEventListener('keydown', e => { if (!e.target.closest('.term')) shortcut(e); });
$('new').onclick = () => openTab();
$('go').onclick = () => { if (cur && cur.ask) return stop(); submit(); };
function submit() { const q = $('ask').value.trim(); if (q && !(cur && cur.ask)) { $('ask').value = ''; ask(q); } }
$('ask').onkeydown = e => {
  if (e.key === 'Enter') {
    if ($('ask').value.trim()) return submit();
    const b = document.querySelector('.turn:last-child [data-insert]'); if (b && !b.disabled) b.click();   // empty box + Enter: take the suggestion
  } else if (e.key === 'Escape') backToPrompt();
  else if (e.key === '#' && !$('ask').value && cur) { e.preventDefault(); cur.typed = true; bridge.write(cur.id, '#'); cur.term.focus(); }
};
$('agent').onclick = () => { const m = modelOf(cur && cur.model); if (!m) return; const prompt = $('ask').value.trim(); $('ask').value = ''; openTab({ ...m, prompt }); };
$('hide').onclick = () => { stop(); if (cur) { cur.open = false; drawAnswer(); cur.term.focus(); } };
$('forget').onclick = () => { stop(); if (cur) { cur.history.length = 0; cur.turns = []; cur.answer = null; } $('hide').onclick(); };
$('auto').onclick = () => { prefs.autoChat = prefs.autoChat === false; save(); drawAuto(); if (cur) cur.term.focus(); };
const drawAuto = () => $('auto').setAttribute('aria-pressed', prefs.autoChat !== false);
window.addEventListener('resize', () => cur && size(cur));

new QWebChannel(qt.webChannelTransport, ch => {
  bridge = ch.objects.bridge;
  bridge.output.connect((id, b) => { const t = tabs.get(id); if (t) feed(t, b); else { if (!early.has(id)) early.set(id, []); early.get(id).push(b); } });
  bridge.exited.connect((id, code) => {
    const t = tabs.get(id); if (!t) return;
    if (t.ask) { const c = cur; cur = t; stop(); cur = c; }
    const list = [...tabs.values()], i = list.indexOf(t);
    if (t.agent && code && !t.closing) { t.dead = true; t.term.write(`\r\n[ended with code ${code}. Close this tab with Ctrl+Shift+W]\r\n`); return; }
    drop(t);
  });
  bridge.ai.connect(onAi);
  bridge.models.connect(s => { found = JSON.parse(s); pickModel(cur && cur.model); });
  bridge.settings(s => { prefs = JSON.parse(s); drawAuto(); bridge.commands(c => programs = new Set(JSON.parse(c))); openTab(); bridge.findModels(); pickModel(); });
});
