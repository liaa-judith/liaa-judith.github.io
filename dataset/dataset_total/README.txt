DATASET TOTAL - SmartStock Vision (fotos reais tiradas na loja)
Gerado em 2026-11-09. Total: 497 fotos.

POR PRODUTO
agua_mineral_500ml: 101 fotos
amendoim_japones: 43 fotos
biscoito_oreo: 63 fotos
coca_cola_lata: 192 fotos
fandangos_90g: 98 fotos

POR LOTE (dia da captura)
2026-11-01: 137 fotos
2026-11-02: 162 fotos
2026-11-09: 198 fotos

COMO ESTÁ ORGANIZADO
fotos/<produto>/<produto>_<data do lote>_<número>.jpg   - as fotos ORIGINAIS, sem corte, sem fundo branco, sem edição
manifesto.csv   - uma linha por foto: produto, variante (Coca Original/Zero), lote, nome original do WhatsApp, tamanho, nitidez
                  e se a foto está no teste real

O QUE ESTE DATASET É (e o que não é)
- São fotos tiradas com o celular dentro da loja, na prateleira, com a mão segurando o produto e vários produtos juntos.
- Muitas fotos são quadros seguidos de um vídeo/rajada: fotos vizinhas são quase iguais. Por isso, ao separar treino e teste,
  separe por BLOCO DE TEMPO (ou por lote), nunca sorteando foto a foto, para não haver vazamento.
- A etiqueta de produto (pasta) foi colocada por sequência de captura e conferida por amostra; fotos de transição podem ter
  um produto vizinho ao fundo. Em Coca, o lote de 01/11 mistura Original e Zero.
- NÃO TEM caixas desenhadas (bounding boxes) ainda. Serve para classificação por pasta; para detecção (YOLO) é preciso rotular.
  As 59 fotos do teste real já foram separadas para rotulação manual (coluna esta_no_teste_real).
- Fandangos só existe no lote de 09/11.
