"""Reconhecimento de produto por foto — comparação de histograma de cor, NAO
é um modelo de IA treinado. Isso e uma primeira etapa realista do Marco 1:
so temos uma foto de referencia por produto (sem varias fotos de prateleira
real, anguladas, com oclusao), entao um modelo treinado do zero nao daria
resultado confiavel ainda. Comparar a "impressao digital de cor" de cada
produto e leve, nao precisa de GPU nem de muita memoria - roda em qualquer
plano do Render, inclusive o gratuito.
"""

from __future__ import annotations

import base64
import io

import numpy as np
from PIL import Image

TAMANHO_NORMALIZADO = (128, 128)
FATIAS_MATIZ = 16
FATIAS_SATURACAO = 8


def _decodificar_base64(imagem_base64: str) -> Image.Image:
    dados = base64.b64decode(imagem_base64.split(",")[-1])
    return Image.open(io.BytesIO(dados)).convert("RGB")


def calcular_histograma(imagem_base64: str) -> list[float]:
    """Histograma de matiz (H) e saturacao (S) em HSV, ignorando o brilho (V)
    de proposito - assim a comparacao fica mais robusta a diferencas de
    iluminacao entre a foto de referencia (catalogo, fundo branco) e a foto
    tirada de verdade na loja."""
    imagem = _decodificar_base64(imagem_base64).resize(TAMANHO_NORMALIZADO)
    hsv = np.asarray(imagem.convert("HSV"), dtype=np.float32)
    matiz, saturacao = hsv[:, :, 0], hsv[:, :, 1]

    histograma, _, _ = np.histogram2d(
        matiz.flatten(), saturacao.flatten(),
        bins=[FATIAS_MATIZ, FATIAS_SATURACAO], range=[[0, 256], [0, 256]],
    )
    histograma = histograma.flatten()
    soma = histograma.sum()
    if soma > 0:
        histograma = histograma / soma
    return histograma.tolist()


def comparar_histogramas(h1: list[float], h2: list[float]) -> float:
    """Similaridade de cosseno: 1.0 = identico, 0.0 = totalmente diferente."""
    v1, v2 = np.array(h1), np.array(h2)
    norma = float(np.linalg.norm(v1) * np.linalg.norm(v2))
    if norma == 0:
        return 0.0
    return float(np.dot(v1, v2) / norma)
