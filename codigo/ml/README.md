# Treinamento do modelo (Marco 3)

Notebook: `treinar_modelo.ipynb`

## Como usar

1. Abra o arquivo no [Google Colab](https://colab.research.google.com) (Arquivo → Fazer upload de notebook, ou arraste o `.ipynb`).
2. Ative a GPU gratuita: Ambiente de execução → Alterar tipo de ambiente de execução → GPU (T4).
3. Rode as células de cima pra baixo, na ordem. Onde precisa de uma ação sua (subir as fotos, colar a chave do Roboflow), está indicado em negrito na célula de texto acima.
4. Antes de subir as fotos, junte as de cada produto em uma pasta separada e compacte cada pasta em um `.zip` com o nome do produto (ex: `batata_frita.zip`). Meta deste trabalho: ~375 fotos por produto (~3.000 no total, para os 8 produtos).

## O que o notebook faz, na ordem

1. Instala as bibliotecas (Ultralytics/YOLOv8, OpenCV, Roboflow).
2. Organiza as fotos dos produtos, enviadas em um `.zip` por produto.
3. Empacota as fotos pra você anotar no Roboflow (bounding box por produto).
4. Importa de volta o dataset já anotado.
5. Roda o baseline sem IA (subtração de fundo) — opcional, só se você também tiver gravado algum vídeo à parte, já que esse baseline compara quadro a quadro de vídeo.
6. Roda o baseline do YOLOv8 sem ajuste (só COCO).
7. Faz o fine-tuning do YOLOv8 nos produtos-alvo (transfer learning).
8. Avalia com F1-score, mAP e IoU.
9. Mede FPS.
10. Baixa o modelo treinado (`best.pt`) — esse arquivo é o que entra na próxima etapa (integração com o backend, substituindo a comparação de cor atual).

Tudo aqui segue exatamente o plano documentado em `visao-computacional-estoque/especificacao-tecnica-e-plano.md`.
