'use strict';
// ── the workspace: one folder whose folders are your projects. Agents start inside a project. ───────────────────
let projectsOpen = false;       // the file panel shows the projects instead of the tab's folder
const withSlash = dir => dir.replace(/\/$/, '') + '/';
// The main folder of the project that this folder is in, or ''.
function projectOf(path) {
  const ws = opt('workspace'); if (!ws || !path || !path.startsWith(withSlash(ws))) return '';
  const name = path.slice(withSlash(ws).length).split('/')[0]; return name && name[0] !== '.' ? withSlash(ws) + name : '';
}
async function projects(seen) { const ws = opt('workspace'), l = await call('files', ws); if (seen) seen.set(ws, namesOf(l)); return l.filter(f => f.dir && f.name[0] !== '.').map(f => ({ name: f.name, path: withSlash(ws) + f.name })); }

// Pick a project, or type a new name to make one. done(path); cancelled() if you leave it.
async function pickProject(title, done, cancelled = () => {}, onlyNew = false) {
  let list; try { list = await projects(); } catch (e) { cancelled(); return showError(`Your workspace folder can’t be opened (${e.message}). Choose another one in the Files panel.`); }
  const make = name => call('make', opt('workspace'), name, true).then(p => { panelsSoon(); done(p); }, e => { cancelled(); showError(e.message); });
  openList(title, (onlyNew ? [] : list).map(p => ({ text: p.name, hint: 'project', run: () => done(p.path) })),
    q => q && (onlyNew || !list.some(p => p.name === q)) ? [{ text: q, hint: 'make this new project', run: () => make(q) }] : [], cancelled);
}
// For anything that starts an agent. then(project folder, or '' without a workspace)
function inProject(what, then, cancelled) {
  if (!opt('workspace')) return then('');
  const go = cwd => { const p = projectOf(cwd); if (p) then(p); else pickProject(`${what}: which project? Type a new name to make one.`, then, cancelled); };
  if (cur && !cur.agent) bridge.cwd(cur.id, go); else go(cur && cur.project || '');
}
const PROGRAMS = { claude: 'Claude Code', codex: 'Codex', grok: 'Grok' };
function launch(provider, model = 'default', prompt = '') {
  inProject(PROGRAMS[provider], root => openTab({ provider, model, key: provider + ':' + model, prompt }, { cwd: root, project: root }));
}

// in the file panel
function useWorkspace(path) { put('workspace', path); projectsOpen = true; if (left !== 'files') toggleLeft('files'); else drawFiles(); }
function showProjects() { projectsOpen = true; drawFiles(); }
function openProject(path) { projectsOpen = false; if (cur && cur.inBox && cur.state === 'prompt') cd(path); else openTab(null, { cwd: path }); }
function workspaceBar() {
  const ws = opt('workspace'), d = el('div', projectsOpen ? 'on' : ''); d.id = 'wsbar';
  if (!ws) { d.append(button('Choose a workspace folder…', () => bridge.pickFolder())); d.title = 'One folder that holds your projects. Agents then start inside a project.'; return d; }
  const b = button('Workspace: ' + base(ws), () => { projectsOpen = !projectsOpen; drawFiles(); }); b.title = ws + '\nShows your projects';
  d.append(b, iconBtn('…', 'Change the workspace', () => under(d.lastChild, [{ text: 'Choose another folder…', run: () => bridge.pickFolder() }, { text: 'Stop using a workspace', hint: 'keeps the folder', run: () => { put('workspace', ''); projectsOpen = false; drawFiles(); } }], true)));
  return d;
}
async function projectList(seen) {
  const list = el('div', 'tree'), here = projectOf(cur && (cur.project || cur.place.cwd)); let l = [];
  const add = button('+ New project', () => pickProject('Name of the new project', openProject, undefined, true)); add.id = 'newproject'; list.append(add);
  try { l = await projects(seen); } catch (e) { list.append(el('p', 'err', 'This folder can’t be opened: ' + e.message)); return list; }
  for (const p of l) {
    const r = el('button', 'file dir project' + (p.path === here ? ' picked' : '')); r.dataset.path = p.path; r.title = p.path; r.append(el('i', '', '▸'), el('span', '', p.name)); r.onclick = () => openProject(p.path);
    r.onmouseup = e => { if (e.button === 2) { e.stopPropagation(); popup(e.clientX, e.clientY, [{ text: 'Open here', run: () => openProject(p.path) }, { text: 'Open in a new tab', run: () => openTab(null, { cwd: p.path }) }, null, { text: 'Open in the system’s file manager', run: () => bridge.openPath(p.path) }, { text: 'Copy path', run: () => bridge.copy(p.path) }]); } };
    list.append(r);
  }
  if (!l.length) list.append(el('p', 'dim', 'No projects yet.')); return list;
}
