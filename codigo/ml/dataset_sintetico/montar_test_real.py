"""
Junta as fotos reais ROTULADAS (rotular.html) no formato do YOLO.

Entrada:  test_real_para_rotular/<produto>/*.jpg + *.txt   (feito com rotular.html)
Saída:    test_real_rotulado/images/test_real/*.jpg
          test_real_rotulado/labels/test_real/*.txt
          test_real_rotulado/data_teste_real.yaml
          test_real_rotulado/resumo.txt   (fotos e caixas por produto: números para o slide)

Rodar:  python montar_test_real.py
A ordem das classes é a mesma do gerar_cenas.py (pastas em ordem alfabética).
"""
import shutil
from collections import Counter
from pathlib import Path

AQUI = Path(__file__).resolve().parent
ENTRADA = AQUI / 'test_real_para_rotular'
SAIDA = AQUI / 'test_real_rotulado'
CLASSES = ['agua_mineral_500ml', 'amendoim_japones', 'biscoito_oreo', 'coca_cola_lata', 'fandangos_90g']


def main():
    for sub in ('images/test_real', 'labels/test_real'):
        (SAIDA / sub).mkdir(parents=True, exist_ok=True)
    fotos = sorted(ENTRADA.glob('*/*.jpg'))
    rotuladas, sem_rotulo, caixas = 0, [], Counter()
    foto_por_classe = Counter()
    for f in fotos:
        txt = f.with_suffix('.txt')
        if not txt.exists():
            sem_rotulo.append(f.name)
            continue
        linhas = [l for l in txt.read_text(encoding='utf-8').splitlines() if l.strip()]
        shutil.copy2(f, SAIDA / 'images/test_real' / f.name)
        shutil.copy2(txt, SAIDA / 'labels/test_real' / txt.name)
        rotuladas += 1
        foto_por_classe[f.parent.name] += 1
        for l in linhas:
            caixas[CLASSES[int(l.split()[0])]] += 1
    nomes = '\n'.join(f'  {i}: {n}' for i, n in enumerate(CLASSES))
    (SAIDA / 'data_teste_real.yaml').write_text(
        f'# Teste com fotos reais da loja, rotuladas à mão (nunca usadas no treino)\n'
        f'train: images/test_real\nval: images/test_real\ntest: images/test_real\nnames:\n{nomes}\n', encoding='utf-8')
    resumo = [f'Fotos selecionadas: {len(fotos)}', f'Fotos rotuladas: {rotuladas}',
              f'Fotos ainda sem rótulo: {len(sem_rotulo)}', f'Caixas no total: {sum(caixas.values())}', '', 'Caixas por produto:']
    resumo += [f'  {n}: {caixas.get(n, 0)}' for n in CLASSES]
    resumo += ['', 'Fotos rotuladas por pasta:'] + [f'  {n}: {foto_por_classe.get(n, 0)}' for n in CLASSES]
    (SAIDA / 'resumo.txt').write_text('\n'.join(resumo) + '\n', encoding='utf-8')
    print('\n'.join(resumo))


if __name__ == '__main__':
    main()
