"""SMARTSTOCK VISION — protótipo de inventário inteligente (Marco 1 → Marco 2).

A visão computacional real ainda não existe aqui — os eventos de detecção
são simulados pelo painel, no lugar de uma câmera + IA de verdade (isso é
trabalho do Marco 3). Tudo o resto (cesta virtual, estoque, divergências,
painel do proprietário) é real.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import settings
from app.routers import auth, dashboard, deteccoes, loja, prateleiras, produtos, sessoes

app = FastAPI(
    title="SmartStock Vision API",
    description="Inventário inteligente com cesta virtual e detecção simulada de produtos.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(produtos.router)
app.include_router(sessoes.router)
app.include_router(prateleiras.router)
app.include_router(dashboard.router)
app.include_router(deteccoes.router)
app.include_router(loja.router)


@app.get("/", tags=["saude"])
def raiz() -> dict:
    return {"servico": "SmartStock Vision API", "status": "no ar", "docs": "/docs"}
