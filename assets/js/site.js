// Scales the fixed-size layout to the window, picks the phone or desktop layout,
// and replaces the few bits of Readymag behaviour the pages rely on.
(function () {
  var MAX_WIDTH = 3626;           // Readymag stopped scaling up past this width
  var PHONE_BREAKPOINT = 768;
  var views = [].slice.call(document.querySelectorAll('.sb-view'));
  var desktop = document.querySelector('.sb-desktop');
  var phone = document.querySelector('.sb-phone');
  var current = desktop;

  function layout() {
    var w = document.documentElement.clientWidth;
    current = phone && w < PHONE_BREAKPOINT ? phone : desktop;
    views.forEach(function (v) { v.hidden = v !== current; });
    var dw = Number(current.dataset.w), dh = Number(current.dataset.h);
    var z = Math.min(w, MAX_WIDTH) / dw;
    document.documentElement.style.setProperty('--z', z);
    // transform: scale() doesn't change layout size, so give the view its scaled height
    // Readymag centres short desktop-layout pages vertically (phone layouts stay top-aligned)
    var top = current === desktop ? Math.max(0, (window.innerHeight - dh * z) / 2) : 0;
    current.style.height = (dh * z + top) + 'px';
    var content = current.querySelector('.sb-content');
    content.style.left = Math.max(0, (w - dw * z) / 2) + 'px';
    content.style.top = top + 'px';
    var bg = current.querySelector('.sb-bg .widget-background');
    if (bg) document.body.style.backgroundColor = getComputedStyle(bg).backgroundColor;
    return z;
  }
  var z = layout();
  window.addEventListener('resize', function () { z = layout(); });

  // Opened straight from disk (file://)? Folder links need an explicit index.html.
  if (location.protocol === 'file:') {
    [].forEach.call(document.querySelectorAll('a[href]'), function (a) {
      var h = a.getAttribute('href');
      if (/^(https?:|mailto:|tel:|#)/.test(h)) return;
      var parts = h.split('#');
      if (parts[0] === '' ) return;
      if (/\/$/.test(parts[0]) || parts[0] === '.' || parts[0] === '..') parts[0] = parts[0].replace(/\/?$/, '/') + 'index.html';
      a.setAttribute('href', parts.join('#'));
    });
  }

  function scrollToPos(pos, smooth) {
    window.scrollTo({ top: Number(pos) * z, behavior: smooth ? 'smooth' : 'auto' });
  }
  document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a');
    if (!a) return;
    if (a.dataset.back) {
      if (history.length > 1 && document.referrer) { e.preventDefault(); history.back(); }
      return;
    }
    var h = a.getAttribute('href') || '';
    if (a.dataset.pos !== undefined && h.charAt(0) === '#') {
      e.preventDefault();
      scrollToPos(a.dataset.pos, true);
      history.replaceState(null, '', h);
    }
  });
  var m = /#pos-([\d.]+)/.exec(location.hash);
  if (m) window.addEventListener('load', function () { scrollToPos(m[1], false); });

  // click-to-play videos (Readymag's custom "play button only" controls)
  [].forEach.call(document.querySelectorAll('.sb-video'), function (box) {
    var v = box.querySelector('video');
    if (!v) {   // YouTube/Vimeo with a custom poster: swap in the player on click
      box.addEventListener('click', function () {
        var f = box.querySelector('template').content.querySelector('iframe').cloneNode(true);
        f.src = box.dataset.src; f.removeAttribute('loading');
        box.innerHTML = ''; box.appendChild(f); box.classList.add('playing');
      }, { once: true });
      return;
    }
    box.addEventListener('click', function (e) {
      if (v.controls) return;   // once the native bar is showing, it handles clicks
      if (v.paused) v.play(); else v.pause();
    });
    v.addEventListener('play', function () { box.classList.add('playing'); if (v.dataset.controls) v.controls = true; });
    v.addEventListener('pause', function () { box.classList.remove('playing'); });
    v.addEventListener('ended', function () { box.classList.remove('playing'); });
  });

  // slideshows
  [].forEach.call(document.querySelectorAll('.sb-slideshow'), function (s) {
    var imgs = s.querySelectorAll('img'), i = 0, n = imgs.length, timer;
    var count = s.querySelector('.sb-count');
    function go(k) {
      imgs[i].classList.remove('on');
      i = (k + n) % n;
      imgs[i].classList.add('on');
      imgs[(i + 1) % n].loading = 'eager';
      if (count) count.textContent = (i + 1) + ' / ' + n;
    }
    function restart() {
      var d = Number(s.dataset.delay);
      clearInterval(timer);
      if (d > 0 && n > 1) timer = setInterval(function () { go(i + 1); }, d * 1000);
    }
    s.querySelector('.sb-prev').onclick = function () { go(i - 1); restart(); };
    s.querySelector('.sb-next').onclick = function () { go(i + 1); restart(); };
    if (n < 2) { s.querySelector('.sb-prev').hidden = s.querySelector('.sb-next').hidden = true; }
    restart();
  });
  // Readymag animations (hover / scroll / on-load), rebuilt from the exported settings.
  var animData = {};
  try { animData = JSON.parse(document.getElementById('sb-anim').textContent); } catch (e) {}
  var reduce = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  function target(w) {
    var a = w.parentElement && w.parentElement.tagName === 'A' ? w.parentElement : w;
    var c = a.parentElement;
    return c && c.classList.contains('animation-container') && c.children.length === 1 ? c : w;
  }
  function apply(el, st, p) {
    // p = 0..1 interpolation between from and to (st = {from,to})
    var f = st.from, t = st.to, k = function (a, b) { return a + (b - a) * p; };
    el.style.opacity = k(f.o, t.o) / 100;
    el.style.scale = String(k(f.s, t.s) / 100);
    el.style.rotate = k(f.r, t.r) + 'deg';
    el.style.translate = k(f.x, t.x) + 'px ' + k(f.y, t.y) + 'px';
  }
  var scrollers = [], loaders = [];
  Object.keys(animData).forEach(function (id) {
    [].forEach.call(document.querySelectorAll('.rmwidget[data-id="' + id + '"]'), function (w) {
      var el = target(w);
      if (/animation-name/.test(el.getAttribute('style') || '')) return; // CSS-driven, already works
      // group containers kept Readymag's mid-animation opacity; we animate the widget itself instead
      for (var c = el; c && !c.classList.contains('page-content-container'); c = c.parentElement) {
        if (c.classList.contains('animation-container')) { c.classList.remove('invisible'); c.style.opacity = ''; }
      }
      animData[id].forEach(function (a) {
        if (a.t === 'load') {
          // Readymag baked load animations into @keyframes on shared group containers, which
          // replayed unreliably (some widgets never animated). Animate each widget on its own instead.
          loaders.push({ el: el, w: w, a: a });
          return;
        }
        if (el.classList.contains('animation-container')) el.style.transform = 'none';
        var ease = 'cubic-bezier(.45,0,.55,1)';
        if (a.t === 'hover') {
          apply(el, a, 0);
          var trig = a.trig.length ? a.trig.map(function (t) {
            return w.closest('.sb-view').querySelector('.rmwidget[data-id="' + t + '"]');
          }).filter(Boolean).map(target) : [el];
          var on = function () { el.style.transition = 'all ' + a.dur + 's ' + ease; apply(el, a, 1); };
          var off = function () { apply(el, a, 0); };
          trig.forEach(function (t) { t.addEventListener('mouseenter', on); t.addEventListener('mouseleave', off); });
        } else if (a.t === 'scroll') {
          // Give each scroll-animated element its own compositor layer. Without it every scroll frame
          // repaints the element in place, which invalidates the page tiles under it; at the bottom of
          // the home page those tiles hold several ~2000px photos, so the GPU re-rasterised them on
          // every frame (300-500ms frames). None of these animations scale, so the layer stays sharp.
          el.style.willChange = 'transform, opacity';
          scrollers.push({ el: el, w: w, a: a, fixed: !!w.closest('.sb-fixed') });
        }
      });
    });
  });
  // Home hero row "MUSIC • DESIGN • WRITING • THEATER": seven hand-placed widgets. Readymag's
  // positions assumed its own font metrics, so with the real fonts the gaps came out uneven.
  var HERO_ROW = ['e52', 'e44', 'e53', 'e61', 'e62', 'e7c', 'e7b'].map(function (s) { return '685092723cd349bfc8942' + s; });
  var canAnimate = !reduce && !!Element.prototype.animate;
  // The widget's outermost animation container holds the load animation's end state inline,
  // so animating it from the "from" state back to its own style replays the entrance.
  function loadBox(w) {
    var top = w;
    for (var p = w.parentElement; p && !p.classList.contains('page-content-container'); p = p.parentElement) {
      if (p.classList.contains('animation-container')) top = p;
    }
    return top;
  }
  var animated = [];
  loaders.forEach(function (L) {
    if (!canAnimate || HERO_ROW.indexOf(L.w.dataset.id) >= 0) return;
    var box = loadBox(L.w);
    if (animated.indexOf(box) >= 0) return;   // grouped widgets share one container
    animated.push(box);
    var f = L.a.from, t = L.a.to;
    box.animate([
      { opacity: f.o / 100, scale: String(t.s ? f.s / t.s : 1), rotate: (f.r - t.r) + 'deg', translate: (f.x - t.x) + 'px ' + (f.y - t.y) + 'px' },
      { opacity: t.o / 100, scale: '1', rotate: '0deg', translate: '0px 0px' }
    ], { duration: L.a.dur * 1000, delay: (L.a.delay || 0) * 1000, easing: 'cubic-bezier(.45,0,.55,1)', fill: 'backwards' });
  });
  (function heroRow() {
    var items = HERO_ROW.map(function (id) {
      return document.querySelector('.sb-desktop .rmwidget[data-id="' + id + '"] .text-viewer > *');
    });
    if (items.some(function (e) { return !e; })) return;
    function layout() {
      items.forEach(function (e) { e.style.position = 'relative'; e.style.left = '0px'; });
      var rs = items.map(function (e) { return (e.querySelector('span') || e).getBoundingClientRect(); });
      var k = items[0].getBoundingClientRect().width / (items[0].offsetWidth || 1);   // screen px per page px
      var fs = parseFloat(getComputedStyle(items[0]).fontSize) * k;
      var gap = fs * 0.34;
      var sum = rs.reduce(function (n, r) { return n + r.width; }, 0);
      var center = (rs[0].left + rs[rs.length - 1].right) / 2;
      var x = center - (sum + gap * (rs.length - 1)) / 2;
      rs.forEach(function (r, i) { items[i].style.left = ((x - r.left) / k) + 'px'; x += r.width + gap; });
    }
    layout();
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(layout);
    if (!canAnimate) return;
    items.forEach(function (e, i) {
      e.animate([{ opacity: 0, translate: '0 0.35em' }, { opacity: 1, translate: '0 0' }],
        { duration: 700, delay: 750 + i * 80, easing: 'cubic-bezier(.2,.8,.2,1)', fill: 'backwards' });
    });
  })();
  function ease(kind, t) {
    if (kind === 'ease-both') return t * t * (3 - 2 * t);
    if (kind === 'ease-out') return 1 - (1 - t) * (1 - t);
    if (kind === 'ease-in') return t * t;
    return t;
  }
  function onScroll() {
    var vh = window.innerHeight, sy = window.scrollY;
    // read every position first, then write, so the style writes don't force a layout per widget
    var ps = scrollers.map(function (s) {
      if (s.w.closest('.sb-view').hidden) return null;
      // Readymag plays a scroll animation over ~300 screen px of scrolling (any zoom), divided by its speed
      var dist = 300 / (s.a.speed || 1), p;
      if (s.fixed) {
        p = sy / dist;            // pinned widgets: driven by page scroll
      } else {
        var r = s.w.getBoundingClientRect();
        var startY = s.a.start === 'top' ? 0 : s.a.start === 'center' ? vh / 2 : vh;
        // the animation starts when the widget reaches startY, but never before scroll 0:
        // widgets already on screen at load begin at their "from" state, as on Readymag
        var startScroll = Math.max(0, r.top + sy + (s.a.off || 0) * z - startY);
        p = (sy - startScroll) / dist;
      }
      return Math.max(0, Math.min(1, p));
    });
    scrollers.forEach(function (s, i) {
      if (ps[i] === null || ps[i] === s.p) return;
      s.p = ps[i];
      apply(s.el, s.a, reduce ? 1 : ease(s.a.acc, ps[i]));
    });
  }
  var ticking = false;
  function queue() { if (!ticking) { ticking = true; requestAnimationFrame(function () { ticking = false; onScroll(); }); } }
  if (scrollers.length) {
    window.addEventListener('scroll', queue, { passive: true });
    window.addEventListener('resize', queue);
    onScroll();
  }

  // ASCII-art doodles: Readymag's "Drag" modifier let visitors push them around (it left the
  // `draggable` class on the widget). Pointer Events cover mouse, pen and touch.
  function isAsciiArt(w) {
    if (w.querySelector('a, button, video, iframe')) return false;
    var t = w.textContent;
    var word = (t.match(/[A-Za-z0-9]/g) || []).length, sym = (t.match(/[^\sA-Za-z0-9]/g) || []).length;
    return sym > word && sym > 4;   // skips the draggable poster captions, which are file names
  }
  [].forEach.call(document.querySelectorAll('.rmwidget.widget-text-v3.draggable'), function (w) {
    if (!isAsciiArt(w)) return;
    // The drag offset goes in front of the widget's own rotate(); scroll/hover animations move the
    // widget's container (or use the separate translate/rotate properties), so nothing collides.
    var base = w.style.transform || '', off = { x: 0, y: 0 }, st = null;
    w.classList.add('sb-drag');
    function put(x, y) { w.style.transform = 'translate(' + x + 'px, ' + y + 'px) ' + base; }
    function mid() { var r = w.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; }
    w.addEventListener('pointerdown', function (e) {
      if (e.button !== 0 || st) return;
      // Measure how a local offset shows up on screen (page zoom, rotated or scaled containers),
      // then invert it so the doodle tracks the pointer exactly.
      var c0 = mid(); put(off.x + 100, off.y); var c1 = mid(); put(off.x, off.y + 100); var c2 = mid(); put(off.x, off.y);
      var a = (c1[0] - c0[0]) / 100, b = (c1[1] - c0[1]) / 100, c = (c2[0] - c0[0]) / 100, d = (c2[1] - c0[1]) / 100;
      var det = a * d - b * c || 1;
      st = { id: e.pointerId, x: e.clientX, y: e.clientY, ox: off.x, oy: off.y, m: [d / det, -c / det, -b / det, a / det], moved: false };
      try { w.setPointerCapture(e.pointerId); } catch (err) {}
      e.preventDefault();   // no text selection or native image drag
    });
    w.addEventListener('pointermove', function (e) {
      if (!st || e.pointerId !== st.id) return;
      var dx = e.clientX - st.x, dy = e.clientY - st.y;
      if (!st.moved) {
        if (dx * dx + dy * dy < 16) return;   // a press that stays within 4px isn't a drag
        st.moved = true;
        w.classList.add('dragging');
        document.documentElement.classList.add('sb-dragging');
      }
      var m = st.m;
      off.x = st.ox + m[0] * dx + m[1] * dy;
      off.y = st.oy + m[2] * dx + m[3] * dy;
      put(off.x, off.y);
    });
    function end(e) {
      if (!st || e.pointerId !== st.id) return;
      st = null;
      w.classList.remove('dragging');
      document.documentElement.classList.remove('sb-dragging');
    }
    w.addEventListener('pointerup', end);
    w.addEventListener('pointercancel', end);
    w.addEventListener('lostpointercapture', end);
    w.addEventListener('dragstart', function (e) { e.preventDefault(); });
  });
})();
