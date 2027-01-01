"""Vecinos de Chozas Vice (versión ligera del protagonista): malla humana CC0 de MakeHuman (paquete anny), con ropa, gafas y cadena hechas aquí."""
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
import sys, os
TIPO = sys.argv[1]
tipos = {'hombre': ['caucasian-male-young', 'universal-male-young-averagemuscle-averageweight'],
         'mujer': ['caucasian-female-young', 'universal-female-young-averagemuscle-averageweight'],
         'mayor': ['caucasian-male-old', 'universal-male-old-averagemuscle-averageweight']}
for n in tipos[TIPO]:
    target(M + n + '.target.gz', 1.0)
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

import fast_simplification, struct
os.makedirs('out', exist_ok=True)
body = [f for f, gg in zip(F, G) if gg == 'body']
ids = sorted({i for f in body for i in f}); mapa = {i: k for k, i in enumerate(ids)}
P = V[ids].copy(); Wv = W[ids]
T = []
for f in body:
    q = [mapa[i] for i in f]
    for k in range(1, len(q) - 1): T.append([q[0], q[k], q[k + 1]])
P2, T2 = fast_simplification.simplify(P.astype(np.float32), np.array(T, dtype=np.int32), target_count=2800)
P2 = P2.astype(float); T2 = T2.astype(int)
cerca = np.array([np.argmin(((P - p) ** 2).sum(1)) for p in P2])
W2 = Wv[cerca]

def normales(P, T):
    n = np.zeros_like(P); c = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    for k in range(3): np.add.at(n, T[:, k], c)
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)

def parte(*nombres):
    return W2[:, [BI[n] for n in nombres if n in BI]].sum(1) / np.maximum(W2.sum(1), 1e-9)
alto = P2[:, 1].max()
X, Y, Z = P2[:, 0], P2[:, 1], P2[:, 2]
cadera = cab['thigh_l'][1]; cuello = cab['neck_01'][1]; ojos = cab['head'][1]
cab_w = parte('head'); mano = parte(*[f'{d}_0{k}_{l}' for d in ('index', 'middle', 'ring', 'pinky', 'thumb') for k in (1, 2, 3) for l in 'lr'], 'hand_l', 'hand_r')
ante = parte('lowerarm_l', 'lowerarm_r'); brazo = parte('upperarm_l', 'upperarm_r')
Z0 = cab['spine_02'][2]
# 0 piel, 1 camisa, 2 pantalón, 3 zapatos, 4 pelo
R = np.ones(len(P2), dtype=int)
R[Y < cadera + 0.08] = 2
R[(brazo > 0.4) & (Y < cadera + 0.08)] = 1
R[Y < 0.085] = 3
R[(Y > cuello + 0.01) & (np.abs(X) < 0.2)] = 0
R[(ante + mano > 0.45)] = 0
if TIPO == 'mujer':
    R[(Y < cadera - 0.36) & (R == 2)] = 0          # falda por la rodilla
pelo = (cab_w > 0.5) & ((Y > ojos + 0.085) | ((Z < cab['head'][2] + 0.01) & (Y > ojos - (0.09 if TIPO == 'mujer' else 0.0))))
if TIPO == 'mujer':
    pelo |= (Z < cab['spine_03'][2] - 0.02) & (Y > cuello - 0.14) & (Y < ojos + 0.2) & (np.abs(X) < 0.15)
R[pelo] = 4
# la ropa queda un poco por fuera de la piel y el pelo abulta
N = normales(P2, T2)
P2 = P2 + N * np.select([R == 1, R == 2, R == 3, R == 4], [0.012, 0.012, 0.014, 0.022], 0.0)[:, None]
if TIPO == 'mujer':
    falda = (R == 2)
    P2[falda, 0] *= 1 + 0.18 * np.clip((cadera + 0.08 - P2[falda, 1]) / 0.44, 0, 1)
# zapatos: los dedos se redondean en un zapato de verdad
for lado in (1, -1):
    pie = (R == 3) & (np.sign(P2[:, 0]) == lado)
    if not pie.any(): continue
    q = P2[pie]
    c = np.array([q[:, 0].mean(), 0.042, (q[:, 2].min() + q[:, 2].max()) / 2])
    medio = np.array([0.062, 0.052, (q[:, 2].max() - q[:, 2].min()) / 2 + 0.006])
    d = (q - c) / medio
    d /= np.maximum((np.abs(d) ** 3).sum(1), 1e-9)[:, None] ** (1 / 3)
    nuevo = c + d * medio
    nuevo[:, 1] = np.maximum(nuevo[:, 1], 0.004)
    m = np.clip((0.1 - q[:, 1]) / 0.04, 0, 1)[:, None]
    P2[pie] = q + (nuevo - q) * m
# pantalón recto: por debajo del muslo la tela no se pega a la pierna
if TIPO != 'mujer':
    for s_ in ('l', 'r'):
        tramos_ = [(cab['thigh_' + s_], cab['calf_' + s_], 0.085, 0.066), (cab['calf_' + s_], cab['foot_' + s_], 0.066, 0.06)]
        for a, b, ra, rb in tramos_:
            for i in np.where((R == 2) & (np.sign(P2[:, 0]) == np.sign(a[0])) & (P2[:, 1] <= a[1]) & (P2[:, 1] > b[1]))[0]:
                k = (a[1] - P2[i, 1]) / max(a[1] - b[1], 1e-6); eje = a + (b - a) * k
                v = P2[i] - eje; v[1] = 0; r = np.linalg.norm(v); quiere = ra + (rb - ra) * k
                if 1e-6 < r < quiere: P2[i] += v / r * (quiere - r)
# la cara: ojos, cejas y boca (pegados a la cabeza)
cara = []
ojo = [centro('helper-l-eye'), centro('helper-r-eye')]
def frente(x, y):
    cerca_ = (np.abs(P2[:, 0] - x) < 0.022) & (np.abs(P2[:, 1] - y) < 0.022) & (P2[:, 1] > cuello)
    return P2[cerca_, 2].max() if cerca_.any() else ojo[0][2] + 0.015
def mancha(x, y, w, h, rol):
    z = frente(x, y) + 0.004
    cara.append((rol, [[x - w, y, z], [x, y - h, z + 0.001], [x + w, y, z], [x, y + h, z + 0.001]]))
for o in ojo:
    mancha(o[0], o[1], 0.011, 0.0065, 5)
    mancha(o[0] * 1.05, o[1] + 0.022, 0.022, 0.0045, 4)
mancha(0.0, (ojo[0][1] + ojo[1][1]) / 2 - 0.068, 0.022, 0.0055, 6)
cabeza = BI['head']
for rol, q in cara:
    base_ = len(P2)
    P2 = np.vstack([P2, q]); R = np.append(R, [rol] * 4)
    j = np.zeros((4, len(orden))); j[:, cabeza] = 1; W2 = np.vstack([W2, j])
    T2 = np.vstack([T2, [[base_, base_ + 1, base_ + 2], [base_, base_ + 2, base_ + 3]]])
N = normales(P2, T2)

huesos = []
for n in orden:
    p = rig[n].get('parent')
    huesos.append(dict(n=n, p=BI[p] if p else -1, c=[round(float(v), 4) for v in cab[n]], f=[round(float(v), 4) for v in fin[n]]))
J = np.argsort(-W2, axis=1)[:, :4]
Wt = np.take_along_axis(W2, J, 1); Wt /= np.maximum(Wt.sum(1, keepdims=True), 1e-9)
blob = b''
for a, t in ((P2, np.float32), (N, np.float32), (Wt, np.float32), (J, np.uint16), (R, np.uint16), (T2, np.uint16)):
    d = np.asarray(a, dtype=t).tobytes(); blob += d + b'\0' * (-len(d) % 4)
json.dump(dict(huesos=huesos, n=len(P2), t=len(T2), alto=float(alto)), open(f'out/{TIPO}.json', 'w'), separators=(',', ':'))
open(f'out/{TIPO}.bin', 'wb').write(blob)
print(TIPO, len(P2), 'vértices', len(T2), 'triángulos', len(blob) // 1024, 'KB', 'alto', round(float(alto), 2))
