/* PDFSearch: what every page needs (1.12.0; before that it was inside base.html).
   PDFS, set in base.html, holds the addresses and whether this is PDFSearch's own window. */
'use strict';
var $ = function (s, at) { return (at || document).querySelector(s); };
var $$ = function (s, at) { return Array.prototype.slice.call((at || document).querySelectorAll(s)); };
var EMBEDDED = window.top !== window;          // inside the pane

function kept(key) { try { return localStorage.getItem(key); } catch (e) { return null; } }
function keep(key, value) { try { localStorage.setItem(key, value); } catch (e) {} }
function toast(text, bad) {
  var t = $('#toast');
  t.textContent = text; t.className = bad ? 'err' : ''; t.hidden = false;
  clearTimeout(toast.timer);
  toast.timer = setTimeout(function () { t.hidden = true; }, bad ? 7000 : 2200);
}
/* A request to the program. A refusal comes back as an Error whose message is the program's own. */
function ask(url, body) {
  return fetch(url, {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(body || {})}).then(function (r) {
    return r.text().then(function (text) {
      var got = {};
      try { got = text ? JSON.parse(text) : {}; } catch (e) { got = {error: text.replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 300)}; }
      if (!r.ok) throw new Error(got.error || 'PDFSearch answered with the number ' + r.status + '.');
      return got;
    });
  }, function () { throw new Error('PDFSearch is not answering. It may have been closed: start it again.'); });
}

/* ---- the size of the page: - and + at the top, by a browser's steps (from Qualcite 6.3.0) */
(function () {
  var STEPS = [50, 67, 75, 80, 90, 100, 110, 125, 150, 175, 200], at = STEPS.indexOf(+kept('pdfsearch.size') || 100);
  if (at < 0) at = 5;
  function show() {
    document.documentElement.style.setProperty('--z', STEPS[at] / 100);
    var less = $('#zoom-out'), more = $('#zoom-in'), now = ' (now ' + STEPS[at] + '%)';
    less.disabled = at === 0; less.title = 'Smaller' + now;
    more.disabled = at === STEPS.length - 1; more.title = 'Larger' + now;
    measure();
  }
  function step(by) { at = Math.max(0, Math.min(STEPS.length - 1, at + by)); keep('pdfsearch.size', STEPS[at]); show(); document.dispatchEvent(new Event('sized')); }
  $('#zoom-out').addEventListener('click', function () { step(-1); });
  $('#zoom-in').addEventListener('click', function () { step(1); });
  window.addEventListener('resize', measure);
  show();
})();
/* The pane beside the results starts under the bar at the top and ends above the strip at the foot. */
function measure() {
  var root = document.documentElement.style, strip = $('#strip');
  root.setProperty('--top-h', $('#top').getBoundingClientRect().height + 'px');
  if (strip && !strip.hidden) root.setProperty('--strip-h', strip.getBoundingClientRect().height + 'px');
}

/* ---- sections that fold: Settings and Help (1.13.0). All are shut when PDFSearch is first opened; after that they are
   as they were left, page by page, for as long as this window stays open (sessionStorage), so that saving, which loads
   the page again, shuts nothing. A link to a section, or to a heading inside one (help#keyboard), opens it. */
(function () {
  var cards = $$('details.card'); if (!cards.length) return;
  var KEY = 'pdfsearch.open:' + location.pathname;
  function remember() { try { sessionStorage.setItem(KEY, cards.filter(function (d) { return d.open; }).map(function (d) { return d.id; }).join(' ')); } catch (e) {} }
  function reveal(id, go) {
    var e = id && document.getElementById(id), d = e && e.closest('details.card');
    if (d) { d.open = true; if (go) e.scrollIntoView(); }
  }
  var was = [];
  try { was = (sessionStorage.getItem(KEY) || '').split(' '); } catch (e) {}
  cards.forEach(function (d) { d.open = was.indexOf(d.id) >= 0; d.addEventListener('toggle', remember); });
  reveal(decodeURIComponent(location.hash.slice(1)), true);
  window.addEventListener('hashchange', function () { reveal(decodeURIComponent(location.hash.slice(1)), true); });
  document.addEventListener('click', function (e) {      // before the browser goes there, so that there is somewhere to go
    var a = e.target.closest('a[href^="#"]'), all = e.target.closest('[data-fold-all]');
    if (a && a.getAttribute('href').length > 1) reveal(decodeURIComponent(a.getAttribute('href').slice(1)), false);
    if (all) cards.forEach(function (d) { d.open = !!all.dataset.foldAll; });
  });
})();

/* ---- the Search link goes back to the last search, with its results */
if (!EMBEDDED) {
  if (PDFS.home === location.pathname) { try { sessionStorage.setItem('pdfsearch.last', location.search); } catch (e) {} }
  else { try { $('#nav-search').href = PDFS.home + (sessionStorage.getItem('pdfsearch.last') || ''); } catch (e) {} }
}

/* ---- pop-ups: opened by an i button; shut by x, Esc or a click outside */
document.addEventListener('click', function (e) {
  var b = e.target.closest('[data-dialog]');
  if (b) { e.preventDefault(); document.getElementById(b.dataset.dialog).showModal(); return; }
  if (e.target.closest('[data-shut]')) { e.target.closest('dialog').close(); return; }
  if (e.target.tagName === 'DIALOG') {
    var r = e.target.getBoundingClientRect();
    if (e.clientX < r.left || e.clientX > r.right || e.clientY < r.top || e.clientY > r.bottom) e.target.close();
    return;
  }
  b = e.target.closest('[data-do]');            // open in app, show in folder
  if (b) { e.preventDefault(); ask(b.dataset.do).catch(function (err) { toast(err.message, true); }); return; }
  var a = e.target.closest('a[href^="https://"]');   // a website: in its own window, handed to the everyday browser
  if (a) {
    if (PDFS.own) { e.preventDefault(); ask(PDFS.outside, {href: a.href}).catch(function (err) { toast(err.message, true); }); }
    else a.target = '_blank';
  }
});

/* ---- the strip at the foot while the index is worked on, and what came of it */
(function () {
  var strip = $('#strip');
  if (!strip || EMBEDDED) return;
  function there() { strip.hidden = false; document.body.classList.add('has-strip'); measure(); }
  if (strip.dataset.running) {
    there();
    var fmt = function (n) { return n.toLocaleString('en-AU'); }, lost = 0;
    (function poll() {
      fetch(PDFS.status, {cache: 'no-store'}).then(function (r) { return r.json(); }).then(function (s) {
        lost = 0;
        if (!s.running) { location.reload(); return; }
        $('.bar-line i', strip).style.width = (s.total ? 100 * s.done / s.total : 0) + '%';
        $('.count', strip).textContent = s.total ? fmt(s.done) + ' of ' + fmt(s.total) + (s.changed ? ', ' + fmt(s.changed) + ' read' : '') : 'Looking for PDFs...';
        $('.cur', strip).textContent = s.current || '';
        setTimeout(poll, 1000);
      }).catch(function () {
        if (++lost < 4) { setTimeout(poll, 2500); return; }
        $('.count', strip).textContent = 'PDFSearch is not answering.';
      });
    })();
    $('form', strip).addEventListener('submit', function (e) {
      e.preventDefault();
      var b = $('button', strip);
      b.disabled = true; b.textContent = b.dataset.stopping;
      fetch(this.action, {method: 'POST'});
    });
    return;
  }
  // what came of the last run: shown until it is closed, or another search is made ten minutes on
  var ended = strip.dataset.ended, seen = null;
  try { seen = sessionStorage.getItem('pdfsearch.seen-run'); } catch (e) {}
  if (seen === ended || Date.now() / 1000 - ended > 600) return;
  there();
  $('[data-dismiss]', strip).addEventListener('click', function () {
    try { sessionStorage.setItem('pdfsearch.seen-run', ended); } catch (e) {}
    strip.hidden = true; document.body.classList.remove('has-strip');
  });
})();

// The snippet in focus (1.10.4). markedText() renders a snippet link's text with each matched term
// wrapped in ⟦ ⟧. focusSnippet() finds that snippet in a container (the page-text <pre>, or the PDF.js
// text layer of the page) and classes the highlights inside it .focus. Both texts are reduced to their
// letters and digits (NFKC-normalised, lower-cased) before comparing, so dashes, soft hyphens, curly
// quotes, ligatures and the text layer's unreliable spacing cannot stop a match. The whole snippet is
// tried first; failing that, each marked term is looked for with twelve characters of context either
// side (then four), so a stray difference elsewhere in the snippet costs nothing. Returns the count.
function markedText(a){
  var s = '';
  a.childNodes.forEach(function(n){ s += n.nodeType === 3 ? n.nodeValue : (n.tagName === 'MARK' ? '\u27E6' + n.textContent + '\u27E7' : n.textContent); });
  return s.trim();
}
function focusSnippet(root, snipMarked, sel, doc){
  var keep = function(ch){ return /[\p{L}\p{N}]/u.test(ch) ? ch.toLowerCase() : ''; };
  var S = '', ranges = [], open = -1, src = snipMarked.normalize('NFKC');
  for (var i = 0; i < src.length; i++) {
    var c = src[i];
    if (c === '\u27E6') { open = S.length; continue; }
    if (c === '\u27E7') { if (open >= 0 && S.length > open) ranges.push([open, S.length]); open = -1; continue; }
    S += keep(c);
  }
  if (!S) return 0;
  var walker = doc.createTreeWalker(root, NodeFilter.SHOW_TEXT), nodes = [], n, T = '', owner = [];
  while ((n = walker.nextNode())) nodes.push(n);
  nodes.forEach(function(node){ var t = node.nodeValue.normalize('NFKC'); for (var j = 0; j < t.length; j++) { var k = keep(t[j]); if (k) { T += k; owner.push(node); } } });
  var spans = [], at = T.indexOf(S);
  if (at >= 0) spans.push([at, at + S.length]);
  else ranges.forEach(function(r){
    var p = -1, piece = '';
    [12, 4].some(function(ctx){ piece = S.slice(Math.max(0, r[0] - ctx), Math.min(S.length, r[1] + ctx)); p = T.indexOf(piece); return p >= 0; });
    if (p >= 0) spans.push([p, p + piece.length]);
  });
  var count = 0;
  spans.forEach(function(sp){
    var first = owner[sp[0]], last = owner[sp[1] - 1], inside = false;
    nodes.forEach(function(node){
      if (node === first) inside = true;
      if (inside) { var h = node.parentNode.closest(sel); if (h && !h.classList.contains('focus')) { h.classList.add('focus'); count++; } }
      if (node === last) inside = false;
    });
  });
  return count;
}
