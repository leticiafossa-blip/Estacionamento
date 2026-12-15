"""Site do IntelPark (estacionamento inteligente) — SENAI Blumenau.

Executar:  streamlit run app.py
"""

import streamlit as st

import sistema
import ui
import usuarios

st.set_page_config(page_title='IntelPark — Estacionamento SENAI',
                   page_icon=f'{sistema.RAIZ}/assets/icone.svg', layout='wide')
ui.aplicar_estilo()

aluno = st.Page('paginas/aluno.py', title='Vagas agora', icon=':material/directions_car:')
guarda = st.Page('paginas/guarda.py', title='Painel do guarda', icon=':material/dashboard:')
demo = st.Page('paginas/demonstracao.py', title='Detecção dos carros', icon=':material/videocam:')
videos = st.Page('paginas/videos.py', title='Configurar câmeras', icon=':material/settings:')
# 'Testar imagem' (paginas/imagem.py) saiu do menu a pedido da Leticia (11/12/2026): o enunciado não pede.


def tela_login():
    """Tela de entrada: aluno, guarda e administração entram com usuário e senha."""
    # Sem menu lateral antes de entrar: ele ficaria vazio (só o logo)
    st.markdown('<style>[data-testid="stSidebar"], [data-testid="stSidebarCollapsedControl"],'
                '[data-testid="stExpandSidebarButton"], [data-testid="stHeader"] img {display:none !important}</style>'
                '<div style="height:8vh"></div>', unsafe_allow_html=True)
    _, meio, _ = st.columns([1, 1.1, 1])
    with meio:
        st.image(f'{sistema.RAIZ}/assets/logo.svg', width=260)
        st.markdown('### Entrar')
        st.caption('Vagas do estacionamento do SENAI Blumenau, a partir das câmeras.')
        with st.form('login'):
            usuario = st.text_input('Usuário')
            senha = st.text_input('Senha', type='password')
            if st.form_submit_button('Entrar', type='primary', width='stretch'):
                perfil = usuarios.entrar(usuario, senha)
                if perfil:
                    st.session_state['perfil'] = perfil
                    st.session_state['usuario'] = usuario.strip().lower()
                    st.rerun()
                st.error('Usuário ou senha incorretos.')


perfil = st.session_state.get('perfil')
if perfil is None:
    st.navigation([st.Page(tela_login, title='Entrar', icon=':material/login:')], position='hidden').run()
    st.stop()

# Menu de cada perfil: aluno e guarda veem só a sua tela; a administração vê
# tudo, com as páginas de IA e configuração num grupo separado
if perfil == 'aluno':
    menu = [aluno]
elif perfil == 'guarda':
    menu = [guarda]
else:
    # Detecção dos carros e Configurar câmeras saíram do menu a pedido da Leticia
    # (15/12/2026). Continuam acessíveis à administração por /?config=1
    if st.query_params.get('config') == '1':
        st.session_state['config'] = True
    if st.session_state.get('config'):
        menu = {'': [aluno, guarda], 'Administração': [demo, videos]}
    else:
        menu = [aluno, guarda]
pagina = st.navigation(menu)

if pagina in (aluno, guarda):
    sistema.atualizar_sozinho()

# Rodapé do menu lateral: resumo ao vivo, quem entrou e o botão de sair
hora = sistema.horario_atual()
if hora is not None:
    areas = sistema.por_area(sistema.estado_em(hora))
    if not areas.empty:
        livres, total = int(areas['livres'].sum()), int(areas['capacidade'].sum())
        st.sidebar.markdown(
            f'<div style="font-size:12px;opacity:.8;margin-top:8px"><span class="ei-ponto"></span>'
            f'&nbsp; Sistema ao vivo<br><b style="font-size:13px;opacity:1">{livres} vagas livres · '
            f'{1 - livres / total:.0%} ocupado</b></div>', unsafe_allow_html=True)
st.sidebar.caption(f'Conectado como **{usuarios.NOME_PERFIL[perfil]}** ({st.session_state["usuario"]})')
if st.sidebar.button('Sair', icon=':material/logout:'):
    for chave in ('perfil', 'usuario'):
        st.session_state.pop(chave, None)
    st.rerun()

pagina.run()
