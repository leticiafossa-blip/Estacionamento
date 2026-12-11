"""Gráfico do slide "Duas contagens que se conferem": portão × câmeras na Área A/B.

Uso: python gerar_grafico_portao.py  →  slides/controle_portao.png
"""
import matplotlib
matplotlib.use('Agg')
import matplotlib.dates as mdates
import matplotlib.pyplot as plt

import sistema

AZUL, LARANJA, CINZA, TEXTO = '#1F6FEB', '#E8782B', '#8A94A6', '#1B2433'


def main():
    df = sistema.controle_por_linha()
    df = df[df['area'] == df['area'].iloc[0]].sort_values('horario')
    t = df['horario']
    correcoes = df.loc[df['corrigido'], 'horario'].tolist()

    plt.rcParams.update({'font.family': 'Segoe UI', 'font.size': 15})
    fig, ax = plt.subplots(figsize=(11.8, 5.4), dpi=150)
    fig.patch.set_facecolor('#F7F8FA')
    ax.set_facecolor('#F7F8FA')

    ax.step(t, df['fileiras'], where='post', color=AZUL, lw=3, label='Câmeras: carros parados nas fileiras')
    ax.step(t, df['linha'], where='post', color=LARANJA, lw=3, label='Portão: entradas − saídas na linha')

    # Entradas e saídas como setas sobre a linha do portão
    for _, r in df.iterrows():
        for _ in range(int(r['entradas'])):
            ax.annotate('▲', (r['horario'], r['linha']), xytext=(0, 9), textcoords='offset points',
                        ha='center', color=LARANJA, fontsize=12)
        for _ in range(int(r['saidas'])):
            ax.annotate('▼', (r['horario'], r['linha']), xytext=(0, -20), textcoords='offset points',
                        ha='center', color=LARANJA, fontsize=12)

    if correcoes:
        c = correcoes[0]
        antes = df[df['horario'] < c].iloc[-1]
        ax.axvspan(t.iloc[0] + (c - t.iloc[0]) * 0.36, c, color=LARANJA, alpha=0.08, lw=0)
        ax.text(c - (c - t.iloc[0]) * 0.5, 33.2, '1 · as duas se afastam:\ncarros entram pelo fundo,\nonde não há linha',
                ha='center', va='center', color=TEXTO, fontsize=13.5)
        ax.axvline(c, color=TEXTO, ls='--', lw=1.3)
        ax.annotate('2 · as câmeras corrigem\no portão (18:16)', (c, antes['fileiras'] + 1.5),
                    xytext=(c + (t.iloc[-1] - c) * 0.04, 33.2), color=TEXTO, fontsize=13.5, va='center',
                    arrowprops=dict(arrowstyle='->', color=TEXTO, lw=1.3))
        ax.text(c + (t.iloc[-1] - c) * 0.62, 33.2, '3 · depois, andam juntas', color=TEXTO, fontsize=13.5,
                va='center', ha='center')

    ax.set_ylim(22.5, 34.5)
    ax.set_ylabel('carros na Área A/B', color=TEXTO)
    ax.xaxis.set_major_formatter(mdates.DateFormatter('%H:%M'))
    ax.grid(axis='y', color='#E3E7EE')
    for lado in ('top', 'right'):
        ax.spines[lado].set_visible(False)
    ax.tick_params(colors=TEXTO)
    ax.legend(loc='lower right', frameon=False, fontsize=13.5)
    fig.tight_layout()
    fig.savefig('slides/controle_portao.png', facecolor=fig.get_facecolor())
    print('ok slides/controle_portao.png', len(correcoes), 'correção(ões)')


if __name__ == '__main__':
    main()
