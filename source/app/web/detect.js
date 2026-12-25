'use strict';
// Is it a sentence or a command? Our own rules: does the first word run, does the line look like shell, how many everyday words.
let programs = new Set();
const PROSE = new Set(('a an the this that these those my your me i im you we it its is are was were be do does did can could would should will have has '
  + 'how what whats why when where which who whos there than then with without from into about to of for on in and or but not dont all every some any please').split(' '));
const OPENERS = new Set('how hows what whats why when where which who whos can could would should is are do does did please hello hi hey thanks tell explain show help i im my the give write create'.split(' '));
const REPLIES = new Set('yes yeah yep no nope ok okay sure continue go stop thanks why how'.split(' '));
const REPLY_LINES = new Set(['do it', 'do that', 'go on', 'go ahead', 'try again', 'keep going', 'not that', 'and then', 'why not']);
const ALWAYS_COMMAND = new Set('for while until if case select function time echo printf git grep egrep rg sed awk notify-send espeak espeak-ng say man apropos sudo claude codex gemini ollama'.split(' '));
const plain = w => w.toLowerCase().replace(/['’]/g, '').replace(/[?.,!:]+$/, '');
const looksLikeShell = line => /[|&;<>$`\\=*~{}()[\]"#]|(^|\s)(-|\.{0,2}\/)/.test(line.replace(/\?+$/, '').replace(/(^|\s)@\S+/g, '$1'));

// done: the whole line is there (not still being typed). reply: the last thing on screen is an answer.
function isSentence(t, line, done, reply = false) {
  line = line.trim();
  if (opt('neverChat').some(w => line === w || line.startsWith(w + ' '))) return false;
  const words = line.split(/\s+/).map(plain), first = line.split(/\s+/)[0];
  if (reply && (REPLIES.has(words[0]) && words.length < 4 || REPLY_LINES.has(words.join(' ')))) return !looksLikeShell(line);
  if (looksLikeShell(line)) return false;
  const known = programs.has(first) || t.names.has(first), prose = words.slice(1).filter(w => PROSE.has(w)).length;
  if (known) return !ALWAYS_COMMAND.has(first) && words.length >= 3 && prose >= 2;
  if (!/^[a-z]+$/.test(words[0])) return false;
  const opens = OPENERS.has(words[0]);
  if (done && (opens || reply && words.length >= 2)) return true;
  return words.length >= 3 && (prose >= 1 || opens);
}
