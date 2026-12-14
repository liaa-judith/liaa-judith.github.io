from __future__ import annotations

import base64
import io
import json

from PIL import Image

from app.services.reconhecimento_service import calcular_histograma
from tests.conftest import auth_header, token_para

VERMELHO = (220, 20, 20)
AZUL = (20, 20, 220)


def _imagem_base64(cor: tuple[int, int, int]) -> str:
    imagem = Image.new("RGB", (64, 64), cor)
    buffer = io.BytesIO()
    imagem.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode("ascii")


def _preparar_produto_com_referencia(db_session, produto, cor_referencia):
    """Simula um produto que ja tem foto de referencia cadastrada (mesmo
    caminho que PUT /products/{id}/photo grava)."""
    produto.histograma_cor = json.dumps(calcular_histograma(_imagem_base64(cor_referencia)))
    db_session.commit()


def _criar_prateleira_e_sessao(client, h, produto_id):
    prateleira = client.post(
        "/api/v1/shelves", headers=h,
        json={"nome": "Prateleira A1", "produto_id": produto_id, "peso_atual_g": 0},
    ).json()
    sessao = client.post("/api/v1/sessions", headers=h).json()
    return prateleira, sessao


def test_deteccao_por_camera_com_confianca_alta_confirma_automatico(client, db_session, usuario_proprietario, produto):
    _preparar_produto_com_referencia(db_session, produto, VERMELHO)
    token = token_para(client, "proprietario@teste.com")
    h = auth_header(token)
    prateleira, sessao = _criar_prateleira_e_sessao(client, h, produto.id)

    resp = client.post(
        f"/api/v1/shelves/{prateleira['id']}/deteccao-camera", headers=h,
        json={"imagem_base64": _imagem_base64(VERMELHO), "sessao_id": sessao["id"], "tipo": "RETIRADA", "quantidade": 1},
    )
    assert resp.status_code == 200, resp.text
    dados = resp.json()
    assert dados["status"] == "CONFIRMADO"
    assert dados["confianca"] > 0.9
    assert dados["revisao_id"] is None

    produtos = client.get("/api/v1/products", headers=h).json()
    assert produtos[0]["quantidade_estoque"] == 19  # 20 - 1, confirmado direto


def test_deteccao_por_camera_com_confianca_baixa_vai_para_revisao(client, db_session, usuario_proprietario, produto):
    _preparar_produto_com_referencia(db_session, produto, VERMELHO)
    token = token_para(client, "proprietario@teste.com")
    h = auth_header(token)
    prateleira, sessao = _criar_prateleira_e_sessao(client, h, produto.id)

    # foto bem diferente da referencia -> confianca baixa
    resp = client.post(
        f"/api/v1/shelves/{prateleira['id']}/deteccao-camera", headers=h,
        json={"imagem_base64": _imagem_base64(AZUL), "sessao_id": sessao["id"], "tipo": "RETIRADA", "quantidade": 1},
    )
    assert resp.status_code == 200, resp.text
    dados = resp.json()
    assert dados["status"] == "REVISAO_PENDENTE"
    assert dados["revisao_id"] is not None
    assert dados["confianca"] < 0.75

    # nao desconta estoque enquanto estiver pendente
    produtos = client.get("/api/v1/products", headers=h).json()
    assert produtos[0]["quantidade_estoque"] == 20

    revisoes = client.get("/api/v1/revisoes", headers=h).json()
    assert len(revisoes) == 1
    assert revisoes[0]["status"] == "PENDENTE"
    assert revisoes[0]["produto"]["nome"] == produto.nome


def test_confirmar_revisao_registra_evento_e_desconta_estoque(client, db_session, usuario_proprietario, produto):
    _preparar_produto_com_referencia(db_session, produto, VERMELHO)
    token = token_para(client, "proprietario@teste.com")
    h = auth_header(token)
    prateleira, sessao = _criar_prateleira_e_sessao(client, h, produto.id)

    resp = client.post(
        f"/api/v1/shelves/{prateleira['id']}/deteccao-camera", headers=h,
        json={"imagem_base64": _imagem_base64(AZUL), "sessao_id": sessao["id"], "tipo": "RETIRADA", "quantidade": 1},
    )
    revisao_id = resp.json()["revisao_id"]

    resp_confirmar = client.post(f"/api/v1/revisoes/{revisao_id}/confirmar", headers=h)
    assert resp_confirmar.status_code == 200, resp_confirmar.text
    assert resp_confirmar.json()["status"] == "CONFIRMADA"

    produtos = client.get("/api/v1/products", headers=h).json()
    assert produtos[0]["quantidade_estoque"] == 19  # so desconta depois de confirmada

    # nao pode confirmar de novo uma revisao ja resolvida
    resp_de_novo = client.post(f"/api/v1/revisoes/{revisao_id}/confirmar", headers=h)
    assert resp_de_novo.status_code == 400


def test_rejeitar_revisao_nao_desconta_estoque(client, db_session, usuario_proprietario, produto):
    _preparar_produto_com_referencia(db_session, produto, VERMELHO)
    token = token_para(client, "proprietario@teste.com")
    h = auth_header(token)
    prateleira, sessao = _criar_prateleira_e_sessao(client, h, produto.id)

    resp = client.post(
        f"/api/v1/shelves/{prateleira['id']}/deteccao-camera", headers=h,
        json={"imagem_base64": _imagem_base64(AZUL), "sessao_id": sessao["id"], "tipo": "RETIRADA", "quantidade": 1},
    )
    revisao_id = resp.json()["revisao_id"]

    resp_rejeitar = client.post(f"/api/v1/revisoes/{revisao_id}/rejeitar", headers=h)
    assert resp_rejeitar.status_code == 200, resp_rejeitar.text
    assert resp_rejeitar.json()["status"] == "REJEITADA"

    produtos = client.get("/api/v1/products", headers=h).json()
    assert produtos[0]["quantidade_estoque"] == 20  # nao mudou

    revisoes_pendentes = client.get("/api/v1/revisoes", headers=h).json()
    assert revisoes_pendentes == []


def test_deteccao_por_camera_produto_sem_foto_referencia_retorna_erro(client, usuario_proprietario, produto):
    token = token_para(client, "proprietario@teste.com")
    h = auth_header(token)
    prateleira, sessao = _criar_prateleira_e_sessao(client, h, produto.id)  # produto sem histograma_cor

    resp = client.post(
        f"/api/v1/shelves/{prateleira['id']}/deteccao-camera", headers=h,
        json={"imagem_base64": _imagem_base64(VERMELHO), "sessao_id": sessao["id"], "tipo": "RETIRADA", "quantidade": 1},
    )
    assert resp.status_code == 400
