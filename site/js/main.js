/* Spoolwatch landing page. One owner per animated thing; every scroll scene is scrubbed by its own ScrollTrigger. */
(function () {
  'use strict';
  var root = document.documentElement;
  var reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  var phone = window.matchMedia('(max-width: 860px)').matches;
  var $ = function (s, c) { return (c || document).querySelector(s); };
  var $$ = function (s, c) { return Array.prototype.slice.call((c || document).querySelectorAll(s)); };

  function finishLoading() {
    window.__booted = true;
    var l = $('[data-loader]');
    if (l) { l.classList.add('done'); setTimeout(function () { l.remove(); }, 700); }
    document.body.classList.remove('loading');
  }

  /* theme: light by default, choice kept in localStorage('theme') */
  var toggle = $('[data-theme-toggle]');
  function setTheme(t) {
    root.setAttribute('data-theme', t);
    try { localStorage.setItem('theme', t); } catch (e) {}
    toggle.setAttribute('aria-pressed', t === 'dark');
    var m = $('meta[name="theme-color"]'); if (m) m.content = t === 'dark' ? '#0d100f' : '#f3f2ec';
  }
  toggle.setAttribute('aria-pressed', root.getAttribute('data-theme') === 'dark');
  toggle.addEventListener('click', function () { setTheme(root.getAttribute('data-theme') === 'dark' ? 'light' : 'dark'); });

  /* copy buttons */
  $$('[data-copy]').forEach(function (b) {
    b.addEventListener('click', function () {
      var t = document.getElementById(b.getAttribute('data-copy')).textContent;
      (navigator.clipboard ? navigator.clipboard.writeText(t) : Promise.reject()).then(function () {
        b.textContent = 'Copied'; setTimeout(function () { b.textContent = 'Copy command'; }, 1600);
      }, function () { b.textContent = 'Select and copy'; });
    });
  });

  /* closing sentence: printer select drives the docs link */
  var sel = $('#printer'), go = $('#go');
  sel.addEventListener('change', function () { go.href = 'docs.html#printer-' + sel.value; });

  /* act 5: calibration, the live thing. Four clicks -> homography bed mm -> image px, like calibrate.py bed. */
  var TRUE = [[519, 403], [1201, 145], [693, 74], [210, 120]];
  var MM = [[16, 16], [240, 16], [240, 240], [16, 240]];
  var CORNER = ['front-left', 'front-right', 'back-right', 'back-left'];
  var NS = 'http://www.w3.org/2000/svg', box = $('#calbox'), clicks = [], H = null, Hinv = null;
  function el(tag, attrs, parent) { var e = document.createElementNS(NS, tag); for (var k in attrs) e.setAttribute(k, attrs[k]); parent.appendChild(e); return e; }
  function solve(A, b) { // Gaussian elimination, 8x8
    var n = b.length, M = A.map(function (r, i) { return r.concat([b[i]]); });
    for (var c = 0; c < n; c++) {
      var p = c; for (var r = c + 1; r < n; r++) if (Math.abs(M[r][c]) > Math.abs(M[p][c])) p = r;
      var t = M[c]; M[c] = M[p]; M[p] = t;
      if (Math.abs(M[c][c]) < 1e-12) return null;
      for (r = 0; r < n; r++) if (r !== c) { var f = M[r][c] / M[c][c]; for (var k = c; k <= n; k++) M[r][k] -= f * M[c][k]; }
    }
    return M.map(function (r, i) { return r[n] / r[i]; });
  }
  function homography(src, dst) {
    var A = [], b = [];
    for (var i = 0; i < 4; i++) {
      var x = src[i][0], y = src[i][1], u = dst[i][0], v = dst[i][1];
      A.push([x, y, 1, 0, 0, 0, -u * x, -u * y]); b.push(u);
      A.push([0, 0, 0, x, y, 1, -v * x, -v * y]); b.push(v);
    }
    var h = solve(A, b); return h && h.concat([1]);
  }
  function apply(h, x, y) { var w = h[6] * x + h[7] * y + h[8]; return [(h[0] * x + h[1] * y + h[2]) / w, (h[3] * x + h[4] * y + h[5]) / w, w]; }
  function drawTargets() {
    var g = $('#cal-targets'); g.innerHTML = '';
    TRUE.forEach(function (p, i) { el('circle', { cx: p[0], cy: p[1], r: 16, 'class': 'target' + (i === clicks.length ? ' next' : '') }, g); });
    var c = $('#cal-clicks'); c.innerHTML = '';
    clicks.forEach(function (p) { el('circle', { cx: p[0], cy: p[1], r: 6, 'class': 'click' }, c); });
  }
  function drawGrid() {
    var g = $('#cal-grid'); g.innerHTML = '';
    if (!H) return;
    for (var v = 0; v <= 256; v += 32) {
      var a = [], b = [];
      for (var s = 0; s <= 256; s += 16) { a.push(apply(H, v, s)); b.push(apply(H, s, v)); }
      [a, b].forEach(function (pts) {
        if (pts.some(function (p) { return p[2] <= 0; })) return;
        el('polyline', { points: pts.map(function (p) { return p[0].toFixed(1) + ',' + p[1].toFixed(1); }).join(' '), 'class': 'grid' }, g);
      });
    }
  }
  function calStatus() {
    var s = $('#cal-status');
    if (clicks.length < 4) s.textContent = 'Click the ' + CORNER[clicks.length] + ' corner mark.';
    else {
      var err = clicks.reduce(function (m, p, i) { return Math.max(m, Math.hypot(p[0] - TRUE[i][0], p[1] - TRUE[i][1])); }, 0);
      s.textContent = 'Calibrated. Your worst click was ' + Math.round(err) + ' px off. Move the pointer over the bed to read millimetres.';
    }
  }
  function calibrate() {
    H = homography(MM, clicks); Hinv = homography(clicks, MM);
    drawGrid(); drawTargets(); calStatus();
    $('#readout').classList.toggle('live', !!Hinv);
    if (window.gsap && !reduce) gsap.fromTo('#cal-grid', { opacity: 0, scale: .96, transformOrigin: '50% 50%' }, { opacity: 1, scale: 1, duration: .6, ease: 'power3.out' });
  }
  function toImage(e) { var r = box.getBoundingClientRect(); return [(e.clientX - r.left) * 1280 / r.width, (e.clientY - r.top) * 720 / r.height, e.clientX - r.left, e.clientY - r.top]; }
  box.addEventListener('click', function (e) {
    if (clicks.length >= 4) return;
    var p = toImage(e); clicks.push([p[0], p[1]]); drawTargets(); calStatus();
    if (clicks.length === 4) calibrate();
  });
  box.addEventListener('pointermove', function (e) {
    if (!Hinv) return;
    var p = toImage(e), mm = apply(Hinv, p[0], p[1]), r = $('#readout');
    r.style.left = p[2] + 'px'; r.style.top = p[3] + 'px';
    r.textContent = (mm[0] < 0 || mm[0] > 256 || mm[1] < 0 || mm[1] > 256) ? 'Off the bed' : 'X ' + Math.round(mm[0]) + ' mm · Y ' + Math.round(mm[1]) + ' mm';
  });
  $('#cal-auto').addEventListener('click', function () { clicks = TRUE.map(function (p) { return p.slice(); }); calibrate(); });
  $('#cal-reset').addEventListener('click', function () { clicks = []; H = Hinv = null; drawGrid(); drawTargets(); calStatus(); $('#readout').classList.remove('live'); });
  drawTargets();

  /* hero image sequence: decoded small on phones, every second frame */
  var frameBox = $('.hero-frame'), canvas = $('canvas', frameBox), ctx = canvas.getContext('2d');
  var N = +frameBox.getAttribute('data-frames'), base = frameBox.getAttribute('data-sequence');
  var step = phone ? 2 : 1, width = phone ? 800 : 1600, frames = [], loaded = 0, total = Math.ceil(N / step);
  var bar = $('.loader-bar i'), label = $('.loader-in span');
  function draw(i) {
    var k = Math.min(frames.length - 1, Math.round(i / step));
    for (var j = k; j >= 0; j--) if (frames[j]) { if (canvas.width !== frames[j].width) { canvas.width = frames[j].width; canvas.height = frames[j].height; } ctx.drawImage(frames[j], 0, 0); return; }
  }
  function loadFrames() {
    var jobs = [];
    for (var i = 0, k = 0; i < N; i += step, k++) (function (i, k) {
      var url = base + String(i).padStart(3, '0') + '.jpg';
      jobs.push(fetch(url).then(function (r) { return r.blob(); })
        .then(function (b) { return createImageBitmap(b, { resizeWidth: width, resizeQuality: 'medium' }); })
        .then(function (bmp) { frames[k] = bmp; })
        .catch(function () {})
        .then(function () {
          loaded++;
          if (bar) bar.style.transform = 'scaleX(' + loaded / total + ')';
          if (label) label.textContent = 'Loading chamber frames ' + loaded + ' / ' + total;
        }));
    })(i, k);
    return Promise.all(jobs);
  }


  /* act 1: a tilted ring of curved panels orbits the camera frame, each panel cut into thin strips on a
     cylinder so it bends (ref: 21st.dev orbit-cards-hero). Two copies: the far half draws under the frame,
     the near half over it. Real Bambu frames and their real classifier scores. */
  var RING = [ // [angle, arc, y, height, kind, payload]
    [-16, 36, -8, 84, 'card', ['al', 'Spaghetti', 'Scored 0.99, a strike']], [-52, 30, 46, 80, 'tile', 'paste-06'],
    [22, 30, 58, 76, 'tile', 'bok-00'], [56, 38, -14, 84, 'card', ['', 'Plate looks right', 'Scored 0.07, keep printing']],
    [98, 26, 30, 84, 'tile', 'good-05'], [-96, 26, -30, 84, 'tile', 'paste-01'],
    [134, 30, 14, 76, 'card', ['al', 'Print paused', 'Three strikes in a row']], [-132, 20, 44, 70, 'glass'],
    [168, 26, -22, 82, 'tile', 'good-02'], [-166, 22, 30, 72, 'glass']];
  function orbit() {
    var hosts = $$('.orbit'); if (!hosts.length) return;
    var R, spins = [], built = [];
    function inner(k, x, W, H) {
      if (k === 'card') return '<div class="pn" style="width:' + W + 'px;height:' + H + 'px"><i class="' + x[0] + '"></i><b style="top:' + (H / 2 - 20 * kScale) + 'px">' + x[1] + '</b><small style="top:' + (H / 2 + 6 * kScale) + 'px">' + x[2] + '</small></div>';
      if (k === 'tile') return '<div class="pn tile" style="width:' + W + 'px;height:' + H + 'px;background-image:url(img/field/' + x + '.jpg)"></div>';
      return '<div class="pn glass" style="width:' + W + 'px;height:' + H + 'px"></div>';
    }
    var kScale = 1;
    function build() {
      var fw = frameBox.offsetWidth, fh = frameBox.offsetHeight;
      kScale = Math.max(.62, fw / 634); R = fw * .6;
      hosts.forEach(function (h) { h.style.setProperty('--k', kScale); h.style.setProperty('--ring-y', (fh * .22) + 'px'); h.innerHTML = '<div class="orb"><div class="spin"></div></div>'; });
      spins = hosts.map(function (h) { return $('.spin', h); });
      built = RING.map(function (p) {
        var phi = p[0], arc = p[1], y = p[2] * kScale, H = p[3] * kScale, n = Math.ceil(arc / 3.4), d = arc / n, rad = Math.PI / 180,
          W = R * arc * rad, slice = W / n, chord = 2 * R * Math.sin(d * rad / 2) + 1.2, html = '';
        for (var i = 0; i < n; i++) {
          var a = phi - arc / 2 + d * (i + .5);
          html += '<div class="st" style="width:' + chord.toFixed(2) + 'px;height:' + H + 'px;left:' + (-chord / 2).toFixed(2) + 'px;top:' + (y - H / 2) + 'px;transform:rotateY(' + a.toFixed(3) + 'deg) translateZ(' + (R * Math.cos(d * rad / 2)).toFixed(2) + 'px)"><div style="position:absolute;top:0;left:' + (-(i * slice) - (chord - slice) / 2).toFixed(2) + 'px">' + inner(p[4], p[5], W.toFixed(1), H) + '</div></div>';
        }
        var els = spins.map(function (sp) { var el = document.createElement('div'); el.className = 'pnl'; el.innerHTML = html; sp.appendChild(el); return el; });
        return { phi: phi, back: els[0], front: els[1], side: null };
      });
    }
    function place(a) {
      spins.forEach(function (sp) { sp.style.transform = 'rotateY(' + a.toFixed(2) + 'deg)'; });
      built.forEach(function (p) { var far = Math.cos((p.phi + a) * Math.PI / 180) < .02; if (far !== p.side) { p.side = far; p.back.hidden = !far; p.front.hidden = far; } });
    }
    build(); place(0);
    var t0 = performance.now(), on = true, ang = 0;
    ScrollTrigger.create({ trigger: '#top', start: 'top top', end: '12% top', onToggle: function (st) { on = st.isActive || st.progress === 0; } });
    (function spinLoop(now) { requestAnimationFrame(spinLoop); if (!on || document.hidden) { t0 = now - ang / 360 * 52000; return; } ang = (now - t0) / 52000 * 360; place(ang); })(t0);
    var rt; addEventListener('resize', function () { clearTimeout(rt); rt = setTimeout(function () { build(); place(ang); }, 200); });
  }

  /* act 6: the open question picks its frame */
  var pics = $$('.faq-pic figure'), qs = $$('.faq-qs details');
  qs.forEach(function (d, i) { d.addEventListener('toggle', function () { if (d.open) pics.forEach(function (f, j) { f.classList.toggle('on', j === i); }); }); });

  /* one background for the whole page: slow folded layers in the photo colours (ref: 21st.dev glass-fold).
     Broad, low-contrast shapes; time-driven only, never by cursor or scroll speed. */
  function background() {
    var c = $('[data-bg]'); if (!c) return;
    var gl = c.getContext('webgl', { antialias: false, alpha: false, depth: false });
    if (!gl) { c.remove(); return; }
    var vs = 'attribute vec2 p;void main(){gl_Position=vec4(p,0.,1.);}';
    var fs = [   // black-to-blue gradient with slow drifting particles (ref: 21st.dev orbit-cards-hero, sparkles)
      'precision mediump float;uniform vec2 r;uniform float t;uniform vec3 c0,c1,c2;',
      'float h(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}',
      'float dots(vec2 p,float sc,float sp,float sz){p*=sc;p.y-=t*sp;p.x+=sin(p.y*.21+t*.05)*.3;vec2 c=floor(p),f=fract(p)-.5;',
      'float n=h(c);if(n<.55)return 0.;vec2 o=vec2(h(c+3.1),h(c+7.7))-.5;float d=length(f-o*.6);',
      'return smoothstep(sz,0.,d)*(.55+.45*sin(t*.6+n*40.));}',
      'void main(){vec2 u=gl_FragCoord.xy/r;vec2 p=gl_FragCoord.xy/r.y;',
      'float g=clamp(u.y*.85+(1.-u.x)*.35+.06*sin(t*.03+u.x*2.),0.,1.);vec3 col=mix(c0,c1,g*g);',
      'float glow=exp(-2.2*length(u-vec2(.78+.05*sin(t*.02),1.05)));col=mix(col,c1,glow*.55);',
      'float s=dots(p,9.,.035,.07)*.55+dots(p+3.7,16.,.022,.06)*.35+dots(p+9.1,4.5,.05,.05)*.8;',
      'col=mix(col,c2,clamp(s,0.,1.)*.7);col+=(h(floor(gl_FragCoord.xy))-.5)*.012;gl_FragColor=vec4(col,1.);}'
    ].join('');
    function sh(type, src) { var o = gl.createShader(type); gl.shaderSource(o, src); gl.compileShader(o); if (!gl.getShaderParameter(o, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(o)); return o; }
    var pr = gl.createProgram(); gl.attachShader(pr, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(pr, sh(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(pr); gl.useProgram(pr);
    gl.bindBuffer(gl.ARRAY_BUFFER, gl.createBuffer()); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array([-1, -1, 3, -1, -1, 3]), gl.STATIC_DRAW);
    var loc = gl.getAttribLocation(pr, 'p'); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    var U = {}; ['r', 't', 'c0', 'c1', 'c2'].forEach(function (k) { U[k] = gl.getUniformLocation(pr, k); });
    function hex(v) { v = v.trim().replace('#', ''); return [0, 2, 4].map(function (i) { return parseInt(v.substr(i, 2), 16) / 255; }); }
    function colours() { var cs = getComputedStyle(root); gl.uniform3fv(U.c0, hex(cs.getPropertyValue('--bg'))); gl.uniform3fv(U.c1, hex(cs.getPropertyValue('--bg-pane'))); gl.uniform3fv(U.c2, hex(cs.getPropertyValue('--bg-crease'))); }
    function size() { var k = .5; c.width = Math.max(1, innerWidth * k | 0); c.height = Math.max(1, innerHeight * k | 0); gl.viewport(0, 0, c.width, c.height); gl.uniform2f(U.r, c.width, c.height); }
    var t0 = performance.now() - 40000, last = 0;
    function draw(now) { gl.uniform1f(U.t, (now - t0) / 1000); gl.drawArrays(gl.TRIANGLES, 0, 3); window.__bgFrames = (window.__bgFrames || 0) + 1; }
    function loop(now) { requestAnimationFrame(loop); if (document.hidden || now - last < 33) return; last = now; draw(now); }
    size(); colours();
    new MutationObserver(function () { colours(); if (reduce) draw(performance.now()); }).observe(root, { attributes: true, attributeFilter: ['data-theme'] });
    addEventListener('resize', function () { size(); if (reduce) draw(performance.now()); });
    if (reduce) draw(performance.now()); else requestAnimationFrame(loop);
  }

  /* act 3: frames open in a dialog in every mode */
  var fieldEl = $('#field'), lb = $('#lightbox');
  function openTile(t) {
    var img = $('img', t), cap = $('figcaption', lb), sc = $('.sc', t).textContent, hi = t.classList.contains('hi');
    $('img', lb).src = img.src; $('img', lb).alt = img.alt; cap.textContent = '';
    var b = document.createElement('b'); b.textContent = hi ? 'Flagged, score ' + sc + '. ' : '';
    cap.appendChild(b); cap.appendChild(document.createTextNode((hi ? '' : 'Score ' + sc + '. ') + $('.tl', t).textContent + '.'));
    lb.showModal();
  }
  if (fieldEl && lb && lb.showModal) {
    $$('.tile', fieldEl).forEach(function (t) { $('button', t).addEventListener('click', function (e) { if (fieldEl.__moved) { e.preventDefault(); return; } openTile(t); }); });
    $('[data-close]', lb).addEventListener('click', function () { lb.close(); });
    lb.addEventListener('click', function (e) { if (e.target === lb) lb.close(); });
  }

  /* act 3 live: an endless field that wraps both ways, leans away at the edges, drags and coasts (ref: 21st.dev infinite-gallery) */
  function liveField() {
    if (!fieldEl) return;
    fieldEl.classList.add('live');
    var tiles = $$('.tile', fieldEl), C = 8, R = Math.ceil(tiles.length / C), U = gsap.utils;
    var tw, th, g, Wg, Hg, fw, fh, ox = 0, oy = 0, vx = 0, vy = 0, drift = -.35, drag = null, on = false;
    function layout() {
      fw = fieldEl.clientWidth; fh = fieldEl.clientHeight;
      tw = phone ? Math.round(fw * .44) : Math.round(U.clamp(220, 320, fw * .19));
      g = phone ? 16 : 28; th = Math.round(tw * .625) + 58;
      Wg = C * (tw + g); Hg = R * (th + g);
      fieldEl.style.setProperty('--tw', tw + 'px');
    }
    var rot = U.clamp(-14, 14);
    function place() {
      var sy = -scrollY * .12, cx0 = fw / 2, cy0 = fh / 2;
      for (var i = 0; i < tiles.length; i++) {
        var col = i % C, row = (i / C) | 0;
        var x = U.wrap(-tw - g, Wg - tw - g, col * (tw + g) + ox);
        var y = U.wrap(-th - g, Hg - th - g, row * (th + g) + (col % 2) * (th + g) / 2 + oy + sy);
        var nx = (x + tw / 2 - cx0) / cx0, ny = (y + th / 2 - cy0) / cy0, d = Math.min(1, nx * nx + ny * ny);
        var out = x > fw || y > fh || x < -tw || y < -th;  // parked off the field: hidden, so it is never on top of anything
        tiles[i].style.visibility = out ? 'hidden' : '';
        tiles[i].style.transform = 'translate3d(' + x.toFixed(1) + 'px,' + y.toFixed(1) + 'px,' + (-d * 90).toFixed(1) + 'px) rotateY(' + rot(-nx * 12).toFixed(2) + 'deg) rotateX(' + rot(ny * 8).toFixed(2) + 'deg)';
      }
    }
    function tick() {
      if (!on) return;
      if (!drag) { ox += vx; oy += vy; vx = vx * .94 + drift * .06; vy *= .94; }
      place();
    }
    layout(); place();
    gsap.ticker.add(tick);
    new IntersectionObserver(function (es) { on = es[0].isIntersecting; }).observe(fieldEl);
    addEventListener('resize', function () { layout(); place(); });
    fieldEl.addEventListener('pointerdown', function (e) {
      if (e.button) return;
      drag = { x: e.clientX, y: e.clientY, sx: e.clientX, sy: e.clientY, touch: e.pointerType === 'touch' }; fieldEl.__moved = false; vx = vy = 0;
      if (!drag.touch) fieldEl.setPointerCapture(e.pointerId);
      fieldEl.classList.add('dragging');
    });
    fieldEl.addEventListener('pointermove', function (e) {
      if (!drag) return;
      var dx = e.clientX - drag.x, dy = drag.touch ? 0 : e.clientY - drag.y;
      drag.x = e.clientX; drag.y = e.clientY; ox += dx; oy += dy; vx = dx; vy = dy;
      if (Math.hypot(e.clientX - drag.sx, e.clientY - drag.sy) > 6) fieldEl.__moved = true;
    });
    function end() { drag = null; fieldEl.classList.remove('dragging'); setTimeout(function () { fieldEl.__moved = false; }, 0); }
    fieldEl.addEventListener('pointerup', end); fieldEl.addEventListener('pointercancel', end); fieldEl.addEventListener('lostpointercapture', end);
    fieldEl.addEventListener('keydown', function (e) {
      var k = { ArrowLeft: [24, 0], ArrowRight: [-24, 0], ArrowUp: [0, 24], ArrowDown: [0, -24] }[e.key];
      if (k) { e.preventDefault(); vx = k[0]; vy = k[1]; }
    });
  }

  function motion() {
    gsap.registerPlugin(ScrollTrigger);
    var lenis = new Lenis({ lerp: .1 });
    lenis.on('scroll', ScrollTrigger.update);
    gsap.ticker.add(function (t) { lenis.raf(t * 1000); });
    gsap.ticker.lagSmoothing(0);
    $$('a[href^="#"]').forEach(function (a) { a.addEventListener('click', function (e) { var t = $(a.getAttribute('href')); if (t) { e.preventDefault(); lenis.scrollTo(t, { offset: 0 }); } }); });

    var prog = $('[data-progress]'), nav = $('[data-nav]');
    ScrollTrigger.create({ start: 0, end: 'max', onUpdate: function (s) { prog.style.transform = 'scaleX(' + s.progress + ')'; nav.classList.toggle('floating', s.scroll() > 40); if (phone) nav.classList.toggle('tucked', s.direction === 1 && s.scroll() > 240); } });  // phones: tucked while reading down, back on the first scroll up

    /* act 1: the print grows while the camera frame opens to the whole screen (z) */
    var seq = { i: 0 };
    canvas.style.opacity = 1; $('img', frameBox).style.visibility = 'hidden';
    draw(0);
    var fullScale = function () { var r = frameBox.getBoundingClientRect(); return Math.max(innerWidth / r.width, innerHeight / r.height) * 1.02; };
    var tl = gsap.timeline({ scrollTrigger: { trigger: '#top', start: 'top top', end: 'bottom bottom', scrub: .6, invalidateOnRefresh: true } });
    tl.to(seq, { i: N - 1, ease: 'none', duration: 1, onUpdate: function () { draw(seq.i); } }, 0)
      // the title leaves before the frame grows, so it never slides across the picture
      .to('.hero h1 span:first-child', { x: '-110vw', autoAlpha: 0, ease: 'power2.in', duration: .13 }, 0)
      .to('.hero h1 span:last-child', { x: '110vw', autoAlpha: 0, ease: 'power2.in', duration: .13 }, 0)
      .to('.hero-foot', { autoAlpha: 0, duration: .15 }, .05)
      .to('.hero-cap', { autoAlpha: 0, duration: .1 }, .1)
      .to('.orbit', { autoAlpha: 0, scale: .8, ease: 'power2.in', duration: .12 }, 0)
      .to(frameBox, { scale: fullScale, borderRadius: 0, ease: 'power2.inOut', duration: .55 }, .15)
      // the frame now fills the screen: darken only while the lines have to hold, raise them out of their masks
      .to('.film-shade', { autoAlpha: 1, ease: 'none', duration: .12 }, .66)
      .set('.film-line', { autoAlpha: 1 }, .69)
      .to('.film-line .zi', { y: 0, ease: 'power3.out', duration: .12, stagger: .03 }, .7);
    orbit();
    if (!phone) { // the frame leans toward the cursor
      var rx = gsap.quickTo(frameBox, 'rotationX', { duration: .8, ease: 'power3' }), ry = gsap.quickTo(frameBox, 'rotationY', { duration: .8, ease: 'power3' });
      gsap.set(frameBox, { transformPerspective: 1200 });
      $('#top').addEventListener('pointermove', function (e) { ry((e.clientX / innerWidth - .5) * 8); rx((.5 - e.clientY / innerHeight) * 6); });
    }

    /* act 2: the held frame. Each look rises over the last with its picture held back inside it; the one beneath
       steps up and darkens; the index lights the look in the frame (ref: 21st.dev stone-house-scroll-hero, residence) */
    var sheets = $$('.res-sheet'), names = $$('.res-names li'), descs = $$('.res-desc p'), last = sheets.length - 1, active = -1;
    var ease3 = function (t) { t = Math.min(1, Math.max(0, t)); return t * t * (3 - 2 * t); };
    var risen = function (s, i) { return i <= 0 ? 1 : ease3((s - (i - 1) - .22) / .6); };
    var parts = sheets.map(function (sh) { return { sh: sh, img: $('img', sh), shade: $('.res-shade', sh) }; });
    gsap.set(sheets, { y: 0, yPercent: function (i) { return i ? 100 : 0; } }); // replace the no-motion CSS offset with GSAP's own
    ScrollTrigger.create({ trigger: '.res', start: 'top top', end: 'bottom bottom', scrub: .4, onUpdate: function (st) {
      var s = st.progress * last;
      parts.forEach(function (p, i) {
        var next = i === last ? 0 : risen(s, i + 1), r = risen(s, i);
        gsap.set(p.sh, { yPercent: (1 - r) * 100 - next * 14 });
        gsap.set(p.img, { yPercent: -(1 - r) * 68, scale: 1.1 - .1 * r });
        p.shade.style.opacity = (next * .55).toFixed(3);
      });
      var n = Math.min(last, Math.max(0, Math.floor(s + .48)));
      if (n !== active) { active = n; [names, descs].forEach(function (list) { list.forEach(function (el, j) { el.toggleAttribute('data-on', j === n); }); }); }
    } });
    gsap.fromTo('.res-pane', { scale: .9 }, { scale: 1, ease: 'none', scrollTrigger: { trigger: '.res', start: 'top bottom', end: 'top top', scrub: true } });

    /* act 3: the endless field of scored frames */
    liveField();

    /* act 4: the install cards turn on an arc (rot) and tilt toward the cursor */
    var cards = $$('[data-card]');
    if (phone) cards.forEach(function (c) { // stacked on phones: each card unmasks from the side instead of turning
      gsap.from(c, { clipPath: 'inset(0 100% 0 0)', duration: .9, ease: 'power3.inOut', scrollTrigger: { trigger: c, start: 'top 85%', once: true } });
    });
    else gsap.fromTo(cards, { rotationY: function (i) { return [28, 0, -28][i]; }, z: -120, transformPerspective: 1400 },
      { rotationY: function (i) { return [10, 0, -10][i]; }, z: 0, ease: 'none', scrollTrigger: { trigger: '#install', start: 'top 85%', end: 'top 15%', scrub: .6 } });
    if (!phone) cards.forEach(function (c) {
      var tx = gsap.quickTo(c, 'rotationX', { duration: .5, ease: 'power3' });
      c.addEventListener('pointermove', function (e) { var r = c.getBoundingClientRect(); tx((.5 - (e.clientY - r.top) / r.height) * 8); });
      c.addEventListener('pointerleave', function () { tx(0); });
    });

    /* act 7: the stamped frame pulls back (z) while the sentence unmasks word by word */
    gsap.timeline({ scrollTrigger: { trigger: '#start', start: 'top 90%', end: 'center 55%', scrub: .6 } })
      .fromTo('#close-frame img', { scale: 1.35 }, { scale: 1, ease: 'none' }, 0)
      .fromTo('#close-line .w, #close-line select, #close-line .go', { clipPath: 'inset(0 100% 0 0)' }, { clipPath: 'inset(0 0% 0 0)', stagger: .08, ease: 'none' }, 0);

    /* entrances: heading, then text, then figure; staggered, once */
    $$('section[data-act]').forEach(function (s) {
      var items = $$('[data-reveal]', s); if (!items.length) return;
      gsap.from(items, { y: 24, autoAlpha: 0, duration: .8, ease: 'power3.out', stagger: .08, scrollTrigger: { trigger: s, start: 'top 75%', once: true } });
    });
    $$('.calbox').forEach(function (p) {
      gsap.from(p, { clipPath: 'inset(0 0 0 100%)', duration: 1, ease: 'power3.inOut', scrollTrigger: { trigger: p, start: 'top 80%', once: true } });
    });
    ScrollTrigger.refresh();
  }

  function staticHero() {
    var img = $('img', frameBox); img.src = base + String(N - 1).padStart(3, '0') + '.jpg';
    img.alt = "A Bambu Lab printer's chamber camera looking at a finished print";
  }

  try { background(); } catch (e) { console.warn('background off', e); var bgc = $('[data-bg]'); if (bgc) bgc.remove(); }

  try {
    if (reduce || !window.gsap || !window.ScrollTrigger || !window.Lenis || !window.createImageBitmap) {
      staticHero(); finishLoading();
    } else {
      var first = Math.min(total, 24), n = 0;
      loadFrames().then(function () { if (!window.__booted) { motion(); finishLoading(); } });
      // start as soon as the first frames are in; the rest stream in behind the scroll
      var poll = setInterval(function () {
        if (loaded >= first && !window.__booted) { clearInterval(poll); try { motion(); } catch (e) { console.warn(e); staticHero(); } finishLoading(); }
        if (++n > 120) clearInterval(poll);
      }, 50);
    }
  } catch (e) {
    console.warn('Spoolwatch boot failed, showing the static page', e);
    staticHero(); finishLoading();
  }
})();
