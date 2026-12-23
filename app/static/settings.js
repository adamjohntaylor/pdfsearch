/* PDFSearch: the Settings page (1.12.0). The folders and OCR are saved by the program in config\config.json; how a hit
   is read is kept by this window or browser, at once. */
'use strict';
$$('[data-keep]').forEach(function (s) {
  var v = kept(s.dataset.keep);
  if (v && $$('option', s).some(function (o) { return o.value === v; })) s.value = v;
  s.addEventListener('change', function () {
    keep(s.dataset.keep, s.value); toast('Saved');
    if (s.id === 'set-theme') { if (s.value === 'plum') delete document.documentElement.dataset.theme; else document.documentElement.dataset.theme = s.value; }
  });
});

/* ---- the collection */
if ($('#roots') && $('#save-roots')) (function () {
  var table = $('#roots'), save = $('#save-roots'), err = $('#roots-err'), box = $('#new-root'), said = $('#roots-said');
  function rows() { return $$('tr', table).map(function (tr) { return tr.dataset.root; }); }
  var before = JSON.stringify(rows());
  function changed() {
    save.disabled = JSON.stringify(rows()) === before;
    said.textContent = save.disabled ? '' : 'Not saved yet.';
    $('#no-roots').hidden = rows().length > 0;
  }
  function fail(text) { err.textContent = text; err.hidden = !text; }
  function add(path) {
    path = path.trim().replace(/^"|"$/g, '').trim();
    if (!path) { fail('Type a folder, or choose one with Browse.'); return false; }
    fail('');
    if (rows().indexOf(path) < 0) {
      var tr = table.insertRow(); tr.dataset.root = path;
      var c = document.createElement('code'); c.textContent = path;
      var td = tr.insertCell(); td.className = 'path'; td.appendChild(c);
      tr.insertCell(); tr.insertCell();
      var b = document.createElement('button'); b.type = 'button'; b.className = 'link'; b.dataset.remove = ''; b.textContent = $('#add-root').dataset.removeWord;
      tr.insertCell().appendChild(b);
    }
    box.value = ''; changed(); return true;
  }
  table.addEventListener('click', function (e) { if (e.target.closest('[data-remove]')) { e.target.closest('tr').remove(); fail(''); changed(); } });
  $('#add-root').addEventListener('click', function () { add(box.value); });
  box.addEventListener('keydown', function (e) { if (e.key === 'Enter') add(box.value); });
  box.addEventListener('chosen', function () { add(box.value); });
  save.addEventListener('click', function () {
    if (box.value.trim() && !add(box.value)) return;
    fail(''); save.disabled = true;
    ask(save.dataset.url, {roots: rows()}).then(function () {
      try { sessionStorage.setItem('pdfsearch.saved', '1'); } catch (e) {}
      location.reload();
    }, function (e) { fail(e.message); save.disabled = false; });
  });
  try {
    if (sessionStorage.getItem('pdfsearch.saved')) { sessionStorage.removeItem('pdfsearch.saved'); said.textContent = 'Saved. Press Update index, below, to bring the index up to date.'; }
  } catch (e) {}
})();

/* ---- OCR */
(function () {
  var out = $('#ocr-out'), test = $('#test-ocr'), save = $('#save-ocr');
  function say(kind, text) { out.innerHTML = ''; var d = document.createElement('div'); d.className = kind; d.textContent = text; out.appendChild(d); }
  if (save) save.addEventListener('click', function () {
    ask(save.dataset.url, {ocr: $('#ocr-always').checked, language: $('#ocr-language').value, folder: $('#ocr-folder').value})
      .then(function () { toast('Saved'); test.disabled = false; out.innerHTML = ''; }, function (e) { say('error', e.message); });
  });
  test.addEventListener('click', function () {
    test.disabled = true; say('muted small', test.dataset.testing);
    ask(test.dataset.url).then(function (r) {
      var name = 'Tesseract' + (r.version ? ' ' + r.version : '');
      say(r.ok ? 'good' : 'error', r.ok ? name + ' read the test page correctly, in ' + r.seconds + (r.seconds === 1 ? ' second.' : ' seconds.') : r.why);
    }, function (e) { say('error', e.message); }).then(function () { test.disabled = false; });
  });
})();

/* ---- Browse: the folders of this computer, by name */
(function () {
  var d = $('#pick'); if (!d) return;
  var target = null, now = null, list = $('.list', d), err = $('.error', d);
  function button(text, path, title) { var b = document.createElement('button'); b.type = 'button'; b.textContent = text; b.dataset.at = path; if (title) b.title = title; return b; }
  function go(at) {
    return ask(d.dataset.url, {at: at}).then(function (r) {
      now = r; err.hidden = true;
      $('.at', d).textContent = r.at;
      $('.places', d).replaceChildren.apply($('.places', d), r.places.map(function (p) { return button(p.label, p.path, p.path); }));
      var in_ = r.at.slice(-1) === r.sep ? r.at : r.at + r.sep;
      list.replaceChildren.apply(list, (r.parent ? [button('\u2191 up one folder', r.parent)] : []).concat(r.folders.map(function (f) { return button(f, in_ + f); })));
      list.scrollTop = 0;
      $('.count', d).textContent = r.pdfs ? r.pdfs.toLocaleString('en-AU') + (r.pdfs === 1 ? ' PDF' : ' PDFs') + ' directly in this folder' : 'No PDFs directly in this folder';
    });
  }
  $$('[data-browse]').forEach(function (b) {
    b.addEventListener('click', function () {
      target = document.getElementById(b.dataset.browse);
      go(target.value || (now ? now.at : '')).catch(function () { return go(''); }).then(function () { d.showModal(); }, function (e) { toast(e.message, true); });
    });
  });
  d.addEventListener('click', function (e) {
    var b = e.target.closest('[data-at]');
    if (b) go(b.dataset.at).catch(function (x) { err.textContent = x.message; err.hidden = false; });
    if (e.target.closest('[data-use]')) { target.value = now.at; d.close(); target.dispatchEvent(new Event('chosen')); }
  });
})();
