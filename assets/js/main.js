// rainhater — small site helpers (no libraries needed)
(function () {
  var root = document.documentElement;
  root.classList.remove('no-js');

  // Intro animation once the page has painted
  requestAnimationFrame(function () {
    requestAnimationFrame(function () { root.classList.add('ready'); });
  });

  // Header gets a glass background after you scroll a little
  var header = document.querySelector('.site-header');
  function onScroll() {
    if (header) header.classList.toggle('scrolled', window.scrollY > 24);
  }
  onScroll();
  window.addEventListener('scroll', onScroll, { passive: true });

  // Phone menu
  var btn = document.querySelector('.menu-btn');
  function setMenu(open) {
    root.classList.toggle('menu-open', open);
    if (btn) {
      btn.setAttribute('aria-expanded', open ? 'true' : 'false');
      
    }
  }
  if (btn) btn.addEventListener('click', function () { setMenu(!root.classList.contains('menu-open')); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') setMenu(false); });
  document.querySelectorAll('.nav a').forEach(function (a) { a.addEventListener('click', function () { setMenu(false); }); });

  // Fade sections in as you scroll
  var els = document.querySelectorAll('.reveal');
  if (!('IntersectionObserver' in window)) {
    els.forEach(function (el) { el.classList.add('in'); });
  } else {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
      });
    }, { threshold: 0.12, rootMargin: '0px 0px -40px 0px' });
    els.forEach(function (el) { io.observe(el); });
  }

  // The world follows your mouse a little
  var scenes = document.querySelectorAll('.scene');
  if (scenes.length && window.matchMedia('(pointer: fine)').matches && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    window.addEventListener('pointermove', function (e) {
      var mx = (e.clientX / window.innerWidth - .5) * 2, my = (e.clientY / window.innerHeight - .5) * 2;
      scenes.forEach(function (s) { s.style.setProperty('--mx', mx.toFixed(3)); s.style.setProperty('--my', my.toFixed(3)); });
    }, { passive: true });
  }

  // Live readouts: visitor's local time, years making music
  var clock = document.querySelectorAll('[data-clock]');
  function tick() {
    var d = new Date();
    var t = String(d.getHours()).padStart(2, '0') + ':' + String(d.getMinutes()).padStart(2, '0') + ':' + String(d.getSeconds()).padStart(2, '0');
    clock.forEach(function (el) { el.textContent = t; });
  }
  if (clock.length) { tick(); setInterval(tick, 1000); }
  document.querySelectorAll('[data-years]').forEach(function (el) {
    el.textContent = new Date().getFullYear() - parseInt(el.getAttribute('data-years'), 10);
  });

  // Safety net: shrink a giant word until it fits its box
  function fit() {
    document.querySelectorAll('.wordmark, .footer-giant').forEach(function (el) {
      el.style.fontSize = '';
      var box = el.parentElement.clientWidth, guard = 0;
      while (el.scrollWidth > el.clientWidth + 1 && guard++ < 40) {
        el.style.fontSize = (parseFloat(getComputedStyle(el).fontSize) * .97) + 'px';
      }
    });
  }
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(fit); else fit();
  window.addEventListener('resize', fit);

  // Footer year
  var y = document.getElementById('year');
  if (y) y.textContent = new Date().getFullYear();
})();
