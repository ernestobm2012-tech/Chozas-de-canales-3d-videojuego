"""Construye el protagonista a partir de la malla humana CC0 de MakeHuman: cuerpo, ropa por capas y texturas."""
import gzip, json, math, struct
import numpy as np
from PIL import Image

D = 'd/anny/data/mpfb2/'
rng = np.random.default_rng(7)

# ---------- malla base ----------
V, VT, F, FT, G = [], [], [], [], []
g = None
for ln in open(D + '3dobjs/base.obj'):
    s = ln.split()
    if not s: continue
    if s[0] == 'v': V.append([float(x) for x in s[1:4]])
    elif s[0] == 'vt': VT.append([float(x) for x in s[1:3]])
    elif s[0] == 'g': g = s[1]
    elif s[0] == 'f':
        vs = [int(a.split('/')[0]) - 1 for a in s[1:]]
        ts = [int(a.split('/')[1]) - 1 for a in s[1:]]
        F.append(vs); FT.append(ts); G.append(g)
V = np.array(V); VT = np.array(VT)

def target(path, w):
    for ln in gzip.open(D + 'targets/' + path, 'rt'):
        s = ln.split()
        if len(s) == 4 and not ln.startswith('#'):
            V[int(s[0])] += w * np.array([float(x) for x in s[1:]])

M = 'macrodetails/'
target(M + 'caucasian-male-young.target.gz', 1.0)
target(M + 'universal-male-young-maxmuscle-averageweight.target.gz', 0.72)
target(M + 'universal-male-young-averagemuscle-averageweight.target.gz', 0.28)
import os
for f in os.listdir(D + 'targets/macrodetails/proportions'):
    if f.startswith('male-young-averagemuscle-averageweight-ideal'):
        target(M + 'proportions/' + f, 0.9)
target(M + 'height/male-young-maxmuscle-averageweight-maxheight.target.gz', 0.18)
V *= 0.1
suelo = V[sorted({i for f, gg in zip(F, G) if gg == 'body' for i in f}), 1].min()
V[:, 1] -= suelo

grupo = {}
for f, gg in zip(F, G):
    grupo.setdefault(gg, set()).update(f)
centro = lambda n: V[sorted(grupo[n])].mean(0)

# ---------- esqueleto y pesos ----------
rig = json.load(open(D + 'rigs/standard/rig.game_engine.json'))
rig = rig.get('bones', rig)
pesos = json.load(open(D + 'rigs/standard/weights.game_engine.json'))['weights']

def punto(d):
    if d['strategy'] == 'CUBE': return centro(d['cube_name'])
    if d['strategy'] == 'VERTEX': return V[d['vertex_index']]
    if d['strategy'] == 'MEAN': return V[d['vertex_indices']].mean(0)
    x, y, z = d['default_position']; return np.array([x, z, -y])

orden = []
def visita(n):
    if n in orden: return
    p = rig[n].get('parent')
    if p: visita(p)
    orden.append(n)
for n in rig: visita(n)
BI = {n: i for i, n in enumerate(orden)}
cab = {n: punto(rig[n]['head']) for n in orden}
fin = {n: punto(rig[n]['tail']) for n in orden}

W = np.zeros((len(V), len(orden)))
for n, l in pesos.items():
    for i, w in l: W[i, BI[n]] += w

def grano(p, esc):
    q = np.floor(p * esc)
    return np.mod(np.abs(np.sin(q @ np.array([127.1, 311.7, 74.7])) * 43758.5453), 1.0) * 2 - 1

def de(*nombres):
    return W[:, [BI[n] for n in nombres]].sum(1) / np.maximum(W.sum(1), 1e-9)
lr = lambda *n: [x + s for x in n for s in ('_l', '_r')]
dedos = ['thumb', 'index', 'middle', 'ring', 'pinky']

# normales del cuerpo
body = [f for f, gg in zip(F, G) if gg == 'body']
def normales(P, caras):
    N = np.zeros_like(P)
    for f in caras:
        a, b, c = P[f[0]], P[f[1]], P[f[2]]
        n = np.cross(P[f[2]] - a, P[f[-1]] - b) if len(f) == 4 else np.cross(b - a, c - a)
        for i in f: N[i] += n
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
NB = normales(V, body)
ALTO = V[sorted(grupo['body']), 1].max()

piezas = []
def tri(caras):
    r = []
    for f in caras:
        for k in range(1, len(f) - 1): r.append([f[0], f[k], f[k + 1]])
    return r

def emite(nombre, mat, P, tris, pw, color, uv=None, doble=False, ondea=None):
    """P: vértices; pw: matriz de pesos (n x huesos); color: (n x 3)"""
    usados = sorted({i for t in tris for i in t})
    mapa = {o: n for n, o in enumerate(usados)}
    P2 = P[usados]; T = np.array([[mapa[i] for i in t] for t in tris])
    N = np.zeros_like(P2)
    n = np.cross(P2[T[:, 1]] - P2[T[:, 0]], P2[T[:, 2]] - P2[T[:, 0]])
    for k in range(3): np.add.at(N, T[:, k], n)
    N /= np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-9)
    w = pw[usados]
    idx = np.argsort(-w, axis=1)[:, :4]
    val = np.take_along_axis(w, idx, 1)
    val /= np.maximum(val.sum(1, keepdims=True), 1e-9)
    piezas.append(dict(nombre=nombre, mat=mat, doble=doble, P=P2, N=N, T=T,
                       UV=(uv[usados] if uv is not None else np.zeros((len(usados), 2))),
                       C=color[usados], J=idx, Wt=val, O=(ondea[usados] if ondea is not None else np.zeros(len(usados)))))

def ruido(P, esc):
    r = np.zeros(len(P))
    for k in range(5):
        d = np.array([math.sin(k * 2.4), math.cos(k * 1.7), math.sin(k * 3.9 + 1)])
        d /= np.linalg.norm(d)
        r += np.sin(P @ d * esc * (1 + k * 0.45) + k)
    return r / 5

def ensancha(caras, off, suaviza=4, arruga=0.0, esc=60):
    ids = sorted({i for f in caras for i in f})
    vec = {i: set() for i in ids}
    borde = {}
    for f in caras:
        for k in range(len(f)):
            a, b = f[k], f[(k + 1) % len(f)]
            vec[a].add(b); vec[b].add(a)
            e = (min(a, b), max(a, b)); borde[e] = borde.get(e, 0) + 1
    enb = {i for e, n in borde.items() if n == 1 for i in e}
    P = V.copy()
    o = off(V) if callable(off) else np.full(len(V), off)
    vb = {}
    for (a, b), n in borde.items():
        if n == 1:
            vb.setdefault(a, set()).add(b); vb.setdefault(b, set()).add(a)
    for _ in range(9):
        Q = P.copy()
        for i, l in vb.items():
            if len(l) == 2: Q[i] = P[i] * 0.5 + P[list(l)].mean(0) * 0.5
        P = Q
    for _ in range(suaviza):
        Q = P.copy()
        for i in ids:
            if i not in enb: Q[i] = P[i] * 0.4 + P[list(vec[i])].mean(0) * 0.6
        P = Q
    extra = o + arruga * ruido(V, esc)
    P[ids] += NB[ids] * extra[ids, None]
    return P

def elige(caras, mascara):
    return [f for f in caras if all(mascara[i] for i in f)]

def tinte(base, P, var=0.05, sucio=None):
    c = np.tile(np.array(base, float) / 255, (len(P), 1))
    c *= 1 + var * ruido(P, 23)[:, None]
    if sucio is not None:
        y0, y1, fuerza = sucio
        k = np.clip((y1 - P[:, 1]) / (y1 - y0), 0, 1)[:, None] * fuerza
        k *= np.clip(0.75 + 0.6 * ruido(P, 47), 0, 1)[:, None]
        c = c * (1 - k) + np.array([0.23, 0.17, 0.11]) * k
    return np.clip(c, 0, 1)

def sin(v): return v / np.linalg.norm(v)

def tramo(n, P):
    """posición a lo largo del hueso (0 en el inicio, 1 en el final) y distancia al eje"""
    a, b = cab[n], fin[n]; d = b - a
    t = (P - a) @ d / (d @ d)
    return t

rodilla = cab['calf_l'][1]; cintura = cab['spine_01'][1] + 0.015; cadera = cab['thigh_l'][1]
hombro = cab['upperarm_l'][1]; cuello = cab['neck_01'][1]; ojos = (centro('joint-l-eye') + centro('joint-r-eye')) / 2
dientes = V[sorted(grupo['helper-upper-teeth'])]; dientes_b = V[sorted(grupo['helper-lower-teeth'])]
boca = np.array([0, (dientes[:, 1].min() + dientes_b[:, 1].max()) / 2, dientes[:, 2].max() + 0.01])
print('joint', centro('joint-mouth'), 'dientes', boca)
print('alto', ALTO, 'cabeza', ALTO - (cuello + 0.055), 'rodilla', rodilla, 'cintura', cintura, 'hombro', hombro, 'ojos', ojos, 'boca', boca)

torso_w = de('pelvis', 'spine_01', 'spine_02', 'spine_03', *lr('clavicle'))
brazo_w = de(*lr('upperarm'))
ante_w = de(*lr('lowerarm'))
pierna_w = de(*lr('thigh', 'calf'))
pie_w = de(*lr('foot', 'ball'))
mano_w = de(*lr('hand'), *[f'{d}_0{k}_{s}' for d in dedos for k in (1, 2, 3) for s in 'lr'])
punta_w = de(*[f'{d}_0{k}_{s}' for d in dedos for k in (2, 3) for s in 'lr'])
cabeza_w = de('head', 'neck_01')
X = V[:, 0]; Y = V[:, 1]; Z = V[:, 2]

ta = np.where(X > 0, tramo('lowerarm_l', V), tramo('lowerarm_r', V))

# ---------- pantalón ----------
m = (pierna_w + de('pelvis') > 0.5) & (Y > rodilla - 0.06) & (Y < cintura + 0.03)
caras = elige(body, m)
P = ensancha(caras, 0.008, 3, 0.002, 90)
emite('pantalon', 'lino', P, tri(caras), W, tinte((62, 50, 42), P))

torso_ids = [i for i in range(len(V)) if G and abs(V[i, 0]) < 0.22 and W[i].sum() > 0 and torso_w[i] > 0.5]
T_pts = V[torso_ids]; T_w = W[torso_ids]
def pesos_de(P, fuente=T_pts, fw=T_w, k=6):
    r = np.zeros((len(P), len(orden)))
    for n, p in enumerate(P):
        d = np.linalg.norm(fuente - p, axis=1)
        i = np.argpartition(d, k)[:k]
        w = 1 / (d[i] + 0.004)
        r[n] = (fw[i] * w[:, None]).sum(0) / w.sum()
    return r

def rejilla(filas, cols, cierra=False):
    t = []
    for a in range(filas - 1):
        for b in range(cols - 1 if not cierra else cols):
            i, j = a * cols + b, a * cols + (b + 1) % cols
            t += [[i, i + cols, j], [j, i + cols, j + cols]]
    return t

def caja(nombre, mat, c, ex, ey, ez, color, hueso=None, r=0.35):
    """bloque de cantos redondeados"""
    n1, n2 = 12, 20
    pts = []
    for a in range(n1 + 1):
        th = math.pi * a / n1
        for b in range(n2):
            ph = 2 * math.pi * b / n2
            d = np.array([math.sin(th) * math.cos(ph), math.cos(th), math.sin(th) * math.sin(ph)])
            d = np.sign(d) * np.abs(d) ** r
            pts.append(c + ex * d[0] + ey * d[1] + ez * d[2])
    pts = np.array(pts)
    tr = [t for t in rejilla(n1 + 1, n2, True)]
    if np.dot(np.cross(ex, ey), ez) > 0: tr = [[a, c_, b] for a, b, c_ in tr]
    if hueso:
        pw = np.zeros((len(pts), len(orden))); pw[:, BI[hueso]] = 1
    else: pw = pesos_de(np.array([c] * len(pts)))
    emite(nombre, mat, pts, tr, pw, tinte(color, pts, 0.08), doble=True)

# ---------- botas altas ----------
m = (pierna_w + pie_w > 0.5) & (Y < rodilla + 0.015) & (Y > 0.085)
caras = elige(body, m)
P = ensancha(caras, lambda Q: 0.012 + 0.006 * np.clip((Q[:, 1] - rodilla + 0.07) / 0.05, 0, 1), 5, 0.0015, 120)
c = tinte((84, 52, 31), P, 0.09, (0.0, 0.26, 0.85))
c[P[:, 1] > rodilla - 0.045] *= 0.68
emite('botas', 'cuero', P, tri(caras), W, c)

def loft(nombre, mat, secciones, pw, color, sucio=None, n=28):
    """secciones: lista de (centro, vector ancho, vector alto, exponente)"""
    pts = []
    for c_, ex, ey, r in secciones:
        for b in range(n):
            ph = 2 * math.pi * b / n
            x, y = math.cos(ph), math.sin(ph)
            x = math.copysign(abs(x) ** r, x); y = math.copysign(abs(y) ** r, y)
            pts.append(c_ + ex * x + ey * y)
    pts = np.array(pts); filas = len(secciones)
    tr = []
    for a in range(filas - 1):
        for b in range(n):
            i, j = a * n + b, a * n + (b + 1) % n
            tr += [[i, j, i + n], [j, j + n, i + n]]
    emite(nombre, mat, pts, tr, np.tile(pw, (len(pts), 1)), tinte(color, pts, 0.09, sucio), doble=True)

def hueso1(n):
    w = np.zeros(len(orden)); w[BI[n]] = 1; return w

for lado in ('l', 'r'):
    sx = 1 if lado == 'l' else -1
    ids = [i for i in grupo['body'] if V[i, 1] < 0.11 and V[i, 0] * sx > 0 and (pie_w[i] + pierna_w[i]) > 0.5]
    p_ = V[ids]
    z0, z1 = p_[:, 2].min() - 0.008, p_[:, 2].max() + 0.016
    secs = []
    for k in [0, 0.03, 0.1, 0.22, 0.36, 0.5, 0.62, 0.74, 0.86, 0.95, 1.0]:
        z = z0 + (z1 - z0) * k
        m_ = np.abs(p_[:, 2] - np.clip(z, z0 + 0.02, z1 - 0.03)) < 0.022
        q = p_[m_]
        cx = (q[:, 0].max() + q[:, 0].min()) / 2
        ancho = (q[:, 0].max() - q[:, 0].min()) / 2 + 0.011
        alto = min(0.118, q[:, 1].max()) + 0.014
        f = 0.35 if k == 0 else 0.75 if k == 0.03 else 0.55 if k == 1.0 else 0.85 if k == 0.95 else 1
        if k > 0.6: alto *= 1 - (k - 0.6) * 0.65
        secs.append((np.array([cx, alto * f / 2 + 0.006, z]), np.array([ancho * f, 0, 0]), np.array([0, alto * f / 2, 0]), 0.7))
    loft(f'pie_{lado}', 'cuero', secs, hueso1('foot_' + lado), (76, 47, 28), (0.0, 0.12, 0.8))
    suela = [(c_ * [1, 0, 1] + [0, 0.012, 0], ex * 1.06, np.array([0, 0.013, 0]), 0.6) for c_, ex, ey, r in secs]
    loft(f'suela_{lado}', 'cuero', suela, hueso1('foot_' + lado), (34, 24, 18))
    # cordones cruzados por la espinilla y correas
    botas = [p for p in piezas if p['nombre'] == 'botas'][0]['P']
    botas = botas[botas[:, 0] * sx > 0]
    def corte(y):
        q = botas[np.argsort(np.abs(botas[:, 1] - y))[:40]]
        return np.array([(q[:, 0].max() + q[:, 0].min()) / 2, y, (q[:, 2].max() + q[:, 2].min()) / 2]), (q[:, 0].max() - q[:, 0].min()) / 2, (q[:, 2].max() - q[:, 2].min()) / 2
    def pierna_punto(y, th, sep=0.005):
        c_, a_, b_ = corte(y)
        return c_ + np.array([math.sin(th) * (a_ + sep), 0, math.cos(th) * (b_ + sep)])
    def cordon(nombre, pts_, ancho, color, mat='cuero'):
        pts = []
        for i, p in enumerate(pts_):
            tg = sin(pts_[min(i + 1, len(pts_) - 1)] - pts_[max(i - 1, 0)])
            c_, _, _ = corte(p[1]); fu = sin((p - c_) * [1, 0, 1]); lat = sin(np.cross(fu, tg))
            pts += [p - lat * ancho / 2, p + fu * 0.004, p + lat * ancho / 2]
        pts = np.array(pts)
        tr = []
        for i in range(len(pts_) - 1):
            for k in range(2):
                a_, b_ = i * 3 + k, (i + 1) * 3 + k
                tr += [[a_, a_ + 1, b_], [b_, a_ + 1, b_ + 1]]
        emite(nombre, mat, pts, tr, np.tile(hueso1('calf_' + lado), (len(pts), 1)), tinte(color, pts, 0.1), doble=True)
    alturas = np.linspace(0.14, rodilla - 0.075, 8)
    for j in range(len(alturas) - 1):
        for s_ in (1, -1):
            cordon(f'cordon_{lado}{j}{s_}', [pierna_punto(alturas[j] + (alturas[j + 1] - alturas[j]) * t, s_ * (0.5 - t)) for t in np.linspace(0, 1, 9)], 0.007, (28, 18, 12))
    for j, y in enumerate((0.125, rodilla - 0.065, rodilla - 0.018)):
        cordon(f'correab_{lado}{j}', [pierna_punto(y, th) for th in np.linspace(-math.pi, math.pi, 33)], 0.024 if j < 2 else 0.034, (52, 33, 21))
        h_ = pierna_punto(y, sx * 1.15, 0.01)
        c_, _, _ = corte(y); fu = sin((h_ - c_) * [1, 0, 1]); la = np.cross([0, 1, 0], fu)
        caja(f'hebbota_{lado}{j}', 'metal', h_, la * 0.012, np.array([0, 0.015, 0]), fu * 0.005, (188, 160, 104), 'calf_' + lado)

# ---------- túnica (torso y mangas) ----------
m = ((torso_w + brazo_w > 0.5) | ((ante_w > 0.4) & (ta < 0.5))) & (Y > cintura - 0.05) & (Y < cuello + 0.02)
caras = elige(body, m)
P = ensancha(caras, lambda Q: 0.016 + 0.006 * np.clip(brazo_w * 2, 0, 1), 7, 0.0045, 75)
emite('tunica', 'lino', P, tri(caras), W, tinte((226, 219, 203), P, 0.05))

# ---------- chaleco de cuero ----------
escote = (Z > 0) & (np.abs(X) < (Y - (hombro - 0.17)) * 0.42)
m = (torso_w > 0.55) & (Y > cintura - 0.02) & (Y < hombro + 0.045) & ~escote
caras = elige(body, m)
P = ensancha(caras, 0.031, 9, 0.002, 40)
c = tinte((104, 66, 38), P, 0.13)
emite('chaleco', 'cuero', P, tri(caras), W, c)

# ---------- brazales y guantes ----------
m = (ante_w + de(*lr('hand')) > 0.5) & (ta > 0.38) & (ta < 0.99)
caras = elige(body, m)
P = ensancha(caras, lambda Q: 0.012 + 0.006 * (np.abs(ta - 0.4) < 0.06) + 0.005 * (ta > 0.9), 3)
emite('brazales', 'cuero', P, tri(caras), W, tinte((72, 45, 28), P, 0.1))
fuera = NB[:, 0] * np.sign(X)
m2 = m & (ta > 0.47) & (ta < 0.86) & ((fuera > 0.25) | (NB[:, 2] < -0.5))
caras2 = elige(body, m2)
P = ensancha(caras2, 0.0205, 3)
emite('placas', 'metal', P, tri(caras2), W, tinte((142, 144, 148), P, 0.06))
m = (mano_w > 0.5) & (punta_w < 0.45) & ((ta >= 0.94) | (mano_w > 0.9))
caras = elige(body, m)
P = ensancha(caras, 0.0032, 0)
emite('guantes', 'cuero', P, tri(caras), W, tinte((48, 33, 23), P, 0.1))

# ---------- piel: cabeza, cuello, antebrazo junto al codo y dedos ----------
mpiel = (cabeza_w > 0.35) | (punta_w > 0.2) | ((mano_w > 0.5) & (punta_w > 0.01))
mpiel = mpiel | ((Y > cuello - 0.04) & (np.abs(X) < 0.11) & (torso_w > 0.3))
caras = [f for f in body if any(mpiel[i] for i in f)]

# textura de la cara pintada en las UV del cuerpo
TAM = 2048
tex = np.zeros((TAM, TAM, 3)) + np.array([178, 128, 100])
def pinta(p):
    """color de la piel en cada punto 3D (p: n x 3)"""
    col = np.tile(np.array([196, 146, 116], float), (len(p), 1))
    n1 = ruido(p, 260)[:, None]; n2 = ruido(p, 900)[:, None]
    col *= 1 + 0.07 * n1 + 0.05 * n2
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    delante = z > boca[2] - 0.085
    def mezcla(m, color, k):
        m = np.clip(m * k, 0, 1)[:, None]
        col[:] = col * (1 - m) + np.array(color, float) * m
    gauss = lambda cx, cy, sx, sy: np.exp(-(((x - cx) / sx) ** 2 + ((y - cy) / sy) ** 2))
    for s in (-1, 1):
        ex, ey = s * abs(ojos[0] - centro('joint-l-eye')[0]), ojos[1]
        ex = s * abs(centro('joint-l-eye')[0])
        mezcla(gauss(ex, ey, 0.021, 0.013) * delante, (126, 82, 68), 0.55)            # cuenca
        mezcla(gauss(ex * 1.25, boca[1] + 0.045, 0.022, 0.02) * delante, (188, 104, 88), 0.3)  # mejilla
        # cejas espesas, algo caídas hacia el centro
        u = (x * s - (abs(ex) - 0.022)) / 0.047
        yc = ey + 0.019 + 0.007 * np.clip(u, 0, 1) - 0.004 * np.clip(u - 0.75, 0, 1) * 4
        ceja = np.exp(-((y - yc) / (0.005 * (1.15 - 0.45 * np.clip(u, 0, 1)))) ** 4) * ((u > -0.05) & (u < 1.05)) * delante
        mezcla(ceja * np.clip(0.8 + 0.5 * grano(p, 900), 0, 1), (38, 26, 18), 0.95)
        mezcla(np.exp(-((y - (ey + 0.0052)) / 0.0016) ** 2) * (np.abs(x - ex) < 0.017) * delante, (52, 32, 24), 0.75)  # pestañas
    # labios
    lab = gauss(0, boca[1] - 0.001, 0.021, 0.0068) * delante
    mezcla(np.clip(lab * 1.5 - 0.15, 0, 1), (144, 78, 68), 0.85)
    mezcla(np.exp(-((y - boca[1]) / 0.0013) ** 2) * (np.abs(x) < 0.021) * delante, (70, 34, 30), 0.85)
    # sombra de barba
    zona = np.clip((boca[1] + 0.018 - y) / 0.012, 0, 1) * np.clip((y - (cuello + 0.015)) / 0.02, 0, 1) * (z > boca[2] - 0.095)
    zona = np.maximum(zona, gauss(0, boca[1] + 0.011, 0.028, 0.0055) * delante)
    zona *= 1 - np.clip(lab * 1.8 - 0.2, 0, 1)
    mezcla(zona * np.clip(0.8 + 0.4 * grano(p, 800), 0, 1), (68, 48, 36), 0.72)
    # sombra de la capucha sobre la parte alta de la cara
    col *= (1 - 0.56 * np.clip((y - (ojos[1] - 0.03)) / 0.042, 0, 1))[:, None]
    return col

for f, ft in zip(F, FT):
    if not any(mpiel[i] for i in f) or G[0] is None: continue
    for k in range(1, len(f) - 1):
        ids = [f[0], f[k], f[k + 1]]; ts = [ft[0], ft[k], ft[k + 1]]
        uv = VT[ts] * [TAM - 1, TAM - 1]; uv[:, 1] = TAM - 1 - uv[:, 1]
        x0, y0 = np.floor(uv.min(0) - 2).astype(int); x1, y1 = np.ceil(uv.max(0) + 2).astype(int)
        x0, y0 = max(x0, 0), max(y0, 0); x1, y1 = min(x1, TAM - 1), min(y1, TAM - 1)
        if x1 <= x0 or y1 <= y0: continue
        xs, ys = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        q = np.stack([xs.ravel(), ys.ravel()], 1).astype(float)
        a, b, c = uv
        den = (b[1] - c[1]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[1] - c[1])
        if abs(den) < 1e-9: continue
        l1 = ((b[1] - c[1]) * (q[:, 0] - c[0]) + (c[0] - b[0]) * (q[:, 1] - c[1])) / den
        l2 = ((c[1] - a[1]) * (q[:, 0] - c[0]) + (a[0] - c[0]) * (q[:, 1] - c[1])) / den
        l3 = 1 - l1 - l2
        dentro = (l1 > -0.08) & (l2 > -0.08) & (l3 > -0.08)
        if not dentro.any(): continue
        p = l1[dentro, None] * V[ids[0]] + l2[dentro, None] * V[ids[1]] + l3[dentro, None] * V[ids[2]]
        qq = q[dentro].astype(int)
        tex[qq[:, 1], qq[:, 0]] = pinta(p)
Image.fromarray(np.clip(tex, 0, 255).astype(np.uint8)).save('out/piel.jpg', quality=90)

# malla de piel con UV (hay que partir vértices en las costuras)
clave = {}; PP, UU, WW, TT = [], [], [], []
for f, ft, gg in zip(F, FT, G):
    if gg != 'body' or not any(mpiel[i] for i in f): continue
    ids = []
    for i, t in zip(f, ft):
        if (i, t) not in clave:
            clave[(i, t)] = len(PP); PP.append(i); UU.append(t)
        ids.append(clave[(i, t)])
    TT += tri([ids])
PP = np.array(PP)
P = V[PP]
emite('piel', 'piel', P, TT, W[PP], np.ones((len(PP), 3)), VT[UU])
# la normal de la piel, sin costuras
piezas[-1]['N'] = NB[PP][sorted({i for t in TT for i in t})]

# ---------- barba y pelo cortos, en capas ----------
suave = lambda v: np.clip(v, 0, 1)
delante_ = suave((Z - (boca[2] - 0.095)) / 0.03)
lim = boca[1] - 0.009 + suave((np.abs(X) - 0.024) / 0.045) * 0.022
dens = suave((lim - Y) / 0.012) * suave((Y - (cuello + 0.022)) / 0.022) * delante_
bigote = 0.85 * np.exp(-((X / 0.025) ** 4) - (((Y - boca[1] - 0.0105) / 0.0045) ** 2)) * suave((Z - (boca[2] - 0.02)) / 0.02)
dens = np.maximum(dens, bigote)
dens *= 1 - np.exp(-((X / 0.024) ** 4) - (((Y - boca[1] + 0.001) / 0.0078) ** 4)) * suave((Z - (boca[2] - 0.02)) / 0.02)
dens *= 0.72 * (cabeza_w > 0.5)
pelo_ = suave((Y - (ojos[1] + 0.068 - suave((0.04 - Z) / 0.08) * 0.09)) / 0.015) * (cabeza_w > 0.5)
def capas(nombre, d, largo, color, n=7):
    mb = d > 0.04
    caras = [f for f in body if any(mb[i] for i in f)]
    for k in range(n):
        h = (k + 1) / n
        P = V + NB * (0.0004 + largo * h)
        uv = np.stack([d, np.full(len(V), h)], 1)
        c = np.tile(np.array(color, float) / 255 * (0.75 + 0.55 * h), (len(V), 1))
        c = c * (1 - 0.5 * np.clip((P[:, 1] - (ojos[1] - 0.03)) / 0.042, 0, 1))[:, None]
        emite(f'{nombre}{k}', 'fibra', P, tri(caras), W, c, uv)
capas('barba', dens, 0.0062, (62, 45, 34))
capas('pelo', pelo_ * (1 - dens), 0.005, (40, 30, 24), 5)

# ---------- ojos ----------
for lado in ('l', 'r'):
    caras = [f for f, gg in zip(F, G) if gg == f'helper-{lado}-eye']
    ids = sorted({i for f in caras for i in f})
    c0 = V[ids].mean(0)
    P = V.copy()
    R = np.linalg.norm(V[ids] - c0, axis=1).mean()
    # esfera propia, con iris y pupila
    n1, n2 = 24, 32
    pts, cols, tr = [], [], []
    for a in range(n1 + 1):
        th = math.pi * (a / n1) ** 1.6
        for b in range(n2):
            ph = 2 * math.pi * b / n2
            d = np.array([math.sin(th) * math.cos(ph), math.sin(th) * math.sin(ph), math.cos(th)])
            pts.append(c0 + d * R * 0.97)
            cols.append((0.02, 0.015, 0.012) if th < 0.17 else (0.045, 0.024, 0.014) if th < 0.46 else (0.36, 0.33, 0.32))
    for a in range(n1):
        for b in range(n2):
            i, j = a * n2 + b, a * n2 + (b + 1) % n2
            tr += [[i, i + n2, j], [j, i + n2, j + n2]]
    pw = np.zeros((len(pts), len(orden))); pw[:, BI['head']] = 1
    emite('ojo_' + lado, 'ojo', np.array(pts), tr, pw, np.array(cols))

# ---------- perfiles del cuerpo vestido, para correas, faja, faldón y capa ----------
vest = [p for p in piezas if p['nombre'] in ('tunica', 'chaleco', 'pantalon')]
A = np.concatenate([p['P'][p['T'][:, 0]] for p in vest]); B = np.concatenate([p['P'][p['T'][:, 1]] for p in vest]); C = np.concatenate([p['P'][p['T'][:, 2]] for p in vest])
torso_tri = np.concatenate([np.abs(p['P'][p['T']].mean(1)[:, 0]) < 0.24 for p in vest])
A, B, C = A[torso_tri], B[torso_tri], C[torso_tri]
def radio(y, th, z0=-0.0):
    """distancia desde el eje del cuerpo hasta la superficie vestida, a la altura y en la dirección th (0 = delante)"""
    o = np.array([0.0, y, z0]); d = np.array([math.sin(th), 0.0, math.cos(th)])
    e1, e2 = B - A, C - A
    h = np.cross(d, e2); a = (e1 * h).sum(1)
    ok = np.abs(a) > 1e-10
    f = np.where(ok, 1 / np.where(ok, a, 1), 0)
    s = o - A; u = f * (s * h).sum(1); q = np.cross(s, e1); v = f * (q @ d); t = f * (e2 * q).sum(1)
    m = ok & (u >= -1e-6) & (v >= -1e-6) & (u + v <= 1 + 1e-6) & (t > 0) & (t < 0.4)
    return t[m].max() if m.any() else None
Z0 = float(cab['spine_02'][2])
def rad(y, th):
    r = radio(y, th, Z0)
    return r if r is not None else 0.12

def cinta(nombre, mat, curva, ancho, color, grosor=0.007, cierra=False):
    """curva: lista de puntos; la cinta se pega al cuerpo"""
    pts = []
    n = len(curva)
    for i, p in enumerate(curva):
        tg = sin(curva[(i + 1) % n if cierra else min(i + 1, n - 1)] - curva[(i - 1) % n if cierra else max(i - 1, 0)])
        fu = sin(np.array([p[0], 0, p[2] - Z0]))
        lat = sin(np.cross(fu, tg))
        for s, h in ((-1, 0), (-0.72, grosor), (0.72, grosor), (1, 0)):
            pts.append(p + lat * s * ancho / 2 + fu * h)
    pts = np.array(pts)
    tr = []
    for i in range(n if cierra else n - 1):
        for k in range(3):
            a, b = i * 4 + k, ((i + 1) % n) * 4 + k
            tr += [[a, a + 1, b], [b, a + 1, b + 1]]
    emite(nombre, mat, pts, tr, pesos_de(pts), tinte(color, pts, 0.1), doble=True)

def en_cuerpo(y, th, sep):
    r = rad(y, th) + sep
    return np.array([math.sin(th) * r, y, Z0 + math.cos(th) * r])

# correas cruzadas (delante y detrás) y hebillas
for s in (-1, 1):
    for nombre, giro in (('del', 0), ('tra', math.pi)):
        c = []
        for t in np.linspace(0, 1, 46):
            y = hombro + 0.02 - t * (hombro + 0.02 - cintura - 0.05)
            th = giro + s * (0.85 - 1.75 * t)
            c.append(en_cuerpo(y, th, 0.009 + (0.004 if s > 0 else 0)))
        cinta(f'correa_{nombre}{s}', 'cuero', c, 0.038, (52, 32, 20))

def hebilla(y, th, sep, w, h, nombre):
    p = en_cuerpo(y, th, sep)
    fu = np.array([math.sin(th), 0, math.cos(th)]); la = np.array([math.cos(th), 0, -math.sin(th)]); up = np.array([0, 1, 0])
    for k, (dx, dy, sx, sy) in enumerate(((0, h, w + 0.006, 0.006), (0, -h, w + 0.006, 0.006), (w, 0, 0.006, h), (-w, 0, 0.006, h), (0, 0, 0.004, h))):
        caja(f'{nombre}{k}', 'metal', p + la * dx + up * dy, la * sx, up * sy, fu * 0.007, (188, 160, 104))

for s in (-1, 1):
    t = 0.28
    hebilla(hombro + 0.02 - t * (hombro + 0.02 - cintura - 0.05), s * (0.85 - 1.75 * t), 0.019, 0.022, 0.026, f'heb{s}')

# faja roja y cinturón ancho
def anillo(y, sep, n=72):
    r = np.array([rad(y, 2 * math.pi * i / n) for i in range(n)])
    r = np.maximum(r, (np.roll(r, 1) + np.roll(r, -1)) / 2)
    return [np.array([math.sin(2 * math.pi * i / n) * (r[i] + sep), y, Z0 + math.cos(2 * math.pi * i / n) * (r[i] + sep)]) for i in range(n)]

filas, n = 9, 72
pts = []
for a in range(filas):
    k = a / (filas - 1)
    y = cintura + 0.075 - k * 0.14
    an = anillo(y, 0.012 + 0.006 * math.sin(k * 11) + 0.006 * math.sin(k * math.pi), n)
    pts += an
pts = np.array(pts)
tr = [[a, c_, b] for a, b, c_ in rejilla(filas, n, True)]
emite('faja', 'lino', pts, tr, pesos_de(pts), tinte((112, 22, 28), pts, 0.16), doble=True)
cinta('cinturon', 'cuero', anillo(cintura - 0.012, 0.03), 0.072, (66, 40, 24), 0.008, True)
hebilla(cintura - 0.012, 0, 0.043, 0.036, 0.031, 'hebc')
# bolsitas
for th, w in ((0.95, 0.04), (-0.9, 0.034), (2.0, 0.045), (-2.25, 0.036)):
    p = en_cuerpo(cintura - 0.07, th, 0.05)
    fu = np.array([math.sin(th), 0, math.cos(th)]); la = np.array([math.cos(th), 0, -math.sin(th)]); up = np.array([0, 1, 0])
    caja(f'bolsa{th}', 'cuero', p, la * w, up * 0.052, fu * 0.027, (86, 54, 32))
    caja(f'solapa{th}', 'cuero', p + up * 0.028 + fu * 0.006, la * (w + 0.003), up * 0.026, fu * 0.027, (62, 38, 23))
    caja(f'boton{th}', 'metal', p + up * 0.008 + fu * 0.033, la * 0.006, up * 0.006, fu * 0.005, (188, 160, 104), r=1)
# pico de la faja colgando
pts = []
for a in range(12):
    k = a / 11
    for b in range(6):
        u = b / 5 - 0.5
        y = cintura - 0.05 - k * 0.42
        base = en_cuerpo(max(y, cadera - 0.05), 0.28, 0.055)
        pts.append(base + np.array([u * (0.11 + 0.03 * k), y - base[1], 0.008 * math.sin(u * 9 + k * 4) + 0.012 * k]))
pts = np.array(pts)
def pesos_falda(P, y0, y1):
    w = np.zeros((len(P), len(orden)))
    for i, p in enumerate(P):
        k = np.clip((y0 - p[1]) / (y0 - y1), 0, 1)
        muslo = np.clip(k * 1.35, 0, 0.92)
        izq = np.clip(0.5 + p[0] / 0.16, 0, 1)
        w[i, BI['pelvis']] = 1 - muslo
        w[i, BI['thigh_l']] = muslo * izq
        w[i, BI['thigh_r']] = muslo * (1 - izq)
    return w
kk = np.clip((cintura - 0.05 - pts[:, 1]) / 0.42, 0, 1)
emite('pico', 'lino', pts, [[a, c_, b] for a, b, c_ in rejilla(12, 6)], pesos_falda(pts, cintura, rodilla), tinte((104, 20, 26), pts, 0.14), doble=True, ondea=kk * 0.8)

# faldón de la túnica: dos paños hasta las rodillas, abiertos delante y detrás
def falda(nombre, th0, th1):
    filas, cols = 22, 30
    top = cintura - 0.03
    pts = []
    base = np.array([rad(top, th0 + (th1 - th0) * b / (cols - 1)) for b in range(cols)]) + 0.014
    maxr = base.copy()
    for a in range(filas):
        k = a / (filas - 1)
        for b in range(cols):
            u_ = b / (cols - 1)
            largo = rodilla + 0.045 - 0.1 * math.sin(u_ * math.pi) ** 0.6 + 0.02 * math.sin(u_ * 2 * math.pi)
            y = top - k * (top - largo)
            th = th0 + (th1 - th0) * b / (cols - 1)
            if y > cadera - 0.14:
                r = radio(y, th, Z0)
                if r is not None and abs(math.sin(th)) * r < 0.3: maxr[b] = max(maxr[b], r + 0.016)
            pliegue = 0.012 * k * math.sin(b * 0.75 + 2 * k) + 0.004 * k * math.sin(b * 2.1)
            r = maxr[b] + 0.06 * k + pliegue
            pts.append(np.array([math.sin(th) * r, y, Z0 + math.cos(th) * r * (1 - 0.06 * k)]))
    pts = np.array(pts)
    c = tinte((222, 214, 197), pts, 0.05, (rodilla - 0.02, rodilla + 0.3, 0.75))
    kk = np.clip((top - pts[:, 1]) / (top - rodilla), 0, 1)
    fil = np.arange(len(pts)) // cols; col = np.arange(len(pts)) % cols
    c[(fil >= filas - 3) & (fil <= filas - 2)] = np.array([0.42, 0.07, 0.09])          # ribete rojo del bajo
    c[(col == 0) | (col == cols - 1)] *= np.array([0.55, 0.3, 0.3])
    emite(nombre, 'lino', pts, [[a, c_, b] for a, b, c_ in rejilla(filas, cols)], pesos_falda(pts, top, rodilla), c, doble=True, ondea=kk ** 1.6)
falda('faldon_l', 0.3, math.pi - 0.16)
falda('faldon_r', -math.pi + 0.16, -0.3)

# ---------- capucha ----------
cab_ids = [i for i in grupo['body'] if V[i, 1] > cuello + 0.05 and cabeza_w[i] > 0.6]
H = V[cab_ids]
hc = np.array([0, (ojos[1] + H[:, 1].max()) / 2 - 0.03, (H[:, 2].max() + H[:, 2].min()) / 2 - 0.004])
rx = np.abs(H[:, 0]).max() + 0.019; ry = H[:, 1].max() - hc[1] + 0.017; rz = (H[:, 2].max() - H[:, 2].min()) / 2 + 0.017
print('capucha', hc, rx, ry, rz)
def capucha():
    filas, cols = 34, 65
    pts = []
    for a in range(filas):
        k = a / (filas - 1)                      # 0 = borde delantero, 1 = nuca
        for b in range(cols):
            ph = -math.pi + 2 * math.pi * b / (cols - 1)  # 0 = arriba, ±pi = abajo
            arriba = math.cos(ph)
            # cada fila es un arco alrededor de la cabeza, de delante hacia atrás
            f = math.cos(k * math.pi / 2)
            z = rz * (1.02 - 2.02 * math.sin(k * math.pi / 2) ** 1.25) if k < 0.999 else -rz
            ancho = math.sqrt(max(0, 1 - (min(0, z) / rz) ** 4))
            ancho *= 1 - 0.06 * math.exp(-(k / 0.12) ** 2)
            x = math.sin(ph) * rx * 1.06 * ancho
            y = math.cos(ph) * ry * 1.04 * ancho
            if arriba > 0:
                pico = math.exp(-(ph / 0.46) ** 2)
                z += pico * 0.078 * (1 - k) ** 2.2         # pico sobre la frente
                y -= 0.052 * math.exp(-(ph / 1.0) ** 2) * (1 - k) ** 2.4
                y += 0.012 * math.exp(-(ph / 0.22) ** 2) * (1 - k) ** 2.4
                punta = math.exp(-(ph / 0.36) ** 2) * math.exp(-((k - 0.64) / 0.2) ** 2)
                y += 0.068 * punta                          # punta de atrás
                z -= 0.055 * punta
            else:
                baja = -arriba
                x *= 1 + 0.38 * baja * (1 - baja * 0.5)
                y -= 0.06 * baja ** 2
                z -= 0.02 * baja * (1 - k)
            borde = math.exp(-(k / 0.06) ** 2)
            z += borde * 0.004
            pliegue = 0.0045 * math.sin(ph * 7 + k * 5) * math.sin(k * math.pi)
            pts.append(hc + np.array([x * (1 + pliegue * 9), y * (1 + pliegue * 6), z - (0.022 * math.sin(k * math.pi) if arriba > 0.3 else 0) * 0]))
    pts = np.array(pts)
    return pts, [[a, c_, b] for a, b, c_ in rejilla(filas, cols)]
pts, tr = capucha()
pw = np.zeros((len(pts), len(orden)))
for i, p in enumerate(pts):
    k = np.clip((cuello + 0.1 - p[1]) / 0.12, 0, 1)
    pw[i, BI['head']] = 1 - 0.75 * k; pw[i, BI['neck_01']] = 0.45 * k; pw[i, BI['spine_03']] = 0.3 * k
c = tinte((228, 221, 205), pts, 0.04)
fil = np.arange(len(pts)) // 65
c[fil <= 1] = np.array([0.50, 0.38, 0.17])
emite('capucha', 'lino', pts, tr, pw, c, doble=True)
centro_c = hc + np.array([0, -0.01, 0.01])
dentro_p = centro_c + (pts - centro_c) * 0.972
tr_in = []
for a_, b_, c_ in tr:
    nn = np.cross(dentro_p[b_] - dentro_p[a_], dentro_p[c_] - dentro_p[a_])
    hacia_fuera = nn @ ((dentro_p[a_] + dentro_p[b_] + dentro_p[c_]) / 3 - centro_c) > 0
    tr_in.append([a_, c_, b_] if hacia_fuera else [a_, b_, c_])
emite('forro', 'lino', dentro_p, tr_in, pw, tinte((46, 38, 32), dentro_p, 0.05))

# esclavina: la tela de la capucha que cae sobre los hombros, acabada en pico
hom_ids = [i for i in range(len(V)) if torso_w[i] + brazo_w[i] + cabeza_w[i] > 0.5 and V[i, 1] > hombro - 0.35]
S = V[hom_ids]; SW = W[hom_ids]
def esclavina():
    filas, cols = 16, 73
    yc = cuello + 0.052
    pts = []
    for a in range(filas):
        k = a / (filas - 1)
        for b in range(cols):
            th = -math.pi + 2 * math.pi * b / (cols - 1)
            del_ = max(0, math.cos(th)) ** 2; tras = max(0, -math.cos(th)) ** 2; lado = math.sin(th) ** 2
            largo_x = 0.255; largo_z = 0.15 + 0.06 * del_ + 0.035 * tras
            R = 1 / math.sqrt((math.sin(th) / largo_x) ** 2 + (math.cos(th) / largo_z) ** 2)
            r = 0.078 + (R - 0.078) * math.sin(k * math.pi / 2) ** 0.9
            caida = 0.115 * lado + 0.15 * del_ + 0.2 * tras
            caida += 0.05 * math.exp(-((abs(th) - math.pi) / 0.35) ** 2) + 0.04 * math.exp(-(th / 0.3) ** 2)
            y = yc - caida * k ** 1.5 - 0.012
            x = math.sin(th) * r; z = Z0 + math.cos(th) * r + 0.004
            pliegue = 0.008 * k * math.sin(th * 11)
            pts.append(np.array([x * (1 + pliegue * 4), y, z + math.cos(th) * pliegue]))
    pts = np.array(pts)
    # se apoya sobre hombros y pecho: nunca por dentro de la ropa
    for i, p in enumerate(pts):
        eje = np.array([0, p[1] - 0.05, Z0])
        d = p - np.array([0, p[1], Z0]); L = np.linalg.norm(d)
        if L < 1e-6: continue
        dn = d / L
        cerca = S[(np.abs(S[:, 1] - p[1]) < 0.022)]
        if len(cerca):
            q = cerca - np.array([0, p[1], Z0]); q[:, 1] = 0
            al = q @ dn
            lat = np.linalg.norm(q - al[:, None] * dn, axis=1)
            m = (lat < 0.045) & (al > 0)
            if m.any():
                need = al[m].max() + 0.047
                if need > L and need < L + 0.14: pts[i] = p + dn * (need - L)
    G2 = pts.reshape(filas, cols, 3)
    for _ in range(3):
        G2[1:-1] = G2[1:-1] * 0.5 + (G2[:-2] + G2[2:]) * 0.25
        G2[:, 1:-1] = G2[:, 1:-1] * 0.5 + (G2[:, :-2] + G2[:, 2:]) * 0.25
    return G2.reshape(-1, 3), [[a, c_, b] for a, b, c_ in rejilla(filas, cols)]
pts, tr = esclavina()
pw = pesos_de(pts, S, SW, 10)
c = tinte((226, 219, 203), pts, 0.05)
c[np.arange(len(pts)) // 73 >= 14] = np.array([0.42, 0.07, 0.09])
emite('esclavina', 'lino', pts, tr, pw, c, doble=True)

# ---------- capa corta con EBM ----------
def capa():
    filas, cols = 26, 22
    top = cuello - 0.02; bajo = cadera - 0.17
    pts, uv = [], []
    zmin = np.zeros(cols) + 9
    for a in range(filas):
        k = a / (filas - 1)
        y = top - k * (top - bajo)
        ancho = 0.15 + 0.07 * min(1, k * 3.5) + 0.07 * k
        for b in range(cols):
            u = b / (cols - 1) * 2 - 1
            x = u * ancho
            # espalda vestida a esa altura y en esa x
            m = (np.abs(A[:, 1] - y) < 0.035) & (np.abs(A[:, 0] - x) < 0.04)
            z = A[m, 2].min() if m.any() else None
            zz = (z if z is not None else -0.1) - 0.05 - 0.035 * k
            zz = min(zz, zmin[b] + 0.012)
            zmin[b] = min(zmin[b], zz)
            zz = min(zz, Z0 - 0.19) if k > 0.16 else zz
            zz += 0.04 * u * u + 0.024 * k * math.sin(u * 9.5)
            corte_ = max(0, 1 - abs(u) * 2.2) * 0.14 * max(0, (k - 0.72) / 0.28)
            pts.append(np.array([x, y + corte_, zz])); uv.append((1 - b / (cols - 1), 1 - k + corte_ / (top - bajo)))
    pts = np.array(pts)
    G2 = pts.reshape(filas, cols, 3)
    for _ in range(6): G2[1:-1, :, 2] = G2[1:-1, :, 2] * 0.5 + (G2[:-2, :, 2] + G2[2:, :, 2]) * 0.25
    return G2.reshape(-1, 3), np.array(uv), [[a, c_, b] for a, b, c_ in rejilla(filas, cols)]
pts, uv, tr = capa()
pw = np.zeros((len(pts), len(orden)))
for i, p in enumerate(pts):
    k = np.clip((cuello - p[1]) / 0.55, 0, 1)
    pw[i, BI['spine_03']] = 1 - k * 0.9; pw[i, BI['spine_01']] = k * 0.5; pw[i, BI['pelvis']] = k * 0.4
kk = np.clip((cuello - 0.06 - pts[:, 1]) / (cuello - cadera + 0.1), 0, 1)
emite('capa', 'capa', pts, tr, pw, np.ones((len(pts), 3)), uv, doble=True, ondea=kk ** 1.4)
for s in (-1, 1):   # broches de la capa
    p = np.array([s * 0.125, cuello - 0.055, 0])
    m = (np.abs(A[:, 1] - p[1]) < 0.03) & (np.abs(A[:, 0] - p[0]) < 0.03)
    p[2] = A[m, 2].min() - 0.06
    caja(f'broche{s}', 'metal', p, np.array([0.022, 0, 0]), np.array([0, 0.022, 0]), np.array([0, 0, 0.012]), (188, 160, 104), 'spine_03', r=1)

# ---------- salida ----------
blob = bytearray(); info = []
for p in piezas:
    d = dict(nombre=p['nombre'], mat=p['mat'], doble=p['doble'], n=len(p['P']), t=len(p['T']), o=len(blob))
    for arr, tipo in ((p['P'], '<f4'), (p['N'], '<f4'), (p['UV'], '<f4'), (p['C'], '<f4'), (p['Wt'], '<f4'), (p['O'], '<f4'), (p['J'], '<u2'), (p['T'], '<u2')):
        blob += np.ascontiguousarray(arr, dtype=tipo).tobytes()
        while len(blob) % 4: blob += b'\0'
    info.append(d)
huesos = [dict(n=n, p=(orden.index(rig[n]['parent']) if rig[n].get('parent') else -1), c=[round(float(v), 5) for v in cab[n]], f=[round(float(v), 5) for v in fin[n]]) for n in orden]
json.dump(dict(huesos=huesos, piezas=info, alto=float(ALTO)), open('out/heroe.json', 'w'))
open('out/heroe.bin', 'wb').write(blob)
print('piezas', len(piezas), 'KB', len(blob) // 1024, 'triángulos', sum(len(p['T']) for p in piezas))
