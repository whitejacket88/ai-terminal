'use strict';
// ── GitHub: your account and picture, repositories, push, pull, branches and pull requests. Nothing is sent until you click. ──
let gha = { login: '' }, ghLogin = null, ghRepos = null, ghPulls = null, ghFind = '', ghDir = '', ghNews = ['', false], ghTurn = 0, ghNew = null, gitNews = ['', false], gitBusy = false, gform = null;
const signedIn = () => !!gha.login;
function setAccount(a) { const was = gha.login; gha = a || { login: '' }; if (gha.login !== was) { ghRepos = ghPulls = null; } drawMe(); if (right === 'github') drawGithub(); }
const loadAccount = fresh => call('ghAccount', !!fresh).then(setAccount, () => {});
function drawMe() {
  const me = $('me'), show_ = opt('ghPicture') && signedIn() && /^data:image\/(png|jpeg|gif|webp);base64,[A-Za-z0-9+/=]+$/.test(gha.picture || ''); me.classList.toggle('pic', show_); me.title = signedIn() ? `Menu · @${gha.login} on GitHub` : 'Menu';
  if (show_) { const i = el('img'); i.alt = ''; i.src = gha.picture; me.replaceChildren(i); } else me.textContent = ((opt('ghPicture') && gha.login) || info.user || '?')[0].toUpperCase();
}
function openGithub() { if (setOpen) closeSettings(); if (right !== 'github') toggleRight('github'); }
const said = (e, set) => { set([e.message, true]); };

// signing in: gh gives a code, you type it on github.com in your own browser
async function signIn() {
  if (ghLogin) return; const mine = ghLogin = {}; ghNews = ['', false]; drawGithub();
  try { Object.assign(mine, await call('ghLogin')); if (ghLogin !== mine) return void call('ghStop').catch(() => {}); drawGithub(); const a = await call('ghWait'); if (ghLogin !== mine) return; ghLogin = null; ghNews = [`Signed in as ${a.login}.`, false]; setAccount(a); }
  catch (e) { if (ghLogin !== mine) return; ghLogin = null; ghNews = [e.message, true]; drawGithub(); }
}
function signInStop() { ghLogin = null; call('ghStop').catch(() => {}); drawGithub(); }

async function drawGithub() {
  const me = ++ghTurn, v = $('view'), root = signedIn() && cur && cur.place.cwd ? await call('changes', cur.place.cwd).then(c => c.root, () => '') : '', at = root ? await call('ghWhere', root).catch(() => ({})) : {}; if (me !== ghTurn || right !== 'github') return;
  const body = el('div', 'changes gh'), say = el('p', ghNews[1] ? 'err' : 'dim', ghNews[0]), old = v.querySelector('.gh'), y = old ? old.scrollTop : 0, f = document.activeElement, keepFocus = f && f.closest('.gh') && f.id ? [f.id, f.selectionStart] : null; say.hidden = !ghNews[0]; say.setAttribute('role', 'status');
  const head = panelHead('GitHub', iconBtn('↻', 'Look again', () => { ghRepos = ghPulls = null; ghNews = ['', false]; loadAccount(true).then(drawGithub); }), iconBtn('×', 'Close', () => toggleRight('github')));
  if (gha.installed === false) body.append(el('p', '', 'This uses GitHub’s own program, gh, which isn’t installed yet.'), button('Put the install command in the input', () => fill(info.mac ? 'brew install gh' : 'sudo apt install gh', 'cmd')), button('Check again', () => loadAccount(true).then(drawGithub)));
  else if (ghLogin) {
    if (!ghLogin.code) body.append(el('p', 'dim', 'Asking GitHub for a code…')); else { body.append(el('p', '', '1. Copy this code'), el('div', 'ghcode', ghLogin.code), el('p', '', '2. Open GitHub, sign in there and type the code'), el('p', 'dim', 'This page goes on by itself when you’re done. Only use a code you asked for yourself.')); const b = el('div', 'btns'); b.append(button('Copy the code', () => bridge.copy(ghLogin.code)), button('Open GitHub', () => bridge.openUrl(ghLogin.url), 'main')); body.append(b); }
    const c = el('div', 'btns'); c.append(button('Cancel', signInStop)); body.append(c);
  } else if (!signedIn()) body.append(el('p', '', 'Sign in to see and clone your repositories, push, pull and open pull requests.'), button('Sign in to GitHub', signIn, 'main'), el('p', 'dim', 'You sign in on github.com in your browser. This app never sees your password; GitHub’s own program (gh) keeps the login.'), ...(gha.problem ? [el('p', 'err', gha.problem)] : []));
  else {
    const who = el('div', 'ghme'), names = el('div', 'grow'), pic = el('span', 'ghpic'); if (/^data:image\//.test(gha.picture || '')) { const i = el('img'); i.alt = ''; i.src = gha.picture; pic.append(i); } else pic.textContent = gha.login[0].toUpperCase();
    names.append(el('b', '', gha.name || gha.login), el('small', '', '@' + gha.login + (gha.offline ? ' · no connection' : '')));
    const out = button('Sign out', async () => { if (!out.dataset.sure) { out.dataset.sure = 1; out.textContent = 'Really sign out?'; ghNews = ['This also signs out gh in your terminal.', false]; say.textContent = ghNews[0]; say.hidden = false; return; } try { const a = await call('ghLogout', gha.login); ghNews = ['Signed out.', false]; setAccount(a); } catch (e) { said(e, x => ghNews = x); drawGithub(); } }); who.append(pic, names, out); body.append(who, say);
    if (at.slug) pullsPart(body, root, at); reposPart(body, root);
  }
  if (!signedIn()) body.append(say); v.replaceChildren(head, body); body.scrollTop = y; if (keepFocus && $(keepFocus[0])) { const n = $(keepFocus[0]); n.focus(); if (n.setSelectionRange && keepFocus[1] != null) n.setSelectionRange(keepFocus[1], keepFocus[1]); }
}
const ghHead = (name, ...more) => { const h = el('div', 'chead'); h.append(el('b', '', name), el('span', 'grow'), ...more); return h; };
function field(id, label, value, on, tag = 'input') { const l = el('label', 'ghfield'), i = el(tag); i.id = id; i.value = value; i.oninput = () => on(i.value); i.onkeydown = e => { if (!e.ctrlKey) e.stopPropagation(); }; l.append(el('span', '', label), i); return l; }

// this project's pull requests
function pullsPart(body, root, at) {
  const list = el('div'); body.append(ghHead('Pull requests · ' + at.slug, button('New', async () => { try { ghNew = { root, body: '', draft: false, ...await call('ghPullStart', root) }; ghNews = ['', false]; } catch (e) { said(e, x => ghNews = x); } drawGithub(); }), button('On GitHub', () => bridge.openUrl('https://github.com/' + at.slug))));
  if (ghNew && ghNew.root === root) {
    const n = ghNew, b = el('div', 'btns'), go = button('Open the pull request', async () => { go.disabled = true; go.textContent = 'Sending…'; try { const url = await call('ghPullMake', root, n.title, n.body, n.base, n.draft); ghNew = null; ghPulls = null; ghNews = ['The pull request is open.', false]; bridge.openUrl(url); } catch (e) { said(e, x => ghNews = x); } drawGithub(); }, 'main'), d = el('label'), c = el('input'); c.type = 'checkbox'; c.checked = n.draft; c.onchange = () => { n.draft = c.checked; }; d.append(c, ' Draft'); b.append(go, button('Cancel', () => { ghNew = null; drawGithub(); }), d);
    const box_ = el('div', 'ghform'); box_.append(el('p', 'dim', `Sends the commits on ${n.branch} to GitHub and asks to add them to ${n.base}.`), field('prtitle', 'Title', n.title, x => { n.title = x; }), field('prbody', 'What it does', n.body, x => { n.body = x; }, 'textarea'), field('prbase', 'Add it to', n.base, x => { n.base = x; }), b); body.append(box_);
  }
  body.append(list); const draw = () => {
    if (ghPulls.error) return list.replaceChildren(el('p', 'err', ghPulls.error)); list.replaceChildren(...ghPulls.list.map(p => { const r = el('button', 'chat'); r.append(el('span', '', `#${p.n} ${p.title}`), el('small', '', `${p.who} · ${p.branch}${p.draft ? ' · draft' : ''}`)); r.onclick = e => popup(e.clientX, e.clientY, [{ text: 'Open on GitHub', run: () => bridge.openUrl(p.url) }, { text: 'Switch to its branch', run: async () => { try { await call('ghPullOpen', root, p.n); ghNews = [`You’re on ${p.branch} now.`, false]; } catch (x) { said(x, y => ghNews = y); } replace_(); drawGithub(); } }]); return r; }));
    if (!ghPulls.list.length) list.append(el('p', 'dim', 'No open pull requests.'));
  };
  if (ghPulls && ghPulls.slug === at.slug) return draw(); list.append(el('p', 'dim', 'Loading…')); call('ghPulls', root).then(l => { ghPulls = { slug: at.slug, list: l }; }, e => { ghPulls = { slug: at.slug, error: e.message }; }).then(() => { if (list.isConnected) draw(); });
}

// your repositories
function reposPart(body, root) {
  const start = root ? up(root) : (cur && cur.place.cwd) || '~';        // not inside another project
  const list = el('div'), dir = field('ghdir', 'Clone into', ghDir || short(start), x => { ghDir = x; }), find = field('ghfind', 'Find one, or type owner/name', ghFind, x => { ghFind = x; draw(); }); body.append(ghHead('Your repositories'), find, dir, list);
  const clone = async (name, b) => { b.disabled = true; b.textContent = 'Cloning…'; let to; const into = ghDir || start; try { to = await call('ghClone', name, into); ghNews = [`Cloned to ${short(to)}. It’s open in a new tab.`, false]; } catch (e) { ghNews = [e.message, true]; } if (to) openTab(null, { cwd: to }); drawGithub(); if (left === 'files') drawFiles(); };
  const row = r => { const d = el('div', 'change'), n = el('button', 'cname ghname', r.name.startsWith(gha.login + '/') ? r.name.slice(gha.login.length + 1) : r.name), b = button('Clone', () => clone(r.name, b)); n.title = r.name + (r.about ? '\n' + r.about : ''); n.onclick = e => popup(e.clientX, e.clientY, [{ text: r.name }, { text: 'Open on GitHub', run: () => bridge.openUrl(r.url) }, { text: 'Copy its address', run: () => bridge.copy(r.url + '.git') }]); d.append(n, el('small', 'dim', r.private === undefined ? '' : r.private ? 'Private' : 'Public'), b); return d; };
  const draw = () => {
    if (!ghRepos) return list.replaceChildren(el('p', 'dim', 'Loading…')); if (ghRepos.error) return list.replaceChildren(el('p', 'err', ghRepos.error)); const w = ghFind.toLowerCase().split(/\s+/).filter(Boolean), l = ghRepos.filter(r => w.every(x => (r.name + ' ' + r.about).toLowerCase().includes(x))), typed = ghFind.trim().replace(/^https:\/\/github\.com\//, '').replace(/(\.git)?\/?$/, '');
    list.replaceChildren(...l.map(row)); if (/^[\w-]+\/[\w.-]+$/.test(typed) && !l.some(r => r.name.toLowerCase() === typed.toLowerCase())) list.append(row({ name: typed, about: '', url: 'https://github.com/' + typed })); else if (!l.length) list.append(el('p', 'dim', w.length ? 'Nothing matches.' : 'You have no repositories yet.')); if (ghRepos.length >= 100) list.append(el('p', 'dim', 'These are the 100 you used last. Type owner/name for another one.'));
  };
  draw(); if (!ghRepos) call('ghRepos').then(l => { ghRepos = l; }, e => { ghRepos = { error: e.message }; }).then(() => { if (list.isConnected) draw(); });
}

// the git panel's top row: branch, pull, push or publish
async function gitDo(what, words, done, ...args) {
  if (gitBusy) return false; gitBusy = true; gitNews = [words, false]; drawChanges(); let ok = true;
  try { await call(what, ...args); gitNews = [done, false]; gform = null; } catch (e) { ok = false; gitNews = e.message === 'DIVERGED' ? ['You and GitHub both have new commits. Merging joins them.', true, () => gitDo('ghPull', 'Merging…', 'Merged. Push to send it to GitHub.', args[0], true)] : [e.message, true]; }
  gitBusy = false; replace_(); if (right === 'changes') drawChanges(); if (left === 'files') drawFiles(); return ok;
}
function replace_() { if (cur && cur.inBox) bridge.place(cur.id, s => { const t = cur; t.place = JSON.parse(s); refresh(); }); }      // the prompt shows the branch
function gitBar(c, at) {
  const box_ = el('div', 'gitbar'), b = el('div', 'btns'), r = c.root, off = x => { x.disabled = gitBusy; return x; }, branch = off(button((c.branch === '(detached)' ? 'No branch' : c.branch) + ' ▾', () => under(branch, [
    ...at.local.slice(0, 30).map(l => ({ text: l.name, on: l.on, run: () => l.on || gitDo('gitSwitch', 'Switching…', `You’re on ${l.name} now.`, r, l.name, 'local') })), ...(at.away.length ? [null, { text: 'Only on GitHub' }, ...at.away.slice(0, 30).map(n => ({ text: n, run: () => gitDo('gitSwitch', 'Switching…', `You’re on ${n} now.`, r, n, 'away') }))] : []), null, { text: 'New branch…', run: () => { gform = { kind: 'branch', root: r, name: '' }; drawChanges(); } }]))); branch.title = 'Switch branch or make a new one'; b.append(branch);
  if (at.remote) {
    const pull = off(button('Pull' + (c.behind ? ' ↓' + c.behind : ''), () => gitDo('ghPull', 'Getting the newest version…', 'You have the newest version.', r))), push = off(button('Push' + (c.ahead ? ' ↑' + c.ahead : ''), () => gitDo('ghPush', 'Sending your commits…', 'Your commits are on GitHub.', r), c.ahead || !at.upstream && !c.first ? 'main' : '')); pull.title = 'Get new commits from GitHub'; push.title = 'Send your commits to GitHub'; pull.disabled = gitBusy || !at.upstream; push.disabled = gitBusy || c.first; const look = off(button('Check', () => gitDo('gitFetch', 'Asking GitHub…', 'Checked. The numbers are up to date.', r))); look.title = 'See if there is anything new, without changing your files'; b.append(pull, push, look);
  } else { const p = off(button('Publish to GitHub', () => { if (!signedIn()) return openGithub(); gform = { kind: 'publish', root: r, name: base(r).replace(/[^\w.-]+/g, '-'), private: true }; drawChanges(); })); p.disabled = gitBusy || c.first; p.title = c.first ? 'Commit something first' : 'Make a new repository from this project'; b.append(p); }
  b.append(button('GitHub', openGithub)); box_.append(b);
  if (gform && gform.root === r) {
    const f = gform, pub = f.kind === 'publish', go = off(button(pub ? 'Publish' : 'Make the branch', () => pub ? gitDo('ghPublish', 'Publishing…', `It’s on GitHub now, ${f.private ? 'private' : 'public'}.`, r, f.name, f.private) : gitDo('gitSwitch', 'Making it…', `You’re on ${f.name.trim()} now.`, r, f.name, 'new'), 'main')), k = el('div', 'btns'), i = field('gname', pub ? 'Name on GitHub' : 'Name of the new branch', f.name, x => { f.name = x; }), form = el('div', 'ghform'); i.querySelector('input').addEventListener('keydown', e => { if (e.key === 'Enter') go.click(); if (e.key === 'Escape') { gform = null; drawChanges(); } }); form.append(i);
    if (pub) form.append(choice({ private: 'Private: only you can see it', public: 'Public: everyone can see it' }, f.private ? 'private' : 'public', x => { f.private = x === 'private'; }), el('p', 'dim', 'Sends every commit on this branch, with all older versions of the files in it. Check that there are no passwords in them.')); k.append(go, button('Cancel', () => { gform = null; drawChanges(); })); form.append(k); box_.append(form);
  }
  const p = el('p', gitNews[1] ? 'err' : 'dim', gitNews[0]); p.id = 'gitnews'; p.hidden = !gitNews[0]; p.setAttribute('role', 'status'); box_.append(p); if (gitNews[2]) box_.append(off(button('Pull and merge', gitNews[2]))); return box_;
}
