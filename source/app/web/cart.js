'use strict';
// ── the side cart: a browser in the right panel. The website itself is a view of the window, laid over #hole (backend: app/cart.py) ──
const carts = {}, noCart = () => ({ url: '', title: '', loading: false, back: false, forward: false, error: '' });
let cartWho = 'you', cartNow = noCart();          // yours, or the one that agents drive with the cart command (app/drive.py)
const servers = new Set();       // addresses on this computer that a command printed, the newest last
function findServers(t, s) {
  s = ((t.tail || '') + s).replace(/\x1b\[[0-9;?]*[A-Za-z]/g, ''); t.tail = s.slice(-200);
  for (const m of s.matchAll(/https?:\/\/(?:localhost|127\.0\.0\.1|0\.0\.0\.0|\[::1?\])(?::\d+)?(?:\/[^\s"'<>\x1b\x07]*)?(?=[\s"'<>])/g)) {
    const u = m[0].replace(/\/\/(0\.0\.0\.0|\[::\])/, '//localhost').replace(/[.,;)]+$/, ''); if (servers.has(u)) continue;
    servers.add(u); if (servers.size > 8) servers.delete([...servers][0]);
    const b = $('h-cart'); if (right === 'cart') { if (!cartNow.url) drawCart(); } else if (b) { b.dataset.dot = 'new'; b.title = 'Side cart: ' + u; }
  }
}
function onCart(s) {
  const now = JSON.parse(s), first = !carts[now.who], asks = now.ask && now.ask !== (carts[now.who] || {}).ask; carts[now.who] = now;
  if (asks) { cartWanted(); if (!document.hasFocus() && opt('notifyAsk')) bridge.notify('An agent wants to open a website', now.ask); }
  if (now.who !== cartWho) { if (right === 'cart' && (first || asks)) drawCart(); return; }
  const was = cartNow; cartNow = now; if (right !== 'cart') return; if (was.ask !== now.ask || was.stopped !== now.stopped || !!was.url !== !!cartNow.url || was.error !== cartNow.error || !$('cartat')) drawCart(); else cartBar(); placeCart();
}
function showCart(who) { if (who === cartWho) return; cartWho = who; cartNow = carts[who] || noCart(); cartWas = [0, 0, 0, 0]; bridge.cartShow(who); if (right === 'cart') drawCart(); }
// An agent opened something. It is shown, unless you are using that panel yourself: then only a dot says so.
function cartWanted() {
  if (right === 'cart' ? cartWho === 'you' && cartNow.url : right === 'file' && dirty() || right === 'note') { const b = $(right === 'cart' ? 'cartagent' : 'h-cart'); if (b) b.dataset.dot = 'new'; return; }
  showCart('agent'); if (right !== 'cart') { right = 'cart'; drawRight(); }
}
function cartGo(text) { cartNow.error = ''; bridge.cartOpen(text); }
function drawCart() {
  const old = $('cartat'), typing = old && document.activeElement === old ? old.value : null, i = el('input'), hole = el('div'), news = el('div'); i.id = 'cartat'; hole.id = 'hole'; news.id = 'cartnews';
  i.placeholder = 'localhost:3000 or example.com'; i.setAttribute('aria-label', 'Web address'); i.spellcheck = false; i.autocomplete = 'off';
  i.onkeydown = e => { if (e.key === 'Enter') { cartGo(i.value); i.blur(); } else if (e.key === 'Escape') { i.blur(); cartBar(); focusRight(); } if (!e.ctrlKey && !e.metaKey) e.stopPropagation(); }; i.onfocus = () => i.select();
  const b = (id, text, tip, fn) => { const x = iconBtn(text, tip, fn); x.id = id; return x; }, more = b('cartmore', '…', 'More', () => under(more, [{ text: 'Open in my own browser', off: !cartNow.url, run: () => bridge.cartOut() }, { text: 'Copy the address', off: !cartNow.url, run: () => bridge.copy(cartNow.url) }, null, { text: 'Forget cookies and logins', run: () => bridge.cartForget() }], true));
  const head = panelHead('Side cart', more, iconBtn('×', 'Close', () => toggleRight('cart'))), bar = el('div', 'cartbar');
  bar.append(b('cartback', '‹', 'Back', () => bridge.cartGo('back')), b('cartfwd', '›', 'Forward', () => bridge.cartGo('forward')), b('cartload', '↻', 'Load again', () => cartNow.loading ? bridge.cartGo('stop') : cartNow.error || !cartNow.url ? cartGo(i.value) : bridge.cartGo('reload')), i);
  if (cartNow.error) news.append(el('p', 'err', cartNow.error));
  if (cartNow.error || !cartNow.url) {
    if (servers.size) news.append(el('p', 'dim', 'Servers that a command here has started:')); for (const u of [...servers].reverse()) news.append(button(u, () => cartGo(u), 'server'));
    if (!servers.size && !cartNow.error) news.append(el('p', 'dim', 'Shows a web app next to the terminal. Start its server, or type an address above.'));
  }
  hole.append(news); $('view').replaceChildren(head, ...(carts.agent ? [cartSides()] : []), bar, ...(cartWho === 'agent' && cartNow.ask ? [cartAsk()] : []), hole); cartBar(); if (typing !== null) { i.value = typing; i.focus(); i.setSelectionRange(typing.length, typing.length); }
  new ResizeObserver(placeCart).observe(hole); const h = $('h-cart'); if (h) { h.dataset.dot = ''; h.title = 'Side cart'; } placeCart();
}
function cartSides() {
  const d = el('div', 'cartsides'), side = (who, id, text) => { const b = button(text, () => showCart(who), cartWho === who ? 'on' : ''); b.id = id; return b; }, off = carts.agent.stopped;
  const a = side('agent', 'cartagent', 'Agents'), stop = button(off ? 'Let agents use it' : 'Stop agents', () => bridge.cartStop(!off)); a.title = 'What agents show and use. It has no logins of yours.'; stop.id = 'cartstop'; if (carts.agent.ask && cartWho !== 'agent') a.dataset.dot = 'new';
  d.append(side('you', 'cartyou', 'Mine'), a, el('span', 'grow'), stop); return d;
}
function cartAsk() {
  const d = el('div', 'cartask'), yes = button('Open it', () => bridge.cartAnswer(true), 'main'), no = button('No', () => bridge.cartAnswer(false)), row = el('div', 'btns'); d.id = 'cartask'; yes.id = 'cartyes'; no.id = 'cartno'; row.append(yes, no);
  let host = ''; try { host = new URL(cartNow.ask).host; } catch { /* shown as it is */ } d.append(el('b', '', 'May an agent open ' + visible(host || cartNow.ask) + '?'), el('p', 'dim', visible(cartNow.ask.slice(0, 300))), row); return d;
}
function cartBar() {
  const i = $('cartat'), b = document.querySelector('#view .phead b'); if (!i) return; if (document.activeElement !== i && (cartNow.url || !cartNow.error)) i.value = cartNow.url;
  $('cartback').disabled = !cartNow.back; $('cartfwd').disabled = !cartNow.forward; $('cartload').textContent = cartNow.loading ? '×' : '↻'; $('cartload').title = cartNow.loading ? 'Stop loading' : 'Load again'; b.textContent = cartNow.title || 'Side cart';
}
// The view lies over the page, so it makes way for anything that opens on top.
let cartWas = [0, 0, 0, 0], cartTurn = 0, cartRest = 0;       // cartRest: the window or the divider moves until then
// A website that is resized for every step of a drag smears and lags: until it rests it only moves along, and then gets its new size once.
function cartMoves() { cartRest = performance.now() + 140; clearTimeout(cartTurn); cartTurn = setTimeout(() => { cartRest = 0; placeCart(); }, 150); placeCart(); }
function placeCart() {
  const h = $('hole'), r = h && right === 'cart' && !$('view').hidden && !setOpen && !pal && cartNow.url && !cartNow.error ? h.getBoundingClientRect() : null, p = document.querySelector('.popup'), q = p && p.getBoundingClientRect();
  const room = r && r.width > 0 && !(q && q.right > r.left && q.bottom > r.top && q.left < r.right && q.top < r.bottom) ? [r.x, r.y, r.width, r.height].map(Math.round) : [0, 0, 0, 0];
  if (cartRest && performance.now() < cartRest && cartWas[2] && room[2]) { room[2] = cartWas[2]; room[3] = cartWas[3]; }
  if (room.join() !== cartWas.join()) { cartWas = room; bridge.cartPlace(...room); }
}
new MutationObserver(() => { if (cartRest && !document.body.classList.contains('dragging')) cartRest = 0; placeCart(); }).observe(document.body, { childList: true, attributes: true, attributeFilter: ['class'] });
new MutationObserver(placeCart).observe($('palette'), { attributes: true, attributeFilter: ['hidden'] });
new MutationObserver(l => l.some(m => m.attributeName === 'style') && document.body.classList.contains('dragging') ? cartMoves() : placeCart()).observe($('view'), { childList: true, attributes: true, attributeFilter: ['hidden', 'style'] });
addEventListener('resize', () => cartMoves());
