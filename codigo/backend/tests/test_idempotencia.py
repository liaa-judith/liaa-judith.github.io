from __future__ import annotations

from tests.conftest import auth_header, token_para


def test_deteccao_com_mesma_chave_idempotencia_nao_desconta_duas_vezes(client, usuario_proprietario, produto):
    token = token_para(client, "proprietario@teste.com")
    h = auth_header(token)
    sessao = client.post("/api/v1/sessions", headers=h).json()

    pedido = {"produto_id": produto.id, "quantidade": 1, "tipo": "RETIRADA", "chave_idempotencia": "chave-repetida-123"}
    r1 = client.post(f"/api/v1/sessions/{sessao['id']}/detect", headers=h, json=pedido)
    assert r1.status_code == 200, r1.text
    assert r1.json()["itens"][0]["quantidade_detectada"] == 1

    # mesma chave, simulando duplo clique / retry de rede
    r2 = client.post(f"/api/v1/sessions/{sessao['id']}/detect", headers=h, json=pedido)
    assert r2.status_code == 200, r2.text
    assert r2.json()["itens"][0]["quantidade_detectada"] == 1  # nao dobrou

    produtos = client.get("/api/v1/products", headers=h).json()
    assert produtos[0]["quantidade_estoque"] == 19  # 20 - 1, nao 20 - 2


def test_deteccao_sem_chave_idempotencia_processa_normalmente_cada_vez(client, usuario_proprietario, produto):
    """Sem chave enviada, nao ha como deduplicar - continua funcionando como
    antes (compatibilidade com qualquer chamador que ainda nao envie chave)."""
    token = token_para(client, "proprietario@teste.com")
    h = auth_header(token)
    sessao = client.post("/api/v1/sessions", headers=h).json()

    pedido = {"produto_id": produto.id, "quantidade": 1, "tipo": "RETIRADA"}
    client.post(f"/api/v1/sessions/{sessao['id']}/detect", headers=h, json=pedido)
    r2 = client.post(f"/api/v1/sessions/{sessao['id']}/detect", headers=h, json=pedido)
    assert r2.json()["itens"][0]["quantidade_detectada"] == 2


def test_chaves_diferentes_processam_normalmente(client, usuario_proprietario, produto):
    token = token_para(client, "proprietario@teste.com")
    h = auth_header(token)
    sessao = client.post("/api/v1/sessions", headers=h).json()

    client.post(
        f"/api/v1/sessions/{sessao['id']}/detect", headers=h,
        json={"produto_id": produto.id, "quantidade": 1, "tipo": "RETIRADA", "chave_idempotencia": "chave-a"},
    )
    r2 = client.post(
        f"/api/v1/sessions/{sessao['id']}/detect", headers=h,
        json={"produto_id": produto.id, "quantidade": 1, "tipo": "RETIRADA", "chave_idempotencia": "chave-b"},
    )
    assert r2.json()["itens"][0]["quantidade_detectada"] == 2  # chaves diferentes = duas acoes de verdade


def test_leitura_sensor_com_mesma_chave_idempotencia_nao_processa_duas_vezes(client, usuario_proprietario, produto):
    token = token_para(client, "proprietario@teste.com")
    h = auth_header(token)
    client.patch(f"/api/v1/products/{produto.id}", headers=h, json={"peso_unitario_g": 100.0})
    prateleira = client.post(
        "/api/v1/shelves", headers=h,
        json={"nome": "Prateleira A1", "produto_id": produto.id, "peso_atual_g": 2000.0},
    ).json()
    client.post("/api/v1/sessions", headers=h)

    pedido = {"peso_atual_g": 1900.0, "chave_idempotencia": "chave-sensor-repetida"}
    r1 = client.post(f"/api/v1/shelves/{prateleira['id']}/reading", headers=h, json=pedido)
    assert r1.status_code == 200, r1.text
    assert r1.json()["evento"]["quantidade"] == 1

    r2 = client.post(f"/api/v1/shelves/{prateleira['id']}/reading", headers=h, json=pedido)
    assert r2.status_code == 200, r2.text
    assert r2.json()["evento"] is None  # segunda vez foi ignorada, nao gerou novo evento

    produtos = client.get("/api/v1/products", headers=h).json()
    assert produtos[0]["quantidade_estoque"] == 19  # so descontou uma vez, nao duas
