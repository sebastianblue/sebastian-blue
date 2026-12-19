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
