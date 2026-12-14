# Câmera da loja ("pegou, levou")

Olha a prateleira, conta os produtos com o modelo YOLO e manda **retirou / devolveu**
para a cesta virtual do cliente (a tela `/#/cliente` do site).

## Como funciona

1. Nos primeiros quadros a câmera vê a prateleira **cheia** e guarda a contagem de cada produto.
2. Depois, se a contagem de um produto **diminui e continua diminuída** por alguns quadros
   seguidos, ela entende que alguém **pegou**. Se aumenta, **devolveu**.
3. Cada evento vai para a compra aberta do cliente (`POST /api/v1/sessions/{id}/detect`,
   `fonte = CAMERA_REAL`), e a cesta no celular dele atualiza sozinha.

Proteções: a mão na frente do produto por poucos quadros não conta; "devolução" nunca passa do que
foi retirado; produto reposto pelo lojista não vira devolução de cliente.

## Instalar (uma vez)

```
python -m venv venv
venv\Scripts\pip install ultralytics opencv-python requests pytest
```

## Testar sem nenhum produto

```
venv\Scripts\python -m pytest -q          # lógica de eventos com contagens simuladas
venv\Scripts\python camera_loja.py --fonte ..\dataset_sintetico\fotos_loja\coca --ensaio
```

`--ensaio` não fala com o servidor, só imprime o que a câmera entenderia.

## Usar na loja (webcam)

1. Suba a API e o site (ver README da raiz) e abra `http://localhost:5173/#/cliente?loja=1` no celular.
2. Rode, com o código da compra que aparece no celular:

```
venv\Scripts\python camera_loja.py --fonte 0 --codigo SS-ABC123 --email operador@demo.smartstockvision.com --senha demo1234 --mostrar
```

3. Espere aparecer **"Prateleira calibrada"** e então pegue um produto da prateleira.

Ajustes úteis: `--roi 0.1,0.2,0.9,0.8` (recorta só a prateleira), `--conf 0.6` (IA mais exigente),
`--frames-estaveis 12` (mais cautela contra falso positivo), `--mapa "{\"coca_cola_lata\": 4}"`
(se o nome do produto cadastrado não combinar com a classe do modelo).

## Limites (para dizer com honestidade ao avaliar)

- Precisa de **uma câmera por prateleira**, vendo os produtos de frente e sem muita sobreposição.
- Produto escondido atrás de outro não é contado.
- Não identifica **quem** pegou: com mais de um cliente na loja, os eventos vão para a compra
  informada em `--codigo`. Associar pessoa e compra (rastreamento) é trabalho futuro.
- O modelo atual cobre 4-5 produtos e confunde Oreo com outros (53/59 acertos nas fotos reais, 90%).
  A acurácia **da câmera ao vivo** só pode ser medida com os produtos reais na prateleira.
