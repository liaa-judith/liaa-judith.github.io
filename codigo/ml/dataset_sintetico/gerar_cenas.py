"""
Passo 2 - Gera o dataset sintético de detecção (formato YOLO) a partir dos recortes.

Monta cenas de prateleira, balcão e cesta com vários produtos juntos (um na frente do outro,
luz variada, sombra, desfoque) e escreve as caixas delimitadoras automaticamente.

Divisão SEM vazamento: cada FOTO original vai inteira para treino, validação OU teste
(as cópias de uma mesma foto nunca aparecem em duas partes). O mesmo vale para os fundos.

Entrada:  recortes/<produto>/*.png  (do passo 1)
          fundos/*.jpg              (opcional: fotos de prateleiras/balcões VAZIOS da loja)
          distratores/*.png         (opcional: recortes de OUTROS produtos, que não são classes)
Saída:    saida/dataset_yolo/
            images/{train,val,test}/   labels/{train,val,test}/   data.yaml
            images/test_real/  labels/test_real/  data_teste_real.yaml   (fotos reais nunca vistas)
            previa.jpg   estatisticas.json   divisao.json

Rodar:
    python gerar_cenas.py
    python gerar_cenas.py --treino 4000 --val 800 --teste 800 --seed 7
"""
import argparse
import hashlib
import json
import math
import random
import shutil
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
PROPORCAO = {'train': 0.70, 'val': 0.15, 'test': 0.15}
VISIVEL_MIN = 0.30      # produto com menos de 30% visível é retirado da cena (não dá para reconhecer)


# ---------------------------------------------------------------- utilidades
def ler(caminho: Path, flags=cv2.IMREAD_UNCHANGED):
    return cv2.imdecode(np.fromfile(str(caminho), dtype=np.uint8), flags)


def salvar(caminho: Path, img, qualidade=92):
    ok, buf = cv2.imencode(caminho.suffix.lower(), img, [cv2.IMWRITE_JPEG_QUALITY, qualidade])
    buf.tofile(str(caminho))


def parte_de(chave: str, semente: int) -> str:
    """Sorteio estável: a mesma foto cai sempre na mesma parte (para a mesma semente)."""
    v = int(hashlib.sha1(f'{semente}:{chave}'.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF
    return 'train' if v < PROPORCAO['train'] else 'val' if v < PROPORCAO['train'] + PROPORCAO['val'] else 'test'


def dividir(itens, chave, semente):
    """Divide garantindo pelo menos 1 item em cada parte quando houver 3 ou mais."""
    partes = {'train': [], 'val': [], 'test': []}
    for it in itens:
        partes[parte_de(chave(it), semente)].append(it)
    if len(itens) >= 3:
        for p in ('val', 'test', 'train'):
            if not partes[p]:
                doadora = max(partes, key=lambda k: len(partes[k]))
                partes[p].append(partes[doadora].pop())
    return partes


# ---------------------------------------------------------------- fundos
def fundo_procedural(rng: np.random.Generator, t: int):
    tipo = rng.integers(0, 5)
    base = rng.integers(40, 230, 3).astype(np.float32)
    yy, xx = np.mgrid[0:t, 0:t].astype(np.float32)
    if tipo == 0:   # madeira
        base = np.array([rng.uniform(40, 120), rng.uniform(70, 160), rng.uniform(110, 210)], np.float32)  # tons de madeira (BGR)
        f = rng.uniform(0.15, 0.4)
        torto = cv2.GaussianBlur(rng.normal(0, 1, (t, t)).astype(np.float32), (0, 0), 25) * 40
        veio = np.sin((yy + torto) * f) * 0.5 + cv2.GaussianBlur(rng.normal(0, 1, (t, t)).astype(np.float32), (0, 0), sigmaX=6, sigmaY=1) * 0.8
        img = base + veio[..., None] * rng.uniform(6, 16)
    elif tipo == 1:  # prateleira com faixas
        img = np.repeat(base[None, None, :], t, 0).repeat(t, 1)
        passo = rng.integers(t // 4, t // 2)
        for y in range(int(rng.integers(0, passo)), t, int(passo)):
            img[y:y + rng.integers(8, 20)] *= rng.uniform(0.4, 0.7)
        img += (yy / t)[..., None] * rng.uniform(-40, 40)
    elif tipo == 2:  # azulejo / grade
        img = np.repeat(base[None, None, :], t, 0).repeat(t, 1)
        p = int(rng.integers(40, 120))
        img[(yy % p < 3) | (xx % p < 3)] *= 0.75
    elif tipo == 3:  # tecido / ruído suave
        ruido = cv2.GaussianBlur(rng.normal(0, 1, (t, t, 3)).astype(np.float32), (0, 0), rng.uniform(2, 12))
        img = base + ruido * 60
    else:            # degradê liso
        outra = rng.integers(40, 230, 3).astype(np.float32)
        a = (xx * rng.uniform(-1, 1) + yy * rng.uniform(-1, 1)) / t
        a = (a - a.min()) / (np.ptp(a) + 1e-6)
        img = base * (1 - a[..., None]) + outra * a[..., None]
    img += rng.normal(0, 4, img.shape)
    return np.clip(img, 0, 255).astype(np.uint8)


def fundo_de_foto(img, rng, t):
    h, w = img.shape[:2]
    lado = int(min(h, w) * rng.uniform(0.5, 1.0))
    y, x = rng.integers(0, h - lado + 1), rng.integers(0, w - lado + 1)
    rec = cv2.resize(img[y:y + lado, x:x + lado], (t, t), interpolation=cv2.INTER_AREA)
    return cv2.flip(rec, 1) if rng.random() < 0.5 else rec


# ---------------------------------------------------------------- transformações do produto
def ajustar_produto(rgba, rng, altura_px, angulo, perspectiva):
    h, w = rgba.shape[:2]
    e = altura_px / h
    rgba = cv2.resize(rgba, (max(4, int(w * e)), max(4, int(h * e))), interpolation=cv2.INTER_AREA if e < 1 else cv2.INTER_LINEAR)
    h, w = rgba.shape[:2]
    if perspectiva:
        d = 0.12
        src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
        dst = src + rng.uniform(-d, d, (4, 2)).astype(np.float32) * [w, h]
        dst = (dst - dst.min(axis=0)).astype(np.float32)
        M = cv2.getPerspectiveTransform(src, dst)
        tw, th = int(dst[:, 0].max()) + 1, int(dst[:, 1].max()) + 1
        rgba = cv2.warpPerspective(rgba, M, (tw, th), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        h, w = rgba.shape[:2]
    if abs(angulo) > 0.5:
        M = cv2.getRotationMatrix2D((w / 2, h / 2), angulo, 1.0)
        c, s = abs(M[0, 0]), abs(M[0, 1])
        nw, nh = int(h * s + w * c) + 2, int(h * c + w * s) + 2
        M[0, 2] += nw / 2 - w / 2
        M[1, 2] += nh / 2 - h / 2
        rgba = cv2.warpAffine(rgba, M, (nw, nh), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
    # luz do produto: brilho/contraste. A cor (matiz) quase não muda: ela identifica o produto.
    cor = rgba[:, :, :3].astype(np.float32)
    cor = (cor - 128) * rng.uniform(0.8, 1.2) + 128 + rng.uniform(-30, 30)
    cor *= rng.uniform(0.95, 1.05, 3)
    rgba = np.dstack([np.clip(cor, 0, 255).astype(np.uint8), rgba[:, :, 3]])
    return rgba


def distrator_procedural(rng, altura):
    """Objeto qualquer (não é produto da lista) para a IA aprender a ignorar."""
    w = int(altura * rng.uniform(0.4, 1.2))
    img = np.zeros((altura, w, 4), np.uint8)
    cor = tuple(int(c) for c in rng.integers(0, 255, 3))
    if rng.random() < 0.5:
        cv2.ellipse(img, (w // 2, altura // 2), (w // 2 - 1, altura // 2 - 1), 0, 0, 360, cor + (255,), -1)
    else:
        cv2.rectangle(img, (0, 0), (w - 1, altura - 1), cor + (255,), -1)
    faixa = tuple(int(c) for c in rng.integers(0, 255, 3))
    y = int(rng.integers(0, altura // 2))
    sub = img[y:y + altura // 4]
    sub[sub[:, :, 3] > 0, :3] = faixa
    ruido = rng.normal(0, 10, img[:, :, :3].shape)
    img[:, :, :3] = np.clip(img[:, :, :3] + ruido, 0, 255).astype(np.uint8)
    return img


# ---------------------------------------------------------------- montagem de uma cena
def montar_cena(rng, t, fundo, objetos, distratores_disp):
    """objetos: lista de (classe_id, rgba). Devolve imagem e lista de caixas (classe, x1, y1, x2, y2)."""
    layout = rng.choice(['prateleira', 'espalhado', 'cesta'], p=[0.45, 0.35, 0.20])
    itens = []
    n = len(objetos)
    if layout == 'prateleira':
        altura_base = t * rng.uniform(0.22, 0.45)
        base_y = t * rng.uniform(0.55, 0.95)
        x = rng.uniform(-0.05, 0.15) * t
        for cid, rgba in objetos:
            p = ajustar_produto(rgba, rng, altura_base * rng.uniform(0.85, 1.15), rng.uniform(-4, 4), rng.random() < 0.3)
            h, w = p.shape[:2]
            itens.append((cid, p, int(x), int(base_y - h + rng.uniform(-0.02, 0.02) * t)))
            x += w * rng.uniform(0.55, 1.05)       # < 1: um produto na frente do outro
            if x > t * 0.95:
                x = rng.uniform(-0.05, 0.15) * t
                base_y -= altura_base * rng.uniform(1.05, 1.3)
    else:
        for cid, rgba in objetos:
            alt = t * (rng.uniform(0.18, 0.5) if layout == 'espalhado' else rng.uniform(0.2, 0.42))
            ang = rng.uniform(-35, 35) if layout == 'espalhado' else rng.uniform(-80, 80)
            p = ajustar_produto(rgba, rng, alt, ang, rng.random() < 0.35)
            h, w = p.shape[:2]
            if layout == 'cesta':   # amontoado no centro
                cx, cy = rng.normal(t / 2, t * 0.15), rng.normal(t / 2, t * 0.15)
            else:
                cx, cy = rng.uniform(0.05, 0.95) * t, rng.uniform(0.05, 0.95) * t
            itens.append((cid, p, int(cx - w / 2), int(cy - h / 2)))

    # distratores (classe -1: aparecem na imagem, mas sem caixa)
    for _ in range(int(rng.integers(0, 3))):
        alt = int(t * rng.uniform(0.12, 0.35))
        if distratores_disp and rng.random() < 0.6:
            d = distratores_disp[int(rng.integers(len(distratores_disp)))]
            p = ajustar_produto(d, rng, alt, rng.uniform(-30, 30), False)
        else:
            p = distrator_procedural(rng, alt)
        itens.insert(int(rng.integers(0, len(itens) + 1)), (-1, p, int(rng.uniform(-0.1, 0.9) * t), int(rng.uniform(-0.1, 0.9) * t)))

    # quem fica na frente: na prateleira, quem está mais embaixo; senão, ordem sorteada
    if layout == 'prateleira':
        itens.sort(key=lambda it: it[3] + it[1].shape[0])
    else:
        rng.shuffle(itens)

    # máscaras no tamanho da cena, para medir o quanto de cada produto fica visível
    def mascara(p, x, y):
        m = np.zeros((t, t), np.float32)
        h, w = p.shape[:2]
        x1, y1, x2, y2 = max(0, x), max(0, y), min(t, x + w), min(t, y + h)
        if x2 <= x1 or y2 <= y1:
            return m, (p[:, :, 3] > 127).sum()
        m[y1:y2, x1:x2] = p[y1 - y:y2 - y, x1 - x:x2 - x, 3] / 255.0
        return m, (p[:, :, 3] > 127).sum()

    while True:
        mascaras = [mascara(p, x, y) for _, p, x, y in itens]
        topo = np.full((t, t), -1, np.int32)
        for i, (m, _) in enumerate(mascaras):
            topo[m > 0.5] = i
        retirar = None
        for i, (cid, *_r) in enumerate(itens):
            if cid < 0:
                continue
            total = mascaras[i][1]
            visivel = (topo == i).sum()
            if total == 0 or visivel / total < VISIVEL_MIN:
                retirar = i
                break
        if retirar is None:
            break
        itens.pop(retirar)

    # desenha: sombra + produto, de trás para frente
    img = fundo.astype(np.float32)
    luz = rng.uniform(-0.3, 0.3, 2)
    for (cid, p, x, y), (m, _) in zip(itens, mascaras):
        if m.max() == 0:
            continue
        h, w = p.shape[:2]
        sig = max(2.0, h * 0.04)
        dx, dy = int(luz[0] * w * 0.15), int(abs(luz[1]) * h * 0.08 + 3)
        pad = int(3 * sig) + abs(dx) + abs(dy) + 2
        r1, r2 = max(0, y - pad), min(t, y + h + pad)   # região da sombra
        c1, c2 = max(0, x - pad), min(t, x + w + pad)
        som = cv2.GaussianBlur(m[r1:r2, c1:c2], (0, 0), sig)
        som = np.roll(np.roll(som, dy, 0), dx, 1)
        img[r1:r2, c1:c2] *= 1 - som[..., None] * rng.uniform(0.25, 0.45)
        x1, y1, x2, y2 = max(0, x), max(0, y), min(t, x + w), min(t, y + h)
        a = m[y1:y2, x1:x2, None]
        img[y1:y2, x1:x2] = img[y1:y2, x1:x2] * (1 - a) + p[y1 - y:y2 - y, x1 - x:x2 - x, :3].astype(np.float32) * a

    caixas = []
    for i, (cid, *_r) in enumerate(itens):
        if cid < 0:
            continue
        ys, xs = np.nonzero(topo == i)
        if len(xs) < 30:
            continue
        caixas.append((cid, xs.min(), ys.min(), xs.max() + 1, ys.max() + 1))

    # câmera: iluminação geral, desfoque, ruído, compressão
    img = img * rng.uniform(0.7, 1.25) + rng.uniform(-20, 20)
    gama = rng.uniform(0.8, 1.25)
    img = 255 * (np.clip(img, 0, 255) / 255) ** gama
    if rng.random() < 0.2:
        img = cv2.GaussianBlur(img, (0, 0), rng.uniform(0.6, 1.8))
    if rng.random() < 0.15:  # tremido
        k = int(rng.integers(5, 13))
        ker = np.zeros((k, k), np.float32)
        ker[k // 2, :] = 1 / k
        ker = cv2.warpAffine(ker, cv2.getRotationMatrix2D((k / 2, k / 2), rng.uniform(0, 180), 1), (k, k))
        img = cv2.filter2D(img, -1, ker / max(ker.sum(), 1e-6))
    if rng.random() < 0.3:
        img += rng.normal(0, rng.uniform(3, 10), img.shape)
    img = np.clip(img, 0, 255).astype(np.uint8)
    q = int(rng.integers(55, 96))
    img = cv2.imdecode(cv2.imencode('.jpg', img, [cv2.IMWRITE_JPEG_QUALITY, q])[1], cv2.IMREAD_COLOR)
    return img, caixas, layout


def linhas_yolo(caixas, t):
    return '\n'.join(f'{c} {(x1 + x2) / 2 / t:.6f} {(y1 + y2) / 2 / t:.6f} {(x2 - x1) / t:.6f} {(y2 - y1) / t:.6f}' for c, x1, y1, x2, y2 in caixas)


def desenhar(img, caixas, nomes):
    out = img.copy()
    for c, x1, y1, x2, y2 in caixas:
        cor = tuple(int(v) for v in np.random.default_rng(c + 3).integers(60, 255, 3))
        cv2.rectangle(out, (int(x1), int(y1)), (int(x2), int(y2)), cor, 2)
        cv2.putText(out, nomes[c], (int(x1) + 2, max(12, int(y1) - 4)), cv2.FONT_HERSHEY_SIMPLEX, 0.45, cor, 1, cv2.LINE_AA)
    return out


# ---------------------------------------------------------------- principal
def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--recortes', default=str(AQUI / 'recortes'))
    ap.add_argument('--fundos', default=str(AQUI / 'fundos'))
    ap.add_argument('--distratores', default=str(AQUI / 'distratores'))
    ap.add_argument('--saida', default=str(AQUI / 'saida' / 'dataset_yolo'))
    ap.add_argument('--treino', type=int, default=3000, help='nº de cenas de treino')
    ap.add_argument('--val', type=int, default=600)
    ap.add_argument('--teste', type=int, default=600)
    ap.add_argument('--tamanho', type=int, default=640)
    ap.add_argument('--min-produtos', type=int, default=1)
    ap.add_argument('--max-produtos', type=int, default=8)
    ap.add_argument('--seed', type=int, default=42)
    args = ap.parse_args()

    t, semente = args.tamanho, args.seed
    pasta_rec = Path(args.recortes)
    nomes = sorted(p.name for p in pasta_rec.iterdir() if p.is_dir() and any(p.glob('*.png'))) if pasta_rec.exists() else []
    if not nomes:
        print('Nenhum recorte encontrado. Rode antes: python recortar.py')
        return

    # divide as FOTOS (não as cenas) entre treino/val/teste
    recortes = {p: {} for p in ('train', 'val', 'test')}  # parte -> classe -> [(arquivo, rgba)]
    divisao = {}
    for cid, nome in enumerate(nomes):
        arquivos = sorted((pasta_rec / nome).glob('*.png'))
        partes = dividir(arquivos, lambda a: f'{nome}/{a.stem}', semente)
        divisao[nome] = {p: [a.stem for a in l] for p, l in partes.items()}
        for p, lista in partes.items():
            recortes[p][cid] = [(a, ler(a)) for a in lista]
        if len(arquivos) < 10:
            print(f'⚠ {nome}: só {len(arquivos)} recortes. O ideal são 30 a 40 fotos por produto.')

    fundos_arq = sorted(f for f in Path(args.fundos).glob('*') if f.suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp')) if Path(args.fundos).exists() else []
    fundos = dividir(fundos_arq, lambda f: 'fundo/' + f.name, semente)
    fundos = {p: [ler(f, cv2.IMREAD_COLOR) for f in l] for p, l in fundos.items()}
    distr_arq = sorted(Path(args.distratores).rglob('*.png')) if Path(args.distratores).exists() else []
    distr = dividir(distr_arq, lambda f: 'distr/' + f.name, semente)
    distr = {p: [ler(f) for f in l] for p, l in distr.items()}

    saida = Path(args.saida)
    if saida.exists():
        shutil.rmtree(saida)
    for p in ('train', 'val', 'test', 'test_real'):
        (saida / 'images' / p).mkdir(parents=True)
        (saida / 'labels' / p).mkdir(parents=True)

    stats = {'classes': nomes, 'seed': semente, 'tamanho': t, 'partes': {}}
    previas = []
    for parte, qtd in (('train', args.treino), ('val', args.val), ('test', args.teste)):
        rng = np.random.default_rng([semente, ['train', 'val', 'test'].index(parte)])
        disponiveis = {c: l for c, l in recortes[parte].items() if l}
        if not disponiveis:
            print(f'⚠ parte "{parte}" sem recortes - tire mais fotos.')
            continue
        cont = {n: 0 for n in nomes}
        banco = []
        layouts = {}
        n_caixas = 0
        for k in range(qtd):
            n = int(rng.integers(args.min_produtos, args.max_produtos + 1))
            classes = list(disponiveis)
            objetos = []
            for _ in range(n):
                c = classes[int(rng.integers(len(classes)))]
                lista = disponiveis[c]
                objetos.append((c, lista[int(rng.integers(len(lista)))][1]))
            usar_foto = fundos[parte] and rng.random() < 0.7
            if usar_foto:
                fundo = fundo_de_foto(fundos[parte][int(rng.integers(len(fundos[parte])))], rng, t)
            else:  # banco de fundos desenhados, reaproveitados com giro/espelho/luz diferentes
                if len(banco) < min(250, qtd):
                    banco.append(fundo_procedural(rng, t))
                fundo = np.rot90(banco[int(rng.integers(len(banco)))], int(rng.integers(4)))
                fundo = fundo[:, ::-1] if rng.random() < 0.5 else fundo
                fundo = np.clip(fundo.astype(np.int16) + rng.integers(-25, 26, 3), 0, 255).astype(np.uint8)
            img, caixas, layout = montar_cena(rng, t, fundo, objetos, distr[parte])
            nome_arq = f'{parte}_{k:05d}'
            salvar(saida / 'images' / parte / f'{nome_arq}.jpg', img)
            (saida / 'labels' / parte / f'{nome_arq}.txt').write_text(linhas_yolo(caixas, t), encoding='utf-8')
            for c, *_r in caixas:
                cont[nomes[c]] += 1
            n_caixas += len(caixas)
            layouts[layout] = layouts.get(layout, 0) + 1
            if parte == 'train' and len(previas) < 12:
                previas.append(desenhar(img, caixas, nomes))
            if (k + 1) % 250 == 0:
                print(f'  {parte}: {k + 1}/{qtd} cenas')
        stats['partes'][parte] = {'cenas': qtd, 'caixas': n_caixas, 'caixas_por_classe': cont, 'layouts': layouts,
                                  'fotos_de_origem': {nomes[c]: len(l) for c, l in recortes[parte].items()},
                                  'fundos_reais': len(fundos[parte])}
        print(f'{parte}: {qtd} cenas, {n_caixas} produtos marcados')

    # teste com FOTOS REAIS que nunca entraram no treino (a caixa vem do recorte do passo 1)
    n_real = 0
    for cid, lista in recortes['test'].items():
        for arq, _ in lista:
            info_arq = arq.with_suffix('.json')
            if not info_arq.exists():
                continue
            info = json.loads(info_arq.read_text(encoding='utf-8'))
            foto = ler(Path(info['foto_original']), cv2.IMREAD_COLOR)
            if foto is None:
                continue
            e = min(1.0, 1600 / max(foto.shape[:2]))   # mesma redução do passo 1
            if e < 1:
                foto = cv2.resize(foto, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
            if (foto.shape[1], foto.shape[0]) != (info['largura'], info['altura']):
                continue
            x, y, w, h = info['caixa']
            W, H = info['largura'], info['altura']
            nome_arq = f'real_{nomes[cid]}_{arq.stem}'
            salvar(saida / 'images' / 'test_real' / f'{nome_arq}.jpg', foto)
            (saida / 'labels' / 'test_real' / f'{nome_arq}.txt').write_text(
                f'{cid} {(x + w / 2) / W:.6f} {(y + h / 2) / H:.6f} {w / W:.6f} {h / H:.6f}', encoding='utf-8')
            n_real += 1
    stats['partes']['test_real'] = {'fotos': n_real}
    print(f'test_real: {n_real} fotos reais (nunca usadas no treino)')

    nomes_yaml = '\n'.join(f'  {i}: {n}' for i, n in enumerate(nomes))
    (saida / 'data.yaml').write_text(f'# Dataset sintético SmartStock Vision (seed {semente})\n# caminhos relativos a esta pasta\ntrain: images/train\nval: images/val\ntest: images/test\nnames:\n{nomes_yaml}\n', encoding='utf-8')
    (saida / 'data_teste_real.yaml').write_text(f'# Avaliação só com fotos reais nunca vistas no treino\ntrain: images/train\nval: images/test_real\ntest: images/test_real\nnames:\n{nomes_yaml}\n', encoding='utf-8')
    (saida / 'divisao.json').write_text(json.dumps(divisao, ensure_ascii=False, indent=1), encoding='utf-8')
    (saida / 'estatisticas.json').write_text(json.dumps(stats, ensure_ascii=False, indent=1), encoding='utf-8')
    if previas:
        linhas = [np.hstack(previas[i:i + 4]) for i in range(0, len(previas) - len(previas) % 4 or len(previas), 4) if len(previas[i:i + 4]) == 4]
        if linhas:
            grade = np.vstack(linhas)
            e = 1600 / grade.shape[1]
            salvar(saida.parent / 'previa.jpg', cv2.resize(grade, None, fx=e, fy=e, interpolation=cv2.INTER_AREA), 85)
    print(f'\nPronto: {saida}')
    print(f'Veja {saida.parent / "previa.jpg"} para conferir as caixas.')


if __name__ == '__main__':
    main()
