"""Gera as imagens dos slides em slides/fotos a partir dos vídeos (rodar da pasta do projeto: python gerar_imagens_slides.py)."""
import os, sys, copy, datetime as dt, warnings
warnings.filterwarnings('ignore')
sys.path.insert(0, os.getcwd())
import cv2, numpy as np
import estacionamento as est
import sistema
from ultralytics import YOLO

SAIDA = os.path.join('slides', 'fotos')
os.makedirs(SAIDA, exist_ok=True)
modelo = YOLO('yolo26s.pt')
cams = sistema.listar_cameras()
DIA = dt.date(2026, 8, 27)


def quadro(id_cam, hora, video=None):
    c = cams[id_cam]
    t = est.tempo_em(c, dt.datetime.combine(DIA, dt.time(*hora)))
    cap = cv2.VideoCapture(video or sistema.video(c))
    cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
    ok, f = cap.read()
    assert ok, (id_cam, hora, t)
    return f


def salvar(nome, img, largura=1600):
    img = cv2.resize(img, (largura, round(img.shape[0] * largura / img.shape[1])), interpolation=cv2.INTER_AREA)
    cv2.imwrite(os.path.join(SAIDA, nome), img, [cv2.IMWRITE_JPEG_QUALITY, 88])
    print('ok', nome)


def etiqueta(img, texto, x, y, escala=1.4, cor=(255, 255, 255), fundo=(20, 20, 20)):
    (w, h), b = cv2.getTextSize(texto, cv2.FONT_HERSHEY_SIMPLEX, escala, 3)
    cv2.rectangle(img, (x - 12, y - h - 14), (x + w + 12, y + b + 8), fundo, -1)
    cv2.putText(img, texto, (x, y), cv2.FONT_HERSHEY_SIMPLEX, escala, cor, 3, cv2.LINE_AA)


NOMES = {2: 'carro', 3: 'moto', 5: 'onibus', 7: 'caminhao'}

# 1) O processo numa câmera: H 2 às 18:40 (noite)
f = quadro('h2', (18, 40, 0))
salvar('1_camera.jpg', f)
r = modelo.predict(f, imgsz=960, conf=0.20, classes=[2, 3, 5, 7], verbose=False)[0]
yolo = f.copy()
for (x1, y1, x2, y2), cl, cf in zip(r.boxes.xyxy.cpu().numpy().astype(int), r.boxes.cls.cpu().numpy().astype(int),
                                     r.boxes.conf.cpu().numpy()):
    cv2.rectangle(yolo, (x1, y1), (x2, y2), (40, 200, 255), 4)
    cv2.putText(yolo, f'{NOMES[cl]} {cf:.2f}', (x1, max(30, y1 - 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (40, 200, 255), 2, cv2.LINE_AA)
salvar('2_yolo.jpg', yolo)
print('carros detectados H2:', len(r.boxes))
mon = est.MonitorVagas(modelo, cams['h2'])
res = mon.analisar_imagem(f)
s, l = est.escalar(cams['h2'], f.shape[1], f.shape[0])
salvar('3_fileiras.jpg', est.desenhar(f, res, s, l, largura_saida=f.shape[1], painel=True))

# 2) Professor (ROI única) x grupo (fileiras): mesma imagem
roi = f.copy()
pts = np.vstack([x['poligono'] for x in s])
casco = cv2.convexHull(pts.astype(np.int32))
camada = roi.copy(); cv2.fillPoly(camada, [casco], (230, 160, 40)); roi = cv2.addWeighted(camada, 0.25, roi, 0.75, 0)
cv2.polylines(roi, [casco], True, (230, 160, 40), 5)
n = 0
for x1, y1, x2, y2 in r.boxes.xyxy.cpu().numpy().astype(int):
    dentro = cv2.pointPolygonTest(casco, (float((x1 + x2) / 2), float((y1 + y2) / 2)), False) >= 0
    if dentro:
        n += 1
        cv2.rectangle(roi, (x1, y1), (x2, y2), (40, 200, 255), 4)
etiqueta(roi, f'ROI unica: {n} veiculos', 40, roi.shape[0] - 50)
salvar('4_roi_unica.jpg', roi)

# 3) Linha do portão na A/B 1: carro entrando às 18:31:53
c = cams['ab1']
f = quadro('ab1', (18, 31, 52))
s, l = est.escalar(c, f.shape[1], f.shape[0])
vazio = dict(periodo='', eventos=[], veiculos=[], setores=[dict(setor=x['nome'], taxa=0, livres=0, capacidade=0, ocupadas=0) for x in s])
img = est.desenhar(f, vazio, [], l, largura_saida=f.shape[1], painel=False)
etiqueta(img, 'ENTRADA 18:31:54', 40, img.shape[0] - 50, fundo=(160, 90, 20))
salvar('5_linha_ab1.jpg', img)

# 4) Zoom na fileira distante (C Esc.)
c = cams['c_esc']
f = quadro('c_esc', (18, 40, 0))
sem = copy.deepcopy(c)
for x in sem['setores']:
    x.pop('zoom', None)
for nome, cfg in (('6_sem_zoom.jpg', sem), ('7_com_zoom.jpg', c)):
    res = est.MonitorVagas(modelo, cfg).analisar_imagem(f)
    s, l = est.escalar(cfg, f.shape[1], f.shape[0])
    img = est.desenhar(f, res, s, l, largura_saida=f.shape[1], painel=False)
    fundo = [x for x in res['setores'] if 'fundo' in x['setor']][0]
    for v in res['veiculos']:
        x1, y1, x2, y2 = np.array(v['caixa']).astype(int)
        cv2.rectangle(img, (x1, y1), (x2, y2), (40, 200, 255), 3)
    print(nome, fundo)
    salvar(nome, img)

# 5) Dia x noite na H 3 (vídeo de 24 h)
c = cams['h3']
for nome, hora in (('8_h3_dia.jpg', (10, 0, 0)), ('9_h3_noite.jpg', (20, 0, 0))):
    f = quadro('h3', hora)
    res = est.MonitorVagas(modelo, c).analisar_imagem(f, dt.datetime.combine(DIA, dt.time(*hora)))
    s, l = est.escalar(c, f.shape[1], f.shape[0])
    salvar(nome, est.desenhar(f, res, s, l, largura_saida=f.shape[1], painel=False))
