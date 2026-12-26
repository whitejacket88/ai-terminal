'use strict';
// ── the manager panel: who checks this project, what you approved, and what happened (backend: app/manager.py) ──
function managerChoice(value, set, none) {
  const s = el('select'); s.append(new Option(none, ''));
  for (const p of found.filter(p => !p.own && !p.note)) for (const m of p.models) s.append(new Option(`${p.label}: ${m}`, p.provider + ':' + m));
  if (value && value !== 'off' && ![...s.options].some(o => o.value === value)) s.append(new Option(value + ' (not available now: you are asked)', value));
  s.value = value; s.onchange = () => set(s.value); return s;
}
function overruleButton(root, key) {
  const b = button('Overrule', () => call('managerOverrule', root, key).then(() => { b.replaceWith(el('span', 'dim', 'Overruled once. Tell the agent to try again; you are still asked.')); }, e => { b.after(el('span', 'err', e.message)); }));
  b.title = 'The manager keeps out of this one action, once'; return b;
}
// Settings kept for one project: an empty value takes it out.
function putFor(key, root, v) { const o = { ...opt(key) }; if (v) o[root] = v; else delete o[root]; put(key, o); }
const DID = { block: 'Blocked', ask: 'Left to you', fine: 'Fine', allowed: 'You allowed', refused: 'You refused' };
let managerTurn = 0;
async function drawManager() {
  const me = ++managerTurn, root = projectOf(cur && (cur.project || cur.place.cwd)), body = el('div', 'manager'), head = panelHead(root ? 'Manager · ' + base(root) : 'Manager', iconBtn('↻', 'Look again', () => drawManager()), iconBtn('×', 'Close', () => toggleRight('manager')));
  if (!root) { body.append(el('p', 'dim', opt('workspace') ? 'Open a project first: the manager works per project.' : 'Choose a workspace folder in the Files panel first. The manager works in its projects.')); return $('view').replaceChildren(head, body); }
  let l = []; try { l = await call('managerLog', root); } catch { /* no log yet */ } if (me !== managerTurn || right !== 'manager') return;
  const who = managerChoice(opt('managerBy')[root] || '', v => { putFor('managerBy', root, v); }, opt('manager') ? `Same as everywhere (${opt('manager')})` : 'No manager'); who.id = 'mwho';
  if (opt('manager')) { who.append(new Option('No manager for this project', 'off')); who.value = opt('managerBy')[root] || ''; }
  const ok = el('textarea'); ok.id = 'approved'; ok.rows = 5; ok.placeholder = 'For example: build the login page, no new packages'; ok.value = opt('approved')[root] || ''; ok.onchange = () => putFor('approved', root, ok.value.trim());
  body.append(el('h4', '', 'Who checks'), who, el('h4', '', 'What you approve'), ok, el('p', 'dim', 'The manager compares what an agent wants to do with this.'), button('Settings and fixed rules', () => openSettings('manager')), el('h4', '', 'What happened'));
  for (const x of l) {
    const r = el('div', 'mlog'); r.append(el('b', x.did === 'block' ? 'bad' : '', DID[x.did] || x.did), ' ', el('small', '', `${x.by === 'rule' ? 'fixed rule' : x.by} · ${x.agent} · ${new Date(x.when * 1000).toLocaleString()}`), el('code', '', visible(x.what))); if (x.why) r.append(el('small', '', x.why)); if (x.key) r.append(' ', overruleButton(root, x.key)); body.append(r);
  }
  if (!l.length) body.append(el('p', 'dim', 'Nothing yet.'));
  const old = $('view').querySelector('.manager'), y = old ? old.scrollTop : 0; $('view').replaceChildren(head, body); body.scrollTop = y;
}
