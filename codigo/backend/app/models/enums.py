"""Enums compartilhados entre modelos, schemas e regras de acesso."""

from __future__ import annotations

import enum


class PapelUsuario(str, enum.Enum):
    ADMIN = "ADMIN"
    PROPRIETARIO = "PROPRIETARIO"
    OPERADOR = "OPERADOR"


class StatusSessao(str, enum.Enum):
    EM_ANDAMENTO = "EM_ANDAMENTO"
    PAGA = "PAGA"
    CANCELADA = "CANCELADA"


class TipoEventoDeteccao(str, enum.Enum):
    RETIRADA = "RETIRADA"
    DEVOLUCAO = "DEVOLUCAO"


class FonteDeteccao(str, enum.Enum):
    # SIMULADO: clique manual no painel. SENSOR_PESO: sensor de peso na
    # prateleira (peso -> unidades), já real. CAMERA_REAL: visão
    # computacional de verdade — ainda é trabalho do Marco 3.
    SIMULADO = "SIMULADO"
    SENSOR_PESO = "SENSOR_PESO"
    CAMERA_REAL = "CAMERA_REAL"


class StatusRevisao(str, enum.Enum):
    PENDENTE = "PENDENTE"
    CONFIRMADA = "CONFIRMADA"
    REJEITADA = "REJEITADA"
