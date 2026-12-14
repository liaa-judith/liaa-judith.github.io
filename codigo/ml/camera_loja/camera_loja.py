"""Camera da loja: olha a prateleira, conta os produtos com o modelo YOLO e manda
"retirou" / "devolveu" para a cesta virtual do cliente (o "pegou, levou").

Exemplos (dentro da pasta ml/camera_loja):

  # 1) Ensaio com a webcam, sem servidor: so mostra o que ela entenderia
  python camera_loja.py --fonte 0 --ensaio --mostrar

  # 2) Ensaio com uma pasta de fotos (cada foto vira um instante da prateleira)
  python camera_loja.py --fonte ../dataset_sintetico/fotos_loja/coca --ensaio

  # 3) De verdade: ligado a uma compra aberta (codigo que o cliente ve no celular)
  python camera_loja.py --fonte 0 --codigo SS-ABC123 --email operador@... --senha ...

A senha tambem pode vir das variaveis SSV_EMAIL e SSV_SENHA (nao precisa digitar no comando).
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import unicodedata
import uuid
from pathlib import Path
from typing import Iterator

from eventos import Evento, RastreadorDePrateleira

EXTENSOES_FOTO = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}
MODELO_PADRAO = Path(__file__).resolve().parent.parent / "dataset_sintetico" / "saida" / "modelo_colab_best.pt"


# ---------------------------------------------------------------- produtos


def _tokens(texto: str) -> set[str]:
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    limpo = "".join(c if c.isalnum() else " " for c in sem_acento.lower())
    return {t for t in limpo.split() if len(t) > 2 and not t.isdigit()}


def mapear_classes_para_produtos(classes: list[str], produtos: list[dict]) -> dict[str, int]:
    """Liga "coca_cola_lata" ao produto "Coca-Cola Lata 350ml" pelas palavras em comum.
    Se duas opcoes empatam, nao chuta: deixa sem ligacao e avisa (use --mapa)."""
    mapa: dict[str, int] = {}
    for classe in classes:
        tk = _tokens(classe)
        pontuacao = sorted(((len(tk & _tokens(p["nome"])), p["id"]) for p in produtos), reverse=True)
        if pontuacao and pontuacao[0][0] > 0 and (len(pontuacao) == 1 or pontuacao[0][0] > pontuacao[1][0]):
            mapa[classe] = pontuacao[0][1]
    return mapa


# ---------------------------------------------------------------- servidor


class ClienteApi:
    def __init__(self, url: str, email: str, senha: str) -> None:
        import requests

        self._r = requests
        self.url = url.rstrip("/")
        resp = requests.post(f"{self.url}/api/v1/auth/login", json={"email": email, "senha": senha}, timeout=15)
        if resp.status_code != 200:
            sys.exit("Login recusado pela API. Confira e-mail e senha.")
        self._h = {"Authorization": f"Bearer {resp.json()['access_token']}"}

    def produtos(self) -> list[dict]:
        resp = self._r.get(f"{self.url}/api/v1/products", headers=self._h, timeout=15)
        resp.raise_for_status()
        return resp.json()

    def sessao_id(self, codigo: str) -> int:
        resp = self._r.get(f"{self.url}/api/v1/sessions?apenas_em_andamento=true", headers=self._h, timeout=15)
        resp.raise_for_status()
        for s in resp.json():
            if s["codigo"] == codigo.strip().upper():
                return s["id"]
        sys.exit(f"Compra {codigo} nao encontrada (ou ja encerrada).")

    def enviar(self, sessao_id: int, produto_id: int, evento: Evento) -> bool:
        resp = self._r.post(
            f"{self.url}/api/v1/sessions/{sessao_id}/detect", headers=self._h, timeout=15,
            json={
                "produto_id": produto_id, "quantidade": evento.quantidade, "tipo": evento.tipo,
                "fonte": "CAMERA_REAL", "chave_idempotencia": str(uuid.uuid4()),
            },
        )
        if resp.status_code != 200:
            print(f"   ! a API recusou: {resp.status_code} {resp.text[:140]}")
        return resp.status_code == 200


# ---------------------------------------------------------------- imagens


def quadros(fonte: str, repetir: int) -> Iterator["object"]:
    """Gera quadros (imagens BGR) de uma webcam (numero), de um video ou de uma pasta de fotos."""
    import cv2

    caminho = Path(fonte)
    if caminho.is_dir():
        fotos = sorted(p for p in caminho.iterdir() if p.suffix.lower() in EXTENSOES_FOTO)
        if not fotos:
            sys.exit(f"Nenhuma foto encontrada em {caminho}")
        for foto in fotos:
            imagem = cv2.imread(str(foto))
            if imagem is None:
                continue
            for _ in range(repetir):  # a mesma foto por varios quadros = prateleira parada
                yield imagem
        return
    captura = cv2.VideoCapture(int(fonte) if fonte.isdigit() else str(caminho))
    if not captura.isOpened():
        sys.exit(f"Nao consegui abrir a fonte '{fonte}'. Confira a camera ou o caminho do video.")
    try:
        while True:
            ok, imagem = captura.read()
            if not ok:
                break
            yield imagem
    finally:
        captura.release()


def recortar(imagem, roi: tuple[float, float, float, float] | None):
    if not roi:
        return imagem
    altura, largura = imagem.shape[:2]
    x1, y1, x2, y2 = roi
    return imagem[int(y1 * altura):int(y2 * altura), int(x1 * largura):int(x2 * largura)]


def contar(modelo, imagem, conf: float) -> tuple[dict[str, int], object]:
    resultado = modelo(imagem, conf=conf, verbose=False)[0]
    contagens: dict[str, int] = {}
    for caixa in resultado.boxes:
        nome = resultado.names[int(caixa.cls)]
        contagens[nome] = contagens.get(nome, 0) + 1
    return contagens, resultado


# ---------------------------------------------------------------- principal


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--modelo", default=str(MODELO_PADRAO), help="arquivo .pt treinado (best.pt)")
    p.add_argument("--fonte", default="0", help="0 = webcam, caminho de um video ou de uma pasta de fotos")
    p.add_argument("--roi", help="area da prateleira na imagem, em fracoes: x1,y1,x2,y2 (ex: 0.1,0.2,0.9,0.8)")
    p.add_argument("--conf", type=float, default=0.5, help="confianca minima da IA (0 a 1)")
    p.add_argument("--frames-estaveis", type=int, default=8, help="quadros iguais seguidos para confirmar uma mudanca")
    p.add_argument("--calibracao", type=int, default=15, help="quadros iniciais usados para ver a prateleira cheia")
    p.add_argument("--repetir", type=int, default=10, help="(pasta de fotos) quadros por foto")
    p.add_argument("--ensaio", action="store_true", help="nao fala com o servidor, so imprime os eventos")
    p.add_argument("--mostrar", action="store_true", help="abre uma janela com a imagem e as caixas")
    p.add_argument("--api", default="http://127.0.0.1:8000")
    p.add_argument("--codigo", help="codigo da compra aberta (SS-XXXXXX)")
    p.add_argument("--email", default=os.environ.get("SSV_EMAIL"))
    p.add_argument("--senha", default=os.environ.get("SSV_SENHA"))
    p.add_argument("--mapa", help='JSON classe->produto_id, ex: {"coca_cola_lata": 4}. Sem ele, liga pelo nome.')
    a = p.parse_args()

    from ultralytics import YOLO

    if not Path(a.modelo).exists():
        sys.exit(f"Modelo nao encontrado: {a.modelo}")
    modelo = YOLO(a.modelo)
    classes = list(modelo.names.values())
    print(f"Modelo carregado. Produtos que ele conhece: {', '.join(classes)}")

    roi = tuple(float(x) for x in a.roi.split(",")) if a.roi else None
    if roi and (len(roi) != 4 or not all(0 <= x <= 1 for x in roi) or roi[0] >= roi[2] or roi[1] >= roi[3]):
        sys.exit("--roi invalido: use quatro numeros entre 0 e 1, na ordem x1,y1,x2,y2 (x1<x2, y1<y2).")

    api = sessao = None
    ligacao: dict[str, int] = {}
    if not a.ensaio:
        if not (a.codigo and a.email and a.senha):
            sys.exit("Para ligar na loja informe --codigo, --email e --senha (ou use --ensaio para testar sem servidor).")
        api = ClienteApi(a.api, a.email, a.senha)
        sessao = api.sessao_id(a.codigo)
        ligacao = json.loads(a.mapa) if a.mapa else mapear_classes_para_produtos(classes, api.produtos())
        sem_ligacao = [c for c in classes if c not in ligacao]
        print("Ligacao produto <-> cadastro:", ligacao or "(nenhuma)")
        if sem_ligacao:
            print(f"AVISO: sem produto cadastrado para: {', '.join(sem_ligacao)} (eventos deles serao ignorados; use --mapa).")

    rastreador = RastreadorDePrateleira(frames_estaveis=a.frames_estaveis, janela=max(a.frames_estaveis + 4, 12))
    calibracao: list[dict[str, int]] = []
    total = 0

    import cv2

    for imagem in quadros(a.fonte, a.repetir):
        contagens, resultado = contar(modelo, recortar(imagem, roi), a.conf)

        if len(calibracao) < a.calibracao:
            calibracao.append(contagens)
            if len(calibracao) == a.calibracao:
                inicial = {c: int(statistics.median(q.get(c, 0) for q in calibracao)) for c in classes}
                rastreador.calibrar(inicial)
                print(f"Prateleira calibrada: {inicial}. Pode comecar a pegar produtos.")
        else:
            for evento in rastreador.processar(contagens):
                total += 1
                simbolo = "PEGOU   " if evento.tipo == "RETIRADA" else "DEVOLVEU"
                print(f"[{total:03d}] {simbolo} {evento.quantidade}x {evento.classe}")
                if api and sessao:
                    produto_id = ligacao.get(evento.classe)
                    if produto_id is None:
                        print("      (ignorado: produto sem ligacao com o cadastro)")
                    else:
                        api.enviar(sessao, produto_id, evento)

        if a.mostrar:
            cv2.imshow("Camera da loja (Q para sair)", resultado.plot())
            if cv2.waitKey(1) & 0xFF in (ord("q"), ord("Q")):
                break

    if a.mostrar:
        cv2.destroyAllWindows()
    if len(calibracao) < a.calibracao:
        print(f"A fonte acabou antes da calibracao ({len(calibracao)}/{a.calibracao} quadros). Use mais quadros ou --calibracao menor.")
    print(f"Fim. {total} evento(s) gerado(s).")


if __name__ == "__main__":
    main()
