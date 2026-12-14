from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.database import get_db
from app.core.deps import obter_usuario_atual
from app.core.rate_limit import limitar_tentativas
from app.core.security import criar_token_acesso, hash_senha, verificar_senha
from app.models.enums import PapelUsuario
from app.models.models import Empresa, Usuario
from app.schemas.schemas import CadastroEmpresaPedido, LoginPedido, TokenResposta, UsuarioResposta

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


def _com_empresa():
    return select(Usuario).options(selectinload(Usuario.empresa))


@router.post(
    "/register", response_model=TokenResposta, status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(limitar_tentativas(5))],
)
def registrar_empresa(pedido: CadastroEmpresaPedido, db: Session = Depends(get_db)) -> TokenResposta:
    """Cadastro publico de um novo cliente (empresa) — cria a empresa e o
    primeiro usuario dela, ja como PROPRIETARIO, e devolve o acesso direto."""
    if db.scalar(select(Usuario).where(Usuario.email == pedido.email)):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ja existe uma conta com esse e-mail.")

    empresa = Empresa(nome=pedido.nome_empresa)
    db.add(empresa)
    db.flush()

    usuario = Usuario(
        empresa_id=empresa.id,
        nome=pedido.nome_usuario,
        email=pedido.email,
        senha_hash=hash_senha(pedido.senha),
        papel=PapelUsuario.PROPRIETARIO,
    )
    db.add(usuario)
    db.commit()

    token = criar_token_acesso(usuario.id, usuario.papel.value)
    return TokenResposta(access_token=token)


@router.post("/login", response_model=TokenResposta, dependencies=[Depends(limitar_tentativas(5))])
def login(pedido: LoginPedido, db: Session = Depends(get_db)) -> TokenResposta:
    usuario = db.scalar(select(Usuario).where(Usuario.email == pedido.email))
    if not usuario or not usuario.ativo or not verificar_senha(pedido.senha, usuario.senha_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="E-mail ou senha inválidos.")
    token = criar_token_acesso(usuario.id, usuario.papel.value)
    return TokenResposta(access_token=token)


@router.get("/me", response_model=UsuarioResposta)
def eu(usuario: Usuario = Depends(obter_usuario_atual), db: Session = Depends(get_db)) -> Usuario:
    return db.scalar(_com_empresa().where(Usuario.id == usuario.id))
