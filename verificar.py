"""Confere os casos já validados olhando as câmeras (evita consertar um e quebrar outro).

Cada caso veio de uma conferência visual das gravações de 27/08/2026.
Rodar depois de mudar setores, capacidades, relógio ou regras:

    python verificar.py
"""
import sys
import warnings

import pandas as pd

warnings.filterwarnings('ignore')
import sistema  # noqa: E402

# (horário, setor ou 'Área X', mínimo de livres, máximo de livres, o que foi visto)
CASOS = [
    ('18:01:00', 'H1 frente esquerda', 0, 0, 'carro parado na vaga da frente'),
    ('18:01:00', 'H1 frente direita', 0, 0, 'carro parado na vaga da frente'),
    ('18:04:00', 'H2 fileira esquerda', 3, 9, 'frente da fileira esquerda vazia'),
    ('18:04:00', 'H2 fundo (muro)', 2, 5, 'vagas vazias junto ao muro'),
    ('18:01:05', 'H2 fileira direita', 2, 2, 'duas vagas vazias na ponta da fileira direita'),
    ('18:03:00', 'C Esc fileira do fundo', 0, 1, 'fileira do fundo cheia'),
    ('18:05:30', 'Área A/B', 1, 6, 'dois carros acharam vaga na A/B 2 às 18:06'),
    ('18:02:00', 'A/B1 fileira da calçada', 0, 1, 'carro branco na primeira vaga da calçada'),
]


def livres(estado, alvo):
    if alvo.startswith('Área '):
        areas = sistema.por_area(estado)
        linha = areas[areas['area'] == alvo[5:]]
    else:
        linha = estado[estado['setor'] == alvo]
    return None if linha.empty else int(linha['livres'].iloc[0])


def main():
    falhas = 0
    for hora, alvo, minimo, maximo, motivo in CASOS:
        estado = sistema.estado_em(pd.Timestamp(f'2026-08-27 {hora}'))
        valor = livres(estado, alvo)
        ok = valor is not None and minimo <= valor <= maximo
        falhas += not ok
        print(f'{"OK  " if ok else "FALHA"} {hora} {alvo}: {valor} livres '
              f'(esperado {minimo}–{maximo}: {motivo})')
    estado = sistema.estado_em(pd.Timestamp('2026-08-27 18:03:00'))
    melhor = sistema.melhor_area(estado)
    areas = sistema.por_area(estado)
    ok = melhor is not None and melhor['livres'] == areas['livres'].max()
    falhas += not ok
    print(f'{"OK  " if ok else "FALHA"} melhor opção é a área com mais vagas livres '
          f'({None if melhor is None else melhor["area"]})')
    print(f'\n{len(CASOS) + 1 - falhas} de {len(CASOS) + 1} casos certos')
    sys.exit(1 if falhas else 0)


if __name__ == '__main__':
    main()
