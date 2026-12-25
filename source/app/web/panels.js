'use strict';
// ── side panels. Left: files and conversations. Right: git changes and an open file. ────────────────────────────
const calls = new Map(); let callN = 0;
const call = (what, ...args) => new Promise((ok, no) => { calls.set(++callN, r => r.error !== undefined ? no(new Error(r.error)) : ok(r.ok)); bridge.call(callN, what, JSON.stringify(args)); });
let left = '', right = '';
const iconBtn = (text, tip, fn, cls = '') => { const b = button(text, fn, cls); b.title = tip; return b; };
function panelHead(name, ...more) { const h = el('div', 'phead'); h.append(el('b', '', name), el('span', 'grow'), ...more); return h; }
function toggleLeft(p) { left = left === p ? '' : p; drawLeft(); }
function toggleRight(p) { if (right === 'file' && !leaveFile()) return; right = right === p ? '' : p; drawRight(); }
function drawLeft() { $('side').hidden = !left; $('sidebar').hidden = !left; for (const k of ['files', 'agents']) { const b = $('h-' + k); if (b) b.classList.toggle('on', left === k); } if (left === 'files') drawFiles(); if (left === 'agents') drawChats(); }
function drawRight() { $('view').hidden = !right; $('viewbar').hidden = !right; const b = $('h-changes'); if (b) b.classList.toggle('on', right === 'changes'); if (right === 'changes') drawChanges(); }
$('sidebar').onmousedown = e => { e.preventDefault(); const w = $('side').offsetWidth, x = e.clientX; drag(m => { $('side').style.width = Math.max(170, Math.min(innerWidth * .5, w + m.clientX - x)) + 'px'; }); };
$('viewbar').onmousedown = e => { e.preventDefault(); const w = $('view').offsetWidth, x = e.clientX; drag(m => { $('view').style.width = Math.max(260, Math.min(innerWidth * .75, w - m.clientX + x)) + 'px'; }); };
let soon = 0; function panelsSoon() { clearTimeout(soon); soon = setTimeout(() => { if (left === 'files') drawFiles(); if (right === 'changes') drawChanges(); }, 250); }   // a command ended, or you went to another folder

// files
const openDirs = new Set(); let hiddenFiles = false, filesTurn = 0, marks = new Map();
async function drawFiles() {
  const me = ++filesTurn, root = cur && cur.place.cwd; if (!root) return;
  try { const c = await call('changes', root); marks = new Map(c.files.map(f => [c.root + '/' + f.path, f.y === '?' ? 'new' : f.conflict ? 'bad' : 'mod'])); } catch { marks = new Map(); }
  const list = el('div', 'tree'), add = async (dir, depth) => {
    let items; try { items = await call('files', dir); } catch (e) { list.append(el('p', 'dim', e.message)); return; }
    for (const f of items) {
      if (!hiddenFiles && f.name[0] === '.') continue; const path = (dir === '/' ? '' : dir) + '/' + f.name, open = openDirs.has(path), row = el('button', 'file ' + (f.dir ? 'dir' : '')), m = marks.get(path) || (f.dir && [...marks.keys()].some(k => k.startsWith(path + '/')) ? 'mod' : '');
      row.style.paddingLeft = 10 + depth * 14 + 'px'; row.append(el('i', '', f.dir ? (open ? '▾' : '▸') : ''), el('span', m ? 'g-' + m : '', f.name)); row.title = path;
      row.onclick = () => { if (!f.dir) return openFile(path); if (open) openDirs.delete(path); else openDirs.add(path); drawFiles(); }; row.onmouseup = e => { if (e.button === 2) { e.stopPropagation(); popup(e.clientX, e.clientY, fileMenu(path, f)); } };
      list.append(row); if (f.dir && open && depth < 12) await add(path, depth + 1);
    }
    if (!items.length && !depth) list.append(el('p', 'dim', 'This folder is empty.'));
  };
  await add(root, 0); if (me !== filesTurn || left !== 'files') return;
  const old = $('side').querySelector('.tree'), y = old ? old.scrollTop : 0;
  $('side').replaceChildren(panelHead(root.split('/').pop() || '/', iconBtn('.*', 'Show hidden files', () => { hiddenFiles = !hiddenFiles; drawFiles(); }, hiddenFiles ? 'on' : ''), iconBtn('↑', 'Go up one folder', () => cd('..')), iconBtn('×', 'Close', () => toggleLeft('files'))), list); list.scrollTop = y;
}
const quoted = p => /^[\w@%+=:,./-]+$/.test(p) ? p : "'" + p.replace(/'/g, "'\\''") + "'";
function cd(p) { if (cur && cur.inBox) runCommand(cur, 'cd ' + quoted(p)); }
function insertText(s) { if (!cur || !cur.inBox) return; box.setRangeText(s, box.selectionStart, box.selectionEnd, 'end'); box.focus(); refresh(); }
const fileMenu = (path, f) => [...(f.dir ? [{ text: 'Go here', hint: 'cd', run: () => cd(path) }, { text: 'Open here in a new tab', run: () => openTab(null, { cwd: path }) }] : [{ text: 'Open', run: () => openFile(path) }]), { text: 'Open with its usual app', run: () => bridge.openPath(path) }, null,
  { text: 'Put the path in the input', run: () => insertText(quoted(path) + ' ') }, ...(f.dir ? [] : [{ text: 'Ask about it', hint: '@', run: () => fill('What does this do? @' + path.replace(/([\s\\])/g, '\\$1'), 'chat') }]), { text: 'Copy path', run: () => bridge.copy(path) }];

// one open file
let doc = null;
const dirty = () => !!(doc && doc.area && doc.area.value !== doc.text);
function leaveFile() { if (!dirty() || doc.sure) { doc = null; bridge.unsaved(false); return true; } doc.sure = true; doc.say('You have unsaved changes. Do that again to throw them away.', true); setTimeout(() => { if (doc) doc.sure = false; }, 4000); return false; }
async function openFile(path) {
  if (right === 'file' && doc && doc.path === path) return; if (right === 'file' && !leaveFile()) return;
  const v = $('view'), msg = el('p', 'dim'); right = 'file'; drawRight(); const d = doc = { path, say: (s, bad) => { msg.textContent = s; msg.className = bad ? 'err' : 'dim'; } };
  const close = iconBtn('×', 'Close', () => { if (leaveFile()) { right = ''; drawRight(); focusRight(); } }), head = more => panelHead(path.split('/').pop(), ...more, close); v.replaceChildren(head([]), msg); msg.textContent = 'Opening…';
  let r; try { r = await call('read', path); } catch (e) { d.say(e.message, true); return; } if (doc !== d) return;
  Object.assign(d, r); const a = d.area = el('textarea', 'code'); a.value = r.text; d.text = a.value; a.spellcheck = false; a.readOnly = r.fixed; a.setAttribute('aria-label', path);
  const save = async force => { if (r.fixed || !dirty() && !force) return; const text = a.value; try { const x = await call('write', path, text, d.stamp, d.crlf, !!force); if (x.changed) { d.say('This file was changed by something else. ', true); msg.append(button('Save mine anyway', () => save(true)), button('Load the new one', () => { doc = null; right = ''; openFile(path); })); return; } d.stamp = x.stamp; d.text = text; d.sure = false; d.say('Saved.'); mark(); panelsSoon(); } catch (e) { d.say('Not saved: ' + e.message, true); } };
  const sv = button('Save', () => save()), mark = () => { sv.disabled = !dirty(); bridge.unsaved(dirty()); };
  a.oninput = () => { d.say(''); mark(); }; a.onkeydown = e => { if (e.ctrlKey && e.key === 's') { e.preventDefault(); save(); } if (e.key === 'Tab' && !e.shiftKey && !e.ctrlKey) { e.preventDefault(); a.setRangeText('    ', a.selectionStart, a.selectionEnd, 'end'); a.oninput(); } e.stopPropagation(); if (e.key === 'Escape') focusRight(); else shortcut(e, true); };
  v.replaceChildren(head([button('Ask', () => { const s = a.value.slice(a.selectionStart, a.selectionEnd); fill((s ? 'About this part of ' + short(path) + ':\n' + s.slice(0, 4000) + '\n' : '') + (s ? '' : 'What does this do? @' + path.replace(/([\s\\])/g, '\\$1')), 'chat'); }), ...(r.fixed ? [] : [sv])]), msg, a); d.say(r.fixed ? 'You can only read this one.' : short(path)); mark(); a.setSelectionRange(0, 0); a.focus();
}

// git changes
const openDiffs = new Set(); let changesTurn = 0, commitText = '';
async function drawChanges() {
  const me = ++changesTurn, v = $('view'), cwd = cur && cur.place.cwd; if (!cwd) return; let c;
  try { c = await call('changes', cwd); } catch (e) { if (me === changesTurn && right === 'changes') v.replaceChildren(panelHead('Changes', iconBtn('×', 'Close', () => toggleRight('changes'))), el('p', 'err', e.message)); return; }
  const say = el('p', 'err'), act = (what, ...a) => async () => { try { await call(what, ...a); } catch (e) { return void (say.textContent = e.message); } drawChanges(); };
  const head = panelHead(c.root ? c.branch + (c.ahead ? ` ↑${c.ahead}` : '') + (c.behind ? ` ↓${c.behind}` : '') : 'Changes', iconBtn('↻', 'Look again', drawChanges), iconBtn('×', 'Close', () => toggleRight('changes'))), body = el('div', 'changes'), jobs = [];
  const section = (name, files, staged) => {
    if (!files.length) return; const h = el('div', 'chead'); h.append(el('b', '', `${name} · ${files.length}`), el('span', 'grow'), button(staged ? 'Unstage all' : 'Stage all', staged ? act('unstage', c.root, files.map(f => f.path), c.first) : act('stage', c.root, files.map(f => f.path)))); body.append(h);
    for (const f of files) {
      const id = staged + f.path, nu = f.y === '?', n = staged ? f.index : f.work, row = el('div', 'change'), name_ = el('button', 'cname', (f.old && staged ? f.old + ' → ' : '') + f.path), box_ = el('div', 'cdiff'), kind_ = nu ? 'N' : f.conflict ? '!' : staged ? f.x : f.y;
      row.append(el('span', 'ck k' + (kind_ === '!' ? 'D' : kind_), kind_), name_, el('span', 'plus', n[0] ? '+' + n[0] : ''), el('span', 'minus', n[1] ? '-' + n[1] : ''));
      if (staged) row.append(button('Unstage', act('unstage', c.root, [f.path], c.first))); else { const x = button(nu ? 'Trash' : 'Undo', () => { if (x.dataset.sure) return act('discard', c.root, f.path, nu)(); x.dataset.sure = 1; x.textContent = nu ? 'Really trash it?' : 'Really undo?'; }); x.title = nu ? 'Move this new file to the trash' : 'Throw away these changes. This can’t be taken back.'; if (!f.conflict) row.append(x); row.append(button('Stage', act('stage', c.root, [f.path]))); }
      const load = async () => { try { box_.replaceChildren(...hunks(f.path, await call('diff', c.root, f.path, staged, nu))); } catch (e) { box_.textContent = e.message; } };
      name_.onclick = () => { if (openDiffs.delete(id)) box_.replaceChildren(); else { openDiffs.add(id); load(); } }; if (openDiffs.has(id)) jobs.push(load()); body.append(row, box_);
    }
  };
  if (!c.root) { body.append(el('p', 'dim', 'This folder isn’t in a git project.'), button('Start one here', () => { fill('git init', 'cmd'); })); }
  else {
    const staged = c.files.filter(f => f.x !== '.' && !f.conflict), work = c.files.filter(f => f.y !== '.' || f.conflict); section('Ready to commit', staged, true); section('Changes', work, false);
    if (c.more) body.append(el('p', 'dim', `And ${c.more} more files.`)); if (!c.files.length) body.append(el('p', 'dim', 'No changes. Everything is committed.'));
    else {
      const m = el('textarea', 'cmsg'); m.placeholder = 'What did you change?'; m.rows = 3; m.value = commitText; m.oninput = () => { commitText = m.value; }; m.onkeydown = e => e.stopPropagation();
      const go = button(`Commit${staged.length ? ' ' + staged.length + ' file' + (staged.length > 1 ? 's' : '') : ''}`, async () => { go.disabled = true; say.textContent = ''; try { await call('commit', c.root, m.value); commitText = ''; drawChanges(); } catch (e) { say.textContent = e.message; go.disabled = false; } }, 'main'); go.disabled = !staged.length;
      const foot = el('div', 'cfoot'), b = el('div', 'btns'); b.append(go, button('Suggest a message', () => askHere('Suggest a short commit message for what is ' + (staged.length ? 'staged' : 'changed') + ' in git here. Don’t commit anything.')), button('Review with AI', () => askHere('Review my uncommitted changes in git here. Point out bugs and risky parts first. Don’t change anything.'))); foot.append(m, b, say); body.append(foot);
    }
  }
  await Promise.all(jobs); if (me !== changesTurn || right !== 'changes') return; const old = v.querySelector('.changes'), y = old ? old.scrollTop : 0, typing = document.activeElement && document.activeElement.classList.contains('cmsg'); v.replaceChildren(head, body); body.scrollTop = y; if (typing && v.querySelector('.cmsg')) v.querySelector('.cmsg').focus();
}
function askHere(q) { if (!cur || !cur.inBox) return; if (cur.ask) return note(cur, 'The agent is still working in this tab.'); ask(q, {}); box.focus(); }
function hunks(path, text) {
  const parts = text.split(/^(?=@@ )/m), out = []; if (parts.length < 2) return [el('p', 'dim', /Binary files/.test(text) ? 'Not a text file.' : 'Nothing to show: only its name or permissions changed, or it is empty.')];
  for (const h of parts.slice(1)) { const pre = el('pre', 'diff'), b = button('Ask about this', () => fill(`About this change in ${path}:\n${h.slice(0, 4000)}\n`, 'chat'), 'hask'); for (const l of h.replace(/\n$/, '').split('\n')) pre.append(el('span', l[0] === '+' ? 'add' : l[0] === '-' ? 'del' : l[0] === '@' ? 'at' : '', visible(l) + '\n')); const d = el('div', 'hunk'); d.append(pre, b); out.push(d); }
  return out;
}

// conversations: what's open now, and the saved ones
let chatFind = '', chatsTurn = 0;
function chatId() { return Date.now().toString(36) + '-' + [...crypto.getRandomValues(new Uint8Array(6))].map(x => x.toString(16).padStart(2, '0')).join(''); }
function saveChat(t) {
  if (!opt('keepChats') || !t.log.length) return; if (!t.chat) t.chat = { id: chatId(), cwd: t.place.cwd || '' };
  const small = x => { const s = JSON.stringify(x || {}); return s.length < 20000 ? x : { note: 'Too long to keep' }; };
  const turns = t.log.slice(-200).map(a => a.old || { question: a.question, who: a.who, text: a.text, error: a.error, steps: (a.order || []).map(s => s.name ? { name: s.name, input: small(s.input), state: s.state === 'run' ? 'no' : s.state, out: (s.out || '').slice(-8000) } : { text: s.text }) });
  call('chatSave', { id: t.chat.id, title: turns[0].question.slice(0, 90), cwd: t.chat.cwd, model: t.model, session: t.session || null, history: t.history, turns }).then(() => { if (left === 'agents') drawChats(); }, e => note(t, 'Couldn’t save this conversation: ' + e.message));
}
function forgetChat(t) { t.chat = t.session = null; t.log = []; }
async function openChat(id) {
  const there = [...tabs.values()].find(t => t.chat && t.chat.id === id); if (there) return show(there); let c; try { c = await call('chatLoad', id); } catch (e) { return cur && note(cur, 'Couldn’t open it: ' + e.message); }
  if (cur && cur.inBox && !cur.log.length && !cur.ask && cur.state === 'prompt' && cur.place.cwd === c.cwd) return bringBack(cur, c); openTab(null, { cwd: c.cwd, chat: c });
}
function bringBack(t, c) {
  t.chat = { id: c.id, cwd: c.cwd }; t.session = c.session; t.history = c.history || []; t.log = []; if (c.model) t.model = c.model;
  for (const x of c.turns) {
    const a = { old: x, question: x.question, who: x.who || { provider: '', model: '' }, text: x.text, error: x.error, tools: new Map(), el: el('div', 'turnbox past') }; a.el.append(el('p', 'you', x.question), el('div', 'who', a.who.provider + (a.who.model ? ' · ' + a.who.model : ''))); a.body = el('div', 'steps'); a.el.append(a.body);
    if (x.steps && x.steps.length) x.steps.forEach((s, i) => { if (s.name) { const k = toolCard(t, a, { id: 'p' + i, name: s.name, input: s.input }); settle(t, k, s.state, { bad: 'Failed', no: 'Skipped' }[s.state] || ''); if (s.out) output(k, s.out); } else { const d = el('div', 'say'); d.append(...drawText(s.text, false)); a.body.append(d); } }); else a.body.append(...drawText(x.text || '', false));
    if (x.error) a.el.append(el('p', 'err', x.error)); t.log.push(a); t.turns.push(a); t.feed.append(a.el);
  }
  t.answer = null; t.feed.append(el('p', 'note', 'You can go on where you left off.'), t.live); if (t === cur) { pickModel(t.model); refresh(); } toEnd(t);
}
async function drawChats() {
  const me = ++chatsTurn; let saved = []; try { saved = await call('chats'); } catch { /* shown as empty */ } if (me !== chatsTurn || left !== 'agents') return;
  const list = el('div', 'tree'), q = el('input'); q.placeholder = 'Search conversations'; q.value = chatFind; q.id = 'chatq'; const typing = document.activeElement && document.activeElement.id === 'chatq';
  const row = (title, sub, fn, menu, on) => { const b = el('button', 'chat' + (on ? ' on' : '')); b.append(el('span', '', title), el('small', '', sub)); b.onclick = fn; if (menu) b.onmouseup = e => { if (e.button === 2) popup(e.clientX, e.clientY, menu); }; list.append(b); };
  const fill_ = () => {
    list.replaceChildren(); const w = chatFind.toLowerCase().split(/\s+/).filter(Boolean), fits = s => w.every(x => s.toLowerCase().includes(x)), live = [...tabs.values()].filter(t => t.log.length), ids = new Set(live.map(t => t.chat && t.chat.id));
    const now = live.filter(t => fits(t.log.map(a => a.question).join(' '))); if (now.length) list.append(el('h4', '', 'Open now')); for (const t of now) row(t.log[0].question.slice(0, 90), (t.pending ? 'Needs your OK' : t.ask ? 'Working' : t.failed ? 'Ran into a problem' : 'Done') + ' · ' + (t.place.short || ''), () => show(t), null, t === cur);
    let day = ''; for (const c of saved) { if (ids.has(c.id) || !fits(c.title + ' ' + c.words + ' ' + c.cwd)) continue; const d = new Date(c.when * 1000).toDateString(), name = d === new Date().toDateString() ? 'Today' : d === new Date(Date.now() - 864e5).toDateString() ? 'Yesterday' : new Date(c.when * 1000).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' }); if (name !== day) list.append(el('h4', '', day = name)); row(c.title, short(c.cwd) + ' · ' + c.model.replace(':', ' '), () => openChat(c.id), [{ text: 'Open', run: () => openChat(c.id) }, { text: 'Delete', run: () => call('chatDelete', c.id).then(drawChats) }]); }
    if (!list.children.length) list.append(el('p', 'dim', w.length ? 'Nothing matches.' : opt('keepChats') ? 'Your conversations will show up here.' : 'Saving conversations is off in Settings → Privacy.'));
  };
  q.oninput = () => { chatFind = q.value; fill_(); }; q.onkeydown = e => e.stopPropagation(); fill_();
  const use = el('div', 'usage'); for (const [who, l] of Object.entries(limits)) for (const [k, n] of [['five_hour', '5 hours'], ['seven_day', '7 days']]) if (l[k] && l[k].used != null) { const m = el('div', 'meter'), i = el('i'); i.style.width = Math.min(100, l[k].used * 100) + '%'; m.append(i); use.append(el('small', '', `${who}, ${n}: ${Math.round(l[k].used * 100)}% used`), m); }
  const old = $('side').querySelector('.tree'), y = old ? old.scrollTop : 0; $('side').replaceChildren(panelHead('Conversations', iconBtn('+', 'New conversation', () => { if (cur && cur.inBox) { slash(cur, 'new', ''); drawChats(); } }), iconBtn('×', 'Close', () => toggleLeft('agents'))), q, list, use); list.scrollTop = y; if (typing) { q.focus(); q.setSelectionRange(q.value.length, q.value.length); }
}
