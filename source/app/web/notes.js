'use strict';
// ── notes: a list in the left panel, the open note on the right. What you type is saved by itself. ──────────────
let nt = null, noteFind = '', notesTurn = 0;
const noteDirty = () => !!(nt && nt.area.value !== nt.text);
const markUnsaved = () => bridge.unsaved(dirty() || noteDirty());
const hereRoot = async () => { const cwd = cur && cur.place.cwd; if (!cwd) return ''; try { return (await call('changes', cwd)).root || cwd; } catch { return cwd; } };
const inFolder = (path, dir) => !!dir && (path === dir || path.startsWith(dir === '/' ? '/' : dir + '/'));

function saveNote(n = nt) {                      // one after the other, so a new note is only made once
  if (!n) return Promise.resolve(); clearTimeout(n.wait);
  return n.line = (n.line || Promise.resolve()).then(async () => {
    const text = n.area.value; if (n.gone || text === n.text || !n.id && !text.trim()) return;
    try { const r = await call('noteSave', n.id, text, n.stamp, n.folder); if (r.apart) n.say('This note was changed somewhere else. What you typed is now a note of its own.', true); else if (n.bad) n.say(''); n.bad = false; n.id = r.id; n.stamp = r.stamp; n.text = text; }
    catch (e) { n.bad = true; n.say('Couldn’t save: ' + e.message, true); }
    markUnsaved(); if (left === 'notes') drawNotes();
  });
}
async function openNote(id, start = '') {
  if (right === 'file' && !leaveFile()) return; if (nt && id && nt.id === id && right === 'note') return nt.area.focus();
  await saveNote(); if (nt && nt.bad && noteDirty()) return; const pin_ = id ? '' : opt('notePin') ? await hereRoot() : ''; let r = { id: '', text: '', stamp: '', folder: pin_ };
  if (id) try { r = await call('noteLoad', id); } catch (e) { if (cur) note(cur, e.message); return; }
  const v = $('view'), a = el('textarea', 'code notetext'), msg = el('p', 'dim'), n = nt = { ...r, area: a, say: (s, bad) => { msg.textContent = s; msg.className = bad ? 'err' : 'dim'; msg.hidden = !s; } }; n.say('');
  a.value = r.text; n.text = a.value; if (start) a.value = start; a.placeholder = 'Write something. The first line is the title.'; a.setAttribute('aria-label', 'Note');
  const part = () => a.value.slice(a.selectionStart, a.selectionEnd), line = () => { const s = a.value.lastIndexOf('\n', a.selectionStart - 1) + 1, e = a.value.indexOf('\n', a.selectionStart); return a.value.slice(s, e < 0 ? undefined : e); };
  const more = iconBtn('⋯', 'More', async () => { const root = await hereRoot(); under(more, [n.folder ? { text: 'Unpin from ' + base(n.folder), run: () => pinNote(n, '') } : { text: 'Pin to ' + base(root), hint: 'shows it first there', off: !root, run: () => pinNote(n, root) }, { text: 'Copy the whole note', run: () => bridge.copy(a.value) }, null, { text: 'Move to the trash', run: () => trashNote(n) }], true); });
  v.replaceChildren(panelHead('Note', button('To input', () => { const s = (part() || line()).trim().replace(/^\$ /, '').replace(/^`([^`]+)`$/, '$1'); if (s) fill(s, 'cmd'); }), button('Ask', () => { const s = part() || a.value; if (s.trim()) fill('\nAbout this note:\n' + s.slice(0, 6000), 'chat'), box.setSelectionRange(0, 0); }), more, iconBtn('×', 'Close', () => { right = ''; drawRight(); focusRight(); })), msg, a);
  v.querySelector('.phead button').title = 'Put the selected text, or the line you’re on, in the input'; v.querySelectorAll('.phead button')[1].title = 'Send the selected text, or the whole note, with a question';
  a.oninput = () => { clearTimeout(n.wait); n.wait = setTimeout(() => saveNote(n), 500); markUnsaved(); };
  a.onkeydown = e => { e.stopPropagation(); if (e.key === 'Escape') focusRight(); else if ((e.ctrlKey || e.metaKey) && e.key === 's') { e.preventDefault(); saveNote(n); } else shortcut(e, true); };
  right = 'note'; drawRight(); a.focus(); a.setSelectionRange(a.value.length, a.value.length); if (start) saveNote(n); if (left === 'notes') drawNotes();
}
async function pinNote(n, to) { n.folder = to; await saveNote(n); if (n.id) try { await call('notePin', n.id, to); } catch (e) { n.say(e.message, true); } if (left === 'notes') drawNotes(); }
async function trashNote(n) {
  if (n.area) { await saveNote(n); if (n.bad && n.area.value !== n.text) return; } if (n.id) try { await call('noteTrash', n.id); } catch (e) { return n.say ? n.say(e.message, true) : cur && note(cur, e.message); }
  if (nt && nt.id === n.id) { nt.gone = true; clearTimeout(nt.wait); nt = null; markUnsaved(); if (right === 'note') { right = ''; drawRight(); } } if (left === 'notes') drawNotes();
}
async function quickNote(text) { try { await call('noteSave', '', text, '', opt('notePin') ? await hereRoot() : ''); if (cur) note(cur, 'Saved as a note. Ctrl+Shift+N shows your notes.'.replace('Ctrl+Shift+N', keyOf('notes') || 'The menu')); if (left === 'notes') drawNotes(); } catch (e) { if (cur) note(cur, 'Couldn’t save the note: ' + e.message); } }

async function drawNotes() {
  const me = ++notesTurn, cwd = cur && cur.place.cwd || ''; let all = [], bad = ''; try { all = await call('notes'); } catch (e) { bad = e.message; } if (me !== notesTurn || left !== 'notes') return;
  const side = $('side'), old = side.querySelector('.tree'), y = old ? old.scrollTop : 0, f = document.activeElement, typing = f && f.id === 'noteq', at = typing ? f.selectionStart : 0, list = el('div', 'tree'), q = el('input'); q.id = 'noteq'; q.placeholder = 'Search notes'; q.value = noteFind; q.setAttribute('aria-label', 'Search notes');
  const row = n => { const b = el('button', 'chat' + (nt && right === 'note' && nt.id === n.id ? ' on' : '')); b.append(el('span', '', n.title), el('small', '', (n.folder ? base(n.folder) + ' · ' : '') + (n.second || new Date(n.when * 1000).toLocaleDateString(undefined, { day: 'numeric', month: 'long', year: 'numeric' })))); b.onclick = () => openNote(n.id);
    b.onmouseup = e => { if (e.button === 2) popup(e.clientX, e.clientY, [{ text: 'Open', run: () => openNote(n.id) }, { text: 'Copy the whole note', run: () => call('noteLoad', n.id).then(r => bridge.copy(r.text)) }, ...(n.folder ? [{ text: 'Unpin from ' + base(n.folder), run: () => pinNote(nt && nt.id === n.id ? nt : { ...n }, '') }] : []), null, { text: 'Move to the trash', run: () => trashNote(nt && nt.id === n.id ? nt : { ...n }) }]); }; return b; };
  const fill_ = () => {
    const w = noteFind.toLowerCase().split(/\s+/).filter(Boolean), l = all.filter(n => w.every(x => (n.words + ' ' + n.folder).toLowerCase().includes(x))), here = l.filter(n => inFolder(cwd, n.folder)), rest = l.filter(n => !here.includes(n)); list.replaceChildren();
    if (here.length) list.append(el('h4', '', 'For this folder'), ...here.map(row)); if (rest.length) list.append(el('h4', '', here.length ? 'Other notes' : 'Notes'), ...rest.map(row));
    if (!l.length) list.append(el('p', bad ? 'err' : 'dim', bad || (w.length ? 'Nothing matches.' : 'No notes yet. Click + to write one, or type /note and what you want to remember.')));
  };
  q.oninput = () => { noteFind = q.value; fill_(); }; q.onkeydown = e => { if (e.key === 'Escape' && q.value) { e.stopPropagation(); q.value = noteFind = ''; fill_(); } else if (!e.ctrlKey) e.stopPropagation(); }; fill_();
  side.replaceChildren(panelHead('Notes', iconBtn('+', 'New note', () => openNote('')), iconBtn('×', 'Close', () => toggleLeft('notes'))), q, list); list.scrollTop = y; if (typing) { q.focus(); q.setSelectionRange(at, at); }
}
