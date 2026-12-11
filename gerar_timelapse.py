"""Time-lapse de 24 h da câmera Estac. H 3 com a validação das vagas.

Cada quadro do vídeo mostra a imagem da câmera naquele horário, os carros
detectados (caixas), as fileiras pintadas pela ocupação calculada pelo sistema
e, ao lado, as vagas livres e a curva do dia até aquele momento.

Usa o que já foi processado (dados/h3) e o vídeo de 24 h do gravador.
Uso:  python gerar_timelapse.py            -> slides/timelapse_h3.mp4
      python gerar_timelapse.py --teste    -> só uma imagem (slides/timelapse_teste.jpg)
"""
import datetime as dt
import json
import os
import sys
import warnings

warnings.filterwarnings('ignore')
import logging
logging.getLogger('streamlit').setLevel(logging.ERROR)

import av
import cv2
import numpy as np
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

import estacionamento as est
import sistema

CAMERA = 'h3'
SAIDA = os.path.join('slides', 'timelapse_h3.mp4')
FPS = 15
L, A = 1920, 1080

# Cores (RGB) iguais às do site/slides
FUNDO = (15, 27, 45)
CARTAO = (24, 39, 62)
TEXTO = (238, 242, 247)
SUAVE = (175, 189, 209)
AZUL = (79, 140, 255)
VERDE, AMARELO, VERMELHO = (80, 200, 80), (230, 200, 40), (220, 60, 60)

FONTE = 'C:/Windows/Fonts/segoeui.ttf'
NEGRITO = 'C:/Windows/Fonts/segoeuib.ttf'


def fonte(tam, negrito=False):
    return ImageFont.truetype(NEGRITO if negrito else FONTE, tam)


F = dict(titulo=fonte(40, True), hora=fonte(96, True), grande=fonte(120, True), med=fonte(30, True),
         texto=fonte(26), peq=fonte(22))


def cor_taxa(taxa):
    b, g, r = est.cor_taxa(taxa)
    return (r, g, b)


config = sistema.listar_cameras()[CAMERA]
dados = sistema.ocupacao()
dados = dados[dados['camera_id'] == CAMERA].sort_values('horario')
setores_nomes = list(dict.fromkeys(dados['setor']))
por_setor = {s: dados[dados['setor'] == s].reset_index(drop=True) for s in setores_nomes}
capacidade = {s: int(por_setor[s]['capacidade'].iloc[0]) for s in setores_nomes}
CAP_TOTAL = sum(capacidade.values())

# Curva do dia (ocupação em 5 min) para o gráfico de baixo
serie = (dados.set_index('horario').groupby('setor')['ocupadas'].resample('5min').mean()
         .unstack(0).ffill().sum(axis=1) / CAP_TOTAL)


def estado(horario):
    linhas = {}
    for s, df in por_setor.items():
        i = df['horario'].searchsorted(horario, side='right') - 1
        linhas[s] = df.iloc[max(i, 0)]
    return linhas


leitor = cv2.VideoCapture(sistema.video(config))


def quadro_camera(horario):
    segundos, _ = sistema.momento_gravado(config, horario)
    leitor.set(cv2.CAP_PROP_POS_MSEC, segundos * 1000)
    ok, f = leitor.read()
    if not ok:
        return None
    f = cv2.resize(f, (1920, 1080))
    est_ = estado(horario)
    setores, linhas = est.escalar(config, f.shape[1], f.shape[0])
    resumo = dict(periodo='', eventos=[], veiculos=[], setores=[
        dict(setor=s, capacidade=capacidade[s], ocupadas=int(est_[s].ocupadas),
             livres=int(est_[s].livres), taxa=float(est_[s].taxa)) for s in setores_nomes])
    caixas = sistema.caixas_em(CAMERA, config, horario)
    if caixas and os.path.exists(caixas):
        # As caixas estão na resolução da foto salva (menor que o vídeo)
        foto = cv2.imread(caixas[:-5] + '.jpg')
        escala = f.shape[1] / foto.shape[1] if foto is not None else 1.0
        with open(caixas, encoding='utf-8') as arq:
            resumo['veiculos'] = [dict(caixa=np.array(v['caixa'], dtype=float) * escala, estacionado=v['estacionado'])
                                  for v in json.load(arq)]
    img = est.desenhar(f, resumo, [s for s in setores if s['nome'] in capacidade], linhas,
                       largura_saida=1920, painel=False)
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB), est_


def montar(horario, camera, est_):
    tela = Image.new('RGB', (L, A), FUNDO)
    d = ImageDraw.Draw(tela)
    noite = horario.hour >= 18 or horario.hour < 6

    # Cabeçalho
    d.text((48, 28), 'Validação das vagas · Estac. H 3 · 24 horas', font=F['titulo'], fill=TEXTO)
    d.text((48, 82), '27/08/2026 · cada segundo do vídeo = cerca de 35 minutos do estacionamento', font=F['texto'], fill=SUAVE)

    # Câmera
    cam = Image.fromarray(camera).resize((1248, 702))
    tela.paste(cam, (48, 140))

    # Painel da direita
    x0 = 1336
    d.rounded_rectangle((x0, 140, L - 48, 842), 20, fill=CARTAO)
    d.text((x0 + 32, 160), horario.strftime('%H:%M'), font=F['hora'], fill=TEXTO)
    selo = 'NOITE' if noite else 'DIA'
    d.rounded_rectangle((x0 + 340, 192, x0 + 340 + (130 if noite else 90), 236), 22,
                        fill=(60, 72, 130) if noite else (200, 150, 30))
    d.text((x0 + 362, 196), selo, font=F['med'], fill=TEXTO)

    livres = sum(int(est_[s].livres) for s in setores_nomes)
    ocup = 1 - livres / CAP_TOTAL
    d.text((x0 + 32, 300), 'Vagas livres nesta câmera', font=F['texto'], fill=SUAVE)
    d.text((x0 + 32, 330), f'{livres}', font=F['grande'], fill=cor_taxa(ocup))
    w = d.textlength(f'{livres}', font=F['grande'])
    d.text((x0 + 48 + w, 400), f'de {CAP_TOTAL}', font=F['med'], fill=SUAVE)

    y = 500
    for s in setores_nomes:
        r = est_[s]
        nome = s.replace('H3 ', '').capitalize()
        d.text((x0 + 32, y), nome, font=F['texto'], fill=TEXTO)
        d.text((L - 80, y), f'{int(r.livres)} livre' + ('' if int(r.livres) == 1 else 's'), font=F['texto'], fill=TEXTO, anchor='ra')
        d.rounded_rectangle((x0 + 32, y + 42, L - 80, y + 56), 7, fill=(45, 60, 85))
        d.rounded_rectangle((x0 + 32, y + 42, x0 + 32 + int((L - 112 - x0) * float(r.taxa)), y + 56), 7,
                            fill=cor_taxa(float(r.taxa)))
        y += 90

    # Legenda
    y = 700
    d.rectangle((x0 + 32, y + 6, x0 + 60, y + 30), outline=(220, 60, 60), width=3)
    d.text((x0 + 76, y), 'carro parado, achado pelo YOLO', font=F['peq'], fill=SUAVE)
    for i, (cor, rot) in enumerate(((VERDE, 'com vaga'), (AMARELO, 'quase cheia'), (VERMELHO, 'lotada'))):
        xx = x0 + 32 + i * 170
        d.rectangle((xx, y + 56, xx + 28, y + 80), fill=cor)
        d.text((xx + 40, y + 52), rot, font=F['peq'], fill=SUAVE)

    # Gráfico do dia, desenhado até o horário atual
    gx0, gx1, gy0, gy1 = 110, L - 60, 890, 1040
    d.text((48, 872), '100%', font=F['peq'], fill=SUAVE)
    d.text((70, 1020), '0%', font=F['peq'], fill=SUAVE)
    d.line((gx0, gy1, gx1, gy1), fill=(60, 75, 100), width=2)
    for h in range(0, 25, 3):
        xx = gx0 + (gx1 - gx0) * h / 24
        d.line((xx, gy0, xx, gy1), fill=(35, 50, 75), width=1)
        d.text((xx, gy1 + 6), f'{h:02d}h', font=F['peq'], fill=SUAVE, anchor='ma')
    for h0, h1 in ((0, 6), (18, 24)):
        d.text((gx0 + (gx1 - gx0) * h0 / 24 + 8, gy0 + 4), 'noite', font=F['peq'], fill=(110, 125, 150))
    ate = serie[serie.index <= horario]
    pts = [(gx0 + (gx1 - gx0) * (t.hour * 60 + t.minute) / 1440, gy1 - (gy1 - gy0) * v) for t, v in ate.items()]
    if len(pts) > 1:
        d.polygon(pts + [(pts[-1][0], gy1), (pts[0][0], gy1)], fill=(35, 70, 140))
        d.line(pts, fill=AZUL, width=4)
    xc = gx0 + (gx1 - gx0) * (horario.hour * 60 + horario.minute) / 1440
    d.line((xc, gy0 - 10, xc, gy1), fill=TEXTO, width=2)
    d.text((xc + 8, gy0 - 14), f'{ocup:.0%} ocupado', font=F['peq'], fill=TEXTO)
    return tela


def horarios():
    dia = dados['horario'].iloc[0].normalize()
    inicio = dados['horario'].iloc[0].ceil('min')
    fim = dados['horario'].iloc[-1]
    t = inicio
    while t <= fim:
        yield t
        t += pd.Timedelta(minutes=5 if t.hour < 6 or t.hour >= 22 else 2)


def main():
    if '--teste' in sys.argv:
        t = pd.Timestamp('2026-08-27 08:30')
        cam, e = quadro_camera(t)
        montar(t, cam, e).save(os.path.join('slides', 'timelapse_teste.jpg'), quality=90)
        print('ok teste')
        return
    lista = list(horarios())
    print(len(lista), 'quadros,', round(len(lista) / FPS, 1), 's')
    saida = av.open(SAIDA, 'w')
    fluxo = saida.add_stream('libx264', rate=FPS)
    fluxo.width, fluxo.height, fluxo.pix_fmt = L, A, 'yuv420p'
    fluxo.options = {'crf': '23', 'preset': 'medium'}
    ultimo = None
    for i, t in enumerate(lista):
        r = quadro_camera(t)
        if r is not None:
            ultimo = montar(t, *r)
        if ultimo is None:
            continue
        repetir = FPS * 2 if i == len(lista) - 1 else 1      # segura o último quadro 2 s
        for _ in range(repetir):
            for p in fluxo.encode(av.VideoFrame.from_image(ultimo)):
                saida.mux(p)
        if i % 50 == 0:
            print(f'{i}/{len(lista)} {t:%H:%M}', flush=True)
    for p in fluxo.encode():
        saida.mux(p)
    saida.close()
    print('ok', SAIDA)


if __name__ == '__main__':
    main()
