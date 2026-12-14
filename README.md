# SmartStock Vision

Site do projeto de **Laboratório de Inteligência Artificial** (prof. Diego Luis Kreutz, UNIPAMPA, 2026/2).

Autora: Judith Otávia Margarido de Andrade.

Reconhecimento por visão computacional (YOLOv8) dos produtos retirados da prateleira, para apoiar o controle de estoque de pequenos estabelecimentos.

Site: https://liaa-judith.github.io

## Situação atual

- Demonstração: https://liaa-judith.github.io/demo/index.html#/demo
- O que foi feito e o que falta: [PROXIMOS_PASSOS.md](PROXIMOS_PASSOS.md)

## Conteúdo do repositório

- `dataset/`: 497 fotos originais dos 5 produtos (ainda sem caixas) e as fotos separadas para o teste real
- `codigo/`: API (FastAPI), site (React), câmera da loja e scripts do dataset
- `modelo/`: pesos YOLOv8 treinados (4 classes)
- `demo/`: demonstração navegável
