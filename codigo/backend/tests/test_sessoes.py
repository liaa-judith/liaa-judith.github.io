from __future__ import annotations

from tests.conftest import auth_header, token_para


def test_deteccao_reserva_estoque(client, usuario_operador, produto):
    token = token_para(client, "operador@teste.com")
    h = auth_header(token)

    sessao = client.post("/api/v1/sessions", headers=h).json()
    r = client.post(
        f"/api/v1/sessions/{sessao['id']}/detect", headers=h,
        json={"produto_id": produto.id, "quantidade": 2, "tipo": "RETIRADA"},
    )
    assert r.status_code == 200, r.text
    dados = r.json()
    assert dados["itens"][0]["quantidade_detectada"] == 2

    produtos = client.get("/api/v1/products", headers=h).json()
    assert produtos[0]["quantidade_estoque"] == 18  # 20 - 2


def test_nao_deixa_retirar_mais_que_o_estoque(client, usuario_operador, produto):
    token = token_para(client, "operador@teste.com")
    h = auth_header(token)
    sessao = client.post("/api/v1/sessions", headers=h).json()
    r = client.post(
        f"/api/v1/sessions/{sessao['id']}/detect", headers=h,
        json={"produto_id": produto.id, "quantidade": 999, "tipo": "RETIRADA"},
    )
    assert r.status_code == 400


def test_devolucao_libera_estoque_de_volta(client, usuario_operador, produto):
    token = token_para(client, "operador@teste.com")
    h = auth_header(token)
    sessao = client.post("/api/v1/sessions", headers=h).json()
    client.post(f"/api/v1/sessions/{sessao['id']}/detect", headers=h, json={"produto_id": produto.id, "quantidade": 2})
    r = client.post(
        f"/api/v1/sessions/{sessao['id']}/detect", headers=h,
        json={"produto_id": produto.id, "quantidade": 1, "tipo": "DEVOLUCAO"},
    )
    dados = r.json()
    assert dados["itens"][0]["quantidade_detectada"] == 1

    produtos = client.get("/api/v1/products", headers=h).json()
    assert produtos[0]["quantidade_estoque"] == 19  # 20 - 2 + 1


def test_pagamento_com_divergencia_e_relatado_e_reconcilia_estoque(client, usuario_operador, produto):
    """Cenário exato do Marco 1: IA detecta 2, cliente paga só 1 — o sistema
    reporta a divergência e devolve a diferença pro estoque (o produto não
    saiu de verdade da loja)."""
    token = token_para(client, "operador@teste.com")
    h = auth_header(token)
    sessao = client.post("/api/v1/sessions", headers=h).json()
    client.post(f"/api/v1/sessions/{sessao['id']}/detect", headers=h, json={"produto_id": produto.id, "quantidade": 2})

    r = client.post(
        f"/api/v1/sessions/{sessao['id']}/pay", headers=h,
        json={"itens": [{"produto_id": produto.id, "quantidade_paga": 1}]},
    )
    assert r.status_code == 200, r.text
    resultado = r.json()
    assert len(resultado["divergencias"]) == 1
    assert resultado["divergencias"][0]["quantidade_detectada"] == 2
    assert resultado["divergencias"][0]["quantidade_paga"] == 1
    assert resultado["sessao"]["status"] == "PAGA"
    assert resultado["sessao"]["valor_total"] == 8.5  # só 1 unidade paga

    produtos = client.get("/api/v1/products", headers=h).json()
    assert produtos[0]["quantidade_estoque"] == 19  # 20 - 2 detectadas + 1 devolvida na reconciliação


def test_pagamento_sem_divergencia(client, usuario_operador, produto):
    token = token_para(client, "operador@teste.com")
    h = auth_header(token)
    sessao = client.post("/api/v1/sessions", headers=h).json()
    client.post(f"/api/v1/sessions/{sessao['id']}/detect", headers=h, json={"produto_id": produto.id, "quantidade": 2})
    r = client.post(
        f"/api/v1/sessions/{sessao['id']}/pay", headers=h,
        json={"itens": [{"produto_id": produto.id, "quantidade_paga": 2}]},
    )
    resultado = r.json()
    assert resultado["divergencias"] == []
    assert resultado["sessao"]["valor_total"] == 17.0


def test_cancelar_sessao_devolve_todo_estoque_reservado(client, usuario_operador, produto):
    token = token_para(client, "operador@teste.com")
    h = auth_header(token)
    sessao = client.post("/api/v1/sessions", headers=h).json()
    client.post(f"/api/v1/sessions/{sessao['id']}/detect", headers=h, json={"produto_id": produto.id, "quantidade": 3})
    r = client.post(f"/api/v1/sessions/{sessao['id']}/cancel", headers=h)
    assert r.status_code == 200
    assert r.json()["status"] == "CANCELADA"

    produtos = client.get("/api/v1/products", headers=h).json()
    assert produtos[0]["quantidade_estoque"] == 20  # voltou tudo


def test_dashboard_mostra_produto_em_baixa(client, usuario_proprietario, produto):
    token = token_para(client, "proprietario@teste.com")
    h = auth_header(token)
    client.patch(f"/api/v1/products/{produto.id}", headers=h, json={"quantidade_estoque": 3})
    r = client.get("/api/v1/dashboard", headers=h)
    assert r.status_code == 200
    nomes_em_baixa = [p["nome"] for p in r.json()["produtos_em_baixa"]]
    assert produto.nome in nomes_em_baixa
