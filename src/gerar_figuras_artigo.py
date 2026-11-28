"""Gera os PDFs vetoriais usados no artigo a partir das frentes arquivadas."""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.lines import Line2D
from matplotlib.patches import FancyBboxPatch
from matplotlib.ticker import FuncFormatter, LogLocator, MaxNLocator, NullFormatter, StrMethodFormatter
import numpy as np

from experiments.config import INSTANCES
from interpretacao_final import ALGORITMOS
from presentation.analysis import analyze_instance, load_campaigns
from problem import PROJECT_ROOT, energy_scale, read_instance


DESTINO = PROJECT_ROOT / "data/output/artigo/figuras"
DADOS_DIDATICOS = PROJECT_ROOT / "src/presentation/data"
ROTULOS = dict(zip(ALGORITMOS, ("PD", "Oci.", "AGE", "SPEA2", "MOEA/D", "VNS-r")))
CORES = dict(zip(ALGORITMOS, ("#5b6470", "#00796d", "#2459a9", "#7449a3", "#bd570c", "#b23c52")))
MARCADORES = dict(zip(ALGORITMOS, ("s", "o", "^", "D", "+", "x")))
LARGURA_COLUNA = 3.45


def carregar_dados():
    campanhas, referencias, _ = load_campaigns()
    dados = []
    for numero, spec in enumerate(INSTANCES, 1):
        nome = spec.path.stem
        execucoes = [r for r in campanhas[nome] if r.algorithm in ALGORITMOS]
        resumo, registros, camadas = analyze_instance(execucoes, referencias[nome])
        escala, _ = energy_scale(read_instance(spec.path))
        # A deduplicação e a dominância usam o TEC inteiro da instância.
        nuvens = {
            metodo: sorted({p for r in execucoes if r.algorithm == metodo for p in r.points})
            for metodo in ALGORITMOS
        }
        dados.append({
            "id": f"I{numero}",
            "nuvens": nuvens,
            "fronteira": sorted(p for p, camada in camadas.items() if camada == 1),
            "escala_tec": escala,
            "camadas": resumo["rank_count"],
            "metricas": {m: resumo["algorithms"][m]["metrics"] for m in ALGORITMOS},
            "hv_execucoes": {
                m: [r["HV"] for r in registros if r["algorithm"] == m and r["HV"] is not None]
                for m in ALGORITMOS
            },
        })
    return dados


def exemplo_tou():
    instancia = json.loads((DADOS_DIDATICOS / "didatica.json").read_text(encoding="utf-8"))
    trace = json.loads((DADOS_DIDATICOS / "trace_heuristica.json").read_text(encoding="utf-8"))
    fig, eixos = plt.subplots(2, 1, figsize=(LARGURA_COLUNA, 2.0), sharex=True, layout="constrained")
    for ax, (chave, titulo) in zip(eixos, (("antes", "Antes da espera"), ("depois", "Depois da espera"))):
        dados = trace["soltura"][chave]
        ax.axvspan(*instancia["peak"], color="#fae1c9", zorder=0)
        for bloco in dados["blocks"]:
            maquina = bloco["machine"]
            inicio = bloco["start"]
            espera = bloco["wait"]
            setup = bloco["setup"]
            if setup:
                ax.barh(maquina, setup, left=inicio - espera - setup, height=.59, color="#b9c1cb")
            if espera:
                ax.barh(maquina, espera, left=inicio - espera, height=.59, color="#efac72")
                ax.text(inicio - espera / 2, maquina, "E", ha="center", va="center", fontsize=6)
            duracao = bloco["end"] - inicio
            ax.barh(maquina, duracao, left=inicio, height=.59, color="#a9c7ea", edgecolor="#356ca5", linewidth=.35)
            ax.text(inicio + duracao / 2, maquina, f"T{bloco['job'] + 1}", ha="center", va="center", fontsize=6.5)
        ax.set(title=titulo, yticks=[0, 1, 2], yticklabels=["M1", "M2", "M3"], ylim=(2.6, -.6))
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y", length=0)
    limite = trace["soltura"]["depois"]["cmax"]
    eixos[-1].set(xlim=(0, limite + .2), xticks=[0, 5, 10, 13, limite], xlabel="Tempo (h)")
    return fig


def fluxo_experimental():
    fig, ax = plt.subplots(figsize=(LARGURA_COLUNA, 2.38), layout="constrained")
    ax.set(xlim=(0, 1), ylim=(0, 1))
    ax.axis("off")
    blocos = [
        (.06, .865, .88, .11, "Instância: tarefas, máquinas, modos e tarifa TOU", "#eef3f9"),
        (.06, .637, .88, .160, "Sequência por máquina de triplas\n(tarefa, modo, espera)\nAvaliador de viabilidade, $C_{\\max}$ e TEC", "#eef3f9"),
        (.025, .365, .295, .216, "PD exata\nCertifica quando\nconclui a prova", "#f6f8fa"),
        (.353, .365, .295, .216, "Construtiva\n+ ociosidade\nModos e inícios", "#eef6f4"),
        (.680, .365, .295, .216, "Meta-heurísticas\n30 réplicas\npor método", "#f6f8fa"),
        (.06, .185, .88, .106, "Frentes finais da campanha principal", "#eef3f9"),
        (.06, .025, .88, .105, "União por instância e filtro de não dominância $\\to P_i^*$", "#e5f2ed"),
    ]
    for x, y, w, h, texto, cor in blocos:
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=.008", fc=cor, ec="#687687", lw=.65))
        ax.text(x + w / 2, y + h / 2, texto, ha="center", va="center", fontsize=6.6)
    setas = [(.5, .865, .797), (.5, .185, .130)]
    for x in (.1725, .5, .8275):
        setas.extend(((x, .637, .581), (x, .365, .291)))
    for x, inicio, fim in setas:
        ax.annotate("", (x, fim), (x, inicio),
                    arrowprops={"arrowstyle": "-|>", "color": "#526173", "lw": .7, "mutation_scale": 7})
    return fig


def legenda(fig, metodos, fronteira=False, colunas=None):
    itens = [
        Line2D([], [], linestyle="none", marker=MARCADORES[m], color=CORES[m],
               label=ROTULOS[m], markersize=4.1)
        for m in metodos
    ]
    if fronteira:
        itens.append(Line2D([], [], color="#20252b", lw=1, label=r"$P_i^*$"))
    fig.legend(handles=itens, loc="outside lower center", ncols=colunas or len(itens), frameon=False,
               handlelength=1.25, columnspacing=1.15)


def painel_pareto(ax, dado, titulo, recorte=False, compacto=False):
    escala = dado["escala_tec"]
    xs = []
    for metodo, pontos in dado["nuvens"].items():
        if pontos:
            x, y = zip(*pontos)
            xs.extend(x)
            ax.scatter(x, [c / escala for c in y], s=2.2 if compacto else 5,
                       marker=MARCADORES[metodo], color=CORES[metodo], alpha=.43,
                       linewidths=.28 if compacto else .40, zorder=2)
    x, y = zip(*dado["fronteira"])
    ax.step(x, [c / escala for c in y], where="post", color="#20252b", lw=1.03, zorder=3)
    log = not recorte and max(xs) / min(xs) > 4
    if log:
        ax.set_xscale("log")
        ax.xaxis.set_major_locator(LogLocator(base=10, subs=(1, 2, 5), numticks=6))
        ax.xaxis.set_minor_formatter(NullFormatter())
    elif recorte:
        ax.set(xlim=(57, 260), ylim=(145, 470))
    if not log:
        ax.xaxis.set_major_locator(MaxNLocator(nbins=2 if compacto else 5, integer=True))
    ax.yaxis.set_major_locator(MaxNLocator(nbins=3 if compacto else 4))
    if compacto:
        inicio, fim = ax.get_xlim()
        marcas = [t for t in ax.get_xticks() if inicio <= t <= fim]
        if len(marcas) > 3:
            ax.set_xticks([marcas[0], marcas[len(marcas) // 2], marcas[-1]])
        ax.set_title(titulo + (" · log" if log else ""), loc="left", fontsize=6.55)
        ax.tick_params(labelsize=5.65, pad=2)
    else:
        ax.set(xlabel=r"$C_{\max}$ (min" + (", escala log)" if log else ")"), ylabel="TEC")
        ax.set_title(titulo, loc="left")
    if log:
        ax.xaxis.set_major_formatter(StrMethodFormatter("{x:.0f}"))
    ax.grid(axis="both")


def fronteira_i4(dado):
    fig, eixos = plt.subplots(2, 1, figsize=(LARGURA_COLUNA, 3.20), layout="constrained")
    painel_pareto(eixos[0], dado, "I4 · União das frentes")
    painel_pareto(eixos[1], dado, "I4 · Região da primeira camada", recorte=True)
    legenda(fig, [m for m in ALGORITMOS if dado["nuvens"][m]], fronteira=True, colunas=3)
    return fig


def frentes_sobrepostas(dados):
    fig, eixos = plt.subplots(3, 3, figsize=(LARGURA_COLUNA, 3.18), layout="constrained")
    for ax, dado in zip(eixos.flat, dados):
        painel_pareto(ax, dado, dado["id"], compacto=True)
    fig.supxlabel(r"$C_{\max}$ (min)", fontsize=6.75)
    fig.supylabel("TEC", fontsize=6.75)
    legenda(fig, ALGORITMOS, fronteira=True, colunas=4)
    return fig


def hv_tempo(dados):
    fig, eixos = plt.subplots(2, 1, figsize=(LARGURA_COLUNA, 3.15),
                              sharex=True, layout="constrained")
    for ax, campo, unidade, titulo in zip(
        eixos, ("HV", "wall_s"), ("HV", "Tempo (s)"), ("Qualidade das frentes", "Esforço computacional")
    ):
        for j, metodo in enumerate(ALGORITMOS):
            valores = [
                (i + (j - 2.5) * .10, d["metricas"][metodo][campo]["mean"])
                for i, d in enumerate(dados, 1) if d["metricas"][metodo]["HV"]["n"]
            ]
            x, y = zip(*valores)
            ax.plot(x, y, linestyle="none", marker=MARCADORES[metodo], markersize=4.1,
                    color=CORES[metodo], markeredgewidth=.75)
        ax.set_ylabel(unidade)
        ax.set_title(titulo, loc="left")
        ax.grid(axis="y")
    eixos[0].yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:.2f}".replace(".", ",")))
    eixos[1].set_yscale("log")
    eixos[1].set(xlabel="Instância", xticks=range(1, 10), xticklabels=[d["id"] for d in dados])
    legenda(fig, ALGORITMOS, colunas=3)
    return fig


def escore_miranda(dados):
    fig, eixos = plt.subplots(3, 3, figsize=(LARGURA_COLUNA, 3.14),
                              sharey=True, layout="constrained")
    for indice, (ax, dado) in enumerate(zip(eixos.flat, dados)):
        for y, metodo in enumerate(ALGORITMOS):
            est = dado["metricas"][metodo]["Eq36"]
            if est["n"]:
                media = est["mean"]
                ax.errorbar(media, y, xerr=[[media - est["min"]], [est["max"] - media]],
                            fmt=MARCADORES[metodo], color=CORES[metodo], linewidth=.86,
                            markersize=3.8, markeredgewidth=.72, capsize=1.6 if est["n"] > 1 else 0,
                            clip_on=False)
        r = dado["camadas"]
        ax.set(xlim=(1, r), ylim=(len(ALGORITMOS) - .53, -.48), xticks=[1, r],
               yticks=range(len(ALGORITMOS)), yticklabels=[ROTULOS[m] for m in ALGORITMOS])
        ax.set_title(f"{dado['id']}  ·  $R_i={r}$", loc="left", fontsize=6.45)
        ax.grid(axis="x")
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y", length=0, pad=2.5, labelleft=indice % 3 == 0, labelsize=6.2)
        ax.tick_params(axis="x", labelsize=6.2, pad=2)
    return fig


def mapa_participacao(dados):
    valores = np.full((len(dados), len(ALGORITMOS)), np.nan)
    for i, dado in enumerate(dados):
        for j, metodo in enumerate(ALGORITMOS):
            media = dado["metricas"][metodo]["Purity"]["mean"]
            if media is not None:
                valores[i, j] = 100 * media

    fig, ax = plt.subplots(figsize=(LARGURA_COLUNA, 2.38), layout="constrained")
    cores = LinearSegmentedColormap.from_list("participacao", ["#f7fafc", "#78bbbd", "#175970"])
    cores.set_bad("#e1e3e6")
    mapa = ax.imshow(np.ma.masked_invalid(valores), cmap=cores, vmin=0, vmax=100, aspect="auto")
    for (i, j), valor in np.ndenumerate(valores):
        if np.isnan(valor):
            rotulo = "—"
        elif 0 < valor < .1:
            rotulo = "<0,1"
        else:
            rotulo = f"{valor:.1f}".replace(".", ",")
        ax.text(j, i, rotulo, ha="center", va="center", color="white" if valor >= 62 else "#18232b",
                fontsize=6.8, fontweight="bold" if valor >= 95 else "normal")
    ax.set_xticks(range(len(ALGORITMOS)), labels=[ROTULOS[m] for m in ALGORITMOS])
    ax.set_yticks(range(len(dados)), labels=[d["id"] for d in dados])
    ax.set_xticks(np.arange(.5, len(ALGORITMOS)), minor=True)
    ax.set_yticks(np.arange(.5, len(dados)), minor=True)
    ax.grid(which="minor", color="white", linewidth=1.0)
    ax.tick_params(which="both", length=0, labelsize=6.6)
    for spine in ax.spines.values():
        spine.set_visible(False)
    barra = fig.colorbar(mapa, ax=ax, ticks=[0, 25, 50, 75, 100], pad=.025)
    barra.set_label("Participação média (%)", fontsize=6.7)
    barra.ax.tick_params(labelsize=6.6)
    return fig


def distribuicao_hv(dados):
    fig, eixos = plt.subplots(3, 3, figsize=(LARGURA_COLUNA, 3.22),
                              sharey=True, layout="constrained")
    orientacao = {"orientation": "horizontal"} if matplotlib.__version_info__[:2] >= (3, 10) else {"vert": False}
    for indice, (ax, dado) in enumerate(zip(eixos.flat, dados)):
        for y, metodo in enumerate(ALGORITMOS):
            valores = dado["hv_execucoes"][metodo]
            cor = CORES[metodo]
            if len(valores) > 1:
                ax.boxplot(
                    valores, positions=[y], widths=.57, patch_artist=True,
                    showmeans=True, manage_ticks=False, **orientacao,
                    boxprops={"facecolor": cor, "edgecolor": cor, "alpha": .47, "linewidth": .7},
                    medianprops={"color": "#17222b", "linewidth": .85},
                    meanprops={"marker": "o", "markersize": 2.6, "markerfacecolor": "white",
                               "markeredgecolor": "#17222b", "markeredgewidth": .55},
                    whiskerprops={"color": cor, "linewidth": .75},
                    capprops={"color": cor, "linewidth": .75},
                    flierprops={"marker": "o", "markersize": 2.3, "markeredgecolor": cor,
                                "markerfacecolor": "none", "markeredgewidth": .55},
                )
            elif valores:
                ax.plot(valores[0], y, marker="D", color=cor, markersize=3.6)
            else:
                ax.text(.055, y, "sem frente", transform=ax.get_yaxis_transform(),
                        va="center", fontsize=5.4, color="#667380")
        ax.set(ylim=(len(ALGORITMOS) - .54, -.46), yticks=range(len(ALGORITMOS)),
               yticklabels=[ROTULOS[m] for m in ALGORITMOS])
        ax.set_title(dado["id"], loc="left", fontsize=6.7)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=3))
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}".replace(".", ",")))
        ax.margins(x=.075)
        ax.grid(axis="x")
        ax.spines["left"].set_visible(False)
        ax.tick_params(axis="y", length=0, pad=2.5, labelleft=indice % 3 == 0, labelsize=6.2)
        ax.tick_params(axis="x", labelsize=6.0, pad=2)
    fig.supxlabel("Hipervolume", fontsize=6.8)
    return fig


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DESTINO)
    destino = parser.parse_args().output_dir
    destino.mkdir(parents=True, exist_ok=True)
    dados = carregar_dados()
    with plt.rc_context({
        "font.size": 7.5, "axes.titlesize": 8.2, "axes.titleweight": "bold",
        "axes.labelsize": 7.4, "axes.labelcolor": "#34404c", "axes.edgecolor": "#a5afb9",
        "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
        "axes.linewidth": .55, "axes.titlelocation": "left", "grid.color": "#dee5eb",
        "grid.linewidth": .55, "xtick.color": "#34404c", "ytick.color": "#34404c",
        "xtick.major.size": 2.6, "ytick.major.size": 2.6, "legend.fontsize": 7.2,
        "pdf.fonttype": 42, "savefig.facecolor": "white",
    }):
        plots = [
            ("exemplo-tou", exemplo_tou, ()),
            ("fluxo-experimental", fluxo_experimental, ()),
            ("front-i4", fronteira_i4, (dados[3],)),
            ("hv-tempo", hv_tempo, (dados,)),
            ("escore-miranda", escore_miranda, (dados,)),
            ("frentes-completas", frentes_sobrepostas, (dados,)),
            ("participacao", mapa_participacao, (dados,)),
            ("distribuicao-hv", distribuicao_hv, (dados,)),
        ]
        for nome, gerar, argumentos in plots:
            fig = gerar(*argumentos)
            caminho = destino / f"{nome}.pdf"
            fig.savefig(caminho, metadata={"Creator": "Matplotlib", "CreationDate": None})
            plt.close(fig)
            print(caminho)


if __name__ == "__main__":
    main()
