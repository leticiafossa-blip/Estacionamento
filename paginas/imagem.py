"""Testar imagem: envia um frame e vê a situação das vagas na hora."""

import os

import cv2
import numpy as np
import pandas as pd
import streamlit as st
from ultralytics import YOLO

import estacionamento as est
import sistema
import ui


@st.cache_resource
def carregar_modelo(nome):
    local = os.path.join(sistema.RAIZ, nome)
    return YOLO(local if os.path.exists(local) else nome)


ui.cabecalho('Testar imagem', 'Envie uma foto de uma câmera e veja a ocupação de cada setor na hora')

cameras = sistema.listar_cameras()
calibradas = {i: c for i, c in cameras.items() if c['setores']}
if not calibradas:
    st.info('Nenhuma câmera tem setores calibrados ainda.')
    st.stop()

c1, c2 = st.columns(2)
id_camera = c1.selectbox('Câmera', list(calibradas), format_func=lambda i: cameras[i]['camera'])
nome_modelo = c2.selectbox('Modelo', sistema.modelos_disponiveis())
config = calibradas[id_camera]
modelo = carregar_modelo(nome_modelo)

fotos = st.file_uploader('Imagens', type=['jpg', 'jpeg', 'png', 'webp'],
                         accept_multiple_files=True)
for foto in fotos or []:
    frame = cv2.imdecode(np.frombuffer(foto.read(), np.uint8), cv2.IMREAD_COLOR)
    monitor = est.MonitorVagas(modelo, config)
    resumo = monitor.analisar_imagem(frame)
    st.subheader(foto.name)
    anotado = est.desenhar(frame, resumo, monitor.setores, monitor.linhas)
    st.image(cv2.cvtColor(anotado, cv2.COLOR_BGR2RGB), width='stretch')
    st.dataframe(pd.DataFrame(resumo['setores']), hide_index=True, width='stretch')
