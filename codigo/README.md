# SmartStock Vision

Protótipo do Marco 1 (Ideação) → Marco 2 (Prototipação): sistema de
inventário inteligente com cesta virtual, controle de estoque e detecção de
divergências.

**Importante:** a visão computacional real (câmera + IA identificando
produtos) ainda não existe — isso é trabalho do Marco 3 (Experimentação),
que exige milhares de fotos de produtos pra treinar um modelo. Por
enquanto, o painel tem um botão "Simular detecção" que representa
exatamente o que a câmera enviaria, deixando o resto do sistema (cesta
virtual, estoque, divergências, painel do proprietário) já funcionando de
verdade.

```
/backend    API (Python, FastAPI, SQLAlchemy, PostgreSQL/SQLite)
/frontend   Painel do proprietário + simulador de loja (React, Vite, TypeScript, Tailwind)
```

## Como rodar (dois terminais)

**Terminal 1 — API:**
```
cd backend
venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

**Terminal 2 — site:**
```
cd frontend
npm install
npm run dev
```

Login de teste: `proprietario@demo.smartstockvision.com` / `demo1234`

## O que já funciona

- Cadastro de produtos com estoque e estoque mínimo.
- Sessão de compra ("cliente na loja") com código único.
- Simulação de detecção (retirada/devolução) — atualiza a cesta virtual e reserva o estoque.
- Pagamento: compara quantidade detectada × quantidade paga, aponta divergências e reconcilia o estoque real.
- Painel do proprietário: faturamento do dia, sessões em andamento, divergências, produtos em baixa.
- Histórico de sessões.

## O que falta (próximas etapas)

- Visão computacional de verdade (Marco 3) — precisa de dataset de fotos dos produtos.
- Identificação de múltiplas unidades sobrepostas/ocultas — depende do modelo treinado.
- App/tela dedicada para o cliente (hoje só existe o painel interno).
- Deploy em produção (Render + banco na nuvem) — mesmo caminho já usado no FLUVIAL TRACK, quando quiser.
