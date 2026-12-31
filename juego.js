'use strict';
const $ = id => document.getElementById(id);
const M = window.MAPA;
const pts = a => { const r = []; for (let i = 0; i < a.length; i += 2) r.push([a[i] / 10, a[i + 1] / 10]); return r; };
let seed = 7; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;

const renderer = new THREE.WebGLRenderer({ canvas: $('c'), antialias: true });
renderer.setPixelRatio(Math.min(devicePixelRatio, 1.75));
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x9fd0f0);
scene.fog = new THREE.Fog(0xb9d9ee, 130, 520);
const camera = new THREE.PerspectiveCamera(62, 1, 0.5, 900);
function resize() { renderer.setSize(innerWidth, innerHeight, false); camera.aspect = innerWidth / innerHeight; camera.updateProjectionMatrix(); }
addEventListener('resize', resize); resize();
const cielo = new THREE.HemisphereLight(0xdcefff, 0x8a7050, 0.75); scene.add(cielo);
const sol = new THREE.DirectionalLight(0xfff1d0, 0.65); sol.position.set(-40, 60, 25); scene.add(sol);
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
sol.castShadow = true; sol.shadow.mapSize.set(1024, 1024); sol.shadow.bias = -0.0015;
Object.assign(sol.shadow.camera, { left: -55, right: 55, top: 55, bottom: -55, near: 1, far: 200 });
scene.add(sol.target);

// ---------- geometría por parcelas de 160 m ----------
const CEL = 160, trozos = new Map();
function trozo(x, z) {
  const k = Math.floor(x / CEL) + ',' + Math.floor(z / CEL);
  if (!trozos.has(k)) trozos.set(k, {});
  return trozos.get(k);
}
const col = new THREE.Color();
// metros que ocupa cada repetición del dibujo
const ESCALA = { liso: 4, revoco: 3, ladrillo: 1.6, piedra: 2.4, teja: 2, asfalto: 5, acera: 2, tierra: 9 };
function tri(t, a, b, c, color, mat = 'liso') {
  col.set(color);
  const d = t[mat] || (t[mat] = { p: [], c: [], u: [] });
  d.p.push(...a, ...b, ...c);
  const ux = b[0] - a[0], uy = b[1] - a[1], uz = b[2] - a[2], vx = c[0] - a[0], vy = c[1] - a[1], vz = c[2] - a[2];
  const nx = uy * vz - uz * vy, ny = uz * vx - ux * vz, nz = ux * vy - uy * vx;
  const h = Math.hypot(nx, nz), plano = Math.abs(ny) > h * 4, e = ESCALA[mat];
  for (const q of [a, b, c]) {
    d.c.push(col.r, col.g, col.b);
    if (plano) d.u.push(q[0] / e, q[2] / e);
    else d.u.push((q[0] * -nz + q[2] * nx) / (h || 1) / e, q[1] * (Math.abs(ny) > h * 0.3 ? 2.2 : 1) / e);
  }
}
const quad = (t, a, b, c, d, color, mat) => { tri(t, a, b, c, color, mat); tri(t, a, c, d, color, mat); };

// ---------- edificios ----------
const PAREDES = [0xf2ead8, 0xe9d9b8, 0xd9a878, 0xc9825f, 0xf6f1e8, 0xe6c79a, 0xb96f52, 0xefe0c0];
const TEJAS = [0xb4532f, 0xa8492b, 0xc0623a, 0x99452c];
const edificios = [];
let iglesia = null, ayunto = null;
for (const [tipo, plano] of M.b) {
  let r = pts(plano);
  let area = 0, cx = 0, cz = 0;
  r.forEach((p, i) => { const q = r[(i + 1) % r.length]; area += p[0] * q[1] - q[0] * p[1]; cx += p[0]; cz += p[1]; });
  if (area < 0) r.reverse();
  cx /= r.length; cz /= r.length; area = Math.abs(area) / 2;
  const t = trozo(cx, cz);
  if (tipo === 1 || tipo === 2) {
    const xs = r.map(p => p[0]), zs = r.map(p => p[1]);
    const m = { r, cx, cz, h: tipo === 1 ? 11 : 8, x0: Math.min(...xs), x1: Math.max(...xs), z0: Math.min(...zs), z1: Math.max(...zs) };
    edificios.push(m); if (tipo === 1) iglesia = m; else ayunto = m;
    continue;
  }
  let h = tipo === 3 ? 5.5 : (rnd() < 0.3 ? 3.4 : 5.8 + rnd() * 0.8);
  const pared = tipo === 3 ? 0xcfd2d4 : PAREDES[rnd() * PAREDES.length | 0];
  const teja = tipo === 3 ? 0x9aa0a6 : TEJAS[rnd() * TEJAS.length | 0];
  const puertaEn = rnd() * r.length | 0;
  const az_ = rnd(), material = tipo === 3 ? 'liso' : az_ < 0.55 ? 'revoco' : az_ < 0.82 ? 'ladrillo' : 'piedra';
  const tono = material === 'ladrillo' ? [0xc4704a, 0xb05f40, 0xcf8660][rnd() * 3 | 0] : material === 'piedra' ? [0xd8c6a4, 0xc9b690][rnd() * 2 | 0] : pared;
  const marco = [0xfbf7ee, 0x6b4a32, 0xfbf7ee, 0x3f5f46][rnd() * 4 | 0], portal = [0x6b4128, 0x3f5f46, 0x7a2f28, 0x2f4a63][rnd() * 4 | 0];
  r.forEach((p, i) => {
    const q = r[(i + 1) % r.length];
    const dx = q[0] - p[0], dz = q[1] - p[1], L = Math.hypot(dx, dz);
    if (L < 0.05) return;
    quad(t, [p[0], 0, p[1]], [p[0], h, p[1]], [q[0], h, q[1]], [q[0], 0, q[1]], tono, material);
    quad(t, [p[0], 0, p[1]], [p[0], 0.55, p[1]], [q[0], 0.55, q[1]], [q[0], 0, q[1]], 0x9c8a74, 'piedra');
    quad(t, [p[0], h - 0.22, p[1]], [p[0], h, p[1]], [q[0], h, q[1]], [q[0], h - 0.22, q[1]], 0x8e5a40);
    // ventanas y puerta pegadas a la fachada
    const ux = dx / L, uz = dz / L, nx = uz * 0.09, nz = -ux * 0.09;
    const hueco = (u, ancho, y0, y1, color, sep) => {
      const ax = p[0] + ux * (u - ancho / 2) + nx * sep, az = p[1] + uz * (u - ancho / 2) + nz * sep;
      const bx = ax + ux * ancho, bz = az + uz * ancho;
      quad(t, [ax, y0, az], [ax, y1, az], [bx, y1, bz], [bx, y0, bz], color);
    };
    const n = Math.floor(L / 3.2);
    for (let k = 0; k < n; k++) {
      const u = (k + 0.5) * L / n;
      const puerta = i === puertaEn && k === 0;
      if (puerta) { hueco(u, 1.5, 0, 2.5, 0xf4efe4, 1); hueco(u, 1.2, 0, 2.3, portal, 2); hueco(u, 0.05, 0, 2.3, 0x1d1712, 3); }
      else { hueco(u, 1.35, 1.05, 2.45, marco, 1); hueco(u, 1.1, 1.17, 2.33, 0x5b7f96, 2); hueco(u, 0.07, 1.17, 2.33, marco, 3); hueco(u, 1.5, 0.95, 1.07, 0xd8d0c0, 3); }
      if (h > 5) { hueco(u, 1.35, 3.65, 4.95, marco, 1); hueco(u, 1.1, 3.77, 4.83, 0x5b7f96, 2); hueco(u, 0.07, 3.77, 4.83, marco, 3); if (k % 2 === 0) { hueco(u, 2, 3.5, 3.65, 0x9c9488, 3); for (let b = -0.9; b <= 0.91; b += 0.3) hueco(u + b, 0.05, 3.65, 4.4, 0x222222, 4); hueco(u, 1.9, 4.38, 4.45, 0x222222, 4); } }
    }
  });
  // tejado
  const anillo = r.map(p => new THREE.Vector2(p[0], p[1]));
  const mTejado = tipo === 3 ? 'liso' : 'teja';
  const tapa = (lista, y, color) => {
    for (const f of THREE.ShapeUtils.triangulateShape(lista, []))
      tri(t, ...f.map(i => [lista[i].x, y, lista[i].y]), color, mTejado);
  };
  if (tipo !== 3 && area < 420 && r.length <= 10) {
    const dentro = anillo.map(v => new THREE.Vector2(v.x + (cx - v.x) * 0.62, v.y + (cz - v.y) * 0.62));
    const alto = Math.min(2.2, Math.sqrt(area) * 0.18);
    anillo.forEach((v, i) => {
      const j = (i + 1) % anillo.length;
      quad(t, [v.x, h, v.y], [dentro[i].x, h + alto, dentro[i].y], [dentro[j].x, h + alto, dentro[j].y], [anillo[j].x, h, anillo[j].y], i % 2 ? teja : 0xaa4e30, 'teja');
    });
    tapa(dentro, h + alto, teja);
  } else tapa(anillo, h, teja);

  let x0 = 1e9, x1 = -1e9, z0 = 1e9, z1 = -1e9;
  for (const p of r) { x0 = Math.min(x0, p[0]); x1 = Math.max(x1, p[0]); z0 = Math.min(z0, p[1]); z1 = Math.max(z1, p[1]); }
  const e = { r, x0, x1, z0, z1, cx, cz, h };
  edificios.push(e);
}

// rejilla para choques
const REJ = 24, rejilla = new Map();
function meter(e) {
  for (let i = Math.floor((e.x0 - 2) / REJ); i <= Math.floor((e.x1 + 2) / REJ); i++)
    for (let j = Math.floor((e.z0 - 2) / REJ); j <= Math.floor((e.z1 + 2) / REJ); j++) {
      const k = i + ',' + j; if (!rejilla.has(k)) rejilla.set(k, []); rejilla.get(k).push(e);
    }
}
edificios.forEach(meter);
const cerca = (x, z) => rejilla.get(Math.floor(x / REJ) + ',' + Math.floor(z / REJ)) || [];
function dentroDe(r, x, z) {
  let d = false;
  for (let i = 0, j = r.length - 1; i < r.length; j = i++) {
    const [ax, az] = r[i], [bx, bz] = r[j];
    if ((az > z) !== (bz > z) && x < (bx - ax) * (z - az) / (bz - az) + ax) d = !d;
  }
  return d;
}
const ocupado = (x, z) => cerca(x, z).some(e => x > e.x0 && x < e.x1 && z > e.z0 && z < e.z1 && dentroDe(e.r, x, z));
function chocar(pos, radio) {
  for (let vuelta = 0; vuelta < 2; vuelta++) for (const e of cerca(pos.x, pos.z)) {
    if (pos.x < e.x0 - radio || pos.x > e.x1 + radio || pos.z < e.z0 - radio || pos.z > e.z1 + radio) continue;
    let mejor = 1e9, mx = 0, mz = 0;
    for (let i = 0; i < e.r.length; i++) {
      const [ax, az] = e.r[i], [bx, bz] = e.r[(i + 1) % e.r.length];
      const dx = bx - ax, dz = bz - az;
      const s = Math.max(0, Math.min(1, ((pos.x - ax) * dx + (pos.z - az) * dz) / (dx * dx + dz * dz || 1)));
      const px = ax + dx * s, pz = az + dz * s, d = Math.hypot(pos.x - px, pos.z - pz);
      if (d < mejor) { mejor = d; mx = px; mz = pz; }
    }
    const dentro = dentroDe(e.r, pos.x, pos.z);
    if (!dentro && mejor >= radio) continue;
    const s = dentro ? -1 : 1, d = mejor || 0.001;
    pos.x = mx + (pos.x - mx) / d * s * radio;
    pos.z = mz + (pos.z - mz) / d * s * radio;
  }
}

// ---------- suelo, calles y zonas ----------
const granoSuelo = document.createElement('canvas'); granoSuelo.width = granoSuelo.height = 256;
{ const g = granoSuelo.getContext('2d'); g.fillStyle = '#c9b584'; g.fillRect(0, 0, 256, 256);
  const tonos = ['#bda770', '#d3c193', '#a9a262', '#c2ae7c', '#97955a'];
  for (let i = 0; i < 2600; i++) { g.fillStyle = tonos[rnd() * tonos.length | 0]; g.fillRect(rnd() * 256, rnd() * 256, 2 + rnd() * 5, 2 + rnd() * 5); } }
const texSuelo = new THREE.CanvasTexture(granoSuelo); texSuelo.wrapS = texSuelo.wrapT = THREE.RepeatWrapping; texSuelo.repeat.set(300, 260);
const suelo = new THREE.Mesh(new THREE.PlaneGeometry(4200, 3600), new THREE.MeshLambertMaterial({ map: texSuelo }));
suelo.receiveShadow = true;
suelo.rotation.x = -Math.PI / 2; suelo.position.y = -0.06; scene.add(suelo);
const COLZONA = { p: 0x86b05a, d: 0xc56b47, z: 0xd8d0c0, c: 0xbfa66c, h: 0x9fae5e, y: 0xe2b873 };
M.a.forEach(([k, , plano], n) => {
  const lista = pts(plano).map(p => new THREE.Vector2(p[0], p[1]));
  const y = (k === 'c' || k === 'h') ? -0.03 : 0.01 + n * 0.0004;
  for (const f of THREE.ShapeUtils.triangulateShape(lista, [])) {
    const t = trozo(lista[f[0]].x, lista[f[0]].y);
    tri(t, ...f.map(i => [lista[i].x, y, lista[i].y]), COLZONA[k], k === 'z' ? 'acera' : 'tierra');
  }
});
const calles = M.r.map(([nombre, ancho, plano]) => ({ nombre, ancho, p: pts(plano) }));
calles.forEach((c, n) => {
  const color = c.ancho < 4 ? 0xb0905f : c.ancho >= 7 ? 0x4c5056 : 0x6d6f73;
  const y = 0.04 + (c.ancho >= 7 ? 0.03 : c.ancho >= 4 ? 0.02 : 0) + (n % 7) * 0.001, w = c.ancho / 2;
  for (let i = 0; i + 1 < c.p.length; i++) {
    const [ax, az] = c.p[i], [bx, bz] = c.p[i + 1], L = Math.hypot(bx - ax, bz - az) || 1;
    const nx = -(bz - az) / L * w, nz = (bx - ax) / L * w, t = trozo(ax, az);
    const firme = c.ancho < 4 ? 'tierra' : 'asfalto';
    quad(t, [ax + nx, y, az + nz], [bx + nx, y, bz + nz], [bx - nx, y, bz - nz], [ax - nx, y, az - nz], color, firme);
    if (c.ancho >= 4) {
      const f = (w + 1.3) / w, ya = 0.012 + (n % 5) * 0.001;
      quad(t, [ax + nx * f, ya, az + nz * f], [bx + nx * f, ya, bz + nz * f], [bx - nx * f, ya, bz - nz * f], [ax - nx * f, ya, az - nz * f], 0xd9cfc0, 'acera');
    }
    for (const [px, pz] of [[ax, az], [bx, bz]])
      for (let k = 0; k < 8; k++) {
        const a = k * Math.PI / 4, b = a + Math.PI / 4;
        tri(t, [px, y - 0.001, pz], [px + Math.cos(a) * w, y - 0.001, pz + Math.sin(a) * w], [px + Math.cos(b) * w, y - 0.001, pz + Math.sin(b) * w], color, firme);
      }
  }
});

function dibujo(pintar) {
  const cv = document.createElement('canvas'); cv.width = cv.height = 256;
  const g = cv.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, 256, 256); pintar(g);
  const t = new THREE.CanvasTexture(cv); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.anisotropy = renderer.capabilities.getMaxAnisotropy();
  return t;
}
const gris = (a, b) => { const v = a + rnd() * (b - a) | 0; return `rgb(${v},${v},${v})`; };
const motas = (g, n, min, max, t) => { for (let i = 0; i < n; i++) { g.fillStyle = gris(min, max); g.fillRect(rnd() * 256, rnd() * 256, 1 + rnd() * t, 1 + rnd() * t); } };
const DIBUJOS = {
  revoco: g => motas(g, 5200, 205, 255, 3),
  ladrillo: g => {
    g.fillStyle = '#e8e2da'; g.fillRect(0, 0, 256, 256);
    for (let f = 0; f < 16; f++) for (let k = -1; k < 6; k++) { g.fillStyle = gris(170, 255); g.fillRect(k * 51.2 + (f % 2) * 25.6 + 2, f * 16 + 2, 47, 12); }
  },
  piedra: g => {
    g.fillStyle = '#b9b4ac'; g.fillRect(0, 0, 256, 256);
    for (let f = 0; f < 8; f++) { let x = -rnd() * 30; while (x < 256) { const w = 28 + rnd() * 42; g.fillStyle = gris(190, 255); g.fillRect(x + 2, f * 32 + 2 + rnd() * 3, w - 4, 27); x += w; } }
    motas(g, 900, 150, 255, 2);
  },
  teja: g => {
    for (let x = 0; x < 256; x += 32) {
      const d = g.createLinearGradient(x, 0, x + 32, 0);
      d.addColorStop(0, '#8d8d8d'); d.addColorStop(0.35, '#ffffff'); d.addColorStop(0.65, '#e4e4e4'); d.addColorStop(1, '#828282');
      g.fillStyle = d; g.fillRect(x, 0, 32, 256);
    }
    for (let y = 0; y < 256; y += 42.67) { g.fillStyle = 'rgba(0,0,0,.28)'; g.fillRect(0, y, 256, 5); }
    motas(g, 500, 120, 230, 4);
  },
  asfalto: g => motas(g, 7000, 175, 255, 2),
  acera: g => {
    g.fillStyle = '#c4c0ba'; g.fillRect(0, 0, 256, 256);
    for (let f = 0; f < 8; f++) for (let k = 0; k < 8; k++) { g.fillStyle = gris(220, 255); g.fillRect(k * 32 + (f % 2) * 16 + 1, f * 32 + 1, 30, 30); }
  },
  tierra: g => motas(g, 3800, 185, 255, 5)
};
const materiales = { liso: new THREE.MeshLambertMaterial({ vertexColors: true, side: THREE.DoubleSide }) };
for (const k in DIBUJOS) materiales[k] = new THREE.MeshLambertMaterial({ map: dibujo(DIBUJOS[k]), vertexColors: true, side: THREE.DoubleSide });
for (const t of trozos.values()) for (const k in t) {
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.Float32BufferAttribute(t[k].p, 3));
  g.setAttribute('color', new THREE.Float32BufferAttribute(t[k].c, 3));
  g.setAttribute('uv', new THREE.Float32BufferAttribute(t[k].u, 2));
  g.computeVertexNormals();
  const m = new THREE.Mesh(g, materiales[k]); m.receiveShadow = true; m.castShadow = k === 'revoco' || k === 'ladrillo' || k === 'piedra' || k === 'teja'; scene.add(m);
}
trozos.clear();

// ---------- árboles ----------
function cercaCalle(x, z, margen) {
  return calles.some(c => c.p.some((p, i) => {
    if (!i) return false;
    const a = c.p[i - 1], dx = p[0] - a[0], dz = p[1] - a[1];
    const s = Math.max(0, Math.min(1, ((x - a[0]) * dx + (z - a[1]) * dz) / (dx * dx + dz * dz || 1)));
    return Math.hypot(x - a[0] - dx * s, z - a[1] - dz * s) < c.ancho / 2 + margen;
  }));
}
const arboles = [];
function arbol(x, z) { if (Math.hypot(x - 7, z + 80) > 20 && !ocupado(x, z) && !cercaCalle(x, z, 1.2)) arboles.push([x, z, 0.55 + rnd() * 0.4]); }
for (const [k, , plano] of M.a) {
  if (k !== 'p' && k !== 'z' && k !== 'h') continue;
  const r = pts(plano), xs = r.map(p => p[0]), zs = r.map(p => p[1]);
  const x0 = Math.min(...xs), z0 = Math.min(...zs), W = Math.max(...xs) - x0, H = Math.max(...zs) - z0;
  for (let i = 0, n = Math.min(60, W * H / 70); i < n; i++) {
    const x = x0 + rnd() * W, z = z0 + rnd() * H; if (dentroDe(r, x, z)) arbol(x, z);
  }
}
for (let i = 0; i < 1600; i++) arbol((rnd() - 0.45) * 1700, (rnd() - 0.45) * 1400);
const tronco = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.18, 0.28, 2.2, 5), new THREE.MeshLambertMaterial({ color: 0x7a5533 }), arboles.length);
const copa = new THREE.InstancedMesh(new THREE.IcosahedronGeometry(1.7, 1), new THREE.MeshLambertMaterial({ color: 0x5f8a45, flatShading: true }), arboles.length);
const mm = new THREE.Object3D();
arboles.forEach(([x, z, s], i) => {
  mm.scale.set(s, s, s); mm.position.set(x, 1.1 * s, z); mm.updateMatrix(); tronco.setMatrixAt(i, mm.matrix);
  mm.position.y = 3.1 * s; mm.updateMatrix(); copa.setMatrixAt(i, mm.matrix);
});
tronco.frustumCulled = copa.frustumCulled = false;
copa.castShadow = true;
scene.add(tronco, copa);

// ---------- farolas (solo luz pintada, para que vaya fluido en el móvil) ----------
const farolas = [];
for (const c of calles) {
  if (c.ancho < 4) continue;
  let resto = 12;
  for (let i = 0; i + 1 < c.p.length; i++) {
    const [ax, az] = c.p[i], dx = c.p[i + 1][0] - ax, dz = c.p[i + 1][1] - az, L = Math.hypot(dx, dz);
    for (; resto < L; resto += 28) {
      const x = ax + dx * resto / L - dz / L * (c.ancho / 2 + 0.2), z = az + dz * resto / L + dx / L * (c.ancho / 2 + 0.2);
      if (!ocupado(x, z) && !farolas.some(f => Math.hypot(f[0] - x, f[1] - z) < 14)) farolas.push([x, z]);
    }
    resto -= L;
  }
}
const instanciar = (geo, mat, y, giro) => {
  const m = new THREE.InstancedMesh(geo, mat, farolas.length), o = new THREE.Object3D();
  farolas.forEach(([x, z], i) => { o.position.set(x, y, z); o.rotation.x = giro || 0; o.updateMatrix(); m.setMatrixAt(i, o.matrix); });
  m.frustumCulled = false; scene.add(m); return m;
};
instanciar(new THREE.CylinderGeometry(0.07, 0.1, 3.8, 5), new THREE.MeshLambertMaterial({ color: 0x2b2f33 }), 1.9);
const bombillas = instanciar(new THREE.SphereGeometry(0.24, 8, 6), new THREE.MeshBasicMaterial({ color: 0x8d8f8a }), 3.9);
const charcos = instanciar(new THREE.CircleGeometry(5.5, 16), new THREE.MeshBasicMaterial({ color: 0xffc766, transparent: true, opacity: 0.2, depthWrite: false, blending: THREE.AdditiveBlending }), 0.13, -Math.PI / 2);
charcos.visible = false;

// ---------- carteles y monumentos ----------
const carteles = [];
function cartel(texto, x, y, z, ancho = 13) {
  const cv = document.createElement('canvas'); cv.width = 512; cv.height = 112;
  const g = cv.getContext('2d');
  g.fillStyle = '#fff'; g.fillRect(0, 0, 512, 112); g.fillStyle = '#8a3b22'; g.fillRect(8, 8, 496, 96);
  g.fillStyle = '#fff'; g.textAlign = 'center'; g.textBaseline = 'middle';
  let s = 54; do { g.font = `800 ${s}px system-ui,sans-serif`; s -= 2; } while (g.measureText(texto).width > 468);
  g.fillText(texto, 256, 58);
  const sp = new THREE.Sprite(new THREE.SpriteMaterial({ map: new THREE.CanvasTexture(cv) }));
  sp.scale.set(ancho, ancho * 112 / 512, 1); sp.position.set(x, y, z); scene.add(sp); carteles.push(sp); return sp;
}
const pieza = (geo, color, x, y, z, padre = scene) => {
  const m = new THREE.Mesh(geo, new THREE.MeshLambertMaterial({ color }));
  m.position.set(x, y, z); padre.add(m); return m;
};
crearMonumentos(scene, M.a.filter(z => z[0] === 'z').map(z => pts(z[2])));
if (iglesia) cartel('Iglesia de Sta. María Magdalena', 52, 17, 106, 17);
if (ayunto) cartel('Ayuntamiento', ayunto.cx, 14, ayunto.cz, 11);
// porterías del campo de fútbol
for (const dx of [-45, 45]) {
  const g = new THREE.Group(); g.position.set(662 + dx, 0, 299); scene.add(g);
  for (const dz of [-3.6, 3.6]) pieza(new THREE.BoxGeometry(0.15, 2.4, 0.15), 0xffffff, 0, 1.2, dz, g);
  pieza(new THREE.BoxGeometry(0.15, 0.15, 7.35), 0xffffff, 0, 2.4, 0, g);
}

// punto de calle libre más cercano
function enCalle(x, z) {
  let m = 1e9, r = [x, z];
  for (const c of calles) for (let i = 0; i + 1 < c.p.length; i++) {
    const [ax, az] = c.p[i], [bx, bz] = c.p[i + 1];
    for (let s = 0; s <= 1; s += 0.1) {
      const px = ax + (bx - ax) * s, pz = az + (bz - az) * s, d = Math.hypot(px - x, pz - z);
      if (d < m && !ocupado(px, pz)) { m = d; r = [px, pz]; }
    }
  }
  return r;
}
const SITIOS = [
  ['Plaza de la Constitución', 6, -76], ['Ayuntamiento', 12, -94], ['La iglesia', 55, 106],
  ['Centro de salud', -34, 235], ['Biblioteca', 253, 87], ['Mi Pequeño Rincón', -199, 195],
  ['Parque de las Espigas', -232, -533], ['Las pistas', -359, 84], ['Parque infantil del oeste', -571, 74],
  ['Parque infantil del sur', -254, 279], ['Campo de fútbol', 662, 299], ['Calle Mayor', 0, 0]
];
const mayor = calles.find(c => c.nombre === 'Calle Mayor');
if (mayor) { const p = mayor.p[mayor.p.length >> 1]; SITIOS[11][1] = p[0]; SITIOS[11][2] = p[1]; }
const sitios = SITIOS.map(([nombre, x, z]) => { const [px, pz] = enCalle(x, z); return { nombre, x: px, z: pz }; });
for (const s of sitios) if (!['Ayuntamiento', 'La iglesia', 'Calle Mayor'].includes(s.nombre)) cartel(s.nombre, s.x, 8.5, s.z, 10);

// ---------- uvas ----------
const geoUva = new THREE.SphereGeometry(0.34, 10, 8);
function hacerUvas(s) {
  const g = new THREE.Group();
  [[0, 0, 0], [-0.4, 0.42, 0], [0.4, 0.42, 0], [0, 0.45, 0.35], [0, 0.45, -0.35], [-0.55, 0.85, 0], [0, 0.88, 0], [0.55, 0.85, 0], [0, -0.42, 0]]
    .forEach(([x, y, z]) => { const m = new THREE.Mesh(geoUva, new THREE.MeshPhongMaterial({ color: 0x8fce3a, emissive: 0x2c4a08, shininess: 80 })); m.position.set(x, y, z); g.add(m); });
  pieza(new THREE.CylinderGeometry(0.07, 0.07, 0.6, 5), 0x6b4a25, 0, 1.3, 0, g);
  const luz = new THREE.Mesh(new THREE.CylinderGeometry(1.1, 1.1, 40, 12, 1, true), new THREE.MeshBasicMaterial({ color: 0xffe36b, transparent: true, opacity: 0.22, side: THREE.DoubleSide, depthWrite: false, fog: false }));
  luz.position.y = 18; g.add(luz);
  g.position.set(s.x, 1.6, s.z); scene.add(g); return g;
}
const uvas = sitios.map(s => ({ s, m: hacerUvas(s), cogida: false }));

// ---------- personajes ----------
function persona(o) {
  const g = new THREE.Group(), piel = o.piel || 0xd9a37c;
  const pierna = dx => {
    const p = new THREE.Group(); p.position.set(dx, 0.85, 0); g.add(p);
    pieza(new THREE.BoxGeometry(0.26, 0.85, 0.3), o.pantalon, 0, -0.42, 0, p);
    pieza(new THREE.BoxGeometry(0.28, 0.14, 0.45), 0x2b2b2b, 0, -0.8, 0.07, p);
    return p;
  };
  const brazo = dx => {
    const p = new THREE.Group(); p.position.set(dx, 1.48, 0); g.add(p);
    pieza(new THREE.BoxGeometry(0.18, 0.3, 0.22), o.camisa, 0, -0.13, 0, p);
    pieza(new THREE.BoxGeometry(0.15, 0.45, 0.17), piel, 0, -0.5, 0, p);
    return p;
  };
  const partes = [pierna(-0.16), pierna(0.16), brazo(-0.43), brazo(0.43)];
  pieza(new THREE.BoxGeometry(0.66, 0.72, 0.38), o.camisa, 0, 1.22, 0, g);
  pieza(new THREE.SphereGeometry(0.27, 16, 12), piel, 0, 1.86, 0, g);
  for (const dx of [-0.09, 0.09]) pieza(new THREE.SphereGeometry(0.033, 6, 6), 0x222222, dx, 1.9, 0.25, g);
  if (o.pelo) pieza(new THREE.SphereGeometry(0.29, 14, 10, 0, Math.PI * 2, 0, Math.PI * 0.42), o.pelo, 0, 1.89, -0.02, g);
  if (o.barba) {
    pieza(new THREE.BoxGeometry(0.2, 0.05, 0.06), o.barba, 0, 1.79, 0.26, g);
    pieza(new THREE.BoxGeometry(0.13, 0.1, 0.08), o.barba, 0, 1.68, 0.21, g);
  }
  g.partes = partes; return g;
}
function andar(g, fase, fuerza) {
  const a = Math.sin(fase) * 0.75 * fuerza;
  g.partes[0].rotation.x = a; g.partes[1].rotation.x = -a; g.partes[2].rotation.x = -a; g.partes[3].rotation.x = a;
}
const jugador = new THREE.Group(); scene.add(jugador);
const yo = persona({ camisa: 0xf7f7f7, pantalon: 0x26303b, barba: 0x4a3426 }); jugador.add(yo);
{
  const cv = document.createElement('canvas'); cv.width = 128; cv.height = 64;
  const g = cv.getContext('2d'); g.fillStyle = '#1483dc'; g.font = '900 52px system-ui,sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('EBM', 64, 34);
  const mat = new THREE.MeshBasicMaterial({ map: new THREE.CanvasTexture(cv), transparent: true });
  const pecho = new THREE.Mesh(new THREE.PlaneGeometry(0.22, 0.11), mat); pecho.position.set(0.15, 1.38, 0.195); yo.add(pecho);
  const espalda = new THREE.Mesh(new THREE.PlaneGeometry(0.44, 0.22), mat); espalda.position.set(0, 1.34, -0.195); espalda.rotation.y = Math.PI; yo.add(espalda);
}
const bici = new THREE.Group(); bici.visible = false; jugador.add(bici);
const ruedas = [-0.65, 0.65].map(z => {
  const r = pieza(new THREE.TorusGeometry(0.42, 0.06, 8, 20), 0x222222, 0, 0.45, z, bici); r.rotation.y = Math.PI / 2; return r;
});
pieza(new THREE.BoxGeometry(0.08, 0.08, 1.2), 0xc8102e, 0, 0.72, 0, bici);
pieza(new THREE.BoxGeometry(0.08, 0.6, 0.08), 0xc8102e, 0, 0.75, 0.55, bici);
pieza(new THREE.BoxGeometry(0.7, 0.07, 0.07), 0x222222, 0, 1.08, 0.55, bici);
pieza(new THREE.BoxGeometry(0.22, 0.08, 0.34), 0x222222, 0, 0.95, -0.3, bici);

// vecinos que pasean por las calles
const paseables = calles.filter(c => c.ancho >= 4 && c.p.some(p => Math.hypot(p[0], p[1]) < 420));
const ROPA = [0xc8102e, 0x1f5fa8, 0x2f8f5b, 0xe0a100, 0x7a4fa3, 0x333f48, 0xd96c9a];
const SALUDOS = ['¡Feliz año!', '¡Hombre, qué tal!', '¿Ya tienes las uvas?', '¡Vaya frío hace!', '¡Hasta luego!', '¿Vas a la plaza?'];
const vecinos = [];
for (let i = 0; i < 45 && paseables.length; i++) {
  const c = paseables[rnd() * paseables.length | 0];
  const g = persona({ camisa: ROPA[rnd() * ROPA.length | 0], pantalon: rnd() < 0.5 ? 0x39424e : 0x6b5a48, pelo: rnd() < 0.75 ? [0x2a1d14, 0x6b4526, 0xb9b4ac][rnd() * 3 | 0] : 0 });
  scene.add(g); vecinos.push({ g, c, i: rnd() * (c.p.length - 1) | 0, s: rnd(), dir: rnd() < 0.5 ? 1 : -1, fase: rnd() * 6, saludo: 0 });
}
function moverVecinos(dt) {
  for (const v of vecinos) {
    let a = v.c.p[v.i], b = v.c.p[v.i + 1], L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    v.s += v.dir * 1.3 * dt / L;
    if (v.s > 1) { if (v.i < v.c.p.length - 2) { v.i++; v.s = 0; } else { v.dir = -1; v.s = 1; } }
    if (v.s < 0) { if (v.i > 0) { v.i--; v.s = 1; } else { v.dir = 1; v.s = 0; } }
    a = v.c.p[v.i]; b = v.c.p[v.i + 1]; L = Math.hypot(b[0] - a[0], b[1] - a[1]) || 1;
    const ux = (b[0] - a[0]) / L, uz = (b[1] - a[1]) / L, lado = v.dir * (v.c.ancho / 2 - 0.8);
    const x = a[0] + (b[0] - a[0]) * v.s - uz * lado, z = a[1] + (b[1] - a[1]) * v.s + ux * lado;
    v.g.position.set(x, 0, z); v.g.rotation.y = Math.atan2(ux * v.dir, uz * v.dir);
    const d = Math.hypot(x - jugador.position.x, z - jugador.position.z);
    v.g.visible = d < 220;
    if (v.g.visible) andar(v.g, v.fase += dt * 6, 0.6);
    v.saludo -= dt;
    if (d < 3.2 && v.saludo <= 0) { v.saludo = 30; avisar('🗨️ ' + SALUDOS[Math.random() * SALUDOS.length | 0], 2); }
  }
}

// ---------- sonido ----------
let audio = null;
function nota(f, dur, cuando = 0, tipo = 'sine', vol = 0.18) {
  if (!audio) return;
  const o = audio.createOscillator(), g = audio.createGain(), t = audio.currentTime + cuando;
  o.type = tipo; o.frequency.value = f; g.gain.setValueAtTime(vol, t); g.gain.exponentialRampToValueAtTime(0.001, t + dur);
  o.connect(g).connect(audio.destination); o.start(t); o.stop(t + dur);
}
function campanadas() { for (let i = 0; i < 12; i++) { nota(392, 1.4, i * 0.75, 'triangle', 0.22); nota(587, 0.9, i * 0.75, 'sine', 0.08); } }

// ---------- estado ----------
let modo = 'menu', tiempo = 0, cogidas = 0, enBici = false, camAng = 0, camAlto = 0, fase = 0, tSin = 9, avisoT = 0;
const inicio = enCalle(6, -55);
const libre = (a, signo) => { let d = 1; while (d < 60 && !ocupado(inicio[0] + Math.sin(a) * d * signo, inicio[1] + Math.cos(a) * d * signo)) d++; return d; };
let rumboIni = 0, mejorVista = -1;
for (let i = 0; i < 32; i++) { const a = i * Math.PI / 16, v = Math.min(libre(a, -1), 10) * 8 + libre(a, 1); if (v > mejorVista) { mejorVista = v; rumboIni = a; } }
jugador.position.set(inicio[0], 0, inicio[1]); jugador.rotation.y = camAng = rumboIni;
const reloj = s => `${s / 60 | 0}:${String(s % 60 | 0).padStart(2, '0')}`;
function avisar(t, seg = 2.5) { $('aviso').textContent = t; $('aviso').style.opacity = 1; avisoT = seg; }
function marcador() { $('top').textContent = modo === 'paseo' ? '🚶 Paseando' : `🍇 ${cogidas}/12 · ${reloj(tiempo)}`; }
function empezar(m) {
  try { audio = audio || new (window.AudioContext || window.webkitAudioContext)(); } catch (e) {}
  modo = m; tiempo = 0; cogidas = 0; tSin = 9;
  uvas.forEach(u => { u.cogida = false; u.m.visible = m === 'juego'; });
  jugador.position.set(inicio[0], 0, inicio[1]); jugador.rotation.y = camAng = rumboIni;
  $('menu').hidden = true; $('fin').hidden = true; marcador();
  if (m === 'juego') avisar('Sigue los rayos de luz. El mapa 🗺️ te dice dónde están.', 4);
}
$('jugar').onclick = () => empezar('juego');
$('pasear').onclick = () => empezar('paseo');
$('otra').onclick = () => empezar('juego');
$('seguir').onclick = () => { modo = 'paseo'; $('fin').hidden = true; marcador(); };
function cambiarBici() { enBici = !enBici; bici.visible = enBici; yo.position.y = enBici ? 0.22 : 0; $('bbici').classList.toggle('on', enBici); }
$('bbici').onclick = cambiarBici;
function ganar() {
  marcador(); modo = 'fin'; let mejor = 0;
  try { mejor = +localStorage.getItem('chozas-mejor') || 0; if (!mejor || tiempo < mejor) localStorage.setItem('chozas-mejor', tiempo); } catch (e) {}
  $('resumen').textContent = `Las 12 uvas en ${reloj(tiempo)}. ` + (!mejor ? 'Primer récord del pueblo.' : tiempo < mejor ? `¡Nuevo récord! Antes: ${reloj(mejor)}.` : `Tu récord: ${reloj(mejor)}.`);
  campanadas(); cohetes(); setTimeout(() => { if (modo === 'fin') $('fin').hidden = false; }, 4000);
}

// ---------- fuegos artificiales ----------
const chispas = [];
function cohetes() {
  for (let k = 0; k < 14; k++) setTimeout(() => {
    const n = 90, p = new Float32Array(n * 3), v = [];
    const cx = jugador.position.x + (Math.random() - 0.5) * 30 - Math.sin(camAng) * -30, cz = jugador.position.z + (Math.random() - 0.5) * 30 + Math.cos(camAng) * 30, cy = 14 + Math.random() * 8;
    for (let i = 0; i < n; i++) {
      p.set([cx, cy, cz], i * 3);
      const a = Math.random() * Math.PI * 2, b = Math.acos(2 * Math.random() - 1), s = 6 + Math.random() * 3;
      v.push([Math.sin(b) * Math.cos(a) * s, Math.cos(b) * s, Math.sin(b) * Math.sin(a) * s]);
    }
    const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(p, 3));
    const m = new THREE.Points(g, new THREE.PointsMaterial({ color: new THREE.Color().setHSL(Math.random(), 1, 0.55), size: 0.8, transparent: true, fog: false }));
    scene.add(m); chispas.push({ m, v, t: 0 });
  }, k * 450);
}
function moverChispas(dt) {
  for (let i = chispas.length - 1; i >= 0; i--) {
    const c = chispas[i], p = c.m.geometry.attributes.position;
    c.t += dt;
    c.v.forEach((v, j) => { v[1] -= 5 * dt; p.setXYZ(j, p.getX(j) + v[0] * dt, p.getY(j) + v[1] * dt, p.getZ(j) + v[2] * dt); });
    p.needsUpdate = true; c.m.material.opacity = Math.max(0, 1 - c.t / 2);
    if (c.t > 2) { scene.remove(c.m); c.m.geometry.dispose(); c.m.material.dispose(); chispas.splice(i, 1); }
  }
}

// ---------- mandos ----------
const teclas = {};
addEventListener('keydown', e => { if (e.target.tagName === 'TEXTAREA') return; teclas[e.key.toLowerCase()] = 1; if (e.key.toLowerCase() === 'b') cambiarBici(); if (e.key.startsWith('Arrow')) e.preventDefault(); });
addEventListener('keyup', e => { teclas[e.key.toLowerCase()] = 0; });
const joy = { id: null, x: 0, y: 0 }, mirar = { id: null, x: 0, y: 0 };
const lienzo = $('c');
function palanca(e) {
  const r = $('joy').getBoundingClientRect();
  let x = (e.clientX - r.left - r.width / 2) / 46, y = (e.clientY - r.top - r.height / 2) / 46;
  const L = Math.hypot(x, y); if (L > 1) { x /= L; y /= L; }
  joy.x = x; joy.y = y; $('knob').style.transform = `translate(${x * 40}px,${y * 40}px)`;
}
lienzo.addEventListener('pointerdown', e => {
  lienzo.setPointerCapture(e.pointerId);
  const r = $('joy').getBoundingClientRect();
  if (joy.id === null && Math.hypot(e.clientX - r.left - 60, e.clientY - r.top - 60) < 95) { joy.id = e.pointerId; palanca(e); }
  else if (mirar.id === null) { mirar.id = e.pointerId; mirar.x = e.clientX; mirar.y = e.clientY; }
});
lienzo.addEventListener('pointermove', e => {
  if (e.pointerId === joy.id) palanca(e);
  else if (e.pointerId === mirar.id) {
    camAng -= (e.clientX - mirar.x) * 0.006; camAlto = Math.max(-2, Math.min(14, camAlto + (e.clientY - mirar.y) * 0.04));
    mirar.x = e.clientX; mirar.y = e.clientY;
  }
});
for (const ev of ['pointerup', 'pointercancel', 'lostpointercapture']) lienzo.addEventListener(ev, e => {
  if (e.pointerId === joy.id) { joy.id = null; joy.x = joy.y = 0; $('knob').style.transform = ''; }
  if (e.pointerId === mirar.id) mirar.id = null;
});

// ---------- noche, vista aérea y notas ----------
let noche = false, aerea = false;
function ponerNoche(n) {
  noche = n;
  scene.background.set(n ? 0x0e1a33 : 0x9fd0f0); scene.fog.color.set(n ? 0x131f38 : 0xb9d9ee);
  cielo.intensity = n ? 0.5 : 0.75; cielo.color.set(n ? 0x7f98d0 : 0xdcefff); sol.intensity = n ? 0.15 : 0.65;
  bombillas.material.color.set(n ? 0xffe2a0 : 0x8d8f8a); charcos.visible = n;
  $('bnoche').textContent = n ? '☀️' : '🌙';
}
function ponerAerea(a) {
  aerea = a; $('baerea').classList.toggle('on', a);
  scene.fog.near = a ? 420 : 130; scene.fog.far = a ? 1300 : 520;
  camera.far = a ? 1800 : 900; camera.updateProjectionMatrix();
}
$('bnoche').onclick = () => ponerNoche(!noche);
$('baerea').onclick = () => ponerAerea(!aerea);
let notas = [];
try { notas = JSON.parse(localStorage.getItem('chozas-notas')) || []; } catch (e) {}
let aqui = null;
const textoNotas = () => notas.map((n, i) => `${i + 1}. ${n.calle || 'sin calle'} [x ${n.x}, z ${n.z}, rumbo ${n.rumbo}]: ${n.texto}`).join('\n');
function pintarNotas() {
  $('lista').textContent = notas.length ? `Notas guardadas en este móvil: ${notas.length}. La última: «${notas[notas.length - 1].texto}»` : 'Todavía no hay notas guardadas.';
}
$('bnota').onclick = () => {
  const p = jugador.position;
  nombreCalle();
  aqui = { calle: $('calle').textContent, x: Math.round(p.x), z: Math.round(p.z), rumbo: ((Math.round(180 - camAng * 180 / Math.PI) % 360) + 360) % 360 };
  $('donde').textContent = 'Estás en ' + (aqui.calle || 'un sitio sin calle') + '. Mira hacia lo que quieres corregir.';
  $('todas').hidden = true; pintarNotas(); $('notas').hidden = false;
};
$('cerrar').onclick = () => { $('notas').hidden = true; };
$('guardar').onclick = () => {
  const t = $('texto').value.trim();
  if (!t) return;
  notas.push({ ...aqui, texto: t });
  try { localStorage.setItem('chozas-notas', JSON.stringify(notas)); } catch (e) {}
  $('texto').value = ''; $('notas').hidden = true; avisar(`📝 Nota ${notas.length} guardada`);
};
$('copiar').onclick = () => {
  if (!notas.length) return;
  const t = textoNotas();
  $('todas').value = t; $('todas').hidden = false; $('todas').select();
  const ok = () => { $('lista').textContent = 'Copiadas. Pégalas en el chat con Claude.'; };
  const mal = () => { $('lista').textContent = 'Mantén pulsado el texto de abajo y cópialo.'; };
  if (navigator.clipboard) navigator.clipboard.writeText(t).then(ok, mal); else mal();
};

// ---------- mapa ----------
const plano = document.createElement('canvas'); const ESC = 1.4, X0 = -900, Z0 = -700; plano.width = 1800 * ESC; plano.height = 1300 * ESC;
{
  const g = plano.getContext('2d'); g.scale(ESC, ESC); g.translate(-X0, -Z0);
  const camino = r => { g.beginPath(); r.forEach((p, i) => i ? g.lineTo(p[0], p[1]) : g.moveTo(p[0], p[1])); };
  g.fillStyle = '#d9caa3'; g.fillRect(X0, Z0, 1800, 1300);
  for (const [k, , p] of M.a) { camino(pts(p)); g.fillStyle = '#' + COLZONA[k].toString(16).padStart(6, '0'); g.fill(); }
  g.lineCap = g.lineJoin = 'round';
  for (const c of calles) { camino(c.p); g.strokeStyle = c.ancho < 4 ? '#b9a071' : '#fff'; g.lineWidth = c.ancho * 1.1; g.stroke(); }
  g.fillStyle = '#b4735a'; for (const e of edificios) { camino(e.r); g.fill(); }
}
function punto(g, x, y, r, color) { g.beginPath(); g.arc(x, y, r, 0, 7); g.fillStyle = color; g.fill(); g.lineWidth = r / 3; g.strokeStyle = '#fff'; g.stroke(); }
function flecha(g, x, y, r) {
  g.save(); g.translate(x, y); g.rotate(-jugador.rotation.y + Math.PI);
  g.beginPath(); g.moveTo(0, -r); g.lineTo(r * 0.7, r * 0.8); g.lineTo(0, r * 0.35); g.lineTo(-r * 0.7, r * 0.8); g.closePath();
  g.fillStyle = '#1483dc'; g.fill(); g.lineWidth = 3; g.strokeStyle = '#fff'; g.stroke(); g.restore();
}
function mini() {
  const cv = $('mini'), g = cv.getContext('2d'), z = 1.25, p = jugador.position;
  g.fillStyle = '#d9caa3'; g.fillRect(0, 0, 236, 236);
  g.drawImage(plano, 118 - (p.x - X0) * z, 118 - (p.z - Z0) * z, 1800 * z, 1300 * z);
  if (modo === 'juego') for (const u of uvas) if (!u.cogida) {
    let x = (u.s.x - p.x) * z, y = (u.s.z - p.z) * z; const d = Math.hypot(x, y);
    if (d > 100) { x *= 100 / d; y *= 100 / d; }
    punto(g, 118 + x, 118 + y, d > 100 ? 6 : 10, '#6fae1f');
  }
  flecha(g, 118, 118, 13);
}
function mapaGrande() {
  const cv = $('grande').querySelector('canvas'), g = cv.getContext('2d'), L = 1500, z = 900 / L, x0 = -700, z0 = -720;
  g.fillStyle = '#d9caa3'; g.fillRect(0, 0, 900, 900);
  g.drawImage(plano, (X0 - x0) * z, (Z0 - z0) * z, 1800 * z, 1300 * z);
  g.font = '800 17px system-ui,sans-serif'; g.textAlign = 'center';
  const puestos = [];
  for (const u of uvas) {
    if (modo === 'juego' && u.cogida) continue;
    const x = (u.s.x - x0) * z, y = (u.s.z - z0) * z;
    punto(g, x, y, 9, modo === 'juego' ? '#6fae1f' : '#8a3b22');
    const w = g.measureText(u.s.nombre).width / 2 + 4, tx = Math.max(w, Math.min(900 - w, x));
    let ty = y - 14;
    for (let i = 0; i < 4 && puestos.some(q => Math.abs(q.x - tx) < q.w + w && Math.abs(q.y - ty) < 19); i++) ty = y + (i % 2 ? -34 - i * 8 : 28 + i * 8);
    puestos.push({ x: tx, y: ty, w });
    g.lineWidth = 4; g.strokeStyle = '#fff'; g.strokeText(u.s.nombre, tx, ty); g.fillStyle = '#1d2a33'; g.fillText(u.s.nombre, tx, ty);
  }
  flecha(g, (jugador.position.x - x0) * z, (jugador.position.z - z0) * z, 17);
  $('grande').style.display = 'flex';
}
$('bmapa').onclick = mapaGrande;
$('grande').onclick = () => { $('grande').style.display = 'none'; };
function nombreCalle() {
  const { x, z } = jugador.position; let m = 9, n = '';
  for (const c of calles) if (c.nombre) for (let i = 0; i + 1 < c.p.length; i++) {
    const [ax, az] = c.p[i], dx = c.p[i + 1][0] - ax, dz = c.p[i + 1][1] - az;
    const s = Math.max(0, Math.min(1, ((x - ax) * dx + (z - az) * dz) / (dx * dx + dz * dz || 1)));
    const d = Math.hypot(x - ax - dx * s, z - az - dz * s);
    if (d < m) { m = d; n = c.nombre; }
  }
  $('calle').textContent = n; $('calle').style.opacity = n ? 1 : 0;
}

// ---------- bucle ----------
let antes = performance.now(), cont = 0;
const objetivo = new THREE.Vector3();
function cuadro(ahora) {
  const dt = Math.min(0.05, (ahora - antes) / 1000); antes = ahora;
  const jugando = modo !== 'menu' && $('grande').style.display !== 'flex' && $('notas').hidden;
  let ix = joy.x + ((teclas.d || teclas.arrowright) ? 1 : 0) - ((teclas.a || teclas.arrowleft) ? 1 : 0);
  let iy = joy.y + ((teclas.s || teclas.arrowdown) ? 1 : 0) - ((teclas.w || teclas.arrowup) ? 1 : 0);
  let fuerza = Math.min(1, Math.hypot(ix, iy)); if (!jugando || fuerza < 0.12) fuerza = 0;
  if (fuerza) {
    const rumbo = camAng + Math.atan2(-ix, -iy);
    const vel = (aerea ? 28 : enBici ? 15 : 6.5) * fuerza, pasos = Math.ceil(vel * dt / 0.3);
    for (let i = 0; i < pasos; i++) {
      jugador.position.x += Math.sin(rumbo) * vel * dt / pasos; jugador.position.z += Math.cos(rumbo) * vel * dt / pasos;
      chocar(jugador.position, 0.55);
    }
    let dif = Math.atan2(Math.sin(rumbo - jugador.rotation.y), Math.cos(rumbo - jugador.rotation.y));
    jugador.rotation.y += dif * Math.min(1, dt * 12);
    fase += dt * (enBici ? 7 : 11);
    ruedas.forEach(r => { r.rotation.z += vel * dt / 0.42; });
    if (mirar.id === null && iy < 0.3) {
      dif = Math.atan2(Math.sin(rumbo - camAng), Math.cos(rumbo - camAng)); camAng += dif * Math.min(1, dt * 1.4);
    }
  }
  andar(yo, fase, fuerza ? (enBici ? 0.55 : 1) : 0);
  if (modo === 'juego') {
    if (jugando) tiempo += dt;
    for (const u of uvas) {
      if (u.cogida) continue;
      u.m.rotation.y += dt * 1.6; u.m.position.y = 1.6 + Math.sin(ahora / 350) * 0.2;
      if (Math.hypot(u.s.x - jugador.position.x, u.s.z - jugador.position.z) < 2.6) {
        u.cogida = true; u.m.visible = false; cogidas++;
        nota(660 + cogidas * 40, 0.25); nota(990 + cogidas * 50, 0.35, 0.1);
        avisar(`🍇 ${u.s.nombre} (${cogidas}/12)`);
        if (cogidas === 12) ganar();
      }
    }
  }
  if (avisoT > 0 && (avisoT -= dt) <= 0) $('aviso').style.opacity = 0;
  moverVecinos(dt); moverChispas(dt);

  // cámara: se acerca si una casa se interpone
  const p = jugador.position;
  let dist = 8.5, alto = 4.2 + camAlto;
  for (let d = 1.5; d <= 8.5; d += 0.5) if (ocupado(p.x - Math.sin(camAng) * d, p.z - Math.cos(camAng) * d)) {
    dist = Math.max(5, d - 0.7); alto = Math.max(alto, 10.5); break;
  }
  objetivo.set(p.x - Math.sin(camAng) * dist, Math.max(2, alto), p.z - Math.cos(camAng) * dist);
  if (aerea) objetivo.set(p.x - Math.sin(camAng) * 150, 190 + camAlto * 8, p.z - Math.cos(camAng) * 150);
  if (modo === 'menu') { camAng += dt * 0.07; objetivo.set(p.x - Math.sin(camAng) * 46, 30, p.z - Math.cos(camAng) * 46); }
  sol.position.set(p.x - 40, 60, p.z + 25); sol.target.position.set(p.x, 0, p.z);
  camera.position.lerp(objetivo, Math.min(1, dt * 7));
  camera.lookAt(p.x, 2, p.z);

  for (const c of carteles) c.material.opacity = Math.max(0, Math.min(1, (Math.hypot(c.position.x - p.x, c.position.z - p.z) - 14) / 14));
  if (++cont % 6 === 0) { mini(); nombreCalle(); if (modo === 'juego') marcador(); }
  renderer.render(scene, camera);
  requestAnimationFrame(cuadro);
}

// conservar la partida si la página se actualiza
const hot = window.claude && window.claude.hot;
if (hot && hot.snapshot) hot.snapshot(() => ({ modo, tiempo, enBici, x: jugador.position.x, z: jugador.position.z, camAng, c: uvas.map(u => u.cogida) }));
function arrancar(d) {
  if (d && (d.modo === 'juego' || d.modo === 'paseo')) {
    empezar(d.modo); tiempo = d.tiempo; jugador.position.set(d.x, 0, d.z); camAng = d.camAng;
    uvas.forEach((u, i) => { u.cogida = d.c[i]; u.m.visible = !u.cogida && d.modo === 'juego'; });
    cogidas = d.c.filter(Boolean).length; if (d.enBici) cambiarBici();
  }
  camera.position.set(jugador.position.x, 30, jugador.position.z + 46);
  requestAnimationFrame(cuadro);
}
window.__juego = { jugador, uvas, sitios, empezar, get estado() { return { modo, cogidas, tiempo, tris: renderer.info.render.triangles, calls: renderer.info.render.calls }; }, mirarA(a) { camAng = a; } };
if (hot && hot.ready) hot.ready(arrancar); else arrancar((hot && hot.data) || null);
