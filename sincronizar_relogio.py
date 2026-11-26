"""Recalibra o relógio de cada câmera lendo a hora gravada na imagem.

O site mostra todas as câmeras no MESMO segundo. Para isso, cada câmera precisa
de um "mapa" tempo do vídeo -> horário real. Os gravadores só gravam quando há
movimento, então o relógio dá saltos; poucos pontos manuais erram por segundos.
Este script lê o relógio da imagem a cada N segundos de vídeo, descarta leituras
erradas do OCR (as que não concordam com as vizinhas) e salva os pontos.

Uso:  python sincronizar_relogio.py [ids...] [--passo 15]
      (sem ids: todas as câmeras com vídeo)
Para o vídeo de 24 h (H3) recalibra só a janela das outras câmeras.
"""
import argparse
import json
import os

import cv2
import numpy as np
import pandas as pd

import estacionamento as est
import relogio
import sistema


def recalibrar(id_camera, config, passo, janela=None):
    caminho = sistema.video(config)
    leitor = cv2.VideoCapture(caminho)
    duracao = leitor.get(cv2.CAP_PROP_FRAME_COUNT) / max(leitor.get(cv2.CAP_PROP_FPS), 1)
    ocr = relogio.criar_ocr()
    inicio, fim = 0.0, duracao
    if janela:
        inicio = max(0.0, (est.tempo_em(config, janela[0]) or 0.0) - 30)
        fim = min(duracao, (est.tempo_em(config, janela[1]) or duracao) + 30)
        leitor.set(cv2.CAP_PROP_POS_MSEC, inicio * 1000)
    leituras = []          # (tempo_video, horario_lido)
    # Lê o vídeo em ordem (pular com set() a cada amostra é muito lento) e passa
    # o OCR em 2 quadros por amostra, meio segundo um do outro
    alvos = [(t, t + 0.5) for t in np.arange(inicio, fim, passo)]
    alvos = [x for par in alvos for x in par]
    k = 0
    while k < len(alvos) and leitor.grab():
        t = leitor.get(cv2.CAP_PROP_POS_MSEC) / 1000
        if t < alvos[k]:
            continue
        while k < len(alvos) and alvos[k] <= t:
            k += 1
        ok, quadro = leitor.retrieve()
        leitura = relogio.ler_imagem(ocr, quadro) if ok else None
        if not leitura:
            continue
        esperado = pd.Timestamp(est.horario_em(config, t))
        # A hora o OCR troca muito; minuto:segundo são confiáveis.
        # Escolhe a hora que deixa a leitura mais perto do esperado.
        candidatos = [esperado.normalize() + pd.Timedelta(hours=h, minutes=leitura['minuto'],
                                                           seconds=leitura['segundo'])
                      for h in range(esperado.hour - 1, esperado.hour + 2)]
        lido = min(candidatos, key=lambda c: abs((c - esperado).total_seconds()))
        if abs((lido - esperado).total_seconds()) < 3600:
            leituras.append((t, lido))
    leitor.release()
    # Mantém só leituras que concordam com uma vizinha (mesmo trecho contínuo:
    # o relógio anda junto com o vídeo, diferença de deslocamento <= 1,5 s)
    leituras.sort()
    desloc = [(lido - pd.Timestamp(0)).total_seconds() - tv for tv, lido in leituras]
    boas = []
    for i, (tv, lido) in enumerate(leituras):
        # vizinha = leitura de OUTRA amostra (os 2 quadros da mesma amostra
        # erram juntos quando o OCR confunde um dígito)
        vizinhas = [j for j in range(max(0, i - 4), min(len(leituras), i + 5))
                    if abs(leituras[j][0] - tv) >= passo / 2]
        if any(abs(desloc[j] - desloc[i]) <= 1.5 for j in vizinhas):
            boas.append((tv, lido))
    # O relógio só avança: remove o que andar para trás
    pontos = []
    for tv, lido in boas:
        if not pontos or (lido > pontos[-1][1] and tv > pontos[-1][0]):
            pontos.append((tv, lido))
    return pontos, len(leituras), duracao


def ajustar_por_busca(id_camera, config, passo=60):
    """Refina o relógio do jeito que o SITE lê o vídeo (pulando para o segundo).

    Para cada minuto do site, pega o quadro que o site mostraria e lê a hora
    gravada nele; se a diferença for pequena (< 2 min) e dois quadros seguidos
    concordarem, vira um ponto novo do relógio. Corrige os poucos segundos que
    sobram depois da calibração em sequência.
    """
    ocr = relogio.criar_ocr()
    inicio = pd.Timestamp('2026-08-27 18:00:30')
    novos = []
    for k in range(int(3540 // passo) + 1):
        alvo = inicio + pd.Timedelta(seconds=k * passo)
        t = est.tempo_em(config, alvo)
        if t is None:
            continue
        deslocs = []
        for d in (0.0, 1.0):
            quadro = sistema.quadro_em(config, est.horario_em(config, t + d))
            leitura = relogio.ler_imagem(ocr, quadro) if quadro is not None else None
            if not leitura:
                continue
            lido = alvo.normalize() + pd.Timedelta(hours=alvo.hour, minutes=leitura['minuto'],
                                                   seconds=leitura['segundo'])
            diferenca = (lido - alvo).total_seconds() - d
            if abs(diferenca) < 120:
                deslocs.append(diferenca)
        if len(deslocs) == 2 and abs(deslocs[0] - deslocs[1]) <= 1.5 and abs(deslocs[0]) > 0.5:
            novos.append([round(t, 2), f'{alvo + pd.Timedelta(seconds=deslocs[0]):%Y-%m-%d %H:%M:%S}'])
    return novos


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('ids', nargs='*')
    parser.add_argument('--passo', type=float, default=15)
    parser.add_argument('--busca', action='store_true', help='só refina pulando como o site')
    args = parser.parse_args()
    cameras = sistema.listar_cameras()
    ids = args.ids or list(cameras)
    janela = (pd.Timestamp('2026-08-27 17:58:00'), pd.Timestamp('2026-08-27 19:02:00'))
    for id_camera in ids:
        config = cameras[id_camera]
        longo = sistema.video_do_nvr(sistema.video(config))
        if args.busca:
            refinar(id_camera, config, longo)
            continue
        pontos, lidas, duracao = recalibrar(id_camera, config, args.passo, janela if longo else None)
        if len(pontos) < 5:
            print(f'{id_camera}: só {len(pontos)} leituras confiáveis, relógio mantido')
            continue
        novos = [[round(tv, 2), f'{lido:%Y-%m-%d %H:%M:%S}'] for tv, lido in pontos]
        if longo:
            # 24 h: troca só os pontos da janela no relogio.json da câmera
            arquivo = os.path.join(sistema.PASTA_DADOS, id_camera, 'relogio.json')
            with open(arquivo, encoding='utf-8') as f:
                antigos = json.load(f)
            a, b = novos[0][0], novos[-1][0]
            juntos = sorted([p for p in antigos if p[0] < a or p[0] > b] + novos)
            with open(arquivo, 'w', encoding='utf-8') as f:
                json.dump(juntos, f)
        else:
            caminho = os.path.join(sistema.PASTA_CONFIG, f'{id_camera}.json')
            with open(caminho, encoding='utf-8') as f:
                bruto = json.load(f)
            bruto['relogio'] = novos
            with open(caminho, 'w', encoding='utf-8') as f:
                json.dump(bruto, f, ensure_ascii=False, indent=2)
        print(f'{id_camera}: {len(pontos)} pontos de {lidas} leituras, '
              f'{novos[0][1][11:]} -> {novos[-1][1][11:]}', flush=True)


def refinar(id_camera, config, longo):
    novos = ajustar_por_busca(id_camera, config)
    if longo:
        arquivo = os.path.join(sistema.PASTA_DADOS, id_camera, 'relogio.json')
        with open(arquivo, encoding='utf-8') as f:
            atuais = json.load(f)
    else:
        caminho = os.path.join(sistema.PASTA_CONFIG, f'{id_camera}.json')
        with open(caminho, encoding='utf-8') as f:
            bruto = json.load(f)
        atuais = bruto['relogio']
    # Os pontos novos mandam: tira os antigos muito perto deles
    juntos = [p for p in atuais if all(abs(p[0] - n[0]) > 20 for n in novos)] + novos
    juntos.sort()
    limpos = []
    for p in juntos:      # o relógio só avança
        if not limpos or p[1] > limpos[-1][1]:
            limpos.append(p)
    if longo:
        with open(arquivo, 'w', encoding='utf-8') as f:
            json.dump(limpos, f)
    else:
        bruto['relogio'] = limpos
        with open(caminho, 'w', encoding='utf-8') as f:
            json.dump(bruto, f, ensure_ascii=False, indent=2)
    print(f'{id_camera}: {len(novos)} correções', flush=True)


if __name__ == '__main__':
    main()
