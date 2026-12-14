# Próximos passos do modelo: situação em 14/12/2026

Lista apresentada na Atividade 11. A coluna "Situação" diz o que está neste repositório.

| # | Item | Situação |
|---|------|----------|
| 01 | Rotular as 59 fotos reais e medir F1 e mAP | Pendente. Fotos separadas em `dataset_sintetico/test_real_para_rotular/` e ferramenta `rotular.html` pronta |
| 02 | Corrigir o Oreo (mais fotos e recortes) | Parcial: há mais fotos; falta novo treino |
| 03 | Comparar com o YOLO sem treino (COCO) | Pendente |
| 04 | Teste de domínio (fotos comerciais x fotos da loja) | Pendente |
| 05 | Gravar retiradas reais | Parcial: há sequências de fotos com a mão pegando produtos; falta gravar vídeos |
| 06 | Anotar com pré-anotação do modelo | Pendente |
| 07 | Congelar o teste real e versionar o dataset | Pendente |
| 08 | Privacidade | Fotos revisadas: só produtos e mãos, sem rostos. Falta registrar a autorização do dono da loja |

## O que há de dados

`dataset_sintetico/dataset_total/`: 497 fotos originais dos produtos, organizadas por classe (ainda sem caixas).
