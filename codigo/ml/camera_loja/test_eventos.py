"""Testes da logica "pegou, levou" com contagens simuladas (nao precisa de camera nem de produtos)."""

from __future__ import annotations

from eventos import Evento, RastreadorDePrateleira


def rodar(rastreador, quadros):
    """Alimenta o rastreador quadro a quadro e junta todos os eventos."""
    saida = []
    for contagens in quadros:
        saida.extend(rastreador.processar(contagens))
    return saida


def novo(**kw):
    r = RastreadorDePrateleira(frames_estaveis=kw.get("frames_estaveis", 5), janela=kw.get("janela", 8))
    r.calibrar({"coca": 4, "oreo": 3})
    return r


def test_prateleira_parada_nao_gera_evento():
    assert rodar(novo(), [{"coca": 4, "oreo": 3}] * 30) == []


def test_retirada_estavel_vira_evento():
    eventos = rodar(novo(), [{"coca": 4, "oreo": 3}] * 5 + [{"coca": 3, "oreo": 3}] * 10)
    assert eventos == [Evento("coca", "RETIRADA", 1)]


def test_mao_na_frente_por_poucos_quadros_nao_conta():
    # A contagem cai por 3 quadros (mao tapando) e volta: nao foi retirada.
    quadros = [{"coca": 4, "oreo": 3}] * 6 + [{"coca": 2, "oreo": 3}] * 3 + [{"coca": 4, "oreo": 3}] * 10
    assert rodar(novo(), quadros) == []


def test_flicker_da_ia_nao_conta():
    quadros = [{"coca": 4 if i % 2 else 3, "oreo": 3} for i in range(40)]
    assert rodar(novo(), quadros) == []


def test_pegou_dois_de_uma_vez():
    eventos = rodar(novo(), [{"coca": 2, "oreo": 3}] * 10)
    assert eventos == [Evento("coca", "RETIRADA", 2)]


def test_pegou_e_devolveu():
    quadros = [{"coca": 3, "oreo": 3}] * 8 + [{"coca": 4, "oreo": 3}] * 8
    assert rodar(novo(), quadros) == [Evento("coca", "RETIRADA", 1), Evento("coca", "DEVOLUCAO", 1)]


def test_produtos_diferentes_ao_mesmo_tempo():
    eventos = rodar(novo(), [{"coca": 3, "oreo": 2}] * 10)
    assert sorted(eventos, key=lambda e: e.classe) == [Evento("coca", "RETIRADA", 1), Evento("oreo", "RETIRADA", 1)]


def test_reposicao_do_lojista_nao_vira_devolucao_do_cliente():
    # Ninguem retirou nada e a contagem sobe (lojista repondo): nao e devolucao de cliente.
    assert rodar(novo(), [{"coca": 7, "oreo": 3}] * 10) == []


def test_devolucao_nao_passa_do_que_foi_retirado():
    quadros = [{"coca": 3, "oreo": 3}] * 8 + [{"coca": 6, "oreo": 3}] * 8  # pegou 1, voltaram 3
    assert rodar(novo(), quadros) == [Evento("coca", "RETIRADA", 1), Evento("coca", "DEVOLUCAO", 1)]


def test_produto_que_some_da_imagem_conta_como_zero():
    eventos = rodar(novo(), [{"oreo": 3}] * 10)  # a classe "coca" nem aparece mais
    assert eventos == [Evento("coca", "RETIRADA", 4)]


def test_configuracao_invalida():
    import pytest
    with pytest.raises(ValueError):
        RastreadorDePrateleira(frames_estaveis=10, janela=5)
