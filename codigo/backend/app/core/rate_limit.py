"""Limitador de tentativas por IP - protege login/cadastro contra forca bruta.
Em memoria (sem Redis): suficiente porque hoje roda numa unica instancia
gratuita; reinicia a cada deploy/restart, o que e aceitavel pro objetivo (frear
uma tentativa automatizada rapida, nao substituir um limitador de producao
compartilhado entre varias instancias)."""

from __future__ import annotations

import time
from collections import defaultdict
from collections.abc import Callable

from fastapi import HTTPException, Request, status

_tentativas: dict[str, list[float]] = defaultdict(list)


def limitar_tentativas(max_por_minuto: int = 5) -> Callable[[Request], None]:
    def dependencia(request: Request) -> None:
        agora = time.monotonic()
        origem = request.client.host if request.client else "desconhecido"
        chave = f"{request.url.path}:{origem}"
        janela = _tentativas[chave]
        while janela and agora - janela[0] > 60:
            janela.pop(0)
        if len(janela) >= max_por_minuto:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Muitas tentativas em pouco tempo - aguarde um minuto e tente de novo.",
            )
        janela.append(agora)

    return dependencia


def resetar_para_testes() -> None:
    """Uso exclusivo dos testes automatizados - limpa o estado entre um teste e
    outro, ja que _tentativas e compartilhado (nivel de modulo) durante todo o
    processo do pytest, nao por requisicao."""
    _tentativas.clear()
