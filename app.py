"""Site do IntelPark (estacionamento inteligente) — SENAI Blumenau.

Executar:  streamlit run app.py
"""

import streamlit as st

import sistema
import ui

st.set_page_config(page_title='IntelPark — Estacionamento SENAI',
                   page_icon=f'{sistema.RAIZ}/assets/icone.svg', layout='wide')
ui.aplicar_estilo()

aluno = st.Page('paginas/aluno.py', title='Vagas agora', icon=':material/directions_car:', default=True)
guarda = st.Page('paginas/guarda.py', title='Painel do guarda', icon=':material/dashboard:')
demo = st.Page('paginas/demonstracao.py', title='Detecção dos carros', icon=':material/videocam:')
videos = st.Page('paginas/videos.py', title='Configurar câmeras', icon=':material/settings:')
# 'Testar imagem' (paginas/imagem.py) saiu do menu a pedido da Leticia (11/12/2026): o enunciado não pede.

pagina = st.navigation({
    'Público': [aluno],
    'Operação': [guarda],
    'Inteligência artificial': [demo],
    'Configuração': [videos],
})

if pagina in (aluno, guarda):
    sistema.atualizar_sozinho()

# Rodapé do menu lateral: resumo ao vivo e onde trocar o tema
hora = sistema.horario_atual()
if hora is not None:
    areas = sistema.por_area(sistema.estado_em(hora))
    if not areas.empty:
        livres, total = int(areas['livres'].sum()), int(areas['capacidade'].sum())
        st.sidebar.markdown(
            f'<div style="font-size:12px;opacity:.8;margin-top:8px"><span class="ei-ponto"></span>'
            f'&nbsp; Sistema ao vivo<br><b style="font-size:13px;opacity:1">{livres} vagas livres · '
            f'{1 - livres / total:.0%} ocupado</b></div>', unsafe_allow_html=True)
st.sidebar.caption('🌓 Tema claro/escuro: menu de três pontinhos, no canto superior direito → Settings.')

pagina.run()
