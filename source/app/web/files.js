'use strict';
// ── the file manager in the left panel: browse, search, make, rename, copy, move, trash ─────────────────────────
const openDirs = new Set(), picked = new Set(); let hiddenFiles = false, filesTurn = 0, marks = new Map(), fileFind = '', lastPick = '', clip = null, naming = null, fileNews = ['', false], filesRoot = '', dragged = null;
const up = p => p.replace(/\/[^/]*$/, '') || '/', join = (dir, name) => (dir === '/' ? '' : dir) + '/' + name, base = p => p.split('/').pop() || '/';
const sizeOf = n => n < 1000 ? n + ' bytes' : n < 1e6 ? (n / 1e3).toFixed(n < 1e4 ? 1 : 0) + ' kB' : n < 1e9 ? (n / 1e6).toFixed(1) + ' MB' : (n / 1e9).toFixed(1) + ' GB';
const count = l => l.length === 1 ? base(l[0]) : l.length + ' items';
function news(text, bad = false) { fileNews = [text, bad]; const p = $('fnews'); if (p) { p.textContent = text; p.className = bad ? 'err' : 'dim'; p.hidden = !text; } }

async function drawFiles() {
  const me = ++filesTurn, root = cur && cur.place.cwd, seen = new Map();
  if (!root) return $('side').replaceChildren(panelHead('Files', iconBtn('×', 'Close', () => toggleLeft('files'))), el('p', 'dim', 'Looking for this tab’s folder…'));     // never what was there before
  if (root !== filesRoot) { filesRoot = root; picked.clear(); lastPick = ''; fileFind = ''; fileNews = ['', false]; naming = null; }
  if (projectsOpen && opt('workspace')) {
    const l = await projectList(seen); if (me !== filesTurn || left !== 'files') return; filesSeen = seen;
    return $('side').replaceChildren(panelHead('Files', iconBtn('↻', 'Look again', () => drawFiles()), iconBtn('×', 'Close', () => toggleLeft('files'))), workspaceBar(), l);
  }
  const list = el('div', 'tree'); list.tabIndex = -1; list.dataset.path = root;
  if (fileFind) {
    let r; try { r = await call('search', root, fileFind, hiddenFiles); } catch (e) { r = { files: [] }; news(e.message, true); }
    for (const f of r.files) list.append(fileRow(f.path, f, 0, f.rel));
    if (!r.files.length) list.append(el('p', 'dim', r.more ? 'Nothing found yet: this folder is too big to search all of it.' : 'Nothing found.')); else if (r.more) list.append(el('p', 'dim', 'There may be more. Type more to narrow it down.'));
  } else {
    try { const c = await call('changes', root); marks = new Map(c.files.map(f => [c.root + '/' + f.path, f.y === '?' ? 'new' : f.conflict ? 'bad' : 'mod'])); } catch { marks = new Map(); }
    const add = async (dir, depth) => {
      if (naming && !naming.path && naming.dir === dir) list.append(nameRow(depth));
      let items; try { items = await call('files', dir); seen.set(dir, namesOf(items)); } catch (e) { seen.set(dir, ''); list.append(el('p', 'dim', e.message)); return; }
      for (const f of items) {
        if (!hiddenFiles && f.name[0] === '.') continue; const path = join(dir, f.name);
        list.append(naming && naming.path === path ? nameRow(depth, f) : fileRow(path, f, depth)); if (f.dir && openDirs.has(path) && depth < 12) await add(path, depth + 1);
      }
      if (!items.length && !depth) list.append(el('p', 'dim', 'This folder is empty.'));
    };
    await add(root, 0);
  }
  if (me !== filesTurn || left !== 'files') return; filesSeen = seen;
  const side = $('side'), old = side.querySelector('.tree'), y = old ? old.scrollTop : 0, had = document.activeElement, inTree = had && had.closest && had.closest('#side .tree'), inFind = had && had.id === 'fileq', at = inFind ? had.selectionStart : 0;
  for (const p of [...picked]) if (![...list.children].some(r => r.dataset.path === p)) picked.delete(p);
  const q = el('input'); q.id = 'fileq'; q.placeholder = 'Search this folder'; q.value = fileFind; q.setAttribute('aria-label', 'Search this folder'); let wait = 0;
  q.oninput = () => { clearTimeout(wait); wait = setTimeout(() => { fileFind = q.value.trim(); drawFiles(); }, 180); }; q.onkeydown = e => { if (e.key === 'Escape') { if (!q.value) return; e.stopPropagation(); q.value = fileFind = ''; clearTimeout(wait); drawFiles(); } else if (!e.ctrlKey) e.stopPropagation(); };
  const say = el('p', fileNews[1] ? 'err' : 'dim', fileNews[0]); say.id = 'fnews'; say.hidden = !fileNews[0]; say.setAttribute('role', 'status');
  const plus = iconBtn('+', 'New file or folder', () => under(plus, [{ text: 'New file', run: () => startNew(root, false) }, { text: 'New folder', run: () => startNew(root, true) }]));
  side.replaceChildren(panelHead(base(root), plus, iconBtn('.*', 'Show hidden files', () => { hiddenFiles = !hiddenFiles; drawFiles(); }, hiddenFiles ? 'on' : ''), iconBtn('↑', 'Go up one folder', () => cd('..')), iconBtn('↻', 'Look again', () => { news(''); drawFiles(); }), iconBtn('×', 'Close', () => toggleLeft('files'))), workspaceBar(), q, list, say);
  list.scrollTop = y; list.onkeydown = treeKeys; dropOn(list, root);
  list.onmouseup = e => { if (e.button === 2 && !e.target.closest('.file')) popup(e.clientX, e.clientY, folderMenu(root)); };
  list.onmousedown = e => { if (e.button === 0 && !e.target.closest('.file')) { picked.clear(); drawPicked(); } };
  const n = $('fname'); if (n) { n.focus(); const dot = naming.path && !naming.isDir ? n.value.lastIndexOf('.') : 0; n.setSelectionRange(0, dot > 0 ? dot : n.value.length); n.scrollIntoView({ block: 'nearest' }); }
  else if (inFind) { q.focus(); q.setSelectionRange(at, at); } else if (inTree) focusRow(lastPick);
}
// An agent makes files without a command of yours: look now and then, and draw only when something came or went.
let filesSeen = new Map(), looking = false;
const namesOf = l => l.map(f => f.name + (f.dir ? '/' : '')).join('\n');
function agentPlace(t) {                // a tab with a program has no prompt that tells where it is
  bridge.place(t.id, r => { const p = JSON.parse(r); if (!tabs.has(t.id) || !p.cwd || p.cwd === t.place.cwd || t.place.cwd && p.cwd === home()) return; t.place = p; if (t === cur) panelsSoon(); });      // once it ended, only your home folder is left to tell
}
setInterval(async () => {
  if (cur && cur.agent && (left || right)) agentPlace(cur);
  const busy = () => left !== 'files' || naming || dragged || fileFind || document.querySelector('.popup'); if (looking || busy()) return;
  looking = true; const seen = filesSeen;
  try { for (const [dir, was] of seen) { const now = await call('files', dir).then(namesOf, () => ''); if (seen !== filesSeen || busy()) break; if (now !== was) { drawFiles(); break; } } } finally { looking = false; }
}, 1200);
const rows = () => [...document.querySelectorAll('#side .file[data-path]')], rowOf = p => rows().find(r => r.dataset.path === p);
function focusRow(p) { const r = rowOf(p) || document.querySelector('#side .tree'); if (r) r.focus(); }
function drawPicked() { for (const r of rows()) { r.classList.toggle('picked', picked.has(r.dataset.path)); r.classList.toggle('cut', !!(clip && clip.move && clip.paths.includes(r.dataset.path))); } }
function pick(path, e = {}) {
  const l = rows().map(r => r.dataset.path);
  if (e.shiftKey && lastPick && l.includes(lastPick)) { const a = l.indexOf(lastPick), b = l.indexOf(path); picked.clear(); for (const p of l.slice(Math.min(a, b), Math.max(a, b) + 1)) picked.add(p); }
  else { if (e.ctrlKey || e.metaKey) { if (!picked.delete(path)) picked.add(path); } else { picked.clear(); picked.add(path); } lastPick = path; }
  drawPicked();
}
function openRow(path, isDir) { if (!isDir) return openFile(path); if (fileFind) { cd(path); return; } if (!openDirs.delete(path)) openDirs.add(path); drawFiles(); }

function fileRow(path, f, depth, label) {
  const open = !fileFind && openDirs.has(path), row = el('button', 'file ' + (f.dir ? 'dir' : '')), m = marks.get(path) || (f.dir && [...marks.keys()].some(k => k.startsWith(path + '/')) ? 'mod' : '');
  row.dataset.path = path; row.dataset.dir = f.dir ? '1' : ''; row.style.paddingLeft = 10 + depth * 14 + 'px'; row.append(el('i', '', f.dir ? (open ? '▾' : '▸') : ''), el('span', m ? 'g-' + m : '', label || f.name));
  row.title = path + (f.when ? '\n' + (f.dir ? '' : sizeOf(f.size) + ', ') + 'changed ' + new Date(f.when * 1000).toLocaleString() : '') + (f.link ? '\nThis is a link' : '');
  if (picked.has(path)) row.classList.add('picked'); if (clip && clip.move && clip.paths.includes(path)) row.classList.add('cut');
  row.onclick = e => { pick(path, e); if (!e.ctrlKey && !e.metaKey && !e.shiftKey) openRow(path, f.dir); };
  row.onmouseup = e => { if (e.button !== 2) return; e.stopPropagation(); if (!picked.has(path)) pick(path); popup(e.clientX, e.clientY, fileMenu(path, f)); };
  row.draggable = true; row.ondragstart = e => { if (!picked.has(path)) pick(path); dragged = topmost(); e.dataTransfer.effectAllowed = 'copyMove'; e.dataTransfer.setData('text/plain', dragged.map(quoted).join(' ') + ' '); };   // onto the input: puts the path there
  row.ondragend = () => { dragged = null; for (const r of document.querySelectorAll('.dropping')) r.classList.remove('dropping'); };
  if (f.dir) dropOn(row, path); return row;
}
const topmost = () => [...picked].filter(p => ![...picked].some(o => o !== p && p.startsWith(o + '/')));      // a folder already brings what is in it
function dropOn(node, dir) {
  node.ondragover = e => { if (!dragged) return; e.preventDefault(); e.stopPropagation(); e.dataTransfer.dropEffect = e.ctrlKey ? 'copy' : 'move'; for (const r of document.querySelectorAll('.dropping')) if (r !== node) r.classList.remove('dropping'); node.classList.add('dropping'); };
  node.ondragleave = () => node.classList.remove('dropping');
  node.ondrop = e => { if (!dragged) return; e.preventDefault(); e.stopPropagation(); node.classList.remove('dropping'); const l = dragged; dragged = null; transfer(l, dir, !e.ctrlKey); };
}

// naming: a text field in the row's place
function startNew(dir, isDir) { fileFind = ''; if (dir !== filesRoot) openDirs.add(dir); naming = { dir, isDir }; news(''); drawFiles(); }
function startRename(path, isDir) { if (fileFind) { fileFind = ''; for (let d = up(path); d.length > filesRoot.length; d = up(d)) openDirs.add(d); } naming = { path, isDir }; news(''); drawFiles(); }
function nameRow(depth, f) {
  const row = el('div', 'file naming'), i = el('input'), n = naming; i.id = 'fname'; i.value = f ? f.name : ''; i.placeholder = n.isDir ? 'Folder name' : 'File name'; i.setAttribute('aria-label', i.placeholder); row.style.paddingLeft = 10 + depth * 14 + 'px'; row.append(el('i', '', n.isDir ? '▸' : ''), i);
  const end = async (ok, left_ = false) => {
    if (naming !== n || n.busy) return; const name = i.value.trim(); if (!ok || !name || f && name === f.name) { naming = null; await drawFiles(); return focusRow(lastPick); }
    n.busy = true; let to; try { to = n.path ? await call('rename', n.path, name) : await call('make', n.dir, name, n.isDir); } catch (e) { n.busy = false; news(e.message, true); if (left_) { naming = null; drawFiles(); } else if (i.isConnected) i.focus(); return; }
    naming = null; if (n.path) moved(n.path, to); picked.clear(); picked.add(to); lastPick = to; news(''); await drawFiles(); focusRow(to); if (!n.path && !n.isDir) openFile(to);
  };
  i.onkeydown = e => { e.stopPropagation(); if (e.key === 'Enter') end(true); if (e.key === 'Escape') end(false); }; i.onblur = () => { if (i.isConnected && document.hasFocus()) end(true, true); }; return row;
}
function moved(from, to) {                 // keep what's open pointing at the right place
  const fix = p => p === from ? to : p.startsWith(from + '/') ? to + p.slice(from.length) : p;
  for (const p of [...openDirs]) if (fix(p) !== p) { openDirs.delete(p); openDirs.add(fix(p)); }
  if (doc && fix(doc.path) !== doc.path) { doc.path = fix(doc.path); const b = document.querySelector('#view .phead b'); if (b) b.textContent = base(doc.path); if (!dirty()) doc.say(short(doc.path)); }
}
async function transfer(paths, dir, move) {
  if (!paths.length) return; news(move ? 'Moving…' : 'Copying…'); let r; try { r = await call('transfer', paths, dir, move); } catch (e) { r = { done: [], error: e.message }; }
  if (move) for (const [a, b] of r.done) moved(a, b); const to = r.done.map(x => x[1]);
  if (to.length) { picked.clear(); to.forEach(p => picked.add(p)); lastPick = to[0]; if (dir !== filesRoot) openDirs.add(dir); }
  news(r.error || (to.length ? `${move ? 'Moved' : 'Copied'} ${count(to)} to ${dir === filesRoot ? 'this folder' : base(dir)}.` : ''), !!r.error); await drawFiles(); if (right === 'changes') drawChanges();
}
async function trash(paths) {
  if (!paths.length) return; if (doc && dirty() && paths.some(p => doc.path === p || doc.path.startsWith(p + '/'))) return news('The open file has changes you haven’t saved. Save or close it first.', true);
  const l = rows().map(r => r.dataset.path), next = l.slice(l.indexOf(paths.at(-1)) + 1).find(p => !paths.some(o => p === o || p.startsWith(o + '/')));
  try { await call('trash', paths); news(`Moved ${count(paths)} to the trash.`); } catch (e) { news(e.message, true); }
  if (doc && paths.some(p => doc && (doc.path === p || doc.path.startsWith(p + '/')))) { leaveFile(); right = ''; drawRight(); }
  picked.clear(); lastPick = next || ''; if (next) picked.add(next); await drawFiles(); if (right === 'changes') drawChanges();
}
function keep(move) { const l = topmost(); if (!l.length) return; clip = { paths: l, move }; news(`${move ? 'Cut' : 'Copied'} ${count(l)}. Paste it where you want it.`); drawPicked(); }
function pasteFiles(dir) { if (!clip) return; const c = clip; if (c.move) clip = null; transfer(c.paths, dir, c.move); }
const placeFor = path => { const r = rowOf(path); return !path || !r ? filesRoot : r.dataset.dir ? path : up(path); };

function treeKeys(e) {
  if (e.target.id === 'fname') return; const l = rows(), r = e.target.closest('.file'), i = l.indexOf(r), path = r && r.dataset.path, isDir = !!(r && r.dataset.dir), k = e.key, ctrl = (e.ctrlKey || e.metaKey) && !e.shiftKey && !e.altKey;
  const go = n => { const t = l[Math.max(0, Math.min(l.length - 1, n))]; if (t) { pick(t.dataset.path, { shiftKey: e.shiftKey }); t.focus(); } };
  if (k === 'ArrowDown') go(i + 1); else if (k === 'ArrowUp') go(i < 0 ? 0 : i - 1); else if (k === 'Home') go(0); else if (k === 'End') go(l.length - 1);
  else if (k === 'ArrowRight' && isDir && !fileFind) { if (openDirs.has(path)) go(i + 1); else openRow(path, true); }
  else if (k === 'ArrowLeft' && r && !fileFind) { if (isDir && openDirs.has(path)) openRow(path, true); else if (up(path) !== filesRoot) { const p = rowOf(up(path)); if (p) { pick(p.dataset.path); p.focus(); } } }
  else if (k === 'F2' && r) startRename(path, isDir); else if ((k === 'Delete' || k === 'Backspace' && e.metaKey) && !e.shiftKey && picked.size) trash(topmost());
  else if (ctrl && k === 'a') { l.forEach(x => picked.add(x.dataset.path)); drawPicked(); } else if (ctrl && k === 'c') keep(false); else if (ctrl && k === 'x') keep(true); else if (ctrl && k === 'v') pasteFiles(placeFor(path));
  else if (k === 'Escape') { if (clip || picked.size) { clip = null; picked.clear(); news(''); drawPicked(); } else focusRight(); } else return;
  e.preventDefault(); e.stopPropagation();
}

const folderMenu = dir => [{ text: 'New file', run: () => startNew(dir, false) }, { text: 'New folder', run: () => startNew(dir, true) }, { text: 'Paste', hint: 'Ctrl+V', off: !clip, run: () => pasteFiles(dir) }, null, { text: 'Open in the system’s file manager', run: () => bridge.openPath(dir) }, { text: 'Copy path', run: () => bridge.copy(dir) }];
function fileMenu(path, f) {
  const l = topmost(), edit = [{ text: 'Cut', hint: 'Ctrl+X', run: () => keep(true) }, { text: 'Copy', hint: 'Ctrl+C', run: () => keep(false) }], bin = { text: l.length > 1 ? `Move ${l.length} items to the trash` : 'Move to the trash', hint: 'Delete', run: () => trash(l) };
  if (picked.size > 1) return [{ text: picked.size + ' selected' }, null, ...edit, { text: 'Copy paths', run: () => bridge.copy(l.join('\n')) }, { text: 'Put the paths in the input', run: () => insertText(l.map(quoted).join(' ') + ' ') }, null, bin];
  return [...(f.dir ? [{ text: 'Go here', hint: 'cd', run: () => cd(path) }, { text: 'Open here in a new tab', run: () => openTab(null, { cwd: path }) }] : [{ text: 'Open', run: () => openFile(path) }]), { text: 'Open with its usual app', run: () => bridge.openPath(path) }, null,
    ...(f.dir && !fileFind ? [{ text: 'New file in here', run: () => startNew(path, false) }, { text: 'New folder in here', run: () => startNew(path, true) }] : []), { text: 'Rename', hint: 'F2', run: () => startRename(path, f.dir) }, { text: 'Duplicate', run: () => transfer([path], up(path), false) }, ...edit, { text: f.dir ? 'Paste in here' : 'Paste', hint: 'Ctrl+V', off: !clip, run: () => pasteFiles(f.dir ? path : up(path)) }, null,
    { text: 'Put the path in the input', run: () => insertText(quoted(path) + ' ') }, ...(f.dir ? [] : [{ text: 'Ask about it', hint: '@', run: () => fill('What does this do? @' + path.replace(/([\s\\])/g, '\\$1'), 'chat') }]), { text: 'Copy path', run: () => bridge.copy(path) }, null, bin];
}
