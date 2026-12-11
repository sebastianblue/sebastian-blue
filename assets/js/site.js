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
  var scrollers = [];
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
          // Readymag baked these into @keyframes on the group container; replay them instead
          var g = w.closest('.animation-container');
          while (g && !(g.firstElementChild && g.firstElementChild.tagName === 'STYLE')) {
            g = g.parentElement && g.parentElement.closest('.animation-container');
          }
          if (!g || reduce) return;
          var m = /@keyframes\s+([\w-]+)/.exec(g.firstElementChild.textContent);
          if (!m) return;
          var total = Math.max(Number(g.dataset.sbTotal || 0), (a.delay || 0) + a.dur);
          g.dataset.sbTotal = total;
          g.style.animation = 'none';
          requestAnimationFrame(function () { g.style.animation = m[1] + ' ' + total + 's linear both'; });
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
          scrollers.push({ el: el, w: w, a: a, fixed: !!w.closest('.sb-fixed') });
        }
      });
    });
  });
  function ease(kind, t) {
    if (kind === 'ease-both') return t * t * (3 - 2 * t);
    if (kind === 'ease-out') return 1 - (1 - t) * (1 - t);
    if (kind === 'ease-in') return t * t;
    return t;
  }
  function onScroll() {
    var vh = window.innerHeight;
    scrollers.forEach(function (s) {
      if (s.w.closest('.sb-view').hidden) return;
      // Readymag plays a scroll animation over ~300 screen px of scrolling (any zoom), divided by its speed
      var dist = 300 / (s.a.speed || 1), p;
      if (s.fixed) {
        p = window.scrollY / dist;            // pinned widgets: driven by page scroll
      } else {
        var r = s.w.getBoundingClientRect();
        var startY = s.a.start === 'top' ? 0 : s.a.start === 'center' ? vh / 2 : vh;
        // the animation starts when the widget reaches startY, but never before scroll 0:
        // widgets already on screen at load begin at their "from" state, as on Readymag
        var startScroll = Math.max(0, r.top + window.scrollY + (s.a.off || 0) * z - startY);
        p = (window.scrollY - startScroll) / dist;
      }
      p = Math.max(0, Math.min(1, p));
      apply(s.el, s.a, reduce ? 1 : ease(s.a.acc, p));
    });
  }
  var ticking = false;
  function queue() { if (!ticking) { ticking = true; requestAnimationFrame(function () { ticking = false; onScroll(); }); } }
  if (scrollers.length) {
    window.addEventListener('scroll', queue, { passive: true });
    window.addEventListener('resize', queue);
    onScroll();
  }
})();
