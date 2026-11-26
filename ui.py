"""Componentes visuais do site (cartões, indicadores, tabela) e o estilo geral.

As páginas montam a tela com estas funções em vez de usar os widgets padrão do
Streamlit, para o site ter cara de produto. As cores acompanham o tema claro ou
escuro escolhido pelo visitante.
"""

from html import escape

import streamlit as st

import sistema

COR_STATUS = {'🟢': '#16a34a', '🟡': '#d97706', '🔴': '#dc2626'}
ROTULO_STATUS = {'🟢': 'Muitas vagas', '🟡': 'Poucas vagas', '🔴': 'Lotado'}
COR_AREA = {'H': '#2563eb', 'A/B': '#7c3aed', 'C': '#0d9488'}

_PALETAS = {
    'claro': dict(card='#ffffff', linha='#e5e9f0', texto='#0f172a', fraco='#64748b',
                  trilho='#e2e8f0', dica_fundo='#eff6ff', dica_borda='#bfdbfe', dica_texto='#1e40af'),
    'escuro': dict(card='#131c2e', linha='#22304a', texto='#e6edf3', fraco='#94a3b8',
                   trilho='#22304a', dica_fundo='#0f1d3a', dica_borda='#1e3a8a', dica_texto='#93c5fd'),
}


def status(taxa, livres=None):
    """(cor, rótulo) da ocupação: verde < 70%, amarelo < 90%, vermelho."""
    icone, rotulo = sistema.faixa(taxa, livres)
    return COR_STATUS[icone], rotulo


def html(conteudo):
    st.markdown(conteudo, unsafe_allow_html=True)


# ---------------------------------------------------------------------------
# Estilo geral
# ---------------------------------------------------------------------------
def aplicar_estilo():
    """Logo, CSS do site e variáveis de cor do tema atual. Chamar no início do app."""
    st.logo(f'{sistema.RAIZ}/assets/logo.svg', size='large', icon_image=f'{sistema.RAIZ}/assets/icone.svg')
    p = _PALETAS['escuro' if sistema.tema_escuro() else 'claro']
    html(f'''<style>
:root{{--card:{p["card"]};--linha:{p["linha"]};--texto:{p["texto"]};--fraco:{p["fraco"]};--trilho:{p["trilho"]};
--dica-fundo:{p["dica_fundo"]};--dica-borda:{p["dica_borda"]};--dica-texto:{p["dica_texto"]}}}
/* moldura do Streamlit */
[data-testid="stAppDeployButton"],[data-testid="stDecoration"],footer{{display:none!important}}
[data-testid="stHeader"]{{background:transparent}}
.block-container{{padding-top:2.2rem;padding-bottom:3rem;max-width:1400px}}
[data-testid="stSidebarNavSeparator"]{{display:none}}
[data-testid="stSidebarNav"] span[data-testid="stNavSectionHeader"],
[data-testid="stSidebarNav"] header{{font-size:10.5px;letter-spacing:.09em;text-transform:uppercase;opacity:.65}}
[data-testid="stImage"] img{{border-radius:12px}}
[data-baseweb="tab-list"]{{gap:4px}}
[data-baseweb="tab"]{{font-weight:600;padding:10px 6px}}
/* componentes */
.ei-cab{{display:flex;align-items:flex-end;gap:16px;margin:0 0 18px}}
.ei-cab h1{{font-size:26px;margin:0;padding:0;letter-spacing:-.01em;line-height:1.2}}
.ei-cab p{{margin:4px 0 0;color:var(--fraco);font-size:14px}}
.ei-vivo{{margin-left:auto;display:inline-flex;align-items:center;gap:8px;font-size:12.5px;color:var(--fraco);
background:var(--card);border:1px solid var(--linha);padding:6px 12px;border-radius:99px;white-space:nowrap}}
.ei-vivo i,.ei-ponto{{width:8px;height:8px;border-radius:50%;background:#22c55e;display:inline-block;animation:eiPulso 2s infinite}}
@keyframes eiPulso{{0%{{box-shadow:0 0 0 0 #22c55e80}}70%{{box-shadow:0 0 0 8px #22c55e00}}100%{{box-shadow:0 0 0 0 #22c55e00}}}}
.ei-grade{{display:grid;gap:14px}}
.ei-card,.ei-kpi,.ei-area{{background:var(--card);border:1px solid var(--linha);border-radius:16px}}
.ei-card{{padding:16px 18px}}
.ei-kpi{{padding:15px 18px}}
.ei-kpi span{{font-size:12.5px;color:var(--fraco)}}
.ei-kpi b{{display:block;font-size:30px;margin:4px 0 2px;letter-spacing:-.02em;color:var(--texto)}}
.ei-kpi em{{font-style:normal;font-size:12px;color:var(--fraco)}}
.ei-barra{{height:7px;border-radius:99px;background:var(--trilho);overflow:hidden;margin-top:8px}}
.ei-barra i{{display:block;height:100%;border-radius:99px}}
.ei-area{{padding:13px 15px}}
.ei-area-top{{display:flex;justify-content:space-between;align-items:center;gap:6px;flex-wrap:wrap}}
.ei-area-top b{{font-size:14.5px;white-space:nowrap;color:var(--texto)}}
.ei-chip{{font-size:11px;font-weight:600;color:var(--c);background:color-mix(in srgb,var(--c) 14%,transparent);
padding:3px 9px;border-radius:99px;white-space:nowrap}}
.ei-tag{{font-size:11px;font-weight:700;color:var(--c);background:color-mix(in srgb,var(--c) 14%,transparent);padding:2px 8px;border-radius:6px}}
.ei-num{{margin:7px 0 2px}} .ei-num b{{font-size:27px;color:var(--texto)}} .ei-num span{{font-size:12px;color:var(--fraco);margin-left:6px}}
.ei-obs{{font-size:11.5px;color:var(--fraco);margin-top:8px}}
.ei-dica{{display:flex;flex-wrap:wrap;gap:8px;align-items:center;background:var(--dica-fundo);border:1px solid var(--dica-borda);
border-radius:14px;padding:12px 14px;margin:14px 0}}
.ei-dica>b{{font-size:13px;color:var(--dica-texto);margin-right:4px}}
.ei-dir{{background:var(--card);border:1px solid var(--dica-borda);border-radius:99px;padding:5px 12px;font-size:12.5px;color:var(--texto)}}
.ei-dir b{{color:#16a34a;margin-right:4px}}
.ei-hero{{background:linear-gradient(135deg,#1d4ed8,#0ea5e9);color:#fff;border-radius:20px;padding:20px 22px}}
.ei-hero small{{opacity:.9;font-size:12.5px}}
.ei-hero .ei-big{{font-size:56px;font-weight:800;line-height:1;margin:8px 0}}
.ei-hero .ei-big span{{font-size:17px;font-weight:500;opacity:.9;margin-left:8px}}
.ei-hero .ei-barra{{background:#ffffff40;margin:4px 0 10px}} .ei-hero .ei-barra i{{background:#fff}}
.ei-melhor{{display:flex;gap:12px;align-items:center;background:var(--card);border:1px solid var(--linha);border-radius:16px;padding:13px 15px;margin:14px 0}}
.ei-melhor .ei-ic{{width:40px;height:40px;border-radius:12px;background:#16a34a22;color:#16a34a;display:grid;place-items:center;font-size:19px;flex:none}}
.ei-melhor b{{display:block;color:var(--texto)}} .ei-melhor span{{font-size:12.5px;color:var(--fraco)}}
.ei-sec{{font-size:11.5px;font-weight:600;color:var(--fraco);text-transform:uppercase;letter-spacing:.06em;margin:20px 2px 10px}}
.ei-tabela{{width:100%;border-collapse:collapse;font-size:13px;color:var(--texto)}}
.ei-tabela th{{text-align:left;font-size:11px;color:var(--fraco);font-weight:600;text-transform:uppercase;letter-spacing:.04em;
padding:10px;border-bottom:1px solid var(--linha)}}
.ei-tabela td{{padding:9px 10px;border-bottom:1px solid var(--linha)}} .ei-tabela tr:last-child td{{border-bottom:0}}
.ei-tabela .n{{text-align:right;font-variant-numeric:tabular-nums}}
.ei-mini{{width:110px;height:6px;border-radius:99px;background:var(--trilho);overflow:hidden}} .ei-mini i{{display:block;height:100%}}
.ei-cam{{display:flex;align-items:center;gap:8px;font-size:13px;color:var(--texto);margin:2px 2px 0}}
.ei-cam span{{margin-left:auto;color:var(--fraco);font-size:12.5px}}
.ei-rodape{{font-size:12px;color:var(--fraco);margin-top:26px}}
.ei-vazio{{text-align:center;padding:36px 20px;color:var(--fraco)}} .ei-vazio b{{display:block;color:var(--texto);font-size:16px;margin-bottom:4px}}
</style>''')


# ---------------------------------------------------------------------------
# Componentes
# ---------------------------------------------------------------------------
def cabecalho(titulo, subtitulo='', hora=None):
    vivo = f'<span class="ei-vivo"><i></i>ao vivo · {hora:%H:%M:%S}</span>' if hora else ''
    html(f'<div class="ei-cab"><div><h1>{escape(titulo)}</h1><p>{escape(subtitulo)}</p></div>{vivo}</div>')


def grade(itens, colunas):
    """Junta blocos HTML numa grade com `colunas` colunas (usa auto-fit no celular)."""
    largura = max(140, 480 // colunas)
    return (f'<div class="ei-grade" style="grid-template-columns:repeat(auto-fit,minmax(min(100%,{largura}px),1fr))">'
            + ''.join(itens) + '</div>')


def kpi(rotulo, valor, detalhe='', barra=None):
    trilho = ''
    if barra is not None:
        cor, _ = status(barra)
        trilho = f'<div class="ei-barra"><i style="width:{min(barra, 1) * 100:.0f}%;background:{cor}"></i></div>'
    return (f'<div class="ei-kpi"><span>{escape(rotulo)}</span><b>{escape(str(valor))}</b>'
            f'<em>{escape(detalhe)}</em>{trilho}</div>')


def cartao_area(a, observacao=''):
    """Cartão de uma área (linha do DataFrame de sistema.por_area)."""
    cor, rotulo = status(a.taxa, a.livres)
    obs = f'<div class="ei-obs">{escape(observacao)}</div>' if observacao else ''
    return (f'<div class="ei-area"><div class="ei-area-top"><b>Área {escape(a.area)}</b>'
            f'<span class="ei-chip" style="--c:{cor}">{rotulo}</span></div>'
            f'<div class="ei-num"><b>{int(a.livres)}</b><span>livres de {int(a.capacidade)}</span></div>'
            f'<div class="ei-barra"><i style="width:{min(a.taxa, 1) * 100:.0f}%;background:{cor}"></i></div>{obs}</div>')


def observacao_area(a):
    if a.sobreposta:
        return 'vista por câmeras de dois ângulos'
    if a.estimadas:
        return f'{int(a.vistas)} vagas vistas + {int(a.estimadas)} estimadas'
    return ''


def direcionar(melhores):
    if melhores.empty:
        return ('<div class="ei-dica"><b>Direcionar para</b><span class="ei-dir">'
                'Nenhuma vaga livre nos setores monitorados</span></div>')
    chips = ''.join(f'<span class="ei-dir"><b>{int(m.livres)}</b> Área {escape(m.area)} · {escape(m.setor)}</span>'
                    for m in melhores.itertuples())
    return f'<div class="ei-dica"><b>Direcionar para</b>{chips}</div>'


def tabela_setores(estado):
    linhas = ''
    for r in estado.sort_values(['area', 'camera', 'setor']).itertuples():
        cor, _ = status(r.taxa)
        linhas += (f'<tr><td><span class="ei-tag" style="--c:{COR_AREA.get(r.area, "#64748b")}">{escape(r.area)}</span></td>'
                   f'<td>{escape(r.camera)}</td><td>{escape(r.setor)}</td>'
                   f'<td class="n">{int(r.ocupadas)}/{int(r.capacidade)}</td>'
                   f'<td><div class="ei-mini"><i style="width:{min(r.taxa, 1) * 100:.0f}%;background:{cor}"></i></div></td>'
                   f'<td class="n"><b>{int(r.livres)}</b></td></tr>')
    return (f'<div class="ei-card" style="padding:4px 8px;overflow-x:auto"><table class="ei-tabela">'
            '<tr><th>Área</th><th>Câmera</th><th>Setor</th><th class="n">Ocupadas</th><th>Ocupação</th>'
            f'<th class="n">Livres</th></tr>{linhas}</table></div>')


def hero_aluno(livres, capacidade, hora):
    taxa_livre = livres / capacidade if capacidade else 0
    return (f'<div class="ei-hero"><small>Vagas livres agora</small>'
            f'<div class="ei-big">{livres}<span>de {capacidade}</span></div>'
            f'<div class="ei-barra"><i style="width:{taxa_livre * 100:.0f}%"></i></div>'
            f'<small>Atualizado às {hora:%H:%M} · estimativa por câmeras</small></div>')


def melhor_opcao(area, melhores):
    """area: linha de sistema.melhor_area; melhores: fileiras de melhores_setores."""
    if area is None:
        return ('<div class="ei-melhor"><div class="ei-ic" style="background:#dc262622;color:#dc2626">!</div>'
                '<div><b>Estacionamento lotado</b><span>Nenhuma vaga livre nos setores monitorados</span></div></div>')
    detalhe = f'{int(area["livres"])} vagas livres na área'
    fileiras = melhores[melhores['area'] == area['area']] if not melhores.empty else melhores
    if not fileiras.empty:
        f = fileiras.iloc[0]
        detalhe += f' · procure em {escape(f["setor"])} ({int(f["livres"])} livres)'
    return (f'<div class="ei-melhor"><div class="ei-ic">➜</div><div><b>Melhor opção: Área {escape(area["area"])}</b>'
            f'<span>{detalhe}</span></div></div>')


def secao(titulo):
    html(f'<div class="ei-sec">{escape(titulo)}</div>')


def vazio(titulo, texto):
    html(f'<div class="ei-card ei-vazio"><b>{escape(titulo)}</b>{escape(texto)}</div>')
