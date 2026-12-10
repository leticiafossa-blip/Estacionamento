"""Gera o material para os slides e o relatório, a partir dos dados processados.

    python gerar_slides.py

Cria a pasta slides/ com:
  * dia_noite_h3.png  — ocupação da Estac. H 3 ao longo do dia inteiro (dia × noite);
  * acerto.png        — contagem manual × contagem do sistema (se a planilha foi preenchida);
  * numeros.txt       — os números do projeto e o acerto, prontos para copiar.

O acerto vem de avaliacao/planilha_contagem.csv (gerada por gerar_avaliacao.py
e preenchida pelo grupo). Rode de novo sempre que a planilha mudar.
"""

import os
import sys
import warnings

warnings.filterwarnings('ignore')
import logging  # noqa: E402

logging.getLogger('streamlit').setLevel(logging.ERROR)

import matplotlib  # noqa: E402

matplotlib.use('Agg')
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

import sistema  # noqa: E402

PASTA = os.path.join(sistema.RAIZ, 'slides')
AZUL = '#2563eb'
plt.rcParams.update({'font.size': 12, 'axes.spines.top': False, 'axes.spines.right': False})


def br(numero, formato='.1f'):
    """Número com vírgula decimal, como se escreve em português."""
    return format(numero, formato).replace('.', ',')


def serie_camera(df, id_camera, persistir_s):
    """Ocupação da câmera em janelas de 10 min (mantém o último valor nos trechos sem gravação)."""
    partes = []
    for _, grupo in df[df['camera_id'] == id_camera].groupby('setor'):
        janelas = grupo.set_index('horario')[['ocupadas', 'capacidade']].resample('10min').mean()
        partes.append(janelas.ffill(limit=int(persistir_s // 600) if persistir_s else None).dropna())
    serie = pd.concat(partes).groupby(level=0).sum()
    return serie['ocupadas'] / serie['capacidade']


def grafico_dia_noite(df, cameras):
    ocupacao = serie_camera(df, 'h3', cameras['h3'].get('persistir_estado_s', 0))
    dia = ocupacao.index.min().normalize()
    fig, ax = plt.subplots(figsize=(11, 4.2), dpi=150)
    ax.fill_between(ocupacao.index, ocupacao.values, color=AZUL, alpha=0.25)
    ax.plot(ocupacao.index, ocupacao.values, color=AZUL, linewidth=2)
    for x0, x1 in ((dia, dia + pd.Timedelta(hours=6)), (dia + pd.Timedelta(hours=18), dia + pd.Timedelta(hours=24))):
        ax.axvspan(x0, x1, color='#64748b', alpha=0.12, linewidth=0)
        ax.text(x0 + pd.Timedelta(minutes=20), 1.0, 'noite', color='#475569', va='top')
    ax.set_xlim(dia, dia + pd.Timedelta(hours=24))
    ax.set_ylim(0, 1.05)
    ax.yaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0))
    ax.xaxis.set_major_locator(mdates.HourLocator(interval=3))
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
    ax.set_ylabel('ocupação')
    ax.set_title(f'Estac. H 3 — ocupação ao longo do dia ({dia:%d/%m/%Y})', loc='left')
    ax.grid(axis='y', alpha=0.3)
    fig.tight_layout()
    fig.savefig(os.path.join(PASTA, 'dia_noite_h3.png'))
    plt.close(fig)
    pico = ocupacao.idxmax()
    noite = ocupacao[(ocupacao.index.hour < 6)].mean()
    return [f'Dia × noite (H 3): pico de {ocupacao.max():.0%} às {pico:%H:%M}; '
            f'madrugada em média {noite:.0%}.']


def grafico_acerto(aval):
    fig, ax = plt.subplots(figsize=(6, 6), dpi=150)
    cores = {'dia': '#d97706', 'noite': AZUL}
    for periodo, grupo in aval.groupby('periodo'):
        ax.scatter(grupo['real'], grupo['sistema'], s=60, alpha=0.7, color=cores.get(periodo, AZUL), label=periodo)
    limite = max(aval['real'].max(), aval['sistema'].max()) + 1
    ax.plot([0, limite], [0, limite], linestyle=':', color='gray')
    ax.set_xlim(0, limite)
    ax.set_ylim(0, limite)
    ax.set_xlabel('carros contados à mão')
    ax.set_ylabel('carros contados pelo sistema')
    ax.set_title('Contagem por fileira: grupo × sistema', loc='left')
    ax.legend(title='período')
    fig.tight_layout()
    fig.savefig(os.path.join(PASTA, 'acerto.png'))
    plt.close(fig)


def resumo_acerto(aval):
    fotos = aval[['camera_id', 'tempo_s']].drop_duplicates().shape[0]
    linhas = [f'Acerto ({len(aval)} fileira(s) em {fotos} foto(s), contadas à mão pelo grupo):',
              f"  erro médio por fileira: {br(aval['erro_abs'].mean())} carro",
              f"  fileiras com contagem exata: {(aval['erro'] == 0).mean():.0%}",
              f"  erro de até 1 carro: {(aval['erro_abs'] <= 1).mean():.0%}",
              f"  tendência: {br(aval['erro'].mean(), '+.1f')} (negativo = o sistema perde carros)"]
    for por, titulo in (('periodo', 'Por período'), ('camera', 'Por câmera')):
        tabela = aval.groupby(por).agg(fileiras=('erro', 'size'), erro_medio=('erro_abs', 'mean'),
                                       exatas=('erro', lambda e: (e == 0).mean()))
        linhas.append(f'\n{titulo}:')
        for nome, r in tabela.iterrows():
            linhas.append(f'  {nome}: {int(r.fileiras)} fileiras, erro médio {br(r.erro_medio)}, '
                          f'{r.exatas:.0%} exatas')
    quem = aval.drop_duplicates(['camera_id', 'tempo_s', 'avaliador']).groupby('avaliador').size()
    linhas.append('\nQuem contou: ' + ', '.join(f'{n} ({q} foto(s))' for n, q in quem.items()))
    return linhas


def main():
    os.makedirs(PASTA, exist_ok=True)
    cameras = sistema.listar_cameras()
    df = sistema.ocupacao()
    if df.empty:
        print('Nenhum vídeo processado ainda.')
        return 1

    horas = df.groupby('camera_id')['tempo_s'].max().sum() / 3600
    analises = df[['camera_id', 'tempo_s']].drop_duplicates().shape[0]
    linhas = ['Números do projeto',
              f'  câmeras: {len(cameras)} (áreas H, A/B e C)',
              f'  vagas monitoradas: {sum(sistema.total_por_area().values())}',
              f"  fileiras calibradas: {sum(len(c['setores']) for c in cameras.values())}",
              f'  vídeo analisado: {br(horas)} h ({analises} imagens)', '']
    linhas += grafico_dia_noite(df, cameras) + ['']

    aval = sistema.resultado_avaliacao()
    if aval.empty:
        linhas.append('Acerto: a planilha avaliacao/planilha_contagem.csv ainda não foi preenchida.')
    else:
        grafico_acerto(aval)
        linhas += resumo_acerto(aval)

    texto = '\n'.join(linhas)
    with open(os.path.join(PASTA, 'numeros.txt'), 'w', encoding='utf-8') as arquivo:
        arquivo.write(texto + '\n')
    print(texto)
    print(f'\nArquivos em {PASTA}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
