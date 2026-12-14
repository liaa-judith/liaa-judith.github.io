from __future__ import annotations

from tests.conftest import auth_header, token_para


def _cadastrar_prateleira(client, h, produto_id: int, peso_unitario_g: float, unidades_iniciais: int) -> dict:
    client.patch(f"/api/v1/products/{produto_id}", headers=h, json={"peso_unitario_g": peso_unitario_g})
    r = client.post(
        "/api/v1/shelves", headers=h,
        json={"nome": "Prateleira A1", "produto_id": produto_id, "peso_atual_g": peso_unitario_g * unidades_iniciais},
    )
    assert r.status_code == 201, r.text
    return r.json()


def test_leitura_de_peso_registra_retirada_na_sessao_unica_em_andamento(client, usuario_proprietario, usuario_operador, produto):
    token = token_para(client, "proprietario@teste.com")
    h = auth_header(token)
    prateleira = _cadastrar_prateleira(client, h, produto.id, peso_unitario_g=100.0, unidades_iniciais=20)

    sessao = client.post("/api/v1/sessions", headers=h).json()

    # peso caiu o equivalente a 2 unidades
    r = client.post(
        f"/api/v1/shelves/{prateleira['id']}/reading", headers=h,
        json={"peso_atual_g": prateleira["peso_atual_g"] - 200.0},
    )
    assert r.status_code == 200, r.text
    dados = r.json()
    assert dados["aviso"] is None
    assert dados["evento"]["tipo"] == "RETIRADA"
    assert dados["evento"]["quantidade"] == 2
    assert dados["evento"]["fonte"] == "SENSOR_PESO"
    assert dados["prateleira"]["peso_atual_g"] == prateleira["peso_atual_g"] - 200.0

    sessao_atualizada = client.get(f"/api/v1/sessions/{sessao['id']}", headers=h).json()
    assert sessao_atualizada["itens"][0]["quantidade_detectada"] == 2

    produtos = client.get("/api/v1/products", headers=h).json()
    assert produtos[0]["quantidade_estoque"] == 18  # 20 - 2


def test_leitura_sem_sessao_em_andamento_vira_aviso_sem_evento(client, usuario_proprietario, produto):
    token = token_para(client, "proprietario@teste.com")
    h = auth_header(token)
    prateleira = _cadastrar_prateleira(client, h, produto.id, peso_unitario_g=100.0, unidades_iniciais=20)

    r = client.post(
        f"/api/v1/shelves/{prateleira['id']}/reading", headers=h,
        json={"peso_atual_g": prateleira["peso_atual_g"] - 100.0},
    )
    assert r.status_code == 200, r.text
    dados = r.json()
    assert dados["evento"] is None
    assert "sessão" in dados["aviso"]
    # o peso da prateleira é atualizado mesmo sem conseguir atribuir a leitura
    assert dados["prateleira"]["peso_atual_g"] == prateleira["peso_atual_g"] - 100.0

    produtos = client.get("/api/v1/products", headers=h).json()
    assert produtos[0]["quantidade_estoque"] == 20  # estoque não muda sem atribuição


def test_variacao_menor_que_uma_unidade_e_ignorada(client, usuario_proprietario, produto):
    token = token_para(client, "proprietario@teste.com")
    h = auth_header(token)
    prateleira = _cadastrar_prateleira(client, h, produto.id, peso_unitario_g=100.0, unidades_iniciais=20)
    client.post("/api/v1/sessions", headers=h)

    r = client.post(
        f"/api/v1/shelves/{prateleira['id']}/reading", headers=h,
        json={"peso_atual_g": prateleira["peso_atual_g"] - 10.0},  # ruído do sensor
    )
    assert r.status_code == 200, r.text
    dados = r.json()
    assert dados["evento"] is None
    assert dados["aviso"] is None


def test_produto_sem_peso_unitario_gera_aviso(client, usuario_proprietario, produto):
    token = token_para(client, "proprietario@teste.com")
    h = auth_header(token)
    r = client.post(
        "/api/v1/shelves", headers=h,
        json={"nome": "Prateleira B1", "produto_id": produto.id, "peso_atual_g": 2000.0},
    )
    prateleira = r.json()
    client.post("/api/v1/sessions", headers=h)

    r = client.post(
        f"/api/v1/shelves/{prateleira['id']}/reading", headers=h,
        json={"peso_atual_g": 1800.0},
    )
    assert r.status_code == 200, r.text
    dados = r.json()
    assert dados["evento"] is None
    assert "peso unitário" in dados["aviso"]
