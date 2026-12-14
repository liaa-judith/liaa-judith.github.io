"""
Passo 1 - Recorta os produtos das fotos (tira o fundo).

Entrada:  fotos/<produto>/*.jpg     (fotos do celular, produto sobre fundo liso)
Saída:    recortes/<produto>/*.png  (produto recortado, fundo transparente)
          recortes/<produto>/*.json (caixa do produto na foto original - usada no teste com fotos reais)
          recortes/revisar_<produto>.jpg  (folha para conferir os recortes de olho)
          recortes/relatorio.txt    (fotos recusadas e por quê)

Rodar:
    python recortar.py
    python recortar.py --rembg      # opcional: usa a IA "rembg" para tirar o fundo (pip install rembg)

Sem --rembg, o fundo é tirado pela cor: por isso a foto precisa de fundo LISO e de cor diferente do produto.
"""
import argparse
import json
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
EXTENSOES = {'.jpg', '.jpeg', '.png', '.webp', '.bmp'}
LADO_MAX = 1600          # reduz fotos grandes do celular para processar rápido
LADO_RECORTE = 800       # tamanho máximo do recorte salvo


def ler_imagem(caminho: Path):
    dados = np.fromfile(str(caminho), dtype=np.uint8)  # funciona com acentos no caminho (Windows)
    img = cv2.imdecode(dados, cv2.IMREAD_COLOR)
    if img is None:
        return None
    escala = LADO_MAX / max(img.shape[:2])
    if escala < 1:
        img = cv2.resize(img, None, fx=escala, fy=escala, interpolation=cv2.INTER_AREA)
    return img


def salvar_imagem(caminho: Path, img, qualidade=92):
    ext = caminho.suffix.lower()
    params = [cv2.IMWRITE_JPEG_QUALITY, qualidade] if ext in ('.jpg', '.jpeg') else []
    ok, buf = cv2.imencode(ext, img, params)
    if not ok:
        raise RuntimeError(f'não consegui salvar {caminho}')
    buf.tofile(str(caminho))


def mascara_por_cor(img):
    """Separa o produto do fundo liso: a cor do fundo é estimada pela borda da foto."""
    h, w = img.shape[:2]
    lab = cv2.cvtColor(cv2.GaussianBlur(img, (5, 5), 0), cv2.COLOR_BGR2LAB).astype(np.float32)
    b = max(4, min(h, w) // 40)
    borda = np.concatenate([lab[:b].reshape(-1, 3), lab[-b:].reshape(-1, 3), lab[:, :b].reshape(-1, 3), lab[:, -b:].reshape(-1, 3)])
    fundo = np.median(borda, axis=0)
    # fundos com sombra/degradê: compara cada pixel com a média local da borda mais próxima não é robusto;
    # usamos a distância à mediana + um limiar automático (Otsu).
    dist = np.linalg.norm(lab - fundo, axis=2)
    dist_borda = np.linalg.norm(borda - fundo, axis=1)
    piso = np.percentile(dist_borda, 98) + 4          # o que varia dentro do próprio fundo
    d8 = np.clip(dist * 255.0 / max(dist.max(), 1), 0, 255).astype(np.uint8)
    otsu, _ = cv2.threshold(d8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    limiar = max(piso, otsu * max(dist.max(), 1) / 255.0 * 0.6)
    mascara = (dist > limiar).astype(np.uint8)

    # refina com GrabCut: certo = muito diferente do fundo; provável = perto do limiar
    gc = np.full((h, w), cv2.GC_PR_BGD, np.uint8)
    gc[dist > limiar] = cv2.GC_PR_FGD
    gc[dist > limiar * 2.0] = cv2.GC_FGD
    gc[dist < piso * 0.7] = cv2.GC_BGD
    gc[:b], gc[-b:], gc[:, :b], gc[:, -b:] = cv2.GC_BGD, cv2.GC_BGD, cv2.GC_BGD, cv2.GC_BGD
    if (gc == cv2.GC_FGD).sum() > 50 and (gc == cv2.GC_BGD).sum() > 50:
        try:
            bgd, fgd = np.zeros((1, 65), np.float64), np.zeros((1, 65), np.float64)
            cv2.grabCut(img, gc, None, bgd, fgd, 3, cv2.GC_INIT_WITH_MASK)
            mascara = np.isin(gc, (cv2.GC_FGD, cv2.GC_PR_FGD)).astype(np.uint8)
        except cv2.error:
            pass
    return mascara


def mascara_por_rembg(img):
    from rembg import remove  # opcional
    rgba = remove(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
    return (np.asarray(rgba)[:, :, 3] > 127).astype(np.uint8)


def limpar_mascara(m):
    """Fica só com o maior objeto, fecha buracos (rótulo branco em fundo branco etc.)."""
    k = max(3, min(m.shape) // 200) | 1
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k)))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k * 3, k * 3)))
    contornos, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contornos:
        return None
    maior = max(contornos, key=cv2.contourArea)
    # Uma faixa da mesma cor do fundo (ex.: rótulo branco em fundo branco) parte o produto em
    # pedaços. Pedaços grandes e próximos do maior são juntados pelo contorno externo (casco convexo).
    x, y, w, h = cv2.boundingRect(maior)
    folga = 0.6 * max(w, h)   # cada foto tem um produto só, então pode juntar com folga
    pedacos = [maior]
    for c in contornos:
        if c is maior or cv2.contourArea(c) < 0.08 * cv2.contourArea(maior):
            continue
        cx, cy, cw, ch = cv2.boundingRect(c)
        if cx < x + w + folga and cx + cw > x - folga and cy < y + h + folga and cy + ch > y - folga:
            pedacos.append(c)
    final = np.zeros_like(m)
    if len(pedacos) > 1:
        cv2.fillConvexPoly(final, cv2.convexHull(np.vstack(pedacos)), 1)
    else:
        cv2.drawContours(final, [maior], -1, 1, thickness=cv2.FILLED)
    return final


def problemas(m):
    h, w = m.shape
    area = m.mean()
    if area < 0.03:
        return 'produto muito pequeno ou não encontrado (chegue mais perto / use fundo de outra cor)'
    if area > 0.85:
        return 'produto ocupa a foto toda ou o fundo não foi separado (afaste um pouco / fundo liso)'
    toques = sum([m[0].any(), m[-1].any(), m[:, 0].any(), m[:, -1].any()])
    if toques >= 2:
        return 'produto encostando na borda da foto (deixe uma margem em volta)'
    return None


def folha_revisao(recortes, titulo):
    """Monta uma folha com os recortes sobre xadrez, para conferir de olho."""
    if not recortes:
        return None
    t, col = 160, 8
    lin = (len(recortes) + col - 1) // col
    folha = np.full((lin * (t + 22) + 40, col * t, 3), 255, np.uint8)
    cv2.putText(folha, titulo, (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (40, 40, 40), 2)
    xadrez = (np.indices((t, t)).sum(axis=0) // 16 % 2 * 40 + 200).astype(np.uint8)
    xadrez = cv2.merge([xadrez] * 3)
    for i, (nome, rgba) in enumerate(recortes):
        h, w = rgba.shape[:2]
        e = (t - 8) / max(h, w)
        p = cv2.resize(rgba, (max(1, int(w * e)), max(1, int(h * e))), interpolation=cv2.INTER_AREA)
        cel = xadrez.copy()
        y0, x0 = (t - p.shape[0]) // 2, (t - p.shape[1]) // 2
        a = p[:, :, 3:4] / 255.0
        cel[y0:y0 + p.shape[0], x0:x0 + p.shape[1]] = (p[:, :, :3] * a + cel[y0:y0 + p.shape[0], x0:x0 + p.shape[1]] * (1 - a)).astype(np.uint8)
        r, c = divmod(i, col)
        folha[40 + r * (t + 22):40 + r * (t + 22) + t, c * t:(c + 1) * t] = cel
        cv2.putText(folha, nome[:22], (c * t + 4, 40 + r * (t + 22) + t + 15), cv2.FONT_HERSHEY_SIMPLEX, 0.38, (60, 60, 60), 1)
    return folha


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--fotos', default=str(AQUI / 'fotos'))
    ap.add_argument('--saida', default=str(AQUI / 'recortes'))
    ap.add_argument('--rembg', action='store_true', help='usa a biblioteca rembg (IA) para tirar o fundo')
    args = ap.parse_args()

    pasta_fotos, pasta_saida = Path(args.fotos), Path(args.saida)
    produtos = sorted(p for p in pasta_fotos.iterdir() if p.is_dir()) if pasta_fotos.exists() else []
    if not produtos:
        print(f'Nenhuma pasta de produto em {pasta_fotos}. Crie fotos/<nome_do_produto>/ e coloque as fotos lá.')
        return
    pasta_saida.mkdir(parents=True, exist_ok=True)
    relatorio = []
    for prod in produtos:
        destino = pasta_saida / prod.name
        destino.mkdir(exist_ok=True)
        fotos = sorted(f for f in prod.iterdir() if f.suffix.lower() in EXTENSOES)
        bons, recusadas = [], 0
        for f in fotos:
            img = ler_imagem(f)
            if img is None:
                relatorio.append(f'{prod.name}/{f.name}: arquivo não abriu'); recusadas += 1; continue
            m = mascara_por_rembg(img) if args.rembg else mascara_por_cor(img)
            m = limpar_mascara(m)
            erro = 'produto não encontrado' if m is None else problemas(m)
            if erro:
                relatorio.append(f'{prod.name}/{f.name}: {erro}'); recusadas += 1; continue
            x, y, w, h = cv2.boundingRect(m)
            alfa = cv2.GaussianBlur((m * 255).astype(np.uint8), (3, 3), 0)  # borda suave
            rgba = np.dstack([img, alfa])[y:y + h, x:x + w]
            e = LADO_RECORTE / max(w, h)
            if e < 1:
                rgba = cv2.resize(rgba, None, fx=e, fy=e, interpolation=cv2.INTER_AREA)
            salvar_imagem(destino / (f.stem + '.png'), rgba)
            (destino / (f.stem + '.json')).write_text(json.dumps({
                'foto_original': str(f.resolve()), 'largura': img.shape[1], 'altura': img.shape[0], 'caixa': [x, y, w, h]
            }), encoding='utf-8')
            bons.append((f.stem, rgba))
        folha = folha_revisao(bons, f'{prod.name}: {len(bons)} recortes')
        if folha is not None:
            salvar_imagem(pasta_saida / f'revisar_{prod.name}.jpg', folha, 85)
        print(f'{prod.name}: {len(bons)} recortes ok, {recusadas} recusada(s)')
    (pasta_saida / 'relatorio.txt').write_text('\n'.join(relatorio) or 'Nenhuma foto recusada.', encoding='utf-8')
    print(f'\nConfira as folhas "revisar_*.jpg" em {pasta_saida}.')
    print('Se algum recorte ficou ruim, apague o .png dele (e o .json) antes do passo 2.')
    if relatorio:
        print(f'{len(relatorio)} foto(s) recusada(s) - motivos em {pasta_saida / "relatorio.txt"}')


if __name__ == '__main__':
    main()
