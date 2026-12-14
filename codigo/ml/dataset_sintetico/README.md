# Dataset sintético de imagens – SmartStock Vision

Gera milhares de imagens de treino para o YOLOv8 **a partir de poucas fotos suas**, já com as
caixas delimitadoras marcadas (não precisa anotar no Roboflow).

```
fotos/<produto>/*.jpg   →  recortar.py  →  recortes/<produto>/*.png  →  gerar_cenas.py  →  saida/dataset_yolo/
 (você tira)                (tira o fundo)                               (monta as cenas)     (pronto para o YOLO)
```

## Por que não usar o dataset antigo (baixado da internet)

O dataset de `Downloads/estoque-inteligente` tinha **91 fotos reais** multiplicadas para 2.400 por
giro/brilho, e o **teste usava cópias das mesmas fotos do treino** (vazamento): a nota da IA no
teste fica alta, mas é falsa. Além disso, as fotos eram da internet (direitos autorais, produtos
diferentes dos da loja) e não tinham as caixas que o YOLO precisa.

Aqui, cada foto vai **inteira** para treino, validação **ou** teste, e existe uma avaliação extra só
com **fotos reais nunca vistas no treino** (`data_teste_real.yaml`).

---

## 1. Como tirar as fotos (≈ 15 minutos por produto)

**Quantidade:** 30 a 40 fotos de **cada** produto (use várias unidades do mesmo produto, se tiver).

1. **Fundo liso e de cor DIFERENTE do produto.** Uma cartolina ou um pano liso serve.
   - Produto claro ou com rótulo branco → fundo **azul, verde ou preto**.
   - Produto escuro → fundo **branco ou amarelo claro**.
   - Evite fundo com estampa, toalha xadrez, mesa com veios fortes.
2. **Um produto por foto**, inteiro, com **margem em volta** (não pode encostar na borda da foto).
3. **Gire o produto** entre as fotos: frente, costas, lados, de cima, inclinado, deitado.
   Mude também a distância (perto / mais longe) e a altura do celular.
4. **Luz:** de preferência perto de uma janela ou com a luz da sala. Varie um pouco entre as fotos
   (luz da janela, luz acesa). Sem flash estourado.
5. **Foco:** toque na tela em cima do produto antes de fotografar. Foto tremida → apague.
6. Se o produto tem **sabores/versões** (ex.: Fandangos presunto e queijo) e a loja precisa
   separar, cada versão é um produto (uma pasta). Se não precisa separar, junte na mesma pasta.

**Opcional, mas ajuda muito:**
- **`fundos/`**: 15 a 30 fotos da **loja de verdade sem produtos na frente**: prateleira vazia,
  balcão, cesta, caixa, bancada. É onde a câmera vai olhar.
- **Distratores**: umas 20 fotos (do mesmo jeito acima) de **outros** produtos da loja que **não**
  são da lista. Ensinam a IA a não confundir. Coloque em `fotos_distratores/outros/` e recorte com
  `python recortar.py --fotos fotos_distratores --saida distratores`.

Organize assim (o nome da pasta vira o nome da classe; sem espaço e sem acento):

```
dataset_sintetico/
  fotos/
    coca_cola_lata/      IMG_0001.jpg ...
    fandangos_90g/       ...
    biscoito_oreo/       ...
    agua_mineral_500ml/  ...
  fundos/                (opcional) prateleira_01.jpg ...
```

## 2. Recortar os produtos

```
pip install -r requirements.txt
python recortar.py
```

Abra as folhas `recortes/revisar_<produto>.jpg`. Cada recorte aparece sobre um xadrez cinza:
**se algum pedaço do fundo ficou junto ou faltou parte do produto, apague aquele `.png` (e o `.json`
de mesmo nome)**. As fotos recusadas e o motivo ficam em `recortes/relatorio.txt`.

> Se muitos recortes ficarem ruins (produto transparente, garrafa de água), use a IA de recorte:
> `pip install rembg` e depois `python recortar.py --rembg`.

## 3. Gerar o dataset

```
python gerar_cenas.py                 # 3000 treino + 600 validação + 600 teste (≈ 12 min)
python gerar_cenas.py --seed 7        # outra versão do dataset (para repetir experimentos)
```

Confira `saida/previa.jpg` (12 cenas de treino com as caixas desenhadas).

O que cada cena tem, sorteado: layout de **prateleira** (produtos lado a lado, um na frente do
outro), **espalhado** (balcão) ou **cesta** (amontoado); 1 a 8 produtos; tamanho, ângulo e leve
perspectiva; sombra; luz geral, desfoque, tremido, ruído e compressão de câmera; objetos que não
são da lista (distratores). Produto com menos de **30% visível** sai da cena (não dá para
reconhecer e confundiria o treino). A caixa marca a **parte visível** de cada produto.

Saída (`saida/dataset_yolo/`):

| Pasta / arquivo | O que é |
|---|---|
| `images/train`, `labels/train` | cenas de treino (fotos de origem só do treino) |
| `images/val`, `labels/val` | cenas de validação (outras fotos de origem) |
| `images/test`, `labels/test` | cenas de teste (outras fotos e outros fundos) |
| `images/test_real`, `labels/test_real` | **fotos reais** do teste, sem montagem – a nota mais honesta |
| `data.yaml` | para treinar (`train/val/test`) |
| `data_teste_real.yaml` | para avaliar só nas fotos reais |
| `divisao.json` | qual foto foi para qual parte (reprodutibilidade) |
| `estatisticas.json` | quantidades por classe, layout e parte |

## 4. Treinar no Colab

Compacte a pasta `saida/dataset_yolo` em `dataset_yolo.zip` e use a **Opção B** do notebook
`../treinar_modelo.ipynb` (sobe o zip, pula o Roboflow, treina e avalia nos dois testes).

## Limitações (para citar no trabalho)

- Cenas montadas não têm reflexos, sombras e oclusões 100% físicas; por isso a métrica que vale
  para a conclusão é a do **teste com fotos reais**. O ideal é completar com 50–100 fotos reais da
  loja (vários produtos juntos) anotadas à mão, só para teste.
- O recorte por cor depende de fundo liso e contrastante; produtos transparentes pedem `--rembg`.
- A técnica é conhecida na literatura como *copy-paste augmentation* / *cut-paste-learn*
  (Dwibedi et al., 2017, "Cut, Paste and Learn: Surprisingly Easy Synthesis for Instance
  Detection"; Ghiasi et al., 2021, "Simple Copy-Paste is a Strong Data Augmentation Method").
