/* The floodlit cricket ground behind the Overview headline.

   An original, procedural scene (no image assets): striped outfield, pitch and
   creases, 30-yard circle, rope, LED boards, a two-tier bowl with a crowd
   texture, the roof, and six floodlight pylons with glow and drifting dust.
   The light is baked into the textures and every material is unlit, so a
   frame is one cheap pass: the camera moves and one time uniform advances.
   While the camera rests only the dust drifts, and 30 frames a second carry it.

   Camera: a damped spring follows the pointer (desktop) and the scroll
   position through the hero (every device). It always continues from where it
   is, so moving the pointer mid-glide bends the path instead of restarting it.
   The loop stops when the hero is off screen, the tab is hidden, or the camera
   has settled and nothing is drifting (reduced motion). */

import {
  ACESFilmicToneMapping, AdditiveBlending, BackSide, BoxGeometry, BufferGeometry, CanvasTexture,
  CircleGeometry, CylinderGeometry, DoubleSide, Float32BufferAttribute, FogExp2, Group, LatheGeometry,
  Mesh, MeshBasicMaterial, PerspectiveCamera, PlaneGeometry, Points, PointsMaterial, RepeatWrapping,
  RingGeometry, Scene, ShaderMaterial, Sprite, SpriteMaterial, SRGBColorSpace, TorusGeometry, Vector2,
  Vector3, WebGLRenderer,
} from 'three';

const ACCENT = '#30D158';
const rand = (() => { let s = 7; return () => ((s = (s * 16807) % 2147483647) / 2147483647); })();

function canvas(w, h, draw) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new CanvasTexture(c);
  t.colorSpace = SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

/* ---------------------------------------------------------------- textures */
function grassTexture() {
  return canvas(1024, 1024, (g, w, h) => {
    g.fillStyle = '#17401d'; g.fillRect(0, 0, w, h);
    // mowing: straight stripes along the pitch
    const n = 18;
    for (let i = 0; i < n; i++) {
      g.fillStyle = i % 2 ? 'rgba(190,255,170,0.045)' : 'rgba(0,0,0,0.06)';
      g.fillRect((i * w) / n, 0, w / n + 1, h);
    }
    // blades: fine speckle keeps the stripes from reading as flat paint
    for (let i = 0; i < 60000; i++) {
      const l = 22 + rand() * 22;
      g.fillStyle = `hsla(${110 + rand() * 30}, 45%, ${l}%, ${0.08 + rand() * 0.12})`;
      g.fillRect(rand() * w, rand() * h, 1 + rand() * 1.5, 1 + rand() * 2);
    }
    // the square: the worn, lighter rectangle around the pitches
    const sq = g.createRadialGradient(w / 2, h / 2, 10, w / 2, h / 2, 120);
    sq.addColorStop(0, 'rgba(140,150,90,0.18)'); sq.addColorStop(1, 'rgba(140,150,90,0)');
    g.fillStyle = sq; g.fillRect(w / 2 - 140, h / 2 - 160, 280, 320);
    // the floodlights' pools on the square, baked: no lights are computed per frame
    const pool = g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w * 0.36);
    pool.addColorStop(0, 'rgba(225,255,200,0.24)'); pool.addColorStop(1, 'rgba(235,255,210,0)');
    g.fillStyle = pool; g.fillRect(0, 0, w, h);
    // the light falls off toward the rope
    const v = g.createRadialGradient(w / 2, h / 2, w * 0.12, w / 2, h / 2, w * 0.5);
    v.addColorStop(0, 'rgba(0,0,0,0)'); v.addColorStop(0.7, 'rgba(0,0,0,0.25)'); v.addColorStop(1, 'rgba(0,0,0,0.62)');
    g.fillStyle = v; g.fillRect(0, 0, w, h);
  });
}

function pitchTexture() {
  return canvas(128, 768, (g, w, h) => {
    g.fillStyle = '#b7a37a'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 9000; i++) {
      g.fillStyle = `rgba(${90 + rand() * 60},${80 + rand() * 50},${50 + rand() * 30},${0.12 + rand() * 0.2})`;
      g.fillRect(rand() * w, rand() * h, 1 + rand() * 2, 1 + rand() * 2);
    }
    // footmarks: darker wear at both ends, where bowlers land
    for (const y of [h * 0.14, h * 0.86]) {
      const r = g.createRadialGradient(w / 2, y, 2, w / 2, y, 46);
      r.addColorStop(0, 'rgba(70,55,35,0.45)'); r.addColorStop(1, 'rgba(70,55,35,0)');
      g.fillStyle = r; g.fillRect(0, y - 50, w, 100);
    }
    g.fillStyle = 'rgba(255,255,255,0.92)';
    const crease = (y) => g.fillRect(0, y, w, 3);
    // bowling crease at the stumps, popping crease 1.22 m in front (to scale: 768 px = 22 m)
    for (const [stumps, dir] of [[h * 0.045, 1], [h * 0.955, -1]]) {
      crease(stumps);
      crease(stumps + dir * 42.6);
      g.fillRect(w * 0.12, Math.min(stumps, stumps + dir * 60), 3, 60);
      g.fillRect(w * 0.88 - 3, Math.min(stumps, stumps + dir * 60), 3, 60);
    }
  });
}

function crowdTexture() {
  // stands: rows of seated figures; aisles every so often; a few phone lights
  const w = 2048; const h = 512;
  const col = canvas(w, h, (g) => {
    g.fillStyle = '#0f1013'; g.fillRect(0, 0, w, h);
    const rows = 32; const rh = h / rows;
    for (let row = 0; row < rows; row++) {
      const y = row * rh;
      g.fillStyle = 'rgba(255,255,255,0.05)'; g.fillRect(0, y + rh - 2, w, 1.5);   // seat-row edge catching light
      for (let x = 0; x < w; x += 7 + rand() * 5) {
        if ((x % 256) < 16) continue;             // aisle
        if (rand() < 0.1) continue;               // empty seat
        const hue = [210, 30, 0, 140, 45, 200][Math.floor(rand() * 6)];
        g.fillStyle = `hsla(${hue}, ${10 + rand() * 22}%, ${16 + rand() * 26}%, 1)`;
        g.beginPath(); g.ellipse(x + 2, y + rh * 0.45 + rand(), 2.6, 3.8, 0, 0, Math.PI * 2); g.fill();
        g.beginPath(); g.arc(x + 2, y + rh * 0.45 - 4.6, 1.9, 0, Math.PI * 2); g.fill();   // head
      }
    }
    for (let i = 0; i < 260; i++) {               // phone lights
      g.fillStyle = `rgba(255,248,230,${0.35 + rand() * 0.5})`;
      g.fillRect(rand() * w, rand() * h, 1.6, 1.6);
    }
    // spill from the floodlights: the front rows are lit, the back rows fall into shadow
    const v = g.createLinearGradient(0, h, 0, 0);
    v.addColorStop(0, 'rgba(0,0,0,0)'); v.addColorStop(0.5, 'rgba(0,0,0,0.25)'); v.addColorStop(1, 'rgba(0,0,0,0.6)');
    g.fillStyle = v; g.fillRect(0, 0, w, h);
  });
  col.wrapS = col.wrapT = RepeatWrapping;
  return { col };
}

function boardsTexture() {
  // LED advertising boards: the product's own name, in the accent, on black
  const words = ['CRICKET INTELLIGENCE', 'EVERY DELIVERY', 'BALL BY BALL', 'IPL  SMAT  T20I'];
  const font = '900 38px Archivo, Inter, sans-serif';
  const m = document.createElement('canvas').getContext('2d'); m.font = font;
  const gap = 70;
  const tile = Math.ceil(words.reduce((n, word) => n + m.measureText(word).width + gap, 0));
  const t = canvas(tile, 64, (g, w, h) => {
    g.fillStyle = '#050607'; g.fillRect(0, 0, w, h);
    g.font = font; g.textBaseline = 'middle';
    let x = gap / 2;
    words.forEach((word, i) => {
      g.fillStyle = i % 2 ? '#e9ffe9' : ACCENT;
      g.globalAlpha = i % 2 ? 0.55 : 1;
      g.fillText(word, x, h / 2 + 2);
      x += g.measureText(word).width + gap;
    });
    g.globalAlpha = 1;
  });
  t.wrapS = RepeatWrapping;
  t.repeat.set(-Math.max(4, Math.round((2 * Math.PI * 67.5 * 38) / tile)), 1);          // seen from inside the ring: flip so the words read left to right
  return t;
}

function glowTexture(inner = 'rgba(255,250,235,1)') {
  return canvas(128, 128, (g, w, h) => {
    const r = g.createRadialGradient(w / 2, h / 2, 0, w / 2, h / 2, w / 2);
    r.addColorStop(0, inner); r.addColorStop(0.18, 'rgba(255,240,210,0.55)');
    r.addColorStop(0.45, 'rgba(255,230,190,0.12)'); r.addColorStop(1, 'rgba(255,230,190,0)');
    g.fillStyle = r; g.fillRect(0, 0, w, h);
  });
}

function lampsTexture() {
  return canvas(256, 160, (g, w, h) => {
    g.fillStyle = '#1a1b1e'; g.fillRect(0, 0, w, h);
    for (let r = 0; r < 5; r++) for (let c = 0; c < 8; c++) {
      g.fillStyle = '#fffaf0';
      g.beginPath(); g.arc(18 + c * 31, 18 + r * 31, 11, 0, Math.PI * 2); g.fill();
    }
  });
}

/* ---------------------------------------------------------------- scene */
function build(scene, mobile) {
  const tex = { grass: grassTexture(), pitch: pitchTexture(), crowd: crowdTexture(), boards: boardsTexture() };

  // outfield
  const field = new Mesh(new CircleGeometry(70, 128),
    new MeshBasicMaterial({ map: tex.grass, color: '#ffffff' }));
  field.rotation.x = -Math.PI / 2;
  scene.add(field);

  // pitch (22 yards); stumps are painted into the texture's creases (sub-pixel at this distance)
  const pitch = new Mesh(new PlaneGeometry(3.05, 22.2),
    new MeshBasicMaterial({ map: tex.pitch, color: '#cfc6b4' }));
  pitch.rotation.x = -Math.PI / 2; pitch.position.y = 0.02;
  scene.add(pitch);

  // 30-yard circle and the rope
  const inner = new Mesh(new RingGeometry(27.35, 27.5, 128),
    new MeshBasicMaterial({ color: '#ffffff', transparent: true, opacity: 0.22 }));
  inner.rotation.x = -Math.PI / 2; inner.position.y = 0.03; scene.add(inner);
  const rope = new Mesh(new TorusGeometry(64.5, 0.16, 6, 180),
    new MeshBasicMaterial({ color: '#9a9a9a' }));
  rope.rotation.x = Math.PI / 2; rope.position.y = 0.16; scene.add(rope);

  // LED boards ring, then the wall below the first tier
  const boards = new Mesh(new CylinderGeometry(67.5, 67.5, 1.1, 160, 1, true),
    new MeshBasicMaterial({ map: tex.boards, side: BackSide }));
  boards.position.y = 0.55; scene.add(boards);

  // the bowl: two tiers and a walkway, turned around the vertical axis
  const profile = [[70, 0], [70.4, 2.2], [72, 2.4], [87, 12.5], [89.5, 12.5], [89.6, 15.2],
    [91, 15.4], [107, 27.5], [108, 33]].map(([r, y]) => new Vector2(r, y));
  tex.crowd.col.repeat.set(mobile ? 4 : 6, 1);
  const stands = new Mesh(new LatheGeometry(profile, mobile ? 96 : 160),
    new MeshBasicMaterial({ map: tex.crowd.col, color: '#e4e7ee', side: DoubleSide }));
  scene.add(stands);

  const rimMat = new MeshBasicMaterial({ color: '#fff0d8', transparent: true, opacity: 0.32, fog: true });
  for (const [r, y, th] of [[72, 2.45, 0.08], [89.55, 12.55, 0.1], [91, 15.45, 0.07]]) {
    const rim = new Mesh(new TorusGeometry(r, th, 4, 200), rimMat);
    rim.rotation.x = Math.PI / 2; rim.position.y = y; scene.add(rim);
  }

  // roof canopy with a strip of light along its inner edge
  const roof = new Mesh(new RingGeometry(100, 122, 160, 1),
    new MeshBasicMaterial({ color: '#0b0c0e', side: DoubleSide }));
  roof.rotation.x = -Math.PI / 2; roof.position.y = 38; scene.add(roof);
  const bulbs = new Float32Array(360 * 3);
  for (let i = 0; i < 360; i++) {
    const a = (i / 360) * Math.PI * 2;
    bulbs[i * 3] = Math.cos(a) * 100.4; bulbs[i * 3 + 1] = 37.4; bulbs[i * 3 + 2] = Math.sin(a) * 100.4;
  }
  const bulbGeo = new BufferGeometry(); bulbGeo.setAttribute('position', new Float32BufferAttribute(bulbs, 3));
  scene.add(new Points(bulbGeo, new PointsMaterial({ color: '#fff4de', size: 2.2, sizeAttenuation: false,
    transparent: true, opacity: 0.9, depthWrite: false })));
  // haze: lit air above the square, one additive sprite
  const haze = new Sprite(new SpriteMaterial({ map: glowTexture('rgba(255,245,225,0.5)'), blending: AdditiveBlending,
    depthWrite: false, transparent: true, opacity: 0.1, fog: false }));
  haze.scale.set(170, 60, 1); haze.position.set(0, 14, -8); scene.add(haze);

  // floodlight pylons: mast, lamp head and glow. Their light on the ground and
  // the stands is baked into the textures (unlit materials: one cheap pass)
  const glow = glowTexture();
  const lamp = lampsTexture();
  const mastMat = new MeshBasicMaterial({ color: '#16171a' });
  const headMat = new MeshBasicMaterial({ map: lamp });
  const heads = [];
  const angles = [0, 48, 132, 180, 228, 312];   // none on the camera's axis (90)
  angles.forEach((deg, i) => {
    const a = (deg * Math.PI) / 180;
    const r = 124;
    const x = Math.cos(a) * r; const z = Math.sin(a) * r;
    const mast = new Mesh(new CylinderGeometry(0.6, 1.4, 62, 8), mastMat);
    mast.position.set(x, 31, z); scene.add(mast);
    const head = new Group();
    head.position.set(x, 63, z);
    head.lookAt(0, 0, 0);
    const face = new Mesh(new PlaneGeometry(13, 8), headMat);
    face.position.z = 0.6; head.add(face);
    const back = new Mesh(new BoxGeometry(13.4, 8.4, 1), mastMat); head.add(back);
    scene.add(head);
    const sprite = new Sprite(new SpriteMaterial({ map: glow, blending: AdditiveBlending, depthWrite: false,
      transparent: true, opacity: 0.95 }));
    sprite.scale.set(46, 46, 1);
    sprite.position.copy(head.position).add(new Vector3(-x, -63, -z).normalize().multiplyScalar(2));
    scene.add(sprite);
    heads.push({ sprite, base: 0.95, phase: i * 1.7 });
  });

  // dust in the light: one points cloud, moved entirely in the vertex shader
  const count = mobile ? 140 : 320;
  const pos = new Float32Array(count * 3);
  const seed = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    const a = rand() * Math.PI * 2; const r = Math.sqrt(rand()) * 52;
    pos[i * 3] = Math.cos(a) * r; pos[i * 3 + 1] = 3 + rand() * 34; pos[i * 3 + 2] = Math.sin(a) * r;
    seed[i] = rand();
  }
  const geo = new BufferGeometry();
  geo.setAttribute('position', new Float32BufferAttribute(pos, 3));
  geo.setAttribute('seed', new Float32BufferAttribute(seed, 1));
  const dust = new Points(geo, new ShaderMaterial({
    transparent: true, depthWrite: false, blending: AdditiveBlending,
    uniforms: { uTime: { value: 0 }, uScale: { value: 1 } },
    vertexShader: `attribute float seed; uniform float uTime; uniform float uScale; varying float vA;
      void main(){ vec3 p = position;
        p.y = 1.5 + mod(p.y + uTime * (0.25 + seed * 0.5), 22.0);
        p.x += sin(uTime * 0.3 + seed * 20.0) * 2.0; p.z += cos(uTime * 0.25 + seed * 13.0) * 2.0;
        vec4 mv = modelViewMatrix * vec4(p, 1.0);
        gl_PointSize = (0.8 + seed * 1.4) * uScale * (140.0 / -mv.z);
        vA = (0.08 + 0.22 * seed) * smoothstep(23.5, 14.0, p.y); gl_Position = projectionMatrix * mv; }`,
    fragmentShader: `varying float vA; void main(){ vec2 d = gl_PointCoord - 0.5; float a = smoothstep(0.5, 0.0, length(d)) * vA;
      gl_FragColor = vec4(vec3(1.0, 0.96, 0.86) * a, a); }`,
  }));
  scene.add(dust);

  // nothing in the ground moves: compute every matrix once, skip it per frame
  scene.updateMatrixWorld(true);
  scene.traverse((o) => { o.matrixAutoUpdate = false; o.matrixWorldAutoUpdate = false; });

  return { heads, dust };
}

/* ---------------------------------------------------------------- the view */
export function mountStadium(host, { reduced, mobile, area = host }) {
  let renderer;
  try {
    renderer = new WebGLRenderer({ antialias: !mobile, alpha: true, powerPreference: 'high-performance' });
  } catch (e) {
    host.classList.add('no-gl');
    return { destroy() {}, setScroll() {} };
  }
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, mobile ? 1.25 : 1.5));
  renderer.toneMapping = ACESFilmicToneMapping;
  renderer.toneMappingExposure = 1.05;
  renderer.outputColorSpace = SRGBColorSpace;
  const el = renderer.domElement;
  el.className = 'stadium-gl';
  el.setAttribute('aria-hidden', 'true');
  host.append(el);

  const scene = new Scene();
  scene.fog = new FogExp2('#0a0d12', 0.0058);
  const camera = new PerspectiveCamera(34, 1, 1, 900);
  const world = build(scene, mobile);

  // camera rest pose (aerial, behind the bowler's end) and where scrolling takes it
  const REST = { x: 0, y: 24, z: 94, lookY: 12, lookZ: -40 };
  const DEEP = { x: 0, y: 40, z: 74, lookY: -2, lookZ: -14 };
  const target = { px: 0, py: 0, s: 0 };
  // one spring per axis (Apple: decompose 2D motion), critically damped, ~0.9 s response
  const axes = ['px', 'py', 's'].map((k) => ({ k, v: 0, vel: 0 }));
  const K = (2 * Math.PI / 0.9) ** 2; const C = 4 * Math.PI / 0.9;
  const look = new Vector3();
  let t0 = performance.now(); let last = t0; let raf = 0;
  let visible = true; let size = { w: 1, h: 1 }; let first = true; let lastDraw = 0;
  // adaptive fallback: the average CPU cost of a frame; a slow device draws the
  // moving ground on every other frame and leaves the rest to the page
  let load = 0; let odd = false;

  function pose() {
    const [px, py, s] = axes.map((a) => a.v);
    const e = s * s * (3 - 2 * s);   // smoothstep: the dolly eases in and out of its range
    camera.position.set(REST.x + (DEEP.x - REST.x) * e + px * 7, REST.y + (DEEP.y - REST.y) * e - py * 3.2,
      REST.z + (DEEP.z - REST.z) * e);
    look.set(px * 2.5, REST.lookY + (DEEP.lookY - REST.lookY) * e, REST.lookZ + (DEEP.lookZ - REST.lookZ) * e);
    camera.lookAt(look);
  }

  function frame(now) {
    raf = 0;
    const dt = Math.min((now - last) / 1000, 1 / 30); last = now;
    let moving = false;
    for (const a of axes) {
      const goal = target[a.k];
      if (reduced) { a.v = goal; a.vel = 0; continue; }
      for (let i = 0; i < 3; i++) {
        const acc = -K * (a.v - goal) - C * a.vel;
        a.vel += acc * (dt / 3); a.v += a.vel * (dt / 3);
      }
      if (Math.abs(a.v - goal) > 1e-4 || Math.abs(a.vel) > 1e-4) moving = true;
    }
    odd = !odd;
    if (!first && ((!moving && now - lastDraw < 30) || (moving && load > 5 && odd))) {
      if (visible && !document.hidden && !reduced) raf = requestAnimationFrame(frame);
      return;
    }
    lastDraw = now;
    pose();
    const time = (now - t0) / 1000;
    world.dust.material.uniforms.uTime.value = reduced ? 0 : time;
    // the lamps breathe very slightly: light that is alive, never flicker
    if (!reduced) for (const hd of world.heads) hd.sprite.material.opacity = hd.base + Math.sin(time * 0.6 + hd.phase) * 0.04;
    const t1 = performance.now();
    renderer.render(scene, camera);
    load = load * 0.85 + (performance.now() - t1) * 0.15;
    if (first) { first = false; host.classList.add('is-lit'); }
    if (visible && !document.hidden && (!reduced || moving)) raf = requestAnimationFrame(frame);
  }
  const kick = () => { if (!raf && visible && !document.hidden) { last = performance.now(); raf = requestAnimationFrame(frame); } };

  function resize() {
    const r = host.getBoundingClientRect();
    if (!r.width || !r.height) return;
    size = { w: r.width, h: r.height };
    renderer.setSize(r.width, r.height, false);
    camera.aspect = r.width / r.height;
    // narrow screens see more of the ground: widen the lens instead of cropping it
    camera.fov = r.width < 700 ? 58 : 40;
    // shift the ground right of centre on wide screens, so the headline has dark sky
    if (r.width >= 1000) camera.setViewOffset(r.width, r.height, -r.width * 0.1, 0, r.width, r.height);
    // phones: the copy fills the lower half, so lift the ground into the upper half
    else if (r.width < 700) camera.setViewOffset(r.width, r.height, 0, r.height * 0.36, r.width, r.height);
    else camera.clearViewOffset();
    world.dust.material.uniforms.uScale.value = Math.min(devicePixelRatio || 1, 1.5);
    camera.updateProjectionMatrix();
    kick();
  }
  const ro = new ResizeObserver(resize); ro.observe(host);
  const io = new IntersectionObserver(([e]) => { visible = e.isIntersecting; kick(); }, { threshold: 0 });
  io.observe(host);
  const onVis = () => kick();
  document.addEventListener('visibilitychange', onVis);

  // pointer parallax: fine pointers only; the target is set, the spring does the rest
  const fine = matchMedia('(hover: hover) and (pointer: fine)').matches;
  const onMove = (e) => {
    target.px = (e.clientX / size.w - 0.5) * 2;
    target.py = (e.clientY / size.h - 0.5) * 2;
    kick();
  };
  const onLeave = () => { target.px = 0; target.py = 0; kick(); };
  if (fine && !reduced) {
    area.addEventListener('pointermove', onMove, { passive: true });
    area.addEventListener('pointerleave', onLeave);
  }
  resize();

  return {
    setScroll(p) {          // 0 = hero at rest, 1 = hero scrolled past
      const s = Math.max(0, Math.min(1, p));
      if (Math.abs(s - target.s) < 1e-4) return;
      target.s = s; kick();
    },
    destroy() {
      cancelAnimationFrame(raf); ro.disconnect(); io.disconnect();
      document.removeEventListener('visibilitychange', onVis);
      renderer.dispose();
      renderer.forceContextLoss();   // free the GPU context now, not at GC
    },
  };
}
