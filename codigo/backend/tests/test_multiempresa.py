from __future__ import annotations

from tests.conftest import auth_header


def _registrar_empresa(client, nome_empresa: str, email: str) -> str:
    resp = client.post(
        "/api/v1/auth/register",
        json={"nome_empresa": nome_empresa, "nome_usuario": "Dono", "email": email, "senha": "senha123"},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["access_token"]


def test_empresa_nao_ve_produtos_de_outra_empresa(client):
    token_a = _registrar_empresa(client, "Loja A", "dono@lojaa.com")
    client.post("/api/v1/products", headers=auth_header(token_a), json={"nome": "Produto da Loja A", "preco": 5.0})

    token_b = _registrar_empresa(client, "Loja B", "dono@lojab.com")
    resp = client.get("/api/v1/products", headers=auth_header(token_b))
    assert resp.status_code == 200
    assert resp.json() == []


def test_empresa_nao_edita_produto_de_outra_empresa_mesmo_sabendo_o_id(client):
    token_a = _registrar_empresa(client, "Loja A2", "dono@lojaa2.com")
    produto_a = client.post("/api/v1/products", headers=auth_header(token_a), json={"nome": "Produto A", "preco": 5.0}).json()

    token_b = _registrar_empresa(client, "Loja B2", "dono@lojab2.com")
    resp = client.patch(f"/api/v1/products/{produto_a['id']}", headers=auth_header(token_b), json={"preco": 999.0})
    assert resp.status_code == 404

    # confirma que o preco da loja A nao foi alterado
    produtos_a = client.get("/api/v1/products", headers=auth_header(token_a)).json()
    assert produtos_a[0]["preco"] == 5.0


def test_empresa_nao_acessa_sessao_de_outra_empresa(client):
    token_a = _registrar_empresa(client, "Loja A3", "dono@lojaa3.com")
    sessao_a = client.post("/api/v1/sessions", headers=auth_header(token_a)).json()

    token_b = _registrar_empresa(client, "Loja B3", "dono@lojab3.com")
    resp = client.get(f"/api/v1/sessions/{sessao_a['id']}", headers=auth_header(token_b))
    assert resp.status_code == 404
