"""Tela do cliente (pegou, levou): entrar, ver a cesta, pagar e sair, sem login."""

from __future__ import annotations

from tests.conftest import auth_header, token_para


def _entrar(client, empresa):
    r = client.post("/api/v1/loja/entrar", json={"empresa_id": empresa.id})
    assert r.status_code == 201, r.text
    return r.json()


def test_cliente_entra_e_ve_cesta_vazia(client, empresa):
    cesta = _entrar(client, empresa)
    assert cesta["codigo"].startswith("SS-")
    assert cesta["status"] == "EM_ANDAMENTO"
    assert cesta["itens"] == []
    assert cesta["total"] == 0


def test_loja_inexistente_e_codigo_inexistente(client):
    assert client.post("/api/v1/loja/entrar", json={"empresa_id": 99999}).status_code == 404
    assert client.get("/api/v1/loja/sessao/SS-XXXXXX").status_code == 404


def test_cesta_acompanha_a_camera_e_paga_o_que_foi_detectado(client, empresa, usuario_operador, produto):
    cesta = _entrar(client, empresa)
    codigo = cesta["codigo"]
    h = auth_header(token_para(client, "operador@teste.com"))

    # A camera (aqui, o endpoint de deteccao) registra 2 retiradas e 1 devolucao.
    sessao_id = next(s["id"] for s in client.get("/api/v1/sessions", headers=h).json() if s["codigo"] == codigo)
    client.post(f"/api/v1/sessions/{sessao_id}/detect", headers=h, json={"produto_id": produto.id, "quantidade": 3, "tipo": "RETIRADA"})
    client.post(f"/api/v1/sessions/{sessao_id}/detect", headers=h, json={"produto_id": produto.id, "quantidade": 1, "tipo": "DEVOLUCAO"})

    ao_vivo = client.get(f"/api/v1/loja/sessao/{codigo}").json()
    assert ao_vivo["total_unidades"] == 2
    assert ao_vivo["total"] == 17.0  # 2 x 8,50
    assert ao_vivo["itens"][0]["nome"] == "Batata frita 100g"
    assert [e["tipo"] for e in ao_vivo["eventos_recentes"]][0] == "DEVOLUCAO"  # mais recente primeiro

    paga = client.post(f"/api/v1/loja/sessao/{codigo}/pagar").json()
    assert paga["status"] == "PAGA"
    assert paga["total"] == 17.0
    assert paga["pago_em"] is not None

    # Estoque: 20 - 2 vendidas.
    assert client.get("/api/v1/products", headers=h).json()[0]["quantidade_estoque"] == 18
    # Nao paga duas vezes.
    assert client.post(f"/api/v1/loja/sessao/{codigo}/pagar").status_code == 400


def test_sair_sem_comprar_devolve_ao_estoque(client, empresa, usuario_operador, produto):
    codigo = _entrar(client, empresa)["codigo"]
    h = auth_header(token_para(client, "operador@teste.com"))
    sessao_id = next(s["id"] for s in client.get("/api/v1/sessions", headers=h).json() if s["codigo"] == codigo)
    client.post(f"/api/v1/sessions/{sessao_id}/detect", headers=h, json={"produto_id": produto.id, "quantidade": 4, "tipo": "RETIRADA"})
    assert client.get("/api/v1/products", headers=h).json()[0]["quantidade_estoque"] == 16

    r = client.post(f"/api/v1/loja/sessao/{codigo}/sair")
    assert r.status_code == 200 and r.json()["status"] == "CANCELADA"
    assert client.get("/api/v1/products", headers=h).json()[0]["quantidade_estoque"] == 20


def test_resposta_do_cliente_nao_expoe_dados_internos(client, empresa):
    cesta = _entrar(client, empresa)
    assert set(cesta) == {"codigo", "status", "loja", "itens", "total", "total_unidades", "eventos_recentes", "pago_em"}
