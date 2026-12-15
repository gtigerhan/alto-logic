/* ==========================================================================
   Alto Logic — site behaviour
   No dependencies, no build step. Works from file:// as well as from a server.
   ========================================================================== */
(function () {
  'use strict';

  var root = document.documentElement;
  var $  = function (s, c) { return (c || document).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || document).querySelectorAll(s)); };

  /* localStorage can throw in private mode / sandboxed contexts. */
  var store = {
    get: function (k) { try { return localStorage.getItem(k); } catch (e) { return null; } },
    set: function (k, v) { try { localStorage.setItem(k, v); } catch (e) {} }
  };

  /* --- theme -------------------------------------------------------------
     Stored as 'system' | 'light' | 'dark'. 'system' is resolved against the
     device setting at paint time and kept in sync while the page is open. */
  var TOTAL_CHAPTERS = 19;

  function storedTheme() {
    var t = store.get('alto-theme');
    return (t === 'light' || t === 'dark' || t === 'system') ? t : 'system';
  }
  function resolveTheme(pref) {
    if (pref !== 'system') return pref;
    try { return matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light'; }
    catch (e) { return 'light'; }
  }
  function applyTheme(pref) {
    root.setAttribute('data-theme', resolveTheme(pref));
  }

  function initTheme() {
    applyTheme(storedTheme());
    /* follow the device while the preference is 'system' */
    try {
      matchMedia('(prefers-color-scheme: dark)').addEventListener('change', function () {
        if (storedTheme() === 'system') applyTheme('system');
      });
    } catch (e) {}
  }


  /* --- top bar (AltoMind site only) --------------------------------------
     The bar is static; the only behaviour it needs is the phone menu. */
  function initTopBar() {
    var nav = $('.nav');
    var burger = nav && $('.nav__burger', nav);
    if (!burger) return;
    burger.addEventListener('click', function () {
      var open = nav.getAttribute('data-open') === 'true';
      nav.setAttribute('data-open', open ? 'false' : 'true');
      burger.setAttribute('aria-expanded', open ? 'false' : 'true');
    });
    $$('.nav__link', nav).forEach(function (a) {
      a.addEventListener('click', function () { nav.setAttribute('data-open', 'false'); });
    });
  }

  /* --- floating menu -----------------------------------------------------
     Replaces the old top bar entirely. Nothing responds to scrolling: the
     button is simply always there, and the panel opens and closes on demand. */
  function initMenu() {
    var btn = $('[data-menu-toggle]');
    var panel = $('#site-menu');
    var scrim = $('[data-menu-scrim]');
    if (!btn || !panel) return;

    var open = false;

    function setOpen(next) {
      open = next;
      btn.setAttribute('aria-expanded', next ? 'true' : 'false');
      btn.setAttribute('aria-label', next ? '메뉴 닫기' : '메뉴 열기');
      if (next) {
        panel.hidden = false;
        if (scrim) scrim.hidden = false;
        /* Flush the closed state synchronously so the open transition has a
           starting point. A rAF would do the same, but it never fires in a
           backgrounded tab — which would leave the panel shown yet at
           opacity 0, i.e. an invisible open menu. */
        void panel.offsetHeight;
        panel.classList.add('is-open');
        if (scrim) scrim.classList.add('is-open');
      } else {
        panel.classList.remove('is-open');
        if (scrim) scrim.classList.remove('is-open');
        /* keep it in the DOM until the fade finishes, then hide it properly */
        setTimeout(function () {
          if (!open) {
            panel.hidden = true;
            if (scrim) scrim.hidden = true;
          }
        }, 200);
      }
    }

    btn.addEventListener('click', function () { setOpen(!open); });
    if (scrim) scrim.addEventListener('click', function () { setOpen(false); });

    document.addEventListener('keydown', function (e) {
      if (e.key === 'Escape' && open) { setOpen(false); btn.focus(); }
    });

    /* Following a link navigates away; closing first avoids the panel
       flashing on the next page if the browser restores from cache. */
    $$('a', panel).forEach(function (a) {
      a.addEventListener('click', function () { setOpen(false); });
    });

    setOpen(false);
    panel.hidden = true;
    if (scrim) scrim.hidden = true;
  }

  /* --- pointer-reactive hero glow ---------------------------------------
     Writes eased pointer coordinates onto .hero as --mx/--my (0-100). The
     easing is what makes it read as a drifting light rather than a cursor
     follower. Costs nothing when the pointer is elsewhere: the rAF loop only
     runs while the values are still settling. */
  function initHeroGlow() {
    var hero = $('.hero');
    if (!hero) return;
    if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    if (!matchMedia('(hover: hover)').matches) return;   /* skip touch */

    var tx = 30, ty = 38;      /* target, matching the CSS resting position */
    var cx = 30, cy = 38;      /* current */
    var running = false;

    function frame() {
      cx += (tx - cx) * 0.08;
      cy += (ty - cy) * 0.08;
      hero.style.setProperty('--mx', cx.toFixed(2));
      hero.style.setProperty('--my', cy.toFixed(2));
      if (Math.abs(tx - cx) > 0.05 || Math.abs(ty - cy) > 0.05) {
        requestAnimationFrame(frame);
      } else {
        running = false;
      }
    }

    function kick() {
      if (!running) { running = true; requestAnimationFrame(frame); }
    }

    window.addEventListener('pointermove', function (e) {
      var r = hero.getBoundingClientRect();
      /* Track the pointer anywhere on screen, expressed relative to the hero,
         so the glow keeps drifting as the reader moves past it. */
      tx = Math.max(-20, Math.min(120, ((e.clientX - r.left) / r.width) * 100));
      ty = Math.max(-20, Math.min(120, ((e.clientY - r.top) / r.height) * 100));
      kick();
    }, { passive: true });
  }

  /* --- profile & settings page ------------------------------------------ */
  function initSettings() {
    var themeBtns = $$('[data-theme-set]');
    if (!themeBtns.length) return;    /* not the settings page */

    function paintSeg(btns, attr, value) {
      btns.forEach(function (b) {
        b.setAttribute('aria-selected', b.getAttribute(attr) === value ? 'true' : 'false');
      });
    }

    /* theme -------------------------------------------------------------- */
    paintSeg(themeBtns, 'data-theme-set', storedTheme());
    themeBtns.forEach(function (b) {
      b.addEventListener('click', function () {
        var pref = b.getAttribute('data-theme-set');
        store.set('alto-theme', pref);
        applyTheme(pref);
        paintSeg(themeBtns, 'data-theme-set', pref);
        paintStorage();
      });
    });

    /* default reading language ------------------------------------------- */
    var langBtns = $$('[data-lang-set]');
    var lang = store.get('alto-lang') === 'en' ? 'en' : 'ko';
    paintSeg(langBtns, 'data-lang-set', lang);
    langBtns.forEach(function (b) {
      b.addEventListener('click', function () {
        var v = b.getAttribute('data-lang-set');
        store.set('alto-lang', v);
        paintSeg(langBtns, 'data-lang-set', v);
        paintStorage();
      });
    });

    /* display name -------------------------------------------------------- */
    var nameInput = $('#set-name');
    if (nameInput) {
      nameInput.value = store.get('alto-name') || '';
      nameInput.addEventListener('input', function () {
        store.set('alto-name', nameInput.value.trim());
        paintStorage();
      });
    }

    /* progress ------------------------------------------------------------ */
    function readVisited() {
      try {
        var v = JSON.parse(store.get('alto-visited') || '[]');
        return Array.isArray(v) ? v : [];
      } catch (e) { return []; }
    }

    function paintProgress() {
      var seen = readVisited();
      var pct = Math.min(100, Math.round(seen.length / TOTAL_CHAPTERS * 100));
      var fill = $('[data-progress-fill]');
      var text = $('[data-progress-text]');
      if (fill) fill.style.width = pct + '%';
      if (text) {
        text.textContent = seen.length
          ? '전체 ' + TOTAL_CHAPTERS + '개 장 가운데 ' + seen.length + '개를 열어 보셨습니다. (' + pct + '%)'
          : '아직 연 장이 없습니다.';
      }
      var resume = $('[data-resume]');
      if (resume) {
        var last = null;
        try { last = JSON.parse(store.get('alto-last') || 'null'); } catch (e) {}
        if (last && last.slug) {
          resume.href = 'chapters/' + last.slug + '.html';
          resume.childNodes[0].nodeValue = '이어서 읽기 — ' + (last.title || last.slug) + ' ';
          resume.hidden = false;
        } else {
          resume.hidden = true;
        }
      }
    }
    paintProgress();

    /* stored data + reset -------------------------------------------------- */
    var KEYS = ['alto-theme', 'alto-lang', 'alto-name', 'alto-visited', 'alto-last'];
    function paintStorage() {
      var held = KEYS.filter(function (k) { return store.get(k) !== null; });
      var el = $('[data-storage-summary]');
      if (!el) return;
      el.textContent = held.length
        ? '이 브라우저에 저장된 항목: ' + held.join(', ')
        : '이 브라우저에 저장된 항목이 없습니다.';
    }
    paintStorage();

    var reset = $('[data-reset]');
    if (reset) {
      reset.addEventListener('click', function () {
        KEYS.forEach(function (k) { try { localStorage.removeItem(k); } catch (e) {} });
        applyTheme('system');
        paintSeg(themeBtns, 'data-theme-set', 'system');
        paintSeg(langBtns, 'data-lang-set', 'ko');
        if (nameInput) nameInput.value = '';
        paintProgress();
        paintStorage();
        var done = $('[data-reset-done]');
        if (done) { done.hidden = false; setTimeout(function () { done.hidden = true; }, 2600); }
      });
    }
  }

  /* --- reading progress ------------------------------------------------- */
  function initProgress() {
    var bar = $('.progress');
    if (!bar) return;
    var tick = function () {
      var h = document.documentElement.scrollHeight - window.innerHeight;
      bar.style.width = (h > 0 ? Math.min(window.scrollY / h, 1) * 100 : 0) + '%';
    };
    tick();
    window.addEventListener('scroll', tick, { passive: true });
    window.addEventListener('resize', tick);
  }

  /* --- sidebar (mobile) ------------------------------------------------- */
  function initRailToggle() {
    var rail = $('.rail--left');
    var btn = rail && $('.rail__toggle', rail);
    if (!btn) return;
    btn.addEventListener('click', function () {
      var open = rail.getAttribute('data-open') === 'true';
      rail.setAttribute('data-open', open ? 'false' : 'true');
      btn.setAttribute('aria-expanded', open ? 'false' : 'true');
    });
  }

  /* --- the framed Stanford original -------------------------------------
     No English text is stored in this repo; the 원문 pane frames the live
     page instead. Framing can fail for reasons we can either predict or
     detect, so every failure path lands on the same link fallback.        */
  /* Stanford's server has been unreachable since late 2026 — the host still
     resolves but nothing answers. Say that plainly rather than blaming the
     reader's connection. */
  var UNREACHABLE = '스탠퍼드 원문 사이트가 응답하지 않습니다. ' +
                    '원문 서버가 중단된 상태로 보이며, 복구되면 이 자리에 다시 표시됩니다.';

  function mountEmbed(pane) {
    var box = $('.embed', pane);
    var fallback = $('.embed-fallback', pane);
    if (!box || box.dataset.mounted) return;
    box.dataset.mounted = '1';

    var url = box.dataset.embedSrc;
    var stage = $('.embed__stage', box);
    var status = $('.embed__status', box);

    function fail(reason) {
      box.hidden = true;
      if (fallback) {
        var why = $('.embed-fallback__why', fallback);
        if (why) why.textContent = reason;
        fallback.hidden = false;
      }
    }

    function mount() {
      var frame = document.createElement('iframe');
      frame.className = 'embed__frame';
      frame.title = '스탠퍼드 원문';
      frame.referrerPolicy = 'no-referrer';
      /* Omitting allow-top-navigation keeps the framed page from taking over
         this tab; the rest is what a static page legitimately needs. */
      frame.setAttribute('sandbox', 'allow-scripts allow-same-origin allow-popups allow-forms');
      frame.addEventListener('load', function () {
        if (status) status.remove();
        box.classList.add('is-loaded');
      });
      frame.src = url;
      stage.appendChild(frame);
    }

    /* A cross-origin frame fires `load` even when the navigation failed, and
       its document cannot be inspected — so the frame itself tells us nothing.
       Decide before mounting instead. */

    /* 1. Deterministic: an http:// frame inside an https:// page is blocked as
          mixed content by every modern browser, and Stanford serves this
          material over http only. Don't even attempt it. */
    if (location.protocol === 'https:' && url.indexOf('http://') === 0) {
      fail('이 사이트는 https 로 열려 있고 스탠퍼드 원문은 http 로만 제공되어, ' +
           '브라우저가 페이지 안에 원문을 표시하는 것을 차단합니다. 새 탭 링크로 열어 보실 수 있으나, ' +
           '현재 원문 서버가 응답하지 않는 상태입니다.');
      return;
    }

    /* 2. From file:// we cannot probe (fetch is disallowed for file origins),
          so mount optimistically — the "새 탭에서 열기" link is always there. */
    if (location.protocol === 'file:' || typeof fetch !== 'function') {
      mount();
      return;
    }

    /* 3. Otherwise ask the network first. A no-cors request resolves opaquely
          when the server answered and rejects when it did not, which is the
          one reliable reachability signal available cross-origin. */
    var settled = false;
    var timer = setTimeout(function () {
      if (settled) return;
      settled = true;
      fail(UNREACHABLE);
    }, 4000);

    fetch(url, { mode: 'no-cors', cache: 'no-store' }).then(function () {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      mount();
    })['catch'](function () {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      fail(UNREACHABLE);
    });
  }

  /* --- language panes + section table of contents ----------------------- */
  /* Remembers which chapters have been opened so the profile page can show
     progress. Slug and title come from the page itself — no build step. */
  function recordVisit() {
    var doc = $('.doc');
    if (!doc) return;
    var slug = (location.pathname.split('/').pop() || '').replace(/\.html$/, '');
    if (!slug) return;
    var seen;
    try { seen = JSON.parse(store.get('alto-visited') || '[]'); } catch (e) { seen = []; }
    if (!Array.isArray(seen)) seen = [];
    if (seen.indexOf(slug) === -1) {
      seen.push(slug);
      store.set('alto-visited', JSON.stringify(seen));
    }
    store.set('alto-last', JSON.stringify({ slug: slug, title: document.title.split(' - ')[0] }));
  }

  function initReader() {
    var doc = $('.doc');
    if (!doc) return;
    recordVisit();

    var panes = { ko: $('#pane-ko'), en: $('#pane-en') };
    if (!panes.ko || !panes.en) return;

    var seg     = $('.seg');
    var miniToc = $('.mini-toc');
    var spy     = null;

    function buildToc(pane) {
      if (!miniToc) return;
      miniToc.innerHTML = '';
      if (spy) { spy.disconnect(); spy = null; }

      var heads = $$('h2[id]', pane);
      var rail = miniToc.closest('.rail');
      if (!heads.length) { if (rail) rail.style.display = 'none'; return; }
      if (rail) rail.style.display = '';

      var links = {};
      heads.forEach(function (h) {
        var a = document.createElement('a');
        a.href = '#' + h.id;
        a.textContent = h.getAttribute('data-toc') || h.textContent.trim();
        miniToc.appendChild(a);
        links[h.id] = a;
      });

      /* Highlight the heading nearest the top of the viewport. */
      var visible = {};
      spy = new IntersectionObserver(function (entries) {
        entries.forEach(function (e) { visible[e.target.id] = e.isIntersecting; });
        var current = null;
        for (var i = 0; i < heads.length; i++) {
          if (visible[heads[i].id]) { current = heads[i].id; break; }
        }
        if (!current) {
          for (var j = heads.length - 1; j >= 0; j--) {
            if (heads[j].getBoundingClientRect().top < 140) { current = heads[j].id; break; }
          }
        }
        Object.keys(links).forEach(function (id) { links[id].classList.toggle('is-active', id === current); });
      }, { rootMargin: '-72px 0px -72% 0px', threshold: 0 });

      heads.forEach(function (h) { spy.observe(h); });
    }

    var reader = $('.reader');

    function setLang(lang, remember) {
      lang = lang === 'en' ? 'en' : 'ko';
      panes.ko.hidden = lang !== 'ko';
      panes.en.hidden = lang !== 'en';
      doc.setAttribute('data-lang', lang);
      /* The reader grid drops its section-TOC column in 원문 mode so the
         framed page gets the full width it was designed for. */
      if (reader) reader.setAttribute('data-lang', lang);
      if (seg) {
        $$('button', seg).forEach(function (b) {
          b.setAttribute('aria-selected', b.dataset.lang === lang ? 'true' : 'false');
        });
      }
      if (remember) store.set('alto-lang', lang);
      buildToc(panes[lang]);
      /* Load the frame only once the reader actually asks for it. */
      if (lang === 'en') mountEmbed(panes.en);
    }

    if (seg) {
      $$('button', seg).forEach(function (b) {
        b.addEventListener('click', function () { setLang(b.dataset.lang, true); });
      });
    }
    /* "원문 보기" button inside the translation placeholder. */
    $$('[data-goto-en]').forEach(function (b) {
      b.addEventListener('click', function () {
        setLang('en', true);
        window.scrollTo({ top: 0, behavior: 'smooth' });
      });
    });
    /* Korean is always the default view; an untranslated chapter shows its
       "번역 준비 중" card with a button through to the original. */
    var param = new URLSearchParams(window.location.search).get('lang');
    setLang(param || store.get('alto-lang') || 'ko', false);
  }

  /* --- reveal on scroll -------------------------------------------------- */
  function initReveal() {
    var items = $$('.reveal');
    if (!items.length) return;
    if (!('IntersectionObserver' in window)) {
      items.forEach(function (el) { el.classList.add('in'); });
      return;
    }
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (e) {
        if (e.isIntersecting) { e.target.classList.add('in'); io.unobserve(e.target); }
      });
    }, { rootMargin: '0px 0px -8% 0px', threshold: 0.05 });
    items.forEach(function (el, i) {
      el.style.transitionDelay = Math.min(i % 6, 5) * 55 + 'ms';
      io.observe(el);
    });

    /* Safety net: anything already within the viewport is shown even if the
       observer never delivers a callback (some embedded//non-compositing
       browser contexts skip it). */
    setTimeout(function () {
      items.forEach(function (el) {
        if (el.classList.contains('in')) return;
        if (el.getBoundingClientRect().top < window.innerHeight * 1.1) {
          el.classList.add('in');
          io.unobserve(el);
        }
      });
    }, 350);
  }

  function init() {
    initTheme();
    initSettings();
    initTopBar();
    initMenu();
    initHeroGlow();
    initProgress();
    initRailToggle();
    initReader();
    initReveal();
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})();
