'use strict';
// ── updates: a line in the menu when there is one, and the buttons on the About page ────────────────────────────
let upd = {}, updNews = ['', false], updBusy = false, updReady = false;
const setUpdate = s => { upd = s || {}; drawDot(); if (setOpen && setAt === 'about') drawSettings(); };
const drawDot = () => $('me').classList.toggle('news', !!upd.new || updReady);
const updCheck = fresh => call('updCheck', !!fresh).then(setUpdate);
const updMenu = () => updReady ? [{ text: 'Restart to finish the update', run: () => bridge.restart() }, null] : upd.new ? [{ text: updBusy ? `Updating to ${upd.latest}…` : `Update to ${upd.latest}`, off: updBusy, run: () => { openSettings('about'); updRun('updInstall'); } }, null] : [];
async function updRun(what) {
  if (updBusy) return; updBusy = true; updNews = [{ updCheck: 'Asking GitHub…', updBack: 'Going back…', updSetup: 'Installing. The first time this takes a few minutes. You can keep working.' }[what] || 'Downloading the new version and trying it out. You can keep working.', false]; const was = upd.current; setUpdate(upd); let s = null;
  try { s = await call(what, ...(what === 'updCheck' ? [true] : [])); updNews = [{ updSetup: `Installed ${s.current}. From now on, start Claude Terminal from ${info.mac ? 'Applications in your home folder' : 'your apps menu'}.`, updCheck: s.new ? `There is a new version: ${s.latest}.` : s.latest ? 'You have the newest version.' : 'There are no releases on GitHub yet.' }[what] || (s.current === was ? 'You have the newest version.' : `Version ${s.current} is ready. Restart to use it.`), false]; if (s.installed) updReady = s.current !== s.version; }
  catch (e) { updNews = [e.message, true]; } updBusy = false; setUpdate(s || upd);
}
function updRow() {
  const d = el('div'), b = el('div', 'btns'), p = el('p', updNews[1] ? 'err' : 'dim', updNews[0]), add = (t, f, c) => { const x = button(t, f, c); x.disabled = updBusy; b.append(x); }; p.hidden = !updNews[0]; p.setAttribute('role', 'status');
  if (updReady) add('Restart now', () => bridge.restart(), 'main'); else if (upd.installed && upd.new) add('Update to ' + upd.latest, () => updRun('updInstall'), 'main');
  if (upd.installed) { add('Check for updates', () => updRun('updCheck')); if (upd.previous && !updReady) add('Go back to ' + upd.previous, () => updRun('updBack')); }
  else add('Install this version', () => updRun('updSetup'));
  if (upd.url) add('What’s new', () => bridge.openUrl(upd.url)); if (upd.installed === false) d.append(el('p', 'dim', `You’re running a copy from a project folder, and that never updates itself. Installing puts a copy of its own on this computer, which does. ${upd.current ? `Installed now: ${upd.current}.` : 'Nothing is installed yet.'}`)); d.append(b, p); return d;
}
