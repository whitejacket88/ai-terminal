'use strict';
// ── colors in the input. The text you see is drawn behind the (see-through) text box. ───────────────────────────
const WORDS = new Set('if then else elif fi for while until do done case esac in function select time !'.split(' ')), CARRY = new Set('sudo env time xargs exec nohup command then else elif do if while until !'.split(' '));
const TOKEN = /(\s+)|(#.*)|('[^']*'?)|("(?:\\.|[^"\\])*"?)|(\$\{[^}]*\}?|\$\w+|\$[?#@*!$-])|(&&|\|\||;;|[0-9]?>&[0-9]|[0-9&]?>>?|<<?<?|[|;&()`]|\$\()|((?:\\.|[^\s'"$`|;&()<>\\]|\\$)+)|([\s\S])/gy;
function colored(t, text, typing = true) {
  const out = []; let head = true, start = true, m; TOKEN.lastIndex = 0; const add = (c, s) => out.push(c ? el('span', c, s) : s);
  while (TOKEN.lastIndex < text.length && (m = TOKEN.exec(text))) {
    const [all, sp, com, q1, q2, v, op, w] = m;
    if (sp) { add('', all); start = true; if (all.includes('\n')) head = true; continue; }
    if (com && start) add('k-com', all);
    else if (com) { add('', '#'); TOKEN.lastIndex -= all.length - 1; }
    else if (q1 || q2) { add('k-str', all); head = false; }
    else if (v) { add('k-var', all); head = false; }
    else if (op) { add('k-op', all); if (!/[<>]/.test(op)) head = true; }
    else if (w && head && /^\w+=/.test(w)) add('k-var', all);
    else if (w && head && start) {
      const known = programs.has(w) || t.names.has(w) || w.includes('/') || w.startsWith('~') || WORDS.has(w), half = typing && TOKEN.lastIndex === text.length;
      add(WORDS.has(w) ? 'k-key' : known ? 'k-cmd' : half ? '' : 'k-bad', all); if (!CARRY.has(w)) head = false;
    } else if (w) { add(w[0] === '-' && start ? 'k-flag' : WORDS.has(w) && /^(do|done|then|fi|in|else)$/.test(w) ? 'k-key' : /[/~]/.test(w) ? 'k-path' : '', all); if (/^(do|then|else)$/.test(w)) head = true; }
    else { add('', all); head = false; }
    start = false;
  }
  return out;
}

// ── Vim keys for the input (a setting). Normal, insert and visual mode; counts, operators, text objects, repeat. ──
const vim = { mode: 'insert', keys: [], reg: '', line: false, undo: [], redo: [], find: null, last: null, from: 0, anchor: 0 };
const vimOn = () => opt('vim') && cur && cur.inBox;
const kind = (c, big) => c === undefined || /\s/.test(c) ? 0 : big || /\w/.test(c) ? 1 : 2;
const V = {
  bol: (s, p) => s.lastIndexOf('\n', p - 1) + 1, eol: (s, p) => { const i = s.indexOf('\n', p); return i < 0 ? s.length : i; },
  w(s, p, big) { const k = kind(s[p], big); while (p < s.length && k && kind(s[p], big) === k) p++; while (p < s.length && !kind(s[p])) p++; return p; },
  b(s, p, big) { p--; while (p > 0 && !kind(s[p])) p--; const k = kind(s[p], big); while (p > 0 && kind(s[p - 1], big) === k) p--; return Math.max(0, p); },
  e(s, p, big) { p++; while (p < s.length && !kind(s[p])) p++; const k = kind(s[p], big); while (p + 1 < s.length && kind(s[p + 1], big) === k) p++; return Math.min(p, Math.max(0, s.length - 1)); },
  find(s, p, k, c, n) { let i = p; const back = k === 'F' || k === 'T', lo = V.bol(s, p), hi = V.eol(s, p); while (n--) { do i += back ? -1 : 1; while (i >= lo && i < hi && s[i] !== c); if (i < lo || i >= hi) return -1; } return k === 't' ? i - 1 : k === 'T' ? i + 1 : i; },
  pair(s, p) { const o = '([{', c = ')]}'; let i = p; while (i < s.length && !(o + c).includes(s[i])) i++; if (i >= s.length) return -1; const f = o.includes(s[i]), a = s[i], b = f ? c[o.indexOf(a)] : o[c.indexOf(a)]; let d = 0; for (let j = i; j >= 0 && j < s.length; j += f ? 1 : -1) { if (s[j] === a) d++; if (s[j] === b && !--d) return j; } return -1; },
  object(s, p, a, c) {                    // iw aw i" a( …: [from, to)
    if (c === 'w' || c === 'W') { const big = c === 'W', k = kind(s[p], big); let x = p, y = p; while (x > 0 && kind(s[x - 1], big) === k) x--; while (y < s.length && kind(s[y], big) === k) y++; if (a) { const z = y; while (y < s.length && /[ \t]/.test(s[y])) y++; if (y === z) while (x > 0 && /[ \t]/.test(s[x - 1])) x--; } return [x, y]; }
    if ('"\'`'.includes(c)) { const lo = V.bol(s, p), hi = V.eol(s, p), q = []; for (let i = lo; i < hi; i++) if (s[i] === c && s[i - 1] !== '\\') q.push(i); for (let i = 0; i + 1 < q.length; i += 2) if (p <= q[i + 1]) return a ? [q[i], q[i + 1] + 1] : [q[i] + 1, q[i + 1]]; return null; }
    const n = 'b()'.includes(c) ? 0 : '[]'.includes(c) ? 1 : 'B{}'.includes(c) ? 2 : -1; if (n < 0) return null; const o = '([{'[n], e = ')]}'[n]; let x = p, y, d = 0; if (s[x] === e) x--; for (; x >= 0; x--) { if (s[x] === e) d++; if (s[x] === o && !d--) break; } if (x < 0) return null; y = V.pair(s, x); return y < 0 ? null : a ? [x, y + 1] : [x + 1, y];
  } };
function vimSet(s, p, change = true) { if (change && s !== box.value) { vim.undo.push([box.value, box.selectionStart]); vim.redo = []; } box.value = s; p = Math.max(0, Math.min(p, s.length)); box.setSelectionRange(p, p); }
function vimMode(m) { vim.mode = m; vim.keys = []; if (m === 'normal') { const p = box.selectionStart; if (p > V.bol(box.value, p) && p === V.eol(box.value, p)) box.setSelectionRange(p - 1, p - 1); } refresh(); }
function vimInsert(p) { box.setSelectionRange(p, p); vim.from = p; vim.before = box.value; vim.mode = 'insert'; }
// [count] motion → {to, incl(usive), line}, 'wait' when a key is still missing, or null
function vimMotion(k, s, p, n, given) {
  const c = k[0]; let q = p;
  const many = f => { for (let i = 0; i < n; i++) q = f(q); return { to: q }; };
  if (c === 'h') return { to: Math.max(V.bol(s, p), p - n) }; if (c === 'l' || c === ' ') return { to: Math.min(V.eol(s, p), p + n) };
  if ('wW'.includes(c)) return many(x => V.w(s, x, c === 'W')); if ('bB'.includes(c)) return many(x => V.b(s, x, c === 'B')); if ('eE'.includes(c)) return { ...many(x => V.e(s, x, c === 'E')), incl: true };
  if (c === '0') return { to: V.bol(s, p) }; if (c === '^' || c === '_') { const b = V.bol(s, p); return { to: b + /^[ \t]*/.exec(s.slice(b))[0].length }; } if (c === '$') return { to: V.eol(s, p) };
  if (c === 'G') return { to: given ? s.split('\n').slice(0, n - 1).join('\n').length + (n > 1 ? 1 : 0) : V.bol(s, s.length), line: true }; if (c === 'g') return k.length < 2 ? 'wait' : k[1] === 'g' ? { to: 0, line: true } : null;
  if (c === 'j' || c === 'k') { const col = p - V.bol(s, p); for (let i = 0; i < n; i++) { if (c === 'j') { const e = V.eol(s, q); if (e >= s.length) return i ? { to: q, line: true } : null; q = Math.min(e + 1 + col, V.eol(s, e + 1)); } else { const b = V.bol(s, q); if (!b) return i ? { to: q, line: true } : null; q = Math.min(V.bol(s, b - 1) + col, b - 1); } } return { to: q, line: true }; }
  if ('fFtT'.includes(c)) { if (k.length < 2) return 'wait'; vim.find = [c, k[1]]; const i = V.find(s, p, c, k[1], n); return i < 0 ? null : { to: i, incl: 'ft'.includes(c) }; }
  if (c === ';' || c === ',') { if (!vim.find) return null; let f = vim.find[0]; if (c === ',') f = f === f.toLowerCase() ? f.toUpperCase() : f.toLowerCase(); const i = V.find(s, p, f, vim.find[1], n); return i < 0 ? null : { to: i, incl: 'ft'.includes(f) }; }
  if (c === '%') { const i = V.pair(s, p); return i < 0 ? null : { to: i, incl: true }; }
  return null;
}
function vimDo(op, a, b, line) {
  const s = box.value; if (a > b) [a, b] = [b, a]; if (line) { a = V.bol(s, a); b = V.eol(s, b); }
  vim.reg = s.slice(a, b); vim.line = !!line; if (op === 'y') { box.setSelectionRange(a, a); return; }
  if (line && op === 'd') { if (b < s.length) b++; else if (a > 0) a--; }
  vimSet(s.slice(0, a) + s.slice(b), a); if (op === 'c') vimInsert(a);
}
function vimKey(e) {                      // true: handled here
  if (!vimOn()) return false; const k = e.key;
  if (vim.mode === 'insert') {
    if (k !== 'Escape') return false; if (!box.value) { vim.mode = 'normal'; refresh(); return !cur.pending && cur.state !== 'busy'; }
    const p = box.selectionStart; if (vim.before !== undefined && vim.before !== box.value) { vim.undo.push([vim.before, vim.from]); vim.redo = []; }
    if (vim.last && vim.last.open) { vim.last.text = box.value.length >= (vim.before || '').length && p >= vim.from ? box.value.slice(vim.from, p) : ''; vim.last.open = false; } vim.before = undefined;
    if (p > V.bol(box.value, p)) box.setSelectionRange(p - 1, p - 1); vimMode('normal'); return true;
  }
  if (k === 'Escape') { const busy = vim.keys.length || vim.mode === 'visual'; vim.keys = []; vim.mode = 'normal'; refresh(); return !!busy; }
  if (e.ctrlKey && k === 'r') { const r = vim.redo.pop(); if (r) { vim.undo.push([box.value, box.selectionStart]); box.value = r[0]; box.setSelectionRange(r[1], r[1]); } refresh(); return true; }
  if (e.ctrlKey || e.altKey || k.length > 1) { if (k === 'Backspace') { vimFeed('h'); return true; } return false; }
  vimFeed(k); return true;
}
function vimFeed(k, again = false) {
  vim.keys.push(k); const r = vimRun(vim.keys.slice()); if (r === 'wait') return refresh(); const keys = vim.keys; vim.keys = [];
  if (r === 'change' && !again) vim.last = { keys, open: vim.mode === 'insert', text: '' };
  const s = box.value, p = box.selectionStart; if (vim.mode !== 'insert' && p > V.bol(s, p) && p === V.eol(s, p)) box.setSelectionRange(p - 1, p - 1); refresh();
}
function vimRun(keys) {
  const s = box.value, p = box.selectionStart, all = keys.join(''), m = /^([1-9]\d*)?(?:([dcy])([1-9]\d*)?)?([\s\S]*)$/.exec(all), given = m[1] || m[3], n = Math.min(500, (Number(m[1]) || 1) * (Number(m[3]) || 1)), op = m[2], k = [...m[4]], c = k[0];
  if (!c && !(op && vim.mode === 'visual')) return 'wait';
  if (vim.mode === 'visual') {
    if (op || 'xsoV'.includes(c)) { const a = Math.min(vim.anchor, p), b = Math.max(vim.anchor, p) + 1; if (c === 'o' && !op) { box.setSelectionRange(vim.anchor, vim.anchor); vim.anchor = p; return; } vim.mode = 'normal'; vimDo(op || (c === 's' ? 'c' : 'd'), a, b); return op === 'y' ? '' : 'change'; }
    if (c === 'v') { vim.mode = 'normal'; return; } if ('ia'.includes(c)) { if (k.length < 2) return 'wait'; const o = V.object(s, p, c === 'a', k[1]); if (o) { vim.anchor = o[0]; box.setSelectionRange(o[1] - 1, o[1] - 1); } return; }
    const r = vimMotion(k, s, p, n, given); if (r === 'wait') return r; if (r) box.setSelectionRange(r.to, r.to); return;
  }
  if (op) {
    const done = op === 'y' ? '' : 'change';
    if (c === op) { let b = p; for (let i = 1; i < n; i++) { const e = V.eol(s, b); if (e < s.length) b = e + 1; } vimDo(op, p, b, true); return done; }
    if ('ia'.includes(c)) { if (k.length < 2) return 'wait'; const o = V.object(s, p, c === 'a', k[1]); if (!o) return; vimDo(op, o[0], o[1]); return done; }
    if (op === 'c' && 'wW'.includes(c) && kind(s[p])) { let q = p - 1; for (let i = 0; i < n; i++) q = i || kind(s[p], c === 'W') === kind(s[p + 1], c === 'W') ? V.e(s, i ? q : p, c === 'W') : p; vimDo('c', p, q + 1); return done; }
    const r = vimMotion(k, s, p, n, given); if (r === 'wait') return r; if (!r) return; vimDo(op, Math.min(p, r.to), Math.max(p, r.to) + (r.incl && !r.line ? 1 : 0), r.line); return done;
  }
  const end = V.eol(s, p), bol = V.bol(s, p);
  if (c === 'i') { vimInsert(p); return 'change'; } if (c === 'a') { vimInsert(Math.min(end, p + 1)); return 'change'; } if (c === 'I') { vimInsert(bol + /^[ \t]*/.exec(s.slice(bol))[0].length); return 'change'; } if (c === 'A') { vimInsert(end); return 'change'; }
  if (c === 'o') { vimSet(s.slice(0, end) + '\n' + s.slice(end), end + 1); vimInsert(end + 1); return 'change'; } if (c === 'O') { vimSet(s.slice(0, bol) + '\n' + s.slice(bol), bol); vimInsert(bol); return 'change'; }
  if (c === 'x' || c === 's') { vimDo(c === 'x' ? 'd' : 'c', p, Math.min(end, p + n)); return 'change'; } if (c === 'X') { vimDo('d', Math.max(bol, p - n), p); return 'change'; }
  if (c === 'D' || c === 'C') { vimDo(c === 'D' ? 'd' : 'c', p, end); return 'change'; } if (c === 'S') { vimDo('c', p, p, true); return 'change'; } if (c === 'Y') { vimDo('y', p, p, true); box.setSelectionRange(p, p); return; }
  if (c === 'r') { if (k.length < 2) return 'wait'; if (p + n <= end) vimSet(s.slice(0, p) + k[1].repeat(n) + s.slice(p + n), p + n - 1); return 'change'; }
  if (c === '~') { const x = s.slice(p, Math.min(end, p + n)); vimSet(s.slice(0, p) + [...x].map(y => y === y.toUpperCase() ? y.toLowerCase() : y.toUpperCase()).join('') + s.slice(p + x.length), p + x.length); return 'change'; }
  if (c === 'p' || c === 'P') { const x = vim.reg.repeat(n); if (!x) return; if (vim.line) { const y = Array(n).fill(vim.reg).join('\n'); if (c === 'p') vimSet(s.slice(0, end) + '\n' + y + s.slice(end), end + 1); else vimSet(s.slice(0, bol) + y + '\n' + s.slice(bol), bol); } else { const i = c === 'p' ? Math.min(end, p + 1) : p; vimSet(s.slice(0, i) + x + s.slice(i), i + x.length - 1); } return 'change'; }
  if (c === 'J') { if (end < s.length) vimSet(s.slice(0, end) + ' ' + s.slice(end + 1).replace(/^[ \t]+/, ''), end); return 'change'; }
  if (c === 'u') { for (let i = 0; i < n; i++) { const u = vim.undo.pop(); if (!u) break; vim.redo.push([box.value, box.selectionStart]); box.value = u[0]; box.setSelectionRange(u[1], u[1]); } return; }
  if (c === 'v') { vim.mode = 'visual'; vim.anchor = p; return; }
  if (c === '.') { const l = vim.last; if (!l) return; vim.keys = []; for (const x of l.keys) vimFeed(x, true); if (vim.mode === 'insert') { const q = box.selectionStart; box.value = box.value.slice(0, q) + l.text + box.value.slice(q); box.setSelectionRange(q + l.text.length, q + l.text.length); vim.last = { ...l, open: true }; vimKey({ key: 'Escape' }); vim.last = l; } return; }
  const r = vimMotion(k, s, p, n, given); if (r === 'wait') return r; if (r) { box.setSelectionRange(r.to, r.to); return; } if (c === 'j') older(1); else if (c === 'k') older(-1);
}
// What's drawn behind the text box: your text in color, the grey suggestion, and Vim's block cursor.
function drawInput(t, v, mode, hint) {
  const typed = el('span', 'typed'), g = $('ghost'); typed.append(...(opt('colors') && t.inBox && mode === 'cmd' ? colored(t, v) : [v])); g.replaceChildren(typed, hint ? hint.slice(v.length) : '​');
  const block = vimOn() && vim.mode !== 'insert'; box.classList.toggle('block-caret', block);
  if (block) { const a = box.selectionStart, from = vim.mode === 'visual' ? Math.min(a, vim.anchor) : a, to = vim.mode === 'visual' ? Math.max(a, vim.anchor) + 1 : a + 1, c = el('span', 'typed vimlayer'); c.append(v.slice(0, from), el('span', 'vcur', v.slice(from, to).replace(/^\n|^$/, x => ' ' + x)), v.slice(to)); g.append(c); }
  $('vim').hidden = !vimOn(); $('vim').textContent = vim.mode.toUpperCase(); g.scrollTop = box.scrollTop;
}
