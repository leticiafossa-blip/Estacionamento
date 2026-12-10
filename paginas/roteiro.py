"""Roteiro da apresentação: o que mostrar, em que ordem, e o controle do relógio.

Página para quem apresenta (não para o aluno ou o guarda). Concentra:
  * os botões que mudam o "agora" do site (ao vivo, acelerado, congelado);
  * o passo a passo da demonstração, com links para cada página e o que falar;
  * a lista de conferência antes de entrar na sala.
"""

from datetime import datetime

import streamlit as st

import sistema
import ui

ui.cabecalho('Roteiro da apresentação', 'O que mostrar, em que ordem, e o controle do relógio do site')

janela = sistema.janela_gravada()
if janela is None:
    ui.vazio('Nenhum vídeo processado ainda', 'Processe os vídeos em Câmeras e vídeos.')
    st.stop()
inicio, fim = janela
dia = inicio.date()

# ---------------------------------------------------------------------------
# Controle do relógio
# ---------------------------------------------------------------------------
ui.secao('Relógio do site')
agora = sistema.horario_atual()
ui.html(ui.grade([
    ui.kpi('As telas mostram agora', f'{agora:%H:%M:%S}', f'gravação de {dia:%d/%m/%Y}'),
    ui.kpi('Modo', sistema.modo_relogio(), 'muda com os botões abaixo'),
    ui.kpi('Gravação com as 7 câmeras', f'{inicio:%H:%M}–{fim:%H:%M}', 'fora disso, a gravação recomeça'),
], 3))

c1, c2, c3 = st.columns(3)
with c1:
    st.markdown('**Ao vivo**')
    st.caption('O normal do produto: a gravação passa em tempo real e as telas se atualizam sozinhas.')
    if st.button('Voltar ao ao vivo', icon=':material/sensors:', width='stretch'):
        sistema.salvar_ajuste_relogio(None, 1, True)
        st.rerun()
with c2:
    st.markdown('**Mostrar o estacionamento mudando**')
    st.caption('Começa às 18:00 e passa 1 hora de gravação em 2 minutos (30×). '
               'Abra a tela do aluno ou do guarda logo depois.')
    if st.button('Acelerar (30×)', icon=':material/fast_forward:', width='stretch', type='primary'):
        sistema.salvar_ajuste_relogio(datetime.combine(dia, inicio.time()), 30, False)
        st.rerun()
with c3:
    st.markdown('**Congelar num horário**')
    st.caption('A tela fica parada nesse momento, para explicar com calma.')
    momento = st.time_input('Horário', datetime.strptime('18:45', '%H:%M').time(), step=300,
                            label_visibility='collapsed')
    if st.button('Congelar', icon=':material/pause:', width='stretch'):
        sistema.salvar_ajuste_relogio(datetime.combine(dia, momento), 0, False)
        st.rerun()
st.caption('As telas de aluno e guarda pegam o novo relógio na próxima atualização (até 10 s). '
           'Depois da apresentação, clique em **Voltar ao ao vivo**.')

# ---------------------------------------------------------------------------
# Passo a passo
# ---------------------------------------------------------------------------
ui.secao('Passo a passo (cerca de 10 minutos)')

PASSOS = [
    ('O problema', None, None,
     'Achar vaga no SENAI à noite é difícil: o motorista roda o estacionamento sem saber onde tem lugar. '
     'O guarda também não tem visão do todo. Já existem 7 câmeras, e a ideia foi usar as gravações delas.'),
    ('A tela do aluno', 'paginas/aluno.py', 'Vagas agora',
     'Mostre o total de vagas livres, a "melhor opção" e a planta colorida. É o que o aluno veria no celular '
     'antes de chegar. Diga que o número tem "~": parte das vagas fica fora da visão das câmeras e é estimada.'),
    ('O painel do guarda', 'paginas/guarda.py', 'Painel do guarda',
     'Visão geral: a faixa "Direcionar para" diz para onde mandar o próximo carro. Aba Câmeras: as 7 imagens '
     'no mesmo horário. Aba Histórico: a área H ao longo do dia inteiro, que é a comparação dia × noite.'),
    ('O estacionamento mudando', None, None,
     'Clique em "Acelerar (30×)" (acima) e volte para a tela do aluno ou do guarda: a planta e os '
     'números mudam sozinhos, como num painel de verdade.'),
    ('A IA funcionando', 'paginas/demonstracao.py', 'Detecção ao vivo',
     'Escolha a Estac. H 2 ou a C Esc. e clique em Iniciar: o YOLO marca cada carro e as fileiras mudam de cor. '
     'Se o computador estiver lento, use o modo "Vídeo já anotado" (mesmo resultado, gravado antes).'),
    ('Como funciona e resultados', 'paginas/como_funciona.py', 'Como funciona',
     'Explique o caminho vídeo → YOLO → rastreamento → fileiras → vagas, as decisões tomadas a partir dos testes, '
     'o acerto medido pelo grupo e as limitações.'),
    ('Fechamento', None, None,
     'Com as câmeras ao vivo, o mesmo sistema analisaria 1 imagem a cada 3 s por câmera, o que este computador '
     'já aguenta. Próximos passos: ligar nas câmeras, contar entradas e saídas nos portões e treinar o modelo '
     'com imagens do próprio SENAI.'),
]

for n, (titulo, pagina, rotulo, fala) in enumerate(PASSOS, start=1):
    with st.container(border=True):
        texto, link = st.columns([5, 2], vertical_alignment='center')
        texto.markdown(f'**{n}. {titulo}**')
        texto.caption(fala)
        if pagina:
            link.page_link(pagina, label=f'Abrir {rotulo}', icon=':material/open_in_new:')

# ---------------------------------------------------------------------------
# Antes de entrar na sala
# ---------------------------------------------------------------------------
ui.secao('Antes de entrar na sala')
st.markdown('''
- Abra o site uns **10 minutos antes** (`iniciar_site.bat`) e passe uma vez por cada página: a primeira
  abertura de cada uma é mais lenta, e a Detecção ao vivo carrega o modelo.
- No projetor, use o **tema claro** (menu de três pontinhos → Settings → Theme): o escuro fica apagado na tela.
- Deixe a pasta `videos` no computador: o painel tira as imagens das câmeras dela. Sem ela, o painel usa as
  fotos salvas e continua funcionando.
- Tenha um **plano B**: grave a tela fazendo este roteiro uma vez (no Windows, **Win + Alt + R** grava a janela).
- Depois de ensaiar com o relógio acelerado ou congelado, clique em **Voltar ao ao vivo**.
''')
