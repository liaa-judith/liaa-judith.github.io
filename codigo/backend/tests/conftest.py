"""Fixtures compartilhadas — banco SQLite em memória, isolado por teste."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import Base, get_db
from app.core.rate_limit import resetar_para_testes
from app.core.security import hash_senha
from app.main import app
from app.models.enums import PapelUsuario
from app.models.models import Empresa, Produto, Usuario


@pytest.fixture(autouse=True)
def _rate_limit_limpo():
    """O limitador de tentativas guarda estado em memoria por todo o processo
    do pytest (nao por teste) - sem isso, testes que chamam login varias vezes
    ao longo da suite acabariam se bloqueando uns aos outros."""
    resetar_para_testes()
    yield


@pytest.fixture()
def db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture()
def client(db_session):
    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture()
def empresa(db_session):
    e = Empresa(nome="Empresa Teste")
    db_session.add(e)
    db_session.commit()
    db_session.refresh(e)
    return e


def _criar_usuario(db_session, empresa_id: int, papel: PapelUsuario, email: str) -> Usuario:
    usuario = Usuario(
        empresa_id=empresa_id, nome=f"Teste {papel.value}", email=email, senha_hash=hash_senha("senha123"), papel=papel
    )
    db_session.add(usuario)
    db_session.commit()
    db_session.refresh(usuario)
    return usuario


@pytest.fixture()
def usuario_proprietario(db_session, empresa):
    return _criar_usuario(db_session, empresa.id, PapelUsuario.PROPRIETARIO, "proprietario@teste.com")


@pytest.fixture()
def usuario_operador(db_session, empresa):
    return _criar_usuario(db_session, empresa.id, PapelUsuario.OPERADOR, "operador@teste.com")


@pytest.fixture()
def produto(db_session, empresa):
    p = Produto(
        empresa_id=empresa.id, nome="Batata frita 100g", categoria="Snacks", preco=8.5,
        quantidade_estoque=20, estoque_minimo=5,
    )
    db_session.add(p)
    db_session.commit()
    db_session.refresh(p)
    return p


def token_para(client, email: str) -> str:
    resp = client.post("/api/v1/auth/login", json={"email": email, "senha": "senha123"})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


def auth_header(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}
