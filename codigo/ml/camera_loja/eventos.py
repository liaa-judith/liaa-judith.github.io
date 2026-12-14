"""Transforma "quantos produtos a camera ve na prateleira" em eventos de
RETIRADA e DEVOLUCAO (a base do "pegou, levou").

A ideia e a mesma do mercado autonomo: a camera nao precisa seguir a mao de
ninguem. Basta olhar a prateleira e contar. Se o que estava la diminuiu de forma
estavel, alguem pegou; se aumentou, alguem devolveu.

Dois cuidados para nao inventar compra:
  1. Estabilidade: a contagem precisa se repetir por `frames_estaveis` quadros
     seguidos antes de virar evento. A mao na frente do produto, um reflexo ou uma
     falha da IA por 1 ou 2 quadros nao geram nada.
  2. Sem falso "devolveu": so conta devolucao ate o que ja foi retirado nesta
     compra (o servidor tambem confere isso).

Este arquivo nao depende de camera nem de IA: recebe so as contagens por classe,
por isso e testavel sem nenhum produto (ver test_eventos.py).
"""

from __future__ import annotations

from collections import Counter, deque
from dataclasses import dataclass


@dataclass(frozen=True)
class Evento:
    classe: str
    tipo: str  # "RETIRADA" ou "DEVOLUCAO"
    quantidade: int


class RastreadorDePrateleira:
    def __init__(self, frames_estaveis: int = 8, janela: int = 12) -> None:
        if frames_estaveis < 1 or janela < frames_estaveis:
            raise ValueError("A janela precisa ser maior ou igual a frames_estaveis (e ambos >= 1).")
        self.frames_estaveis = frames_estaveis
        self._recentes: dict[str, deque[int]] = {}
        self._janela = janela
        self.confirmado: dict[str, int] = {}  # ultima contagem estavel por classe
        self.retirado_na_sessao: Counter[str] = Counter()

    def calibrar(self, contagens: dict[str, int]) -> None:
        """Define o estado inicial da prateleira (antes de o cliente chegar)."""
        self.confirmado = dict(contagens)
        self._recentes = {c: deque([n], maxlen=self._janela) for c, n in contagens.items()}

    def processar(self, contagens: dict[str, int]) -> list[Evento]:
        """Recebe a contagem de UM quadro e devolve os eventos confirmados (se houver)."""
        eventos: list[Evento] = []
        for classe in set(contagens) | set(self.confirmado):
            n = contagens.get(classe, 0)
            historico = self._recentes.setdefault(classe, deque(maxlen=self._janela))
            historico.append(n)
            if classe not in self.confirmado:
                # Classe que apareceu depois da calibracao: so passa a valer quando estabilizar.
                if self._estavel(historico):
                    self.confirmado[classe] = historico[-1]
                continue
            if not self._estavel(historico):
                continue
            atual = historico[-1]
            delta = atual - self.confirmado[classe]
            if delta == 0:
                continue
            self.confirmado[classe] = atual
            if delta < 0:
                self.retirado_na_sessao[classe] += -delta
                eventos.append(Evento(classe, "RETIRADA", -delta))
            else:
                devolvidos = min(delta, self.retirado_na_sessao[classe])
                if devolvidos > 0:
                    self.retirado_na_sessao[classe] -= devolvidos
                    eventos.append(Evento(classe, "DEVOLUCAO", devolvidos))
                # O que sobrou (delta > devolvidos) e produto novo reposto na prateleira: nao e do cliente.
        return eventos

    def _estavel(self, historico: deque[int]) -> bool:
        ultimos = list(historico)[-self.frames_estaveis:]
        return len(ultimos) >= self.frames_estaveis and len(set(ultimos)) == 1
