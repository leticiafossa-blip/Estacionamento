"""Site do Estacionamento Inteligente — SENAI Blumenau.

Executar:  streamlit run app.py
"""

import streamlit as st

import sistema
import ui

st.set_page_config(page_title='Estacionamento Inteligente — SENAI',
                   page_icon=f'{sistema.RAIZ}/assets/icone.svg', layout='wide')
ui.aplicar_estilo()

aluno = st.Page('paginas/aluno.py', title='Vagas agora', icon=':material/directions_car:', default=True)
guarda = st.Page('paginas/guarda.py', title='Painel do guarda', icon=':material/dashboard:')
demo = st.Page('paginas/demonstracao.py', title='Detecção ao vivo', icon=':material/videocam:')
videos = st.Page('paginas/videos.py', title='Câmeras e vídeos', icon=':material/settings:')
imagem = st.Page('paginas/imagem.py', title='Testar imagem', icon=':material/image_search:')
roteiro = st.Page('paginas/roteiro.py', title='Roteiro da apresentação', icon=':material/co_present:')
como = st.Page('paginas/como_funciona.py', title='Como funciona', icon=':material/schema:')

pagina = st.navigation({
    'Público': [aluno],
    'Operação': [guarda],
    'Apresentação': [roteiro, demo, como],
    'Administração': [videos, imagem],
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
