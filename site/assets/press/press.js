// Press page: the ASCII doodles can be picked up and moved around.
(function () {
  [].forEach.call(document.querySelectorAll('.doodle'), function (el) {
    var base = getComputedStyle(el).transform;
    base = base === 'none' ? '' : base;
    var x = 0, y = 0, sx = 0, sy = 0, id = null;
    el.addEventListener('pointerdown', function (e) {
      id = e.pointerId; sx = e.clientX - x; sy = e.clientY - y;
      el.setPointerCapture(id); el.classList.add('dragging');
      e.preventDefault();
    });
    el.addEventListener('pointermove', function (e) {
      if (e.pointerId !== id) return;
      x = e.clientX - sx; y = e.clientY - sy;
      el.style.transform = 'translate(' + x + 'px,' + y + 'px) ' + base;
    });
    function end(e) {
      if (e.pointerId !== id) return;
      id = null; el.classList.remove('dragging');
    }
    el.addEventListener('pointerup', end);
    el.addEventListener('pointercancel', end);
  });
})();

// Board: two columns on wide screens, each clipping going into whichever column is shorter
// (so reading left-right, top-down stays roughly newest first and there are no empty patches).
(function () {
  var board = document.querySelector('.board');
  if (!board) return;
  var clips = [].slice.call(board.children);
  var mq = window.matchMedia('(min-width: 601px)');
  function layout() {
    var cols = [].slice.call(board.querySelectorAll(':scope > .col'));
    if (!mq.matches) {
      clips.forEach(function (c) { board.appendChild(c); });
      cols.forEach(function (c) { c.remove(); });
      board.classList.remove('cols');
      return;
    }
    if (!cols.length) {
      cols = [document.createElement('div'), document.createElement('div')];
      cols.forEach(function (c) { c.className = 'col'; board.appendChild(c); });
      board.classList.add('cols');
    }
    clips.forEach(function (c) { cols[0].appendChild(c); });  // measure each at column width
    var h = [0, cols[1].offsetTop - cols[0].offsetTop + 70];
    clips.forEach(function (c) {
      var i = h[0] <= h[1] ? 0 : 1;
      cols[i].appendChild(c);
      h[i] += c.offsetHeight + 46;
    });
  }
  var t;
  window.addEventListener('resize', function () { clearTimeout(t); t = setTimeout(layout, 150); });
  layout();
})();
