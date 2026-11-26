"""Processa o vídeo de UMA câmera e grava os resultados para o site.

Uso:
    python processar.py h2 videos/H2/corte_ch97.mp4
    python processar.py h3 videos/H3/NVR_ch98_main_20260827000000_20260827235959.mp4
    python processar.py h3 videos/H3/NVR_....mp4 --modelo yolo26l.pt --device 0

Vídeos curtos (cortes de 1 h) são lidos inteiros. Vídeos longos do NVR (24 h,
gravados por movimento) são lidos só nos quadros-chave, e o relógio gravado na
imagem é lido automaticamente (relogio.py), porque o vídeo pula no tempo.

Saída em dados/<camera>/:
    ocupacao.csv    uma linha por setor a cada frame processado
    eventos.csv     entradas e saídas nas linhas configuradas
    fotos/          frame limpo + caixas (painel do guarda)
    relogio.json    horários lidos na imagem (vídeos longos)
    progresso.json  andamento, lido pela página "Vídeos e câmeras"
"""

import argparse
import json
import os
import shutil
import time
import traceback

import cv2
import pandas as pd
from ultralytics import YOLO

import estacionamento as est

RAIZ = os.path.dirname(os.path.abspath(__file__))
LIMITE_VIDEO_LONGO_S = 2 * 3600


def gravar_progresso(pasta, **dados):
    temporario = os.path.join(pasta, 'progresso.tmp')
    with open(temporario, 'w', encoding='utf-8') as arquivo:
        json.dump(dados, arquivo)
    os.replace(temporario, os.path.join(pasta, 'progresso.json'))


def duracao_s(video):
    capt = cv2.VideoCapture(video)
    fps = capt.get(cv2.CAP_PROP_FPS) or 30
    n = capt.get(cv2.CAP_PROP_FRAME_COUNT)
    capt.release()
    return n / fps


def ler_relogio(video, config, pasta, refazer):
    """Lê o relógio gravado na imagem e o guarda em dados/<camera>/relogio.json."""
    import relogio
    caminho = os.path.join(pasta, 'relogio.json')
    if os.path.exists(caminho) and not refazer:
        with open(caminho, encoding='utf-8') as arquivo:
            config['relogio'] = json.load(arquivo)
    else:
        info = relogio.data_do_arquivo(os.path.basename(video))
        limites = (info[1], info[2]) if info else (0, 86399)
        data = info[0] if info else config.get('inicio_gravacao', '2026-01-01')[:10]
        inicio = time.time()

        def progresso(fracao):
            gravar_progresso(pasta, status='relogio', pct=round(fracao * 0.5, 4),
                             restante_s=round((time.time() - inicio) / max(fracao, 0.01) * (1 - fracao)))
            print(f'\r    lendo o relógio da imagem: {fracao:4.0%}', end='', flush=True)

        pontos, estatisticas = relogio.ancoras(video, limites=limites, progresso=progresso)
        print(f'\n    relógio: {estatisticas}')
        if len(pontos) < 2:
            raise RuntimeError('Não consegui ler o relógio da imagem deste vídeo. '
                               'Confira se a data/hora aparece no canto superior esquerdo.')
        config['relogio'] = relogio.para_config(pontos, data)
        with open(caminho, 'w', encoding='utf-8') as arquivo:
            json.dump(config['relogio'], arquivo)
        with open(os.path.join(pasta, 'relogio_info.json'), 'w', encoding='utf-8') as arquivo:
            json.dump(dict(estatisticas, segundos=round(time.time() - inicio)), arquivo)
    config['inicio_gravacao'] = config['relogio'][0][1]
    config['persistir_estado_s'] = 12 * 3600   # gravação por movimento: sem imagem = nada mudou
    return config


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('camera', help='id da câmera (nome do JSON em config/)')
    parser.add_argument('video')
    parser.add_argument('--modelo', default='yolo26s.pt')
    parser.add_argument('--modo', choices=['auto', 'todos', 'chave'], default='auto',
                        help='todos: decodifica tudo; chave: só quadros-chave (padrão: chave se o '
                             'vídeo tiver mais de 2 h)')
    parser.add_argument('--passo', type=int, default=None,
                        help='modo todos: 1 a cada N frames (padrão: automático, 1 a cada 1–3 s)')
    parser.add_argument('--foto-s', type=float, default=None,
                        help='segundos de vídeo entre as fotos do painel (padrão: 10, ou 90 nos longos)')
    parser.add_argument('--device', default=None, help='0 para GPU, cpu para CPU')
    parser.add_argument('--dados', default=os.path.join(RAIZ, 'dados'))
    parser.add_argument('--refazer-relogio', action='store_true')
    args = parser.parse_args()

    config = est.carregar_config(os.path.join(RAIZ, 'config', f'{args.camera}.json'))
    pasta = os.path.join(args.dados, args.camera)
    os.makedirs(pasta, exist_ok=True)
    gravar_progresso(pasta, status='iniciando', pct=0)

    modo = args.modo
    if modo == 'auto':
        modo = 'chave' if duracao_s(args.video) > LIMITE_VIDEO_LONGO_S else 'todos'
    foto_s = args.foto_s if args.foto_s is not None else (90 if modo == 'chave' else 10)

    # Carrega o modelo ANTES de apagar o resultado anterior: se o download
    # falhar (rede, certificado...), o processamento antigo continua valendo
    try:
        modelo = YOLO(args.modelo)
        if args.device is not None:
            modelo.to('cpu' if args.device == 'cpu' else f'cuda:{args.device}')
            config['half'] = args.device != 'cpu'
    except Exception:
        gravar_progresso(pasta, status='erro', pct=0,
                         erro=f'Não foi possível carregar o modelo {args.modelo}. Se ele não '
                              'baixou, copie o arquivo .pt para a pasta do projeto.\n\n'
                              + traceback.format_exc()[-1000:])
        raise

    try:
        if modo == 'chave':
            config = ler_relogio(args.video, config, pasta, args.refazer_relogio)
        else:
            for velho in ('relogio.json', 'relogio_info.json'):   # de um vídeo longo anterior
                if os.path.exists(os.path.join(pasta, velho)):
                    os.remove(os.path.join(pasta, velho))
        for nome in ('ocupacao.csv', 'eventos.csv'):
            if os.path.exists(os.path.join(pasta, nome)):
                os.remove(os.path.join(pasta, nome))
        shutil.rmtree(os.path.join(pasta, 'fotos'), ignore_errors=True)
        os.makedirs(os.path.join(pasta, 'fotos'))
        inicio = time.time()
        proxima_foto = [0.0]
        base_pct = 0.5 if modo == 'chave' else 0.0     # a 1ª metade da barra é o relógio

        def progresso(i, total, frame, resumo, monitor, tempo_s):
            if tempo_s >= proxima_foto[0]:
                # Foto LIMPA + caixas em JSON: o site desenha os setores com a ocupação
                # atual (capacidade e suavização podem mudar depois do processamento)
                base = os.path.join(pasta, 'fotos', f'{int(tempo_s):06d}')
                escala = 960 / frame.shape[1]
                cv2.imwrite(base + '.jpg', cv2.resize(frame, None, fx=escala, fy=escala),
                            [cv2.IMWRITE_JPEG_QUALITY, 80])
                with open(base + '.json', 'w', encoding='utf-8') as arquivo:
                    json.dump([dict(caixa=[round(float(c) * escala) for c in v['caixa']],
                                    estacionado=bool(v['estacionado'])) for v in resumo['veiculos']],
                              arquivo)
                proxima_foto[0] = tempo_s + foto_s
            if i % 10 == 0:
                decorrido = time.time() - inicio
                pct = (i + 1) / max(total, 1)
                restante = round(decorrido / max(pct, 1e-6) - decorrido)
                gravar_progresso(pasta, status='processando', pct=round(base_pct + (1 - base_pct) * pct, 4),
                                 restante_s=restante)
                print(f'\r    {pct:5.1%} · faltam ~{restante // 60} min   ', end='', flush=True)

        registros, eventos = est.processar_video(modelo, config, args.video, passo=args.passo,
                                                 callback=progresso, modo=modo)
        pd.DataFrame(registros).to_csv(os.path.join(pasta, 'ocupacao.csv'), index=False)
        pd.DataFrame(eventos, columns=['tempo_s', 'horario', 'linha', 'sentido']).to_csv(
            os.path.join(pasta, 'eventos.csv'), index=False)
        gravar_progresso(pasta, status='concluido', pct=1,
                         duracao_s=round(time.time() - inicio))
        print(f'\n    concluído: {len(registros)} registros, {len(eventos)} passagens')
    except Exception:
        gravar_progresso(pasta, status='erro', pct=0, erro=traceback.format_exc()[-1500:])
        raise


if __name__ == '__main__':
    main()
