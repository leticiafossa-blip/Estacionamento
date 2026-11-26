"""Processa de uma vez todas as câmeras que estão prontas.

Uma câmera está pronta quando tem vídeo (em videos/<pasta>/), setores
calibrados e horário de início — os dois últimos são feitos no site.
Câmeras já processadas são puladas (use --refazer para processar de novo).

Uso:
    python processar_tudo.py
    python processar_tudo.py --modelo yolo26l.pt --device 0     (com GPU)
"""

import argparse
import glob
import json
import os
import subprocess
import sys

import estacionamento as est
import relogio

RAIZ = os.path.dirname(os.path.abspath(__file__))


def ja_processada(id_camera, video):
    """Processada com sucesso E depois da última troca do vídeo."""
    caminho = os.path.join(RAIZ, 'dados', id_camera, 'progresso.json')
    if not os.path.exists(caminho):
        return False
    with open(caminho, encoding='utf-8') as arquivo:
        concluida = json.load(arquivo).get('status') == 'concluido'
    return concluida and os.path.getmtime(caminho) > os.path.getmtime(video)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--modelo', default='yolo26s.pt')
    parser.add_argument('--passo', type=int, default=None,
                        help='1 a cada N frames (padrão: automático por câmera)')
    parser.add_argument('--device', default=None, help='0 para GPU, cpu para CPU')
    parser.add_argument('--refazer', action='store_true',
                        help='processa de novo as câmeras já processadas')
    args = parser.parse_args()

    feitas, puladas = [], []
    for caminho in sorted(glob.glob(os.path.join(RAIZ, 'config', '*.json'))):
        id_camera = os.path.splitext(os.path.basename(caminho))[0]
        config = est.carregar_config(caminho)
        video = est.localizar_video(config, os.path.join(RAIZ, 'videos'))

        falta = []
        if video is None:
            falta.append(f"vídeo em videos/{config.get('pasta', id_camera)}")
        if not config['setores']:
            falta.append('setores (site, aba 2)')
        if not config.get('inicio_gravacao') and not relogio.data_do_arquivo(os.path.basename(video or '')):
            falta.append('horário de início (site, aba 1)')
        if falta:
            puladas.append(f"{config['camera']}: falta {', '.join(falta)}")
            continue
        if ja_processada(id_camera, video) and not args.refazer:
            puladas.append(f"{config['camera']}: já processada (use --refazer)")
            continue

        print(f"\n>>> {config['camera']}: {os.path.relpath(video, RAIZ)}", flush=True)
        comando = [sys.executable, os.path.join(RAIZ, 'processar.py'), id_camera, video,
                   '--modelo', args.modelo]
        if args.passo is not None:
            comando += ['--passo', str(args.passo)]
        if args.device is not None:
            comando += ['--device', args.device]
        resultado = subprocess.run(comando, cwd=RAIZ)
        (feitas if resultado.returncode == 0 else puladas).append(
            config['camera'] if resultado.returncode == 0 else f"{config['camera']}: ERRO")

    print('\n=== Resumo ===')
    print('Processadas:', ', '.join(feitas) or 'nenhuma')
    for linha in puladas:
        print(' -', linha)


if __name__ == '__main__':
    main()
