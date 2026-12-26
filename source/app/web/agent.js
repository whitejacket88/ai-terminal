'use strict';
// ── the agent in the conversation: text and tool cards, in the order they happen (backend: app/agent.py) ─────────
const agentful = t => t.inBox && opt('agentMode') && ['claude', 'codex', 'ollama'].includes((modelOf(t.model) || {}).provider);
const agentTab = id => [...tabs.values()].find(t => t.ag && t.ag.id === id);
const earlyAgent = new Map();
const limits = {};       // how much of each plan is used

// With a workspace the agent works in a project's main folder: the one the tab is in, else the one it already had, else you choose.
function agentAsk(question, context = {}, bare = false) {
  const t = cur, m = modelOf(t && t.model);
  if (!t || !m || !question.trim()) return;
  if (t.ask) return note(t, 'The agent is still working. Stop it, or wait for it to finish.');
  if (!opt('workspace')) return agentGo(t, m, question, context, bare, '', false);
  bridge.cwd(t.id, cwd => {
    const root = projectOf(cwd) || (t.ag && t.ag.root); if (root) return agentGo(t, m, question, context, bare, root, false);
    pickProject('Which project should the agent work in? Type a new name to make one.', p => { if (tabs.has(t.id) && !t.ask) { if (cur !== t) show(t); if (t.state === 'prompt') cd(p); agentGo(t, m, question, context, bare, p, true); } }, () => { if (cur === t && !box.value) fill('# ' + question); });
  });
}
// moved: the terminal is on its way to that folder too
function agentGo(t, m, question, context, bare, root, moved) {
  t.ask = 'agent'; t.stopSoon = false;
  const a = t.answer = { who: m, question, text: '', error: '', busy: true, agent: true, tools: new Map(), texts: [], order: [], el: el('div', 'turnbox') };
  t.log.push(a); t.turns.push(a); if (t.turns.length > 50) t.turns.shift();
  const history = t.history.slice(); t.history.push({ role: 'user', text: question });
  a.el.append(el('p', 'you', question), el('div', 'who', m.provider + (m.model ? ' · ' + m.model : '') + (root ? ' · ' + base(root) : '') + (t.plan ? ' · plan only' : '')));
  a.body = el('div', 'steps'); a.foot = el('div', 'working'); a.foot.append(el('i'), a.doing = el('span', '', 'Starting…')); a.el.append(a.body, a.foot);
  t.feed.append(a.el); if (t.state !== 'busy') t.feed.append(t.live); toEnd(t); refresh(); dot(t);
  const say = fresh => bridge.cwd(t.id, cwd => {
    if (t.stopSoon) { t.ask = null; return agentEnd(t, a, { stopped: true }); }
    bridge.agentSay(t.ag.id, JSON.stringify({ question, bare, history: fresh ? history : [], resume: fresh && old, context: { ...context, cwd: moved ? root : cwd, root } }), err => { if (err) agentEnd(t, a, { error: err }); });
  });
  if (t.ag && t.ag.provider === m.provider && t.ag.root === root) {
    if (t.ag.model !== m.model) { bridge.agentSet(t.ag.id, 'model', m.model); t.ag.model = m.model; }
    return say(false);
  }
  agentClose(t); const old = t.session && t.session.provider === m.provider && (!t.root || t.root === root) ? t.session.id : ''; t.session = null;
  bridge.cwd(t.id, cwd => bridge.agentStart(JSON.stringify({ ...m, cwd: root || cwd, plan: !!t.plan, resume: old }), r => {
    r = JSON.parse(r); if (r.error) return agentEnd(t, a, { error: r.error });
    if (!tabs.has(t.id)) return bridge.agentClose(r.id);
    t.ag = { id: r.id, provider: m.provider, model: m.model, root }; t.root = root;
    for (const ev of earlyAgent.get(r.id) || []) onAgent(r.id, ev);
    earlyAgent.delete(r.id); if (t.ag) say(true);
  }));
}
function agentClose(t) { if (t.ag) { bridge.agentClose(t.ag.id); t.ag = null; } }
function onAgent(id, s) {
  const ev = typeof s === 'string' ? JSON.parse(s) : s, t = agentTab(id);
  if (!t) { if (!earlyAgent.has(id)) earlyAgent.set(id, []); if (ev.t !== 'gone') earlyAgent.get(id).push(ev); return; }
  if (ev.t === 'limit') { limits[ev.who] = ev; return; }
  if (ev.t === 'session') { t.session = { provider: t.ag.provider, id: ev.id }; return; }
  const a = t.answer;
  if (ev.t === 'gone') { t.ag = null; if (a && a.busy) agentEnd(t, a, { error: ev.error || 'The agent ended.' }); return; }
  if (!a || !a.agent || !a.busy) return;
  const end = atEnd(t);
  if (ev.t === 'think') { a.part = null; a.doing.textContent = 'Thinking…'; }
  else if (ev.t === 'begin') { a.part = null; a.doing.textContent = 'Writing…'; }
  else if (ev.t === 'text') {
    if (!a.part) { a.part = { text: '', el: el('div', 'say') }; a.texts.push(a.part); a.order.push(a.part); a.body.append(a.part.el); if (a.text) a.text += '\n\n'; }
    a.part.text += ev.text; a.text += ev.text; a.part.el.replaceChildren(...drawText(a.part.text, true));
  } else if (ev.t === 'note') a.body.append(el('p', 'dim', ev.text));
  else if (ev.t === 'tool') { a.part = null; toolCard(t, a, ev); a.doing.textContent = 'Working…'; }
  else if (ev.t === 'checking') a.doing.textContent = 'The manager is checking this…';
  else if (ev.t === 'blocked') blockedCard(t, a, ev);
  else if (ev.t === 'ask') askCard(t, a, ev);
  else if (ev.t === 'unask') { const c = [...a.tools.values()].find(x => x.req === ev.req); if (c) settle(t, c, 'no', 'Cancelled'); }
  else if (ev.t === 'result') {
    const c = a.tools.get(ev.id);
    if (c) { if (!c.refused) settle(t, c, ev.error ? 'bad' : 'ok', ev.error ? 'Failed' : ''); if (!c.refused && c.name !== 'ExitPlanMode') output(c, ev.text); if (c.name === 'ExitPlanMode' && !c.refused) t.plan = false; }
    a.doing.textContent = 'Working…';
  } else if (ev.t === 'done') { if (!a.text && ev.text) { a.text = ev.text; const p = { text: ev.text, el: a.body.appendChild(el('div', 'say')) }; a.texts.push(p); a.order.push(p); } agentEnd(t, a, ev); }
  if (end) toEnd(t);
}
function agentEnd(t, a, ev) {
  a.busy = false; t.ask = null; t.stopSoon = false; t.pending = null; a.foot.remove();
  for (const c of a.tools.values()) if (c.state === 'run' || c.state === 'ask') { c.refused = true; settle(t, c, 'no', 'Stopped'); }
  if (ev.stopped) a.el.append(el('p', 'dim', 'Stopped.')); else if (ev.error) a.el.append(el('p', 'err', ev.error));
  else if (!a.body.children.length) a.el.append(el('p', 'dim', 'No answer.'));
  redrawText(a);
  if (a.text) t.history.push({ role: 'assistant', text: a.text }); else t.history.pop();
  t.failed = !!ev.error; if (t !== cur || !document.hasFocus()) { t.unseen = true; if (opt('notifyAgent') && !ev.stopped) bridge.notify(ev.error ? 'The agent ran into a problem' : 'The agent is done', a.question); }
  saveChat(t); panelsSoon(); if (left === 'agents') drawChats();
  dot(t); if (t === cur) { refresh(); refreshInsert(); }
}
// When it's finished, the code blocks get their Insert and Copy buttons.
function redrawText(a) { for (const p of a.texts) p.el.replaceChildren(...drawText(p.text, false)); }

const VERBS = { Bash: 'Run', Read: 'Read', Edit: 'Edit', Write: 'Write', NotebookEdit: 'Edit notebook', WebSearch: 'Search the web', WebFetch: 'Open page', ExitPlanMode: 'Plan', Patch: 'Change' };
// Characters that could make a command look different from what it is are written out.
const visible = s => String(s).replace(/[\x00-\x08\x0b-\x1f\x7f-\x9f\u00ad\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff]/g, c => `⟨${c.charCodeAt(0).toString(16).padStart(4, '0')}⟩`);
const short = p => { const h = home(); p = String(p || ''); const c = cur && cur.place.cwd; if (c && c !== '/' && p.startsWith(c + '/')) return p.slice(c.length + 1); return h && p.startsWith(h + '/') ? '~' + p.slice(h.length) : p; };
function toolCard(t, a, ev) {
  if (a.tools.has(ev.id)) return a.tools.get(ev.id);
  const g = ev.input || {}, c = { id: ev.id, name: ev.name, input: g, state: 'run', el: el('div', 'tool') };
  const mcp = /^mcp__(.+?)__(.+)$/.exec(ev.name), head = el('div', 'thead');
  c.icon = el('span', 'ticon'); c.status = el('span', 'tstat');
  const what = ev.name === 'Patch' ? (g.files || []).map(f => short(f.path) + (f.to ? ' → ' + short(f.to) : '')).join(', ') : g.file_path || g.notebook_path ? short(g.file_path || g.notebook_path) : g.query || g.url || g.description || '';
  head.append(c.icon, el('b', '', mcp ? `Use ${mcp[1]}` : VERBS[ev.name] || ev.name), el('span', 'twhat', visible(mcp ? mcp[2] : what)), c.status);
  c.el.append(head);
  if (ev.name === 'Bash') c.el.append(c.code = el('pre', 'tcode', visible(g.command || '')));
  else if (ev.name === 'Edit') c.el.append(fold(diff(g.old_string, g.new_string)));
  else if (ev.name === 'Write') c.el.append(fold(diff('', g.content)));
  else if (ev.name === 'Patch') for (const f of g.files || []) c.el.append(fold(patch(f)));
  else if (ev.name === 'ExitPlanMode') { const p = el('div', 'plan'); p.append(...drawText(g.plan || '', false, true)); c.el.append(p); }
  else if (mcp || !VERBS[ev.name]) c.el.append(fold(el('pre', 'tcode', visible(JSON.stringify(g, null, 2)))));
  a.tools.set(ev.id, c); if (a.order) a.order.push(c); a.body.append(c.el); settle(t, c, 'run', '');
  return c;
}
function settle(t, c, state, text) {
  c.state = state; c.el.className = 'tool ' + state; c.status.textContent = text;
  c.icon.textContent = { run: '', ask: '?', ok: '✓', bad: '!', no: '–' }[state];
  if (state !== 'ask' && c.ask) { c.ask.remove(); c.ask = null; if (t.pending === c) t.pending = null; dot(t); if (t === cur) refresh(); }
}
function fold(node) {
  const box = el('div', 'fold'); box.append(node);
  requestAnimationFrame(() => { if (node.scrollHeight > 230) { box.classList.add('shut'); const b = el('button', 'more', 'Show all'); b.onclick = () => { const s = box.classList.toggle('shut'); b.textContent = s ? 'Show all' : 'Show less'; }; box.append(b); } });
  return box;
}
function patch(f) {
  if (f.kind === 'add' || f.kind === 'delete') return f.kind === 'add' ? diff('', f.diff) : diff(f.diff, '');
  const out = el('pre', 'diff'); for (const l of String(f.diff).replace(/\n$/, '').split('\n')) out.append(el('span', l[0] === '+' ? 'add' : l[0] === '-' ? 'del' : l[0] === '@' ? 'at' : '', visible(l) + '\n')); return out;
}
function output(c, text) {
  c.out = text;
  if (!text.trim() || c.name === 'Edit' || c.name === 'Write') { if (c.state !== 'bad') return; }
  const d = el('details', 'tout'), n = text.split('\n').length;
  d.append(el('summary', '', `Output · ${n} line${n > 1 ? 's' : ''}`), el('pre', '', visible(text))); d.open = c.state === 'bad' || c.name === 'Bash' && n <= 12; c.el.append(d);
}
// Lines removed and added; what both sides share at the start and end is shown once.
function diff(a, b) {
  const x = a ? String(a).split('\n') : [], y = b ? String(b).split('\n') : [], out = el('pre', 'diff'); let i = 0, j = 0;
  while (i < x.length && i < y.length && x[i] === y[i]) i++;
  while (j < x.length - i && j < y.length - i && x[x.length - 1 - j] === y[y.length - 1 - j]) j++;
  const row = (cls, sign, s) => out.append(el('span', cls, sign + ' ' + visible(s) + '\n'));
  x.slice(0, i).slice(-3).forEach(s => row('', ' ', s)); x.slice(i, x.length - j).forEach(s => row('del', '-', s));
  y.slice(i, y.length - j).forEach(s => row('add', '+', s)); x.slice(x.length - j).slice(0, 3).forEach(s => row('', ' ', s));
  return out;
}
function askCard(t, a, ev) {
  const c = a.tools.get(ev.id) || toolCard(t, a, { id: ev.id || ev.req, name: ev.name, input: ev.input });
  c.req = ev.req; c.input = ev.input; settle(t, c, 'ask', 'Needs your OK');
  const row = c.ask = el('div', 'task'), btn = (cls, text, tip, fn) => { const b = el('button', cls, text); b.title = tip; b.onclick = fn; row.append(b); return b; };
  const k = ev.check || {}, plan = ev.name === 'ExitPlanMode', file = ['Edit', 'Write', 'NotebookEdit', 'Patch'].includes(ev.name);
  btn('main', plan ? 'Start' : ev.name === 'Bash' ? 'Run' : 'Allow', keyOf('approve'), () => decide(t, true));
  if (ev.name === 'Bash' && !ev.fixed) btn('', 'Edit', 'Change the command first', e => {
    if (c.edit) return; c.edit = el('textarea', 'tcode'); c.edit.value = ev.input.command; c.edit.rows = Math.min(12, ev.input.command.split('\n').length + 1); c.edit.spellcheck = false; c.code.replaceWith(c.edit); c.edit.focus(); e.target.remove();
  });
  btn('', plan ? 'Keep planning' : 'Skip', 'Esc', () => decide(t, false));
  if (!plan && !k.once) btn('', file ? 'Allow all edits here' : ev.name === 'Bash' ? 'Always run this one' : 'Always allow this tool', 'Until this conversation ends', () => decide(t, true, true));
  const w = ev.name === 'Bash' ? [...new Set(RISKY.filter(r => r[0].test(ev.input.command || '')).map(r => r[1]))] : [];
  if (w.length) row.append(el('span', 'warn', '⚠ ' + w.join(', ')));
  if (k.why) row.append(el('span', 'judged v-' + (k.verdict || 'rule'), (k.by === 'manager' ? k.verdict === 'fine' ? 'Manager: fine. ' : 'Manager: your call. ' : '') + k.why));
  c.el.append(row); t.pending = c; a.doing.textContent = 'Waiting for you';
  if (t !== cur || !document.hasFocus()) { if (opt('notifyAsk')) bridge.notify('The agent needs your OK', ev.name === 'Bash' ? ev.input.command : (VERBS[ev.name] || ev.name) + ' ' + (ev.input.file_path ? short(ev.input.file_path) : c.el.querySelector('.twhat').textContent)); }
  dot(t); if (t === cur) refresh();
}
function blockedCard(t, a, ev) {
  const c = a.tools.get(ev.id); if (!c) return; c.refused = true; settle(t, c, 'no', 'Blocked'); a.doing.textContent = 'Working…';
  const row = el('div', 'task'); row.append(el('span', 'judged v-block', (ev.by === 'manager' ? 'Blocked by the manager: ' : 'Blocked by a fixed rule: ') + ev.why)); if (ev.key) row.append(overruleButton(ev.root, ev.key)); c.el.append(row);
}
// message: typed instead of an answer, "no, do this instead"
function decide(t, allow, always = false, message = '') {
  const c = t.pending; if (!c) return false;
  const command = c.edit && c.edit.value.trim();
  if (allow && c.edit && !command) return true;
  if (c.edit) { c.edit.replaceWith(c.code); if (allow) c.code.textContent = visible(command); c.edit = null; }
  bridge.agentAnswer(t.ag.id, c.req, JSON.stringify({ allow, always, message, ...(allow && command ? { input: { command } } : {}) }));
  c.refused = !allow; settle(t, c, allow ? 'run' : 'no', allow ? '' : 'Skipped'); if (message) c.el.append(el('p', 'dim', 'You: ' + message));
  t.answer.doing.textContent = 'Working…'; if (t === cur) $('ask').focus();
  return true;
}

// ── small markdown: headings, lists, bold, code, tables stay readable text. Built as elements, never as HTML. ────
function inline(node, s) {
  s.split(/(`[^`\n]+`|\*\*[^*\n]+\*\*)/).forEach(x => { if (!x) return; if (/^`.+`$/.test(x)) node.append(el('code', '', x.slice(1, -1))); else if (/^\*\*.+\*\*$/.test(x)) node.append(el('strong', '', x.slice(2, -2))); else node.append(x); });
  return node;
}
function prose(text) {
  const out = []; let list = null, par = null;
  for (const line of text.split('\n')) {
    let m;
    if ((m = /^#{1,6}\s+(.*)/.exec(line))) { out.push(inline(el('h4'), m[1])); list = par = null; }
    else if ((m = /^(\s*)([-*•]|\d+[.)])\s+(.*)/.exec(line))) {
      const tag = /\d/.test(m[2]) ? 'ol' : 'ul'; if (!list || list.localName !== tag) { list = el(tag); if (tag === 'ol') list.start = parseInt(m[2]); out.push(list); }
      const li = inline(el('li'), m[3]); if (m[1].length > 1) li.className = 'deep'; list.append(li); par = null;
    } else if (/^\s*(---+|\*\*\*+)\s*$/.test(line)) { out.push(el('hr')); list = par = null; }
    else if (/^\s*\|.*\|\s*$/.test(line)) { if (!par || par.localName !== 'pre') { par = el('pre', 'table'); out.push(par); } if (!/^[\s|:-]+$/.test(line)) par.append(line.trim() + '\n'); list = null; }
    else if (!line.trim()) { par = null; if (list) list.done = true; }
    else if (list && !list.done && /^\s{2,}/.test(line)) { list.lastChild.append(' '); inline(list.lastChild, line.trim()); }
    else { list = null; if (par && par.localName === 'p') par.append('\n'); else out.push(par = el('p')); inline(par, line); }
  }
  return out;
}
function drawText(text, busy, plain = false) {
  const out = [];
  for (const p of split(text)) {
    if (p.text) { out.push(...prose(p.text)); continue; }
    const c = el('div', 'cmd'), row = el('div'), cp = el('button', '', 'Copy'); cp.onclick = () => bridge.copy(p.code);
    if (p.lang === '' || /^(sh|bash|shell|console|zsh)$/.test(p.lang)) {
      const ins = el('button', 'main', 'Insert'); ins.title = 'Puts it at the prompt. You press Enter to run it.'; if (!plain) ins.dataset.insert = 1; ins.onclick = () => insert(p.code); row.append(ins, cp);
      const w = [...new Set(RISKY.filter(r => r[0].test(p.code)).map(r => r[1]))]; if (w.length) row.append(el('span', 'warn', '⚠ ' + w.join(', ')));
    } else row.append(cp);
    c.append(el('pre', '', p.code)); if (!busy) c.append(row); out.push(c);
  }
  return out;
}
