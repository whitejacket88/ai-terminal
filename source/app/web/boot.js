'use strict';
// Last: connects the page to the program (app/main.py) once every script is there.
new QWebChannel(qt.webChannelTransport, ch => {
  bridge = ch.objects.bridge;
  bridge.output.connect((id, b) => { const t = tabs.get(id); if (t) feed_(t, b); else { if (!early.has(id)) early.set(id, []); early.get(id).push(b); } });
  bridge.exited.connect((id, code) => {
    const t = tabs.get(id); if (!t) return;
    if (t.ask) { const c = cur; cur = t; stop(); cur = c; }
    if (t.agent && code && !t.closing) { t.dead = true; t.term.write(`\r\n[ended with code ${code}. Close this tab with Ctrl+Shift+W]\r\n`); return; }
    drop(t);
  });
  bridge.secret.connect((id, on) => { const t = tabs.get(id); if (t) { t.hush = on; secretLook(t); } });
  setInterval(() => { for (const t of cur ? panesOf(cur.g) : []) if (t !== cur && t.state === 'busy') drawStill(t); }, 5000);      // how long it has been running
  bridge.photoPicked.connect(usePhoto); bridge.folderPicked.connect(useWorkspace);
  bridge.ai.connect(onAi); bridge.cartState.connect(onCart); bridge.cartWanted.connect(cartWanted);
  bridge.completed.connect(onCompleted);
  bridge.agentEvent.connect(onAgent);
  bridge.ran.connect((n, s) => { const f = calls.get(n); calls.delete(n); if (f) f(JSON.parse(s)); });
  bridge.models.connect(s => { found = JSON.parse(s); pickModel(cur && cur.model); if (setOpen && setAt === 'cli') drawSettings(); });
  bridge.settings(s => {
    prefs = JSON.parse(s);
    bridge.about(a => {
      info = JSON.parse(a); apply(); edges(); if (opt('ghPicture')) loadAccount(); if (opt('updCheck')) { updCheck().catch(() => {}); setInterval(() => updCheck().catch(() => {}), 6 * 36e5); }
      bridge.history(h => cmds = JSON.parse(h)); bridge.commands(c => programs = new Set(JSON.parse(c)));
      bridge.findModels(); pickModel();
      bridge.savedTabs(r => {                          // one after the other, so they keep their order
        const list = opt('restore') ? JSON.parse(r).slice(0, 20) : [], next = () => { const o = list.shift(); if (o) openTab(null, { ...o, restored: true, done: next }); else if (!tabs.size) openTab(); };
        next();
      });
    });
  });
});
