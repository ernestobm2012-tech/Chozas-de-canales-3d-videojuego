"""Protagonista de Chozas Vice: malla humana CC0 de MakeHuman (paquete anny), con ropa, gafas y cadena hechas aquí."""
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
target(M + 'universal-male-young-maxmuscle-averageweight.target.gz', 0.66)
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


Z0 = float(cab['spine_02'][2])
comisura = np.exp(-(((np.abs(X) - 0.025) / 0.01) ** 2) - (((Y - boca[1]) / 0.012) ** 2)) * (Z > boca[2] - 0.05)
V[:, 1] += 0.0036 * comisura
tu = np.where(X > 0, tramo('upperarm_l', V), tramo('upperarm_r', V))

# ---------- pantalón claro ----------
m = (pierna_w + de('pelvis') > 0.5) & (Y > 0.075) & (Y < cintura + 0.03)
caras = elige(body, m)
P = ensancha(caras, lambda Q: 0.013 + 0.021 * np.clip((rodilla + 0.2 - Q[:, 1]) / 0.45, 0, 1), 8, 0.0032, 85)
emite('pantalon', 'lino', P, tri(caras), W, tinte((214, 199, 170), P, 0.05))

def bordes(caras):
    n = {}
    for f in caras:
        for k in range(len(f)):
            e = tuple(sorted((f[k], f[(k + 1) % len(f)]))); n[e] = n.get(e, 0) + 1
    return sorted({i for e, c in n.items() if c == 1 for i in e})
def ribete(nombre, P, ids, color, r):
    """canuto a lo largo de un borde (ordenado de abajo arriba), para que quede limpio"""
    l = sorted(ids, key=lambda i: P[i, 1])
    c = np.array([P[i] for i in l])
    for _ in range(4): c[1:-1] = c[1:-1] * 0.4 + (c[:-2] + c[2:]) * 0.3
    pts, tr = [], []
    for i, p in enumerate(c):
        tg = sin(c[min(i + 1, len(c) - 1)] - c[max(i - 1, 0)]); a = sin(np.cross(tg, [0.0, 0.0, 1.0])); b = np.cross(tg, a)
        for k in range(8):
            ph = math.pi * k / 4
            pts.append(p + a * math.cos(ph) * r * 2.1 + b * math.sin(ph) * r)
    for i in range(len(c) - 1):
        for k in range(8):
            x, y = i * 8 + k, i * 8 + (k + 1) % 8
            tr += [[x, y, x + 8], [x + 8, y, y + 8]]
    pts = np.array(pts)
    emite(nombre, 'lino', pts, tr, pesos_de(pts), tinte(color, pts, 0.04), doble=True)

# ---------- camiseta blanca ----------
m = (torso_w > 0.5) & (Y > cintura - 0.03) & (Y < hombro + 0.045) & ~((Z > Z0) & (np.abs(X) < (Y - (hombro - 0.05)) * 0.8))
caras = elige(body, m)
P = ensancha(caras, 0.007, 5, 0.0012, 110)
escote_ = [i for i in bordes(caras) if Z[i] > Z0 and abs(X[i]) < 0.085 and Y[i] > hombro - 0.075]
for i in escote_: P[i, 1] = hombro - 0.05 + abs(P[i, 0]) / 0.8
emite('camiseta', 'lino', P, tri(caras), W, tinte((238, 236, 231), P, 0.03))
for s_ in (1, -1):
    ribete(f'cuello_camiseta{s_}', P, [i for i in escote_ if P[i, 0] * s_ > 0], (228, 226, 220), 0.0045)

# ---------- camisa abierta, estampada (con UV: EBM va en la espalda) ----------
abre = 0.032 + 0.045 * np.clip((Y - (hombro - 0.2)) / 0.22, 0, 1) + 0.012 * np.clip((cintura + 0.08 - Y) / 0.16, 0, 1)
m = ((torso_w + brazo_w > 0.5) & (Y > cintura - 0.115) & (Y < cuello + 0.005) & ~((Z > Z0) & (np.abs(X) < abre)) & ((brazo_w < 0.5) | (tu < 0.74)))
caras = elige(body, m)
P = ensancha(caras, lambda Q: 0.02 + 0.007 * np.clip(brazo_w * 2, 0, 1) + 0.008 * np.clip((cintura + 0.05 - Q[:, 1]) / 0.15, 0, 1), 8, 0.003, 70)
frente_ = [i for i in bordes(caras) if Z[i] > Z0 and abs(X[i]) < abre[i] + 0.035 and Y[i] < cuello - 0.012]
for i in frente_: P[i, 0] = np.sign(X[i]) * abre[i]
y0, y1 = cintura - 0.115, cuello + 0.03
uv = np.stack([np.mod(np.arctan2(P[:, 0], P[:, 2] - Z0) / (2 * math.pi), 1.0), np.clip((P[:, 1] - y0) / (y1 - y0), 0, 1)], 1)
vuelo = np.clip((cintura + 0.04 - P[:, 1]) / 0.16, 0, 1) * 0.35
emite('camisa', 'camisa', P, tri(caras), W, np.ones((len(P), 3)), uv, doble=True, ondea=vuelo)
for s_ in (1, -1):
    ribete(f'tapeta{s_}', P, [i for i in frente_ if P[i, 0] * s_ > 0], (10, 36, 52), 0.0062)
print('espalda EBM en v =', (hombro - 0.12 - y0) / (y1 - y0))

# ---------- zapatillas ----------
for lado in ('l', 'r'):
    sx = 1 if lado == 'l' else -1
    ids = [i for i in grupo['body'] if V[i, 1] < 0.11 and V[i, 0] * sx > 0 and (pie_w[i] + pierna_w[i]) > 0.5]
    p_ = V[ids]
    z0, z1 = p_[:, 2].min() - 0.01, p_[:, 2].max() + 0.018
    secs = []
    for k in [0, 0.03, 0.1, 0.22, 0.36, 0.5, 0.62, 0.74, 0.86, 0.95, 1.0]:
        z = z0 + (z1 - z0) * k
        m_ = np.abs(p_[:, 2] - np.clip(z, z0 + 0.02, z1 - 0.03)) < 0.022
        q = p_[m_]
        cx = (q[:, 0].max() + q[:, 0].min()) / 2
        ancho = (q[:, 0].max() - q[:, 0].min()) / 2 + 0.009
        alto = min(0.112, q[:, 1].max()) + 0.01
        f = 0.4 if k == 0 else 0.8 if k == 0.03 else 0.6 if k == 1.0 else 0.88 if k == 0.95 else 1
        if k > 0.6: alto *= 1 - (k - 0.6) * 0.7
        secs.append((np.array([cx, alto * f / 2 + 0.018, z]), np.array([ancho * f, 0, 0]), np.array([0, alto * f / 2, 0]), 0.75))
    loft(f'pie_{lado}', 'cuero', secs, hueso1('foot_' + lado), (240, 238, 233))
    suela = [(c_ * [1, 0, 1] + [0, 0.018, 0], ex * 1.09, np.array([0, 0.018, 0]), 0.45) for c_, ex, ey, r in secs]
    loft(f'suela_{lado}', 'lino', suela, hueso1('foot_' + lado), (250, 250, 248))
    banda = [(c_ * [1, 0, 1] + [0, 0.039, 0], ex * 1.075, np.array([0, 0.006, 0]), 0.5) for c_, ex, ey, r in secs]
    loft(f'banda_{lado}', 'cuero', banda, hueso1('foot_' + lado), (40, 176, 190))
    talon = [(c_ + [0, 0.004, 0], ex * 1.05, ey * 1.03, r) for c_, ex, ey, r in secs[:4]]
    loft(f'talon_{lado}', 'cuero', talon, hueso1('foot_' + lado), (232, 70, 120))
# ---------- piel: cabeza, cuello, antebrazo junto al codo y dedos ----------
mpiel = (cabeza_w > 0.35) | (ante_w + mano_w + punta_w > 0.3) | ((brazo_w > 0.4) & (tu > 0.55))
mpiel = mpiel | ((Y > hombro - 0.12) & (np.abs(X) < 0.13) & (Z > Z0) & (torso_w + cabeza_w > 0.3)) | ((Y > cuello - 0.06) & (np.abs(X) < 0.12) & (torso_w > 0.3))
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
        mezcla(ceja * np.clip(0.8 + 0.5 * grano(p, 900), 0, 1), (58, 40, 28), 0.8)
        mezcla(np.exp(-((y - (ey + 0.0052)) / 0.0016) ** 2) * (np.abs(x - ex) < 0.017) * delante, (52, 32, 24), 0.75)  # pestañas
    # labios
    lab = gauss(0, boca[1] - 0.001, 0.021, 0.0068) * delante
    mezcla(np.clip(lab * 1.5 - 0.15, 0, 1), (144, 78, 68), 0.85)
    mezcla(np.exp(-((y - boca[1]) / 0.0013) ** 2) * (np.abs(x) < 0.021) * delante, (96, 52, 46), 0.6)
    # sombra de barba
    zona = np.clip((boca[1] + 0.018 - y) / 0.012, 0, 1) * np.clip((y - (cuello + 0.015)) / 0.02, 0, 1) * (z > boca[2] - 0.095)
    zona = np.maximum(zona, gauss(0, boca[1] + 0.011, 0.028, 0.0055) * delante)
    zona *= 1 - np.clip(lab * 1.8 - 0.2, 0, 1)
    mezcla(zona * np.clip(0.8 + 0.4 * grano(p, 800), 0, 1), (68, 48, 36), 0.72)
    # sombra de la capucha sobre la parte alta de la cara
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

# ---------- barba corta y pelo peinado hacia atrás ----------
suave = lambda v: np.clip(v, 0, 1)
delante_ = suave((Z - (boca[2] - 0.095)) / 0.03)
lim = boca[1] - 0.009 + suave((np.abs(X) - 0.024) / 0.045) * 0.022
dens = suave((lim - Y) / 0.012) * suave((Y - (cuello + 0.022)) / 0.022) * delante_
bigote = 0.85 * np.exp(-((X / 0.025) ** 4) - (((Y - boca[1] - 0.0105) / 0.0045) ** 2)) * suave((Z - (boca[2] - 0.02)) / 0.02)
dens = np.maximum(dens, bigote)
dens *= 1 - np.exp(-((X / 0.024) ** 4) - (((Y - boca[1] + 0.001) / 0.0078) ** 4)) * suave((Z - (boca[2] - 0.02)) / 0.02)
dens *= 0.62 * (cabeza_w > 0.5)
pelo_ = suave((Y - (ojos[1] + 0.052 - suave((0.04 - Z) / 0.08) * 0.085)) / 0.014) * (cabeza_w > 0.5)
lados = suave((Y - (ojos[1] - 0.004 - suave((0.06 - Z) / 0.08) * 0.05)) / 0.016) * (cabeza_w > 0.5) * suave((boca[2] - 0.055 - Z) / 0.022)
def capas(nombre, d, largo, color, n=7):
    mb = d > 0.04
    caras = [f for f in body if any(mb[i] for i in f)]
    for k in range(n):
        h = (k + 1) / n
        l = largo(V) if callable(largo) else np.full(len(V), largo)
        P = V + NB * (0.0004 + l * h)[:, None]
        P[:, 2] -= (l - l.min()) * h * 0.5
        uv = np.stack([d, np.full(len(V), h)], 1)
        c = np.tile(np.array(color, float) / 255 * (0.75 + 0.55 * h), (len(V), 1))
        emite(f'{nombre}{k}', 'fibra', P, tri(caras), W, c, uv)
capas('barba', dens, 0.0052, (54, 40, 31))
arriba = lambda Q: 0.006 + 0.022 * np.clip((Q[:, 1] - ojos[1] - 0.06) / 0.05, 0, 1) * np.clip((Q[:, 2] + 0.02) / 0.1, 0, 1)
capas('pelo', pelo_ * (1 - dens), arriba, (38, 27, 20), 9)

capas('rapado', np.maximum(lados, 0) * (1 - pelo_) * 0.9, 0.0036, (40, 29, 21), 5)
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

vest = [p for p in piezas if p['nombre'] in ('camiseta', 'pantalon')]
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

def anillo(y, sep, n=72):
    r = np.array([rad(y, 2 * math.pi * i / n) for i in range(n)])
    r = np.maximum(r, (np.roll(r, 1) + np.roll(r, -1)) / 2)
    return [np.array([math.sin(2 * math.pi * i / n) * (r[i] + sep), y, Z0 + math.cos(2 * math.pi * i / n) * (r[i] + sep)]) for i in range(n)]

# ---------- cinturón ----------
def cinta(nombre, mat, curva, ancho, color, grosor=0.007, cierra=False):
    pts = []; n = len(curva)
    for i, p in enumerate(curva):
        tg = sin(curva[(i + 1) % n if cierra else min(i + 1, n - 1)] - curva[(i - 1) % n if cierra else max(i - 1, 0)])
        fu = sin(np.array([p[0], 0, p[2] - Z0])); lat = sin(np.cross(fu, tg))
        for s_, h in ((-1, 0), (-0.72, grosor), (0.72, grosor), (1, 0)):
            pts.append(p + lat * s_ * ancho / 2 + fu * h)
    pts = np.array(pts); tr = []
    for i in range(n if cierra else n - 1):
        for k in range(3):
            a, b = i * 4 + k, ((i + 1) % n) * 4 + k
            tr += [[a, a + 1, b], [b, a + 1, b + 1]]
    emite(nombre, mat, pts, tr, pesos_de(pts), tinte(color, pts, 0.06), doble=True)
def en_cuerpo(y, th, sep):
    r = rad(y, th) + sep
    return np.array([math.sin(th) * r, y, Z0 + math.cos(th) * r])
cinta('cinturon', 'cuero', anillo(cintura - 0.005, 0.008), 0.038, (92, 58, 36), 0.005, True)
def placa(y, th, sep, w, h, nombre):
    p = en_cuerpo(y, th, sep)
    fu = np.array([math.sin(th), 0, math.cos(th)]); la = np.array([math.cos(th), 0, -math.sin(th)])
    caja(nombre, 'oro', p, la * w, np.array([0, h, 0]), fu * 0.005, (235, 190, 90), 'pelvis')
placa(cintura - 0.005, 0, 0.016, 0.028, 0.02, 'hebilla')

# ---------- cadena de oro ----------
def canuto(nombre, mat, curva, r, color, pw, lados=8, cierra=False, eslabon=0.0):
    pts = []; n = len(curva)
    for i, p in enumerate(curva):
        tg = sin(curva[(i + 1) % n if cierra else min(i + 1, n - 1)] - curva[(i - 1) % n if cierra else max(i - 1, 0)])
        a = sin(np.cross(tg, [0.13, 1.0, 0.07])); b = np.cross(tg, a)
        rr = r * (1 + eslabon * (1 if i % 2 else -1))
        for k in range(lados):
            ph = 2 * math.pi * k / lados
            pts.append(p + (a * math.cos(ph) + b * math.sin(ph)) * rr)
    pts = np.array(pts); tr = []
    for i in range(n if cierra else n - 1):
        for k in range(lados):
            x, y = i * lados + k, i * lados + (k + 1) % lados
            u, v = ((i + 1) % n) * lados + k, ((i + 1) % n) * lados + (k + 1) % lados
            tr += [[x, y, u], [u, y, v]]
    peso = pw if pw is not None else pesos_de(pts)
    if peso.ndim == 1: peso = np.tile(peso, (len(pts), 1))
    emite(nombre, mat, pts, tr, peso, tinte(color, pts, 0.05), doble=True)
def cadena(nombre, caida, r, n=120):
    c = []
    for i in range(n):
        th = -math.pi + 2 * math.pi * i / n
        d = max(0.0, math.cos(th))
        y = cuello + 0.012 - caida * d ** 2.6
        rr = radio(y, th, Z0)
        rr = (rr if rr is not None and rr < 0.2 else 0.068) + 0.006
        rr = max(rr, 0.064)
        c.append(np.array([math.sin(th) * rr, y, Z0 + math.cos(th) * rr]))
    c = np.array(c)
    for _ in range(3): c = c * 0.5 + (np.roll(c, 1, 0) + np.roll(c, -1, 0)) * 0.25
    canuto(nombre, 'oro', list(c), r, (240, 192, 84), None, 7, True, 0.28)
    return c
c_ = cadena('cadena', 0.15, 0.0042)
p_ = c_[60]
caja('medalla', 'oro', p_ + np.array([0, -0.022, 0.006]), np.array([0.017, 0, 0]), np.array([0, 0.021, 0]), np.array([0, 0, 0.004]), (240, 192, 84), 'spine_03', r=0.9)

# ---------- gafas de sol ----------
ex_ = abs(centro('joint-l-eye')[0]); ey_ = ojos[1] - 0.001
cerca_ = V[sorted(grupo['body'])]
zf = cerca_[(np.abs(cerca_[:, 1] - ey_) < 0.018) & (np.abs(cerca_[:, 0]) < 0.07), 2].max() + 0.008
cab_p = hueso1('head')
for s_ in (1, -1):
    n = 30; borde = []
    for i in range(n):
        a = 2 * math.pi * i / n
        cx, cy = math.cos(a), math.sin(a)
        x = math.copysign(abs(cx) ** 0.75, cx) * 0.029
        y = math.copysign(abs(cy) ** 0.75, cy) * (0.019 if cy > 0 else 0.022)
        px = s_ * ex_ * 1.04 + x
        borde.append(np.array([px, ey_ + y, zf - 2.2 * (px - s_ * ex_) * s_ * 0.16 - (abs(px) - 0.02) ** 2 * 3.5]))
    medio = np.mean(borde, 0) + [0, 0, 0.004]
    pts = np.array(borde + [medio])
    tr = [[n, i, (i + 1) % n] if s_ > 0 else [n, i, (i + 1) % n] for i in range(n)]
    emite(f'lente{s_}', 'gafas', pts, tr, np.tile(cab_p, (len(pts), 1)), np.tile(np.array([0.03, 0.025, 0.03]), (len(pts), 1)), doble=True)
    canuto(f'aro{s_}', 'oro', borde, 0.0017, (240, 196, 96), cab_p, 6, True)
    sien = borde[0] if s_ > 0 else borde[n // 2]
    lado = cerca_[(np.abs(cerca_[:, 1] - (ey_ + 0.005)) < 0.012) & (cerca_[:, 2] < zf - 0.08) & (cerca_[:, 2] > zf - 0.14)]
    ax = np.abs(lado[:, 0]).max() + 0.004 if len(lado) else 0.08
    canuto(f'patilla{s_}', 'oro', [sien + [0, 0.006, 0], np.array([s_ * ax, ey_ + 0.008, zf - 0.04]), np.array([s_ * ax, ey_ + 0.006, zf - 0.095]), np.array([s_ * (ax - 0.004), ey_ - 0.022, zf - 0.118])], 0.0019, (240, 196, 96), cab_p, 6)
canuto('puente', 'oro', [np.array([-ex_ + 0.027, ey_ + 0.01, zf]), np.array([0, ey_ + 0.015, zf + 0.004]), np.array([ex_ - 0.027, ey_ + 0.01, zf])], 0.0018, (240, 196, 96), cab_p, 6)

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
