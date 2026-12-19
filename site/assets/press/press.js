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

// Zigzag board: each right-hand clipping starts about halfway down the one before it.
(function () {
  var board = document.querySelector('.board');
  if (!board) return;
  function tuck() {
    var clips = board.children;
    for (var i = 1; i < clips.length; i += 2) {
      var prev = clips[i - 1];
      // pull it up beside the previous card, but never so far that the next left-hand card collides with that one
      var up = Math.min(prev.offsetHeight * 0.55, clips[i].offsetHeight - 40);
      clips[i].style.setProperty('--tuck', -Math.max(0, Math.round(up)) + 'px');
    }
  }
  var t;
  window.addEventListener('resize', function () { clearTimeout(t); t = setTimeout(tuck, 150); });
  window.addEventListener('load', tuck);
  [].forEach.call(board.querySelectorAll('img'), function (img) { if (!img.complete) img.addEventListener('load', tuck); });
  tuck();
})();
