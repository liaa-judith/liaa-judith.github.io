from __future__ import annotations

from tests.conftest import auth_header, token_para


def test_login_com_credenciais_corretas_retorna_token(client, usuario_proprietario):
    resp = client.post("/api/v1/auth/login", json={"email": "proprietario@teste.com", "senha": "senha123"})
    assert resp.status_code == 200, resp.text
    assert "access_token" in resp.json()


def test_login_com_senha_errada_retorna_401(client, usuario_proprietario):
    resp = client.post("/api/v1/auth/login", json={"email": "proprietario@teste.com", "senha": "senha_errada"})
    assert resp.status_code == 401


def test_login_com_email_inexistente_retorna_401(client):
    resp = client.post("/api/v1/auth/login", json={"email": "naoexiste@teste.com", "senha": "qualquer"})
    assert resp.status_code == 401


def test_me_retorna_dados_do_usuario_logado(client, usuario_proprietario):
    token = token_para(client, "proprietario@teste.com")
    resp = client.get("/api/v1/auth/me", headers=auth_header(token))
    assert resp.status_code == 200, resp.text
    dados = resp.json()
    assert dados["email"] == "proprietario@teste.com"
    assert dados["empresa"]["nome"] == "Empresa Teste"


def test_registrar_nova_empresa_cria_conta_e_retorna_token(client):
    resp = client.post(
        "/api/v1/auth/register",
        json={"nome_empresa": "Mercadinho Teste", "nome_usuario": "Dono", "email": "dono@mercadinho.com", "senha": "senha456"},
    )
    assert resp.status_code == 201, resp.text
    token = resp.json()["access_token"]

    resp_me = client.get("/api/v1/auth/me", headers=auth_header(token))
    assert resp_me.status_code == 200
    dados = resp_me.json()
    assert dados["email"] == "dono@mercadinho.com"
    assert dados["papel"] == "PROPRIETARIO"
    assert dados["empresa"]["nome"] == "Mercadinho Teste"


def test_registrar_com_email_ja_existente_retorna_409(client, usuario_proprietario):
    resp = client.post(
        "/api/v1/auth/register",
        json={"nome_empresa": "Outra Empresa", "nome_usuario": "Outro", "email": "proprietario@teste.com", "senha": "senha456"},
    )
    assert resp.status_code == 409


def test_rate_limit_bloqueia_apos_muitas_tentativas_de_login(client, usuario_proprietario):
    for _ in range(5):
        resp = client.post("/api/v1/auth/login", json={"email": "proprietario@teste.com", "senha": "senha_errada"})
        assert resp.status_code == 401
    resp_bloqueado = client.post("/api/v1/auth/login", json={"email": "proprietario@teste.com", "senha": "senha_errada"})
    assert resp_bloqueado.status_code == 429
