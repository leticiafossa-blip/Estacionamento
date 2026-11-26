"""Gera o material da demonstração em sala: trechos curtos e vídeos já anotados.

1. Para cada câmera, acha no corte de 1 h a janela com mais movimento e a recorta
   (sem reprocessar o vídeo) em demo/<camera>.mp4 (~10 a 20 MB).
2. Com --anotar, roda a detecção nesses trechos e grava demo/<camera>_anotado.mp4
   (H.264, toca no navegador): é o plano B se o computador da sala não der conta
   de detectar ao vivo.

Uso:
    python gerar_demo.py                      (só os trechos)
    python gerar_demo.py --anotar             (trechos + vídeos anotados)
    python gerar_demo.py --anotar --cameras h2 ab1 --duracao 120
"""

import argparse
import glob
import os
import time

import av
import cv2
import numpy as np

import estacionamento as est

RAIZ = os.path.dirname(os.path.abspath(__file__))
PASTAS = {'h1': 'H1', 'h2': 'H2', 'h3': 'H3', 'ab1': 'AB1', 'ab2': 'AB2',
          'c_rampa': 'C_Rampa', 'c_esc': 'C_Esc'}


def achar_corte(pasta):
    cortes = sorted(glob.glob(os.path.join(RAIZ, 'videos', pasta, 'corte_*.mp4')))
    return cortes[0] if cortes else None


def janela_mais_ativa(video, duracao_s):
    """Início (em s) da janela de `duracao_s` com mais movimento, medido nos quadros-chave."""
    container = av.open(video)
    stream = container.streams.video[0]
    stream.codec_context.skip_frame = 'NONKEY'
    tempos, atividade, anterior = [], [], None
    for quadro in container.decode(stream):
        pequeno = cv2.resize(quadro.to_ndarray(format='gray'), (128, 72)).astype(np.int16)
        if anterior is not None:
            tempos.append(float(quadro.time))
            atividade.append(np.abs(pequeno - anterior).mean())
        anterior = pequeno
    container.close()
    tempos, atividade = np.array(tempos), np.array(atividade)
    melhor, inicio = -1.0, 5.0
    for i, t in enumerate(tempos):
        if t < 5 or t + duracao_s > tempos[-1]:
            continue
        soma = atividade[(tempos >= t) & (tempos < t + duracao_s)].sum()
        if soma > melhor:
            melhor, inicio = soma, t
    return inicio


def extrair_trecho(video, inicio_s, duracao_s, destino):
    """Copia os pacotes de [inicio, inicio + duracao] para `destino`, sem recodificar."""
    entrada = av.open(video)
    ent = entrada.streams.video[0]
    saida = av.open(destino, 'w')
    sai = saida.add_stream_from_template(ent)
    base = float(ent.time_base)
    deslocamento, copiados = None, 0
    for pacote in entrada.demux(ent):
        if pacote.dts is None or pacote.pts is None:
            continue
        tempo = pacote.pts * base
        if deslocamento is None:
            if tempo >= inicio_s and pacote.is_keyframe:
                deslocamento = pacote.pts
            else:
                continue
        if tempo > inicio_s + duracao_s:
            break
        pacote.pts -= deslocamento
        pacote.dts -= deslocamento
        pacote.stream = sai
        saida.mux(pacote)
        copiados += 1
    saida.close()
    entrada.close()
    return copiados


def anotar(modelo, config, trecho, destino, fps_saida=5.0):
    """Detecta nos quadros do trecho e grava um MP4 H.264 com setores, caixas e painel."""
    captura = cv2.VideoCapture(trecho)
    fps = captura.get(cv2.CAP_PROP_FPS) or 30
    passo = max(1, round(fps / fps_saida))
    monitor = est.MonitorVagas(modelo, config, fps_processado=fps / passo)
    container = av.open(destino, 'w')
    stream = container.add_stream('libx264', rate=int(round(fps / passo)))
    stream.pix_fmt = 'yuv420p'
    stream.options = {'crf': '23', 'preset': 'veryfast'}
    n = 0
    try:
        while True:
            ok, frame = captura.read()
            if not ok:
                break
            if n % passo == 0:
                resumo = monitor.processar(frame)
                img = est.desenhar(frame, resumo, monitor.setores, monitor.linhas, largura_saida=960)
                h, w = img.shape[:2]
                img = img[: h - h % 2, : w - w % 2]
                if not stream.width:
                    stream.width, stream.height = img.shape[1], img.shape[0]
                for pacote in stream.encode(av.VideoFrame.from_ndarray(img, format='bgr24')):
                    container.mux(pacote)
            n += 1
        for pacote in stream.encode():
            container.mux(pacote)
    finally:
        container.close()
        captura.release()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cameras', nargs='*', default=list(PASTAS))
    parser.add_argument('--duracao', type=float, default=90.0, help='segundos de cada trecho')
    parser.add_argument('--anotar', action='store_true', help='também grava os vídeos anotados')
    parser.add_argument('--modelo', default='yolo26s.pt')
    args = parser.parse_args()

    pasta_demo = os.path.join(RAIZ, 'demo')
    os.makedirs(pasta_demo, exist_ok=True)
    modelo = None
    if args.anotar:
        from ultralytics import YOLO
        modelo = YOLO(os.path.join(RAIZ, args.modelo) if os.path.exists(os.path.join(RAIZ, args.modelo)) else args.modelo)

    for camera in args.cameras:
        corte = achar_corte(PASTAS[camera])
        if corte is None:
            print(f'{camera}: sem corte em videos/{PASTAS[camera]}')
            continue
        trecho = os.path.join(pasta_demo, f'{camera}.mp4')
        if not os.path.exists(trecho):
            t0 = time.time()
            inicio = janela_mais_ativa(corte, args.duracao)
            copiados = extrair_trecho(corte, inicio, args.duracao, trecho)
            print(f'{camera}: trecho de {args.duracao:.0f} s a partir de {inicio / 60:.1f} min '
                  f'({copiados} pacotes, {os.path.getsize(trecho) / 1e6:.1f} MB, {time.time() - t0:.0f} s)', flush=True)
        if args.anotar:
            anotado = os.path.join(pasta_demo, f'{camera}_anotado.mp4')
            if os.path.exists(anotado):
                continue
            t0 = time.time()
            config = est.carregar_config(os.path.join(RAIZ, 'config', f'{camera}.json'))
            anotar(modelo, config, trecho, anotado)
            print(f'{camera}: vídeo anotado pronto ({os.path.getsize(anotado) / 1e6:.1f} MB, '
                  f'{time.time() - t0:.0f} s)', flush=True)


if __name__ == '__main__':
    main()
