/* PDFSearch: the Search page's results and the pane a hit opens in (1.12.0; before that inside base.html and
   index.html). QUERY, set in index.html, is the query as typed. */
'use strict';

/* ---- recent searches, kept by this window or browser */
(function () {
  var KEY = 'pdfsearch.recent', list = [], sel = $('#recent'), ul = $('#recent-list');
  try { list = JSON.parse(kept(KEY) || '[]'); } catch (e) {}
  if (QUERY) {
    list = list.filter(function (r) { return r.q !== QUERY; });
    list.unshift({q: QUERY, url: location.pathname + location.search});
    list = list.slice(0, 10);
    keep(KEY, JSON.stringify(list));
  }
  list.forEach(function (r) { var o = document.createElement('option'); o.value = r.url; o.textContent = r.q; sel.appendChild(o); });
  sel.addEventListener('change', function () { if (this.value) location.href = this.value; });
  if (ul) {
    list.forEach(function (r) { var li = document.createElement('li'), a = document.createElement('a'); a.href = r.url; a.textContent = r.q; li.appendChild(a); ul.appendChild(li); });
    $('#recent-none').hidden = list.length > 0;
  }
})();

/* ---- the line above the results */
$$('[data-all]').forEach(function (b) {
  b.addEventListener('click', function () { $$('details.hits-wrap').forEach(function (d) { d.open = !!b.dataset.all; }); if (!b.dataset.all) closePane(); });
});
if ($('#copy-names')) $('#copy-names').addEventListener('click', function () {
  var names = this.dataset.names, n = names.split(', ').length;
  navigator.clipboard.writeText(names).then(function () { toast('Copied ' + n + (n === 1 ? ' name' : ' names')); }, function () { prompt('Copy the file names:', names); });
});
// A document folded away takes its page out of the pane with it.
document.addEventListener('toggle', function (e) { if (e.target.matches('details.hits-wrap') && !e.target.open) closePane(); }, true);

/* ---- the pane. Its place, the view a hit opens as and the size of the PDF are chosen on the Settings page and
   kept in localStorage: pdfsearch.split (below, side), pdfsearch.view (text, pdf), pdfsearch.zoom (split, page-fit,
   page-width, auto). The first of each is what a new computer has. */
var paneSnip = '';                              // the snippet of the hit last opened, for the viewer's outline
function viewPref() { return kept('pdfsearch.view') === 'pdf' ? 'pdf' : 'text'; }
var paneMode = viewPref();                      // which of the two the reader last chose in the pane
function wide() { return window.innerWidth > 820; }
function sideNow() { return document.body.classList.contains('side') && wide(); }
function paneZoom() {
  var v = kept('pdfsearch.zoom');
  return ['page-fit', 'page-width', 'auto'].indexOf(v) >= 0 ? v : (sideNow() ? 'page-fit' : 'auto');
}
function withZoom(url) { return url + (url.indexOf('?') >= 0 ? '&' : '?') + 'zoom=' + paneZoom(); }
if (kept('pdfsearch.split') === 'side') document.body.classList.add('side');

// In the PDF viewer: PDF.js lays its own highlights; those inside the snippet get the outline, through a
// style injected into the viewer document with the page's --accent. Re-run on each find/text-layer
// event, since PDF.js re-renders the highlights.
function outlineSnippetInViewer(frame, url, snip){
  var m = /\/view\/\d+\/(\d+)/.exec(url), pageNo = m ? parseInt(m[1], 10) : 0;
  var w = frame.contentWindow, app = w && w.PDFViewerApplication;
  if (!pageNo || !snip || !app || !app.initializedPromise) return;
  var doc = frame.contentDocument, accent = getComputedStyle(document.documentElement).getPropertyValue('--accent').trim();
  if (!doc.getElementById('pdfsearch-focus-style')) {
    var st = doc.createElement('style'); st.id = 'pdfsearch-focus-style';
    st.textContent = '.textLayer .highlight.focus { outline:3px solid ' + accent + '; outline-offset:2px; border-radius:3px; }';
    doc.head.appendChild(st);
  }
  function apply(){
    var pv = app.pdfViewer.getPageView(pageNo - 1), layer = pv && pv.textLayer && pv.textLayer.div;
    if (!layer || !layer.querySelector('.highlight') || layer.querySelector('.highlight.focus')) return;
    focusSnippet(layer, snip, '.highlight', doc);
  }
  function soon(){ setTimeout(apply, 0); setTimeout(apply, 200); }
  app.initializedPromise.then(function(){
    ['textlayerrendered', 'updatetextlayermatches', 'updatefindmatchescount', 'updatefindcontrol'].forEach(function(ev){ app.eventBus.on(ev, soon); });
    soon();
  });
}
// Whole page: PDF.js brings the first match into view once the text layer is ready, which leaves the page part-way
// down. For the first seconds the page is seated at its top again on each report of the find controller; a wheel, key
// or click in the viewer ends this at once.
function holdWholePage(frame, url){
  var m = /\/view\/\d+\/(\d+)/.exec(url), pageNo = m ? parseInt(m[1], 10) : 0;
  var w = frame.contentWindow, app = w && w.PDFViewerApplication;
  if (!pageNo || !app || !app.initializedPromise) return;
  var active = true;
  function stop(){ active = false; }
  ['wheel', 'keydown', 'mousedown', 'touchstart'].forEach(function(t){ w.addEventListener(t, stop, {capture: true, once: true}); });
  function seat(){
    if (!active || app.pdfViewer.currentScaleValue !== 'page-fit') return;
    app.pdfViewer.scrollPageIntoView({pageNumber: pageNo});
  }
  function soon(){ setTimeout(seat, 0); setTimeout(seat, 120); }
  app.initializedPromise.then(function(){
    ['updatefindcontrol', 'updatetextlayermatches', 'updatefindmatchescount', 'textlayerrendered'].forEach(function(ev){ app.eventBus.on(ev, soon); });
    setTimeout(stop, 4000);
  });
}
function resetPaneSize() { ['--pane-w', '--pane-h'].forEach(function (v) { document.documentElement.style.removeProperty(v); }); }
// Beside the results the pane is part of the layout for as long as there are results: it opens with the first hit,
// and folding a document or pressing Escape blanks it; only its own close button takes it away.
function panePersistent() { return sideNow() && !!$('article.doc'); }
function openFirstHit() {
  if (!panePersistent() || document.body.classList.contains('split')) return;
  var a = $('article.doc li.hit .snip a');
  if (a) openFromLink(a);
}
function openPane(url, name, pdf, txt) {
  var f = $('#pane-frame');
  pdf = pdf || url; txt = txt || url;
  if (url === pdf && url !== txt) url = withZoom(url);     // the viewer: size the page as Settings says
  if (f.getAttribute('src') !== url) {
    var isViewer = url !== txt, snip = paneSnip;
    f.onload = isViewer ? function () { if (paneZoom() === 'page-fit') holdWholePage(f, url); outlineSnippetInViewer(f, url, snip); } : null;
    f.src = url;
  }
  $('#pane-name').textContent = name || '';
  $('#pane-pop').href = pdf; $('#pane-pdf').href = pdf; $('#pane-txt').href = txt;
  $('#pane-pdf').hidden = paneMode === 'pdf';
  $('#pane-txt').hidden = paneMode !== 'pdf';
  $('#pane-pop').hidden = false;
  document.body.classList.add('split');
}
function markCurrent(hit) { $$('li.hit.current').forEach(function (li) { li.classList.remove('current'); }); if (hit) hit.classList.add('current'); }
function closePane(force) {
  paneMode = viewPref();
  markCurrent(null);
  $('#pane-frame').removeAttribute('src');
  if (panePersistent() && !force) {             // stays in its place, empty
    $('#pane-name').textContent = '';
    ['#pane-txt', '#pane-pdf', '#pane-pop'].forEach(function (id) { $(id).hidden = true; });
    return;
  }
  document.body.classList.remove('split');
  resetPaneSize();
}
$('#pane-close').addEventListener('click', function () { closePane(true); });
document.addEventListener('click', function (e) {
  var a = e.target.closest('a[target="pdfviewer"], a[target="pane"]');
  if (!a || e.ctrlKey || e.metaKey || e.shiftKey || e.button !== 0) return;
  e.preventDefault();
  if (a.closest('.title')) { var d = a.closest('details.hits-wrap'); if (d) d.open = true; }
  if (a.id === 'pane-pdf' || a.id === 'pane-txt') {
    paneMode = a.id === 'pane-pdf' ? 'pdf' : 'text';
    openPane(a.href, $('#pane-name').textContent, $('#pane-pdf').href, $('#pane-txt').href);
    return;
  }
  openFromLink(a);
});
// Open a hit (its page number, snippet, "page text" or file name) in the pane. Also what the arrow keys do.
function openFromLink(a) {
  var row = a.closest('article.doc'), name = row ? $('.title', row).title : $('#pane-name').textContent;
  var txt = a.href, pdf = a.dataset.pdf || null;
  var hit = a.closest('li.hit') || (row && $('li.hit', row)), snipA = hit && $('.snip a', hit);
  paneSnip = snipA ? markedText(snipA).slice(0, 700) : '';
  if (snipA && txt.indexOf('snip=') < 0) txt += (txt.indexOf('?') >= 0 ? '&' : '?') + 'snip=' + encodeURIComponent(paneSnip);
  // A view chosen in the pane holds for that paper; a hit in another paper goes back to the view Settings names.
  if (name !== $('#pane-name').textContent) paneMode = viewPref();
  if (a.classList.contains('textlink')) paneMode = 'text';
  markCurrent(hit);
  openPane(paneMode === 'pdf' && pdf ? pdf : txt, name, pdf, txt);
}
document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && document.body.classList.contains('split') && !$('dialog[open]')) closePane(); });
// Below the results, a click outside the pane closes it.
document.addEventListener('mousedown', function (e) {
  if (!document.body.classList.contains('split') || panePersistent()) return;
  if (e.target.closest('#pane, dialog, #top, .strip, a[target="pdfviewer"], a[target="pane"]')) return;
  closePane();
});
// Drag the pane's bar (below) or its left edge (beside) to resize it. The two sizes are the stylesheet's.
(function () {
  function start(e, side) {
    e.preventDefault(); document.body.classList.add('resizing');
    function move(ev) {
      if (side) document.documentElement.style.setProperty('--pane-w', Math.min(Math.max(window.innerWidth - ev.clientX, 240), window.innerWidth - 320) + 'px');
      else document.documentElement.style.setProperty('--pane-h', Math.min(Math.max(window.innerHeight - ev.clientY, 120), window.innerHeight - 140) + 'px');
    }
    function up() { document.body.classList.remove('resizing'); window.removeEventListener('mousemove', move); window.removeEventListener('mouseup', up); measure(); }
    window.addEventListener('mousemove', move); window.addEventListener('mouseup', up);
  }
  $('#pane-bar').addEventListener('mousedown', function (e) { if (!e.target.closest('a, button') && !sideNow()) start(e, false); });
  $('#pane-grip').addEventListener('mousedown', function (e) { if (sideNow()) start(e, true); });
})();

// Keyboard navigation of the results (1.7.0). With the focus on a snippet or a file name:
//   Down / Up   move to the next / previous snippet. Past the last snippet of a document the focus goes on
//               to the next document: its first snippet if it is expanded, otherwise its file name (the
//               file name of an expanded document is not a stop on the way through; Up mirrors all this).
//   Right       expands the current document (on an expanded file name: moves to its first snippet).
//   Left        collapses it and puts the focus on its file name.
// Landing on a snippet opens that page in the pane, so the arrows act as a preview cursor; landing on a
// collapsed file name previews its first hit page without unfolding it. The load waits 120 ms so that a
// held-down key does not fetch a page per repeat. Enter still opens the focused link as a click would.
(function(){
  var timer = null;
  function sequence(){   // every row in order; a file name is a stop only when its document is collapsed
    var seq = [];
    document.querySelectorAll('article.doc details.hits-wrap').forEach(function(d){
      seq.push({el: d.querySelector('summary.row'), stop: !d.open});
      if (d.open) d.querySelectorAll('li.hit .snip a').forEach(function(a){ seq.push({el: a, stop: true}); });
    });
    return seq;
  }
  function current(t){   // the row the focused element belongs to: its snippet link, or the file-name row
    if (!t || !t.closest) return null;
    var hit = t.closest('li.hit');
    return hit ? hit.querySelector('.snip a') : t.closest('details.hits-wrap > summary.row');
  }
  function reveal(el){   // keep the focused row clear of the pane and the status strip at the foot of the window
    var r = el.getBoundingClientRect(), bottom = window.innerHeight, pad = 40, head = $('#top').getBoundingClientRect().bottom + 10;
    var pane = document.getElementById('pane');
    if (document.body.classList.contains('split')) { var pr = pane.getBoundingClientRect(); if (pr.left < 1) bottom = Math.min(bottom, pr.top); }
    var sb = document.querySelector('#strip:not([hidden])'); if (sb) bottom = Math.min(bottom, sb.getBoundingClientRect().top);
    if (r.bottom > bottom - pad) window.scrollBy(0, r.bottom - (bottom - pad));
    else if (r.top < head) window.scrollBy(0, r.top - head);
  }
  function land(el){
    el.focus({preventScroll: true}); reveal(el);
    clearTimeout(timer);
    var d = el.closest('details.hits-wrap');
    var a = el.matches('a') ? el : (!d.open ? d.querySelector('summary .title a') : null);
    if (a) timer = setTimeout(function(){ openFromLink(a); reveal(el); }, 120);
  }
  document.addEventListener('keydown', function(e){
    if (e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
    var step = {ArrowDown: 1, ArrowUp: -1, ArrowRight: 0, ArrowLeft: 0};
    if (!(e.key in step)) return;
    var cur = current(e.target); if (!cur) return;
    var d = cur.closest('details.hits-wrap');
    e.preventDefault();
    if (e.key === 'ArrowRight') {
      if (!d.open) d.open = true;
      else if (cur.matches('summary')) land(d.querySelector('li.hit .snip a'));
      return;
    }
    if (e.key === 'ArrowLeft') { d.open = false; d.querySelector('summary.row').focus(); return; }
    var seq = sequence(), i = seq.findIndex(function(x){ return x.el === cur; });
    for (var j = i + step[e.key]; j >= 0 && j < seq.length; j += step[e.key]) {
      if (seq[j].stop) { land(seq[j].el); return; }
    }
  });
})();
openFirstHit();
