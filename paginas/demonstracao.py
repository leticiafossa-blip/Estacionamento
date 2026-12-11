"""Demonstração em sala: o vídeo rodando e a aplicação detectando os carros.

Usa os trechos curtos de demo/ (gerar_demo.py). Dois modos:
  * Detecção ao vivo: roda o modelo agora, quadro a quadro, e desenha os setores,
    as caixas dos carros e as vagas livres em cima do vídeo.
  * Vídeo já anotado: o mesmo resultado, gravado antes. Toca sem esperar e não
    depende da velocidade do computador (plano B).
"""

import os
import time

import cv2
import streamlit as st
from ultralytics import YOLO

import estacionamento as est
import sistema
import ui

PASTA_DEMO = os.path.join(sistema.RAIZ, 'demo')


@st.cache_resource
def carregar_modelo(nome):
    local = os.path.join(sistema.RAIZ, nome)
    return YOLO(local if os.path.exists(local) else nome)


ui.cabecalho('Detecção dos carros',
             'Veja o modelo de IA encontrar cada carro no vídeo da câmera e contar quantos há em cada fileira')
cameras = {i: c for i, c in sistema.listar_cameras().items()
           if c['setores'] and os.path.exists(os.path.join(PASTA_DEMO, f'{i}.mp4'))}
if not cameras:
    st.info('Ainda não há trechos de demonstração. No terminal, rode: `python gerar_demo.py`')
    st.stop()

c1, c2 = st.columns([2, 3])
id_camera = c1.selectbox('Câmera', list(cameras), format_func=lambda i: cameras[i]['camera'])
modo = c2.radio('Modo', ['Detecção ao vivo', 'Vídeo já anotado'], horizontal=True,
                help='O vídeo anotado é o mesmo resultado, gravado antes: toca na hora e não '
                     'depende do computador.')
trecho = os.path.join(PASTA_DEMO, f'{id_camera}.mp4')
anotado = os.path.join(PASTA_DEMO, f'{id_camera}_anotado.mp4')

if modo == 'Vídeo já anotado':
    if os.path.exists(anotado):
        st.video(anotado, autoplay=True, loop=True, muted=True)
    else:
        st.info('Este vídeo ainda não foi gerado. No terminal: `python gerar_demo.py --anotar`')
    with st.expander('Ver o vídeo original, sem detecção'):
        st.video(trecho, loop=True, muted=True)
    st.stop()

# ---------------------------------------------------------------------------
# Detecção ao vivo
# ---------------------------------------------------------------------------
a, b, c = st.columns(3)
nome_modelo = a.selectbox('Modelo', sistema.modelos_disponiveis(),
                          help='n e s são os mais rápidos; l é o mais preciso (e o mais lento).')
analises = b.slider('Análises por segundo', 1, 6, 3,
                    help='Quantas imagens por segundo o modelo analisa. Mais = mais fluido, '
                         'mas o computador precisa dar conta.')
imgsz = c.select_slider('Resolução do modelo', [480, 640, 960], value=640,
                        help='Menor = mais rápido; maior = enxerga carros mais distantes.')

# Carrega o modelo ao abrir a página: o clique em Iniciar já começa na hora
with st.spinner('Carregando o modelo…'):
    modelo = carregar_modelo(nome_modelo)

executar = st.button('▶️ Iniciar detecção ao vivo', type='primary')
quadro_tela = st.empty()
painel = st.empty()
rodape = st.empty()

if not executar:
    captura = cv2.VideoCapture(trecho)
    captura.set(cv2.CAP_PROP_POS_FRAMES, 30)
    ok, primeiro = captura.read()
    captura.release()
    if ok:
        quadro_tela.image(primeiro, channels='BGR', width='stretch')
    st.caption('Clique em **Iniciar** para rodar o modelo sobre o vídeo, ao vivo. '
               'Para parar, mude de câmera ou de página.')
    st.stop()

config = dict(cameras[id_camera])
config['imgsz'] = imgsz
# O trecho dura 90 s: a regra de "parado" e a suavização precisam caber nele
config['regras'] = {**config.get('regras', {}), 'segundos_parado': 5, 'janela_suavizacao_s': 15}

captura = cv2.VideoCapture(trecho)
fps = captura.get(cv2.CAP_PROP_FPS) or 30
passo = max(1, round(fps / analises))
monitor = est.MonitorVagas(modelo, config, fps_processado=fps / passo)

n, analisados, inicio = 0, 0, time.time()
while True:
    if not captura.grab():
        break
    if n % passo == 0:
        _, frame = captura.retrieve()
        t_modelo = time.time()
        resumo = monitor.processar(frame)
        imagem = est.desenhar(frame, resumo, monitor.setores, monitor.linhas, largura_saida=1100)
        quadro_tela.image(imagem, channels='BGR', width='stretch')
        analisados += 1
        livres = sum(s['livres'] for s in resumo['setores'])
        total = sum(s['capacidade'] for s in resumo['setores'])
        colunas = painel.columns(3)
        colunas[0].metric('Carros detectados agora', len(resumo['veiculos']))
        colunas[1].metric('Vagas livres', f'{livres} / {total}')
        colunas[2].metric('Período', 'noite 🌙' if resumo['periodo'] == 'noite' else 'dia ☀️')
        rodape.caption(f'Vídeo: {n / fps:4.0f} s de {captura.get(cv2.CAP_PROP_FRAME_COUNT) / fps:.0f} s · '
                       f'{analisados / (time.time() - inicio):.1f} análises/s · '
                       f'{(time.time() - t_modelo) * 1000:.0f} ms por imagem')
    n += 1
captura.release()
rodape.success('Fim do trecho. Clique em **Iniciar** para rodar de novo.')
