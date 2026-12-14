"""Testes da ligacao classe do modelo -> produto cadastrado (sem camera, sem servidor)."""

from __future__ import annotations

from camera_loja import mapear_classes_para_produtos

PRODUTOS = [
    {"id": 1, "nome": "Coca-Cola Lata 350ml"},
    {"id": 2, "nome": "Biscoito Oreo 90g"},
    {"id": 3, "nome": "Fandangos 90g"},
    {"id": 4, "nome": "Água mineral 500ml"},
    {"id": 5, "nome": "Amendoim japonês"},
]


def test_liga_pelo_nome_mesmo_com_acento_e_hifen():
    classes = ["coca_cola_lata", "biscoito_oreo", "fandangos_90g", "agua_mineral_500ml", "amendoim_japones"]
    assert mapear_classes_para_produtos(classes, PRODUTOS) == {
        "coca_cola_lata": 1, "biscoito_oreo": 2, "fandangos_90g": 3, "agua_mineral_500ml": 4, "amendoim_japones": 5,
    }


def test_empate_nao_chuta():
    produtos = [{"id": 1, "nome": "Refrigerante lata 350ml"}, {"id": 2, "nome": "Energético lata 250ml"}]
    assert mapear_classes_para_produtos(["suco_lata"], produtos) == {}


def test_classe_sem_produto_correspondente_fica_de_fora():
    assert mapear_classes_para_produtos(["pastel_queijo"], PRODUTOS) == {}
