"""Interpretação final: três réguas, nove instâncias, um pódio. Números de data/trace_interpretacao.json."""

from manim import (
    Create, Dot, FadeIn, FadeOut, GrowFromEdge, Indicate, LaggedStart, Line, Polygon, Rectangle, Square,
    Transform, Triangle, VGroup, ValueTracker, VMobject, always_redraw, linear, smooth, LEFT, RIGHT, UP,
)

from fabrica import EIXO, CenaContinua, plano, rotulo
from introducao import FRENTE, plano_objetivos
from visual import (
    COLORS, CORAL, FUNDO, GOLD, GRID, HERE, INK, MUTED,
    axes, dots, left, pos, pt, read_json, staircase, text,
)

D = read_json(HERE / "data" / "trace_interpretacao.json")
PEQ, GIG = D["pequena"], D["gigante"]
NAO_EXATOS = ("ociosidade", "age", "spea2", "moead", "vns_vnd_new")
METODOS = ("exact_dp", *NAO_EXATOS)
NOME = {"exact_dp": "DP exata", "ociosidade": "Ociosidade", "age": "AGE-MOEA", "spea2": "SPEA2",
        "moead": "MOEA/D", "vns_vnd_new": "VNS/VND"}
# DP em branco: o dourado já significa a fronteira de referência.
COR = {m: COLORS[m] for m in METODOS} | {"exact_dp": INK}
REF = D["hv_reference"]
METRICAS = {"hv": "hipervolume", "participacao": "participação", "rank": "rank ponderado"}
F_PEQ = f"Campanha · 6 tarefas × 2 máquinas · execução {D['execucao']} (seed 1001) de cada método"
F_MEDIA = "Campanha · média de 30 execuções (DP e ociosidade: uma) · data/output/interpretacao_final"
XMAX = 1.25


def curta(nome):
    n, m = nome.split("_")[:2]
    return f"{n}×{m}" + ("*" if nome.endswith("derivada") else "")


def quadro_base(final=False):
    """Gantt do plano de 15 h e plano de objetivos da instância didática."""
    p = plano(15)
    barras = VGroup(*(VGroup(EIXO.setup(b), EIXO.espera(b), EIXO.bloco(b)) for b in p["blocks"]))
    axis, labels = plano_objetivos((5.02, .35), 2.75, 2.7)
    ponto = Dot(axis.c2p(p["cmax"], p["tec"]), radius=.11, color=GOLD)
    extra = VGroup()
    if final:
        escada = staircase(axis, FRENTE, GOLD).set_stroke(opacity=.35)
        extra = VGroup(escada, dots(axis, FRENTE, GOLD, .05).set_opacity(.35),
                       text("instância didática · ilustração", 15, MUTED).move_to(pos(4.95, -2.1)))
    return barras, VGroup(axis, labels), ponto, extra


def plano_pequeno():
    return axes((0, XMAX, .25), (0, XMAX, .25), center=(-2.6, -.22), width=7.0, height=4.0,
                x_label="Cmax normalizado", y_label="TEC normalizado", numbers=True)


def legenda(x=2.75, y=1.5, metodos=METODOS, gap=.42):
    return VGroup(*(VGroup(Dot(pos(x, y - gap * i), radius=.09, color=COR[m]),
                           left(text(NOME[m], 20), x + .2, y - gap * i)) for i, m in enumerate(metodos)))


class Interpretacao(CenaContinua):
    chapter, total = "INTERPRETAÇÃO DOS RESULTADOS", 3
    fonte = F_MEDIA
    ritmo = 1.55  # a animação ocupa cerca de metade do tempo de fala

    def play(self, *args, run_time=None, **kwargs):
        if run_time is not None:
            kwargs["run_time"] = run_time * self.ritmo
        super().play(*args, **kwargs)

    def abrir(self, titulo=None):
        super().abrir(titulo)
        self.fontear(self.fonte)

    def fontear(self, valor):
        self.cabecalho[4].become(left(text(valor, 17, MUTED, width=11.85), -6.55, -3.60))


class InterpretacaoReguas(Interpretacao):
    number, fonte = 1, F_PEQ

    def construct(self):
        self.abrir()
        self.fundo = VGroup(*self.base())
        self.barras, self.plan, self.ponto, _ = quadro_base()
        self.add(self.fundo, self.barras, self.plan, self.ponto)
        self.uniao()
        self.hv()
        self.participacao()
        self.rank()

    def uniao(self):
        self.beat("uniao", "Seis métodos: quem chegou mais perto?")
        self.axis, self.rot = plano_pequeno()
        self.play(FadeOut(self.fundo, self.barras, shift=pos(-.6, 0)), FadeOut(self.ponto),
                  Transform(self.plan, VGroup(self.axis, self.rot)), run_time=1.2)
        self.leg = legenda()
        # Cada método despeja a própria frente no mesmo plano.
        self.frentes = {m: dots(self.axis, PEQ["metodos"][m]["points"], COR[m], .06) for m in METODOS}
        for i, m in enumerate(METODOS):
            self.play(FadeIn(self.leg[i], shift=pos(-.2, 0)),
                      LaggedStart(*(FadeIn(d, shift=pos(0, -.5)) for d in self.frentes[m]), lag_ratio=.03),
                      run_time=1.0 if i < 2 else .7)
        self.wait(.6)
        todos = [q for q in PEQ["uniao"]]
        dentro = [q for q in todos if q[0] <= XMAX]
        nuvem = VGroup(*(Dot(self.axis.c2p(x, y), radius=.03, color=MUTED, fill_opacity=.55) for x, y, _ in dentro))
        nuvem.set_z_index(-1)
        conta = left(text(f"{len(todos)} pontos distintos", 24, bold=True), 2.65, -1.45)
        nota = VGroup(left(text("todas as execuções", 18, MUTED), 2.65, -1.85),
                      left(text(f"{len(todos) - len(dentro)} à direita do quadro", 16, MUTED), 2.65, -2.17))
        self.play(FadeIn(nuvem), FadeIn(conta), FadeIn(nota), run_time=.9)
        self.wait(.6)
        self.nuvem, self.extras = nuvem, VGroup(conta, nota)
        self.hold()

    def hv(self):
        alvo = "spea2"
        dados = PEQ["metodos"][alvo]
        self.beat("hv", "Régua 1: quanta área a frente cobre?", self.extras, self.nuvem)
        self.play(*(self.frentes[m].animate.set_opacity(.08) for m in METODOS if m != alvo),
                  *(self.leg[i].animate.set_opacity(.25) for i, m in enumerate(METODOS) if m != alvo), run_time=.6)
        canto = self.axis.c2p(REF, REF)
        caixa = Polygon(self.axis.c2p(0, 0), self.axis.c2p(REF, 0), canto, self.axis.c2p(0, REF),
                        color=CORAL, stroke_width=2)
        pino = VGroup(Dot(canto, radius=.1, color=CORAL), text("1,1 · 1,1", 17, CORAL).next_to(canto, UP, buff=.12))
        self.play(Create(caixa), FadeIn(pino), run_time=.9)
        pts = sorted(p for p in dados["points"] if p[0] < REF and p[1] < REF)
        faixas, soma = [], 0
        for i, (x, y) in enumerate(pts):
            fim = pts[i + 1][0] if i + 1 < len(pts) else REF
            soma += (fim - x) * (REF - y)
            faixas.append((x, fim, y))
        assert abs(soma - dados["hv"]) < 1e-9
        t = ValueTracker(0)

        def ate(v):
            return [(a, min(b, v), y) for a, b, y in faixas if a < v]

        area = always_redraw(lambda: VGroup(*(
            Polygon(self.axis.c2p(a, y), self.axis.c2p(b, y), self.axis.c2p(b, REF), self.axis.c2p(a, REF),
                    stroke_width=0, fill_color=COR[alvo], fill_opacity=.35) for a, b, y in ate(t.get_value()))))
        num = always_redraw(lambda: left(rotulo(pt(sum((b - a) * (REF - y) for a, b, y in ate(t.get_value()))),
                                                48, COR[alvo], True), 2.65, -1.75))
        tag = left(text("hipervolume", 20, MUTED), 2.65, -1.22)
        self.add(area, num, tag)
        self.play(t.animate.set_value(REF), run_time=3.2, rate_func=linear)
        fixa, fixo = area.copy().clear_updaters(), num.copy().clear_updaters()
        self.remove(area, num)
        self.add(fixa, fixo)
        self.wait(.5)
        # As notas dos seis cabem em poucos centésimos.
        notas = VGroup(*(text(pt(PEQ["metodos"][m]["hv"]), 20, COR[m], bold=True).move_to(pos(5.75, 1.5 - .42 * i))
                         for i, m in enumerate(METODOS)))
        self.play(*(self.leg[i].animate.set_opacity(1) for i in range(6)), run_time=.3)
        self.play(LaggedStart(*(FadeIn(n, shift=pos(.2, 0)) for n in notas), lag_ratio=.15), run_time=1.1)
        self.wait(.8)
        self.extras = VGroup(caixa, pino, fixa, fixo, tag, notas)
        self.hold()

    def participacao(self):
        self.beat("participacao", "Régua 2: quantos pontos da melhor fronteira?", self.extras,
                  *(self.frentes[m] for m in METODOS))
        total = len(PEQ["P"])
        ouro = dots(self.axis, PEQ["P"], GOLD, .075)
        self.play(FadeIn(ouro), FadeOut(self.leg), run_time=.7)
        self.wait(.4)
        # Cada ponto da fronteira vira uma casa da régua.
        x0, passo = -4.0, .192
        ys = {m: 1.55 - .72 * i for i, m in enumerate(METODOS)}
        self.play(FadeOut(self.plan),
                  *(d.animate.move_to(pos(x0 + passo * i, 2.18)) for i, d in enumerate(ouro)), run_time=1.5)
        nomes = VGroup(*(text(NOME[m], 21, COR[m], bold=True).move_to(pos(-4.25, ys[m]), aligned_edge=RIGHT)
                         for m in METODOS))
        casas = {m: VGroup(*(Square(side_length=.165, stroke_color=GRID, stroke_width=1, fill_opacity=0)
                             .move_to(pos(x0 + passo * i, ys[m])) for i in range(total))) for m in METODOS}
        self.play(FadeIn(nomes), *(FadeIn(c) for c in casas.values()), run_time=.6)
        conta = VGroup()
        for i, m in enumerate(METODOS):
            em = PEQ["metodos"][m]["em_p"]
            acesas = [casas[m][k] for k in range(total) if em[k]]
            n = VGroup(text(f"{sum(em)}/{total}", 22, COR[m], bold=True).move_to(pos(5.05, ys[m])),
                       text(pt(PEQ["metodos"][m]["participacao"], 2), 19, MUTED).move_to(pos(6.1, ys[m])))
            self.play(LaggedStart(*(a.animate.set_fill(COR[m], 1) for a in acesas), lag_ratio=.04),
                      FadeIn(n), run_time=1.1 if i < 2 else .7)
            conta.add(n)
        self.wait(1)
        self.ouro, self.tudo = ouro, VGroup(nomes, conta, *casas.values())
        self.hold()

    def rank(self):
        R = PEQ["R"]
        self.beat("rank", "Régua 3: erraram por quanto?", self.tudo)
        self.remove(self.ouro)
        self.add(self.ouro)

        def cx(c):
            return -3.75 + .52 * (c - 1)
        ys = {m: 1.45 - .78 * i for i, m in enumerate(METODOS)}
        grade = VGroup(*(Line(pos(cx(c), 1.85), pos(cx(c), -2.75), color=GOLD if c == 1 else GRID,
                              stroke_width=2 if c == 1 else 1) for c in range(1, R + 1)),
                       *(text(str(c), 15, GOLD if c == 1 else MUTED).move_to(pos(cx(c), 2.08)) for c in range(1, R + 1)),
                       text("camada", 17, MUTED).move_to(pos(-4.75, 2.08)),
                       text(f"z (máx. {R})", 16, MUTED).move_to(pos(5.75, 2.08)))
        self.play(FadeOut(self.ouro, target_position=pos(cx(1), 2.1), scale=.2), FadeIn(grade), run_time=.9)
        nomes = VGroup(*(text(NOME[m], 21, COR[m], bold=True).move_to(pos(-4.35, ys[m]), aligned_edge=RIGHT)
                         for m in METODOS))
        self.play(FadeIn(nomes), run_time=.4)
        for i, m in enumerate(METODOS):
            d = PEQ["metodos"][m]
            n = sum(d["camadas"].values())
            bolas = VGroup(*(Dot(pos(cx(int(c)), ys[m]), radius=.23 * (q / max(1, 43)) ** .5 + .03, color=COR[m])
                             for c, q in d["camadas"].items()))
            media = sum(int(c) * q for c, q in d["camadas"].items()) / n
            assert abs(R + 1 - media - d["z"]) < 1e-9
            # Triângulo: ponto de equilíbrio da balança.
            tri = Triangle(color=INK, fill_opacity=1, stroke_width=0).scale(.1).move_to(pos(cx(1), ys[m] - .36))
            z = text(pt(d["z"], 1), 24, COR[m], bold=True).move_to(pos(5.75, ys[m]))
            self.play(LaggedStart(*(FadeIn(b, shift=pos(-.3, 0)) for b in bolas), lag_ratio=.1), FadeIn(tri),
                      run_time=.7)
            self.play(tri.animate.move_to(pos(cx(media), ys[m] - .36)), FadeIn(z), run_time=.5)
        self.wait(.9)
        self.hold()


# --- nove instâncias -----------------------------------------------------------------------

INST = D["instancias"]


def ix(i):
    return -5.5 + 1.12 * i


def grade_instancias(topo, titulo):
    g = VGroup(*(Line(pos(ix(0) - .3, gy(v, topo)), pos(ix(8) + .3, gy(v, topo)), color=MUTED if v == 0 else GRID,
                      stroke_width=1.5 if v == 0 else .8) for v in (0, .25, .5, .75, 1)),
               *(text(pt(v, 2), 15, MUTED).move_to(pos(ix(0) - .65, gy(v, topo))) for v in (0, .25, .5, .75, 1)),
               *(text(curta(n), 17, INK).move_to(pos(ix(i), -2.75)) for i, n in enumerate(INST)),
               text("tarefas × máquinas   (* derivada)", 15, MUTED).move_to(pos(-1.0, -3.08)))
    return g, left(text(titulo, 18, MUTED), -6.5, 2.28)


def gy(v, topo):
    return -2.4 + 4.35 * v / topo


def trecho(metrica, m, a, b, topo):
    vals = D["medias"][metrica][m]
    pts = [pos(ix(i), gy(vals[INST[i]], topo)) for i in range(a, b) if vals.get(INST[i]) is not None]
    g = VGroup(*(Dot(p, radius=.075, color=COR[m]) for p in pts))
    if len(pts) > 1:
        g.add_to_back(VMobject(stroke_color=COR[m], stroke_width=3.5).set_points_as_corners(pts))
    return g


def linhas(metrica, m, topo):
    return trecho(metrica, m, 0, 9, topo)


def legenda_lateral(y=1.6):
    return legenda(4.75, y, METODOS, .5)


TOPO = {"hv": 1.2, "rank": 1.05}


class InterpretacaoPortes(Interpretacao):
    number = 2

    def construct(self):
        self.abrir()
        self.porte()
        self.caixa()
        self.colocacao()

    def porte(self):
        self.beat("porte", "E quando o problema cresce?")
        topo = TOPO["hv"]
        self.grade, self.nome = grade_instancias(topo, "hipervolume médio")
        self.leg = legenda_lateral()
        self.play(FadeIn(self.grade), FadeIn(self.nome), FadeIn(self.leg), run_time=.8)
        # Cursor de porte: cortina que revela as instâncias da esquerda para a direita.
        self.curvas = {m: linhas("hv", m, topo) for m in METODOS}
        pequenas = {m: trecho("hv", m, 0, 3, topo) for m in METODOS}
        self.play(LaggedStart(*(Create(pequenas[m]) for m in METODOS), lag_ratio=.2), run_time=2.2)
        fim = VGroup(text("DP: sem frente", 15, MUTED).move_to(pos(ix(2) + .1, gy(1.13, topo))))
        self.play(FadeIn(fim), run_time=.3)
        self.wait(.8)
        resto = {m: trecho("hv", m, 2, 9, topo) for m in NAO_EXATOS}
        self.play(*(Create(resto[m]) for m in NAO_EXATOS), run_time=3.6, rate_func=linear)
        self.remove(*pequenas.values(), *resto.values())
        self.add(*self.curvas.values())
        self.play(FadeOut(fim), run_time=.2)
        zeros = VGroup(*(text("0", 24, CORAL, bold=True).move_to(pos(ix(i), gy(0, topo) + .35)) for i in (7, 8)))
        for i in (7, 8):
            assert all(D["medias"]["hv"][m][INST[i]] == 0 for m in NAO_EXATOS[1:])
        self.play(FadeIn(zeros, scale=1.6), run_time=.5)
        self.wait(1)
        self.zeros = zeros
        self.hold()

    def caixa(self):
        self.beat("caixa", "Zero quer dizer que não acharam nada?", self.grade, self.nome, self.zeros,
                  *self.curvas.values(), self.leg[0])
        self.fontear("Campanha · 750 tarefas × 10 máquinas · frentes não dominadas e nuvens de todas as execuções")
        axis, rot = axes((0, 1.25, .25), (0, 2.75, .5), center=(-1.6, -.2), width=8.4, height=4.0,
                         x_label="Cmax normalizado", y_label="TEC normalizado", numbers=True)
        self.play(FadeIn(axis), FadeIn(rot), run_time=.6)
        oc = VGroup(staircase(axis, GIG["P"], COR["ociosidade"], 4))
        self.play(Create(oc), run_time=1.1)
        caixa = Polygon(axis.c2p(0, 0), axis.c2p(REF, 0), axis.c2p(REF, REF), axis.c2p(0, REF), color=CORAL,
                        stroke_width=2.5, fill_color=CORAL, fill_opacity=.08)
        tag = text("caixa do hipervolume", 17, CORAL).move_to(axis.c2p(.8, 1.2))
        self.play(Create(caixa), FadeIn(tag), run_time=.8)
        for m in NAO_EXATOS[1:]:
            assert all(y > REF and x <= 1.25 and y <= 2.75 for x, y in GIG["nuvem"][m])
            self.play(LaggedStart(*(FadeIn(Dot(axis.c2p(*q), radius=.028, color=COR[m])) for q in GIG["nuvem"][m]),
                                  lag_ratio=.004), run_time=.8)
        nota = text("têm frente, mas acima da caixa", 20, INK, bold=True).move_to(axis.c2p(.72, 1.65))
        self.play(FadeIn(nota), run_time=.5)
        self.wait(1.2)
        self.hold()

    def colocacao(self):
        fora = [m for m in self.mobjects if m is not self.cabecalho and m is not self.titulo
                and m not in self.leg.submobjects and m is not self.leg]
        self.beat("colocacao", "A régua do rank ainda separa os gigantes", *fora)
        self.fontear(F_MEDIA)
        topo = TOPO["rank"]
        grade, nome = grade_instancias(topo, "rank ponderado médio (z/R)")
        curvas = {m: linhas("rank", m, topo) for m in METODOS}
        self.play(FadeIn(grade), FadeIn(nome), FadeIn(self.leg[0]), run_time=.6)
        self.play(*(Create(curvas[m]) for m in METODOS), run_time=2.6, rate_func=linear)
        self.wait(.5)
        # Nas de 250 e 750 tarefas com 20 máquinas o VNS lidera as metaheurísticas.
        r = D["medias"]["rank"]
        destaque = []
        for i in (6, 8):
            vals = {m: r[m][INST[i]] for m in NAO_EXATOS[1:]}
            assert max(vals, key=vals.get) == "vns_vnd_new"
            destaque.append(i)
        self.play(*(a for m in METODOS if m != "vns_vnd_new" for a in (
            curvas[m][0].animate.set_stroke(opacity=.15),
            *(d.animate.set_opacity(.15) for d in curvas[m][1:]))), run_time=.5)
        aneis = VGroup(*(text(pt(r["vns_vnd_new"][INST[i]], 2), 20, COR["vns_vnd_new"], bold=True)
                         .move_to(pos(ix(i), gy(r["vns_vnd_new"][INST[i]], topo) + .3)) for i in destaque))
        pior = text(pt(r["vns_vnd_new"][INST[7]], 2), 20, COR["vns_vnd_new"], bold=True).move_to(
            pos(ix(7), gy(r["vns_vnd_new"][INST[7]], topo) - .25))
        self.play(FadeIn(aneis), run_time=.5)
        self.play(Indicate(aneis, color=INK), run_time=.8)
        self.play(FadeIn(pior), run_time=.4)
        self.wait(1)
        self.play(*(a for m in METODOS for a in (
            curvas[m][0].animate.set_stroke(opacity=1), *(d.animate.set_opacity(1) for d in curvas[m][1:]))), run_time=.5)
        self.hold()


# --- pódio -----------------------------------------------------------------------------------

def py(p, n):
    return 1.55 - 4.0 * (p - 1) / (n - 1)


COLUNAS = {"hv": -3.6, "participacao": -.2, "rank": 3.2}


def fichas(escopo, metrica, metodos):
    dados = D["posicoes"][escopo][metrica]
    n, grupos, out = len(metodos), [], {}
    for m in sorted(metodos, key=lambda m: dados[m]["posicao"]):
        # Posições próximas demais para empilhar ficam lado a lado, cada uma na sua altura.
        if grupos and py(dados[grupos[-1][-1]]["posicao"], n) - py(dados[m]["posicao"], n) < .30:
            grupos[-1].append(m)
        else:
            grupos.append([m])
    for ms in grupos:
        for k, m in enumerate(ms):
            p = dados[m]["posicao"]
            out[m] = ficha(m, p, COLUNAS[metrica] + (k - (len(ms) - 1) / 2) * 1.62, py(p, n), len(ms) > 1)
    return out


def ficha(m, p, x, y, estreita=False):
    caixa = Rectangle(width=1.56 if estreita else 2.1, height=.31, stroke_width=0, fill_color=COR[m],
                      fill_opacity=1).move_to(pos(x, y))
    r = text(f"{NOME[m]} · {pt(p, 2)}", 17, FUNDO, caixa.width - .14, bold=True).move_to(caixa)
    return VGroup(caixa, r)


class InterpretacaoPodio(Interpretacao):
    number = 3

    def construct(self):
        self.abrir()
        self.podio()
        self.exato()
        self.seeds()

    def moldura(self, n):
        return VGroup(*(VGroup(Line(pos(-5.5, py(p, n)), pos(5.5, py(p, n)), color=GRID, stroke_width=1),
                               text(f"{p}º", 22, MUTED).move_to(pos(-6.0, py(p, n)))) for p in range(1, n + 1)))

    def preencher(self, escopo, metodos):
        tudo, anterior = VGroup(), None
        for metrica in METRICAS:
            f = fichas(escopo, metrica, metodos)
            if anterior:
                fios = VGroup(*(Line(anterior[m].get_right(), f[m].get_left(), color=COR[m], stroke_width=4)
                                for m in metodos))
                # Os fios ficam atrás das fichas.
                fios.set_z_index(-1)
                self.play(*(Create(l) for l in fios), run_time=.7)
                tudo.add(fios)
            ordem = sorted(metodos, key=lambda m: -D["posicoes"][escopo][metrica][m]["posicao"])
            self.play(LaggedStart(*(FadeIn(f[m], shift=pos(0, .3)) for m in ordem), lag_ratio=.18), run_time=1.1)
            tudo.add(*f.values())
            anterior = f
        return tudo

    def podio(self):
        self.beat("podio", "Posição média nas nove instâncias")
        self.mold = self.moldura(5)
        self.cols = VGroup(*(text(v, 21, INK, bold=True).move_to(pos(COLUNAS[k], 2.25)) for k, v in METRICAS.items()))
        self.play(FadeIn(self.mold), FadeIn(self.cols), run_time=.6)
        self.tudo = self.preencher("nao_exatos", NAO_EXATOS)
        self.wait(1.2)
        self.hold()

    def exato(self):
        self.beat("exato", "E onde a resposta certa é conhecida?", self.tudo)
        nova = self.moldura(6)
        sub = text("6 e 10 tarefas: fronteira provada pela DP", 18, GOLD).move_to(pos(0, -3.05))
        self.play(Transform(self.mold, nova), FadeIn(sub), run_time=.7)
        assert D["posicoes"]["com_exato"]["hv"]["exact_dp"]["instancias"] == 2
        self.tudo = VGroup(self.preencher("com_exato", METODOS), sub)
        self.wait(1.2)
        self.hold()

    def seeds(self):
        self.beat("sementes", "E se juntarmos as trinta execuções?", self.tudo, self.mold, self.cols)
        self.fontear("Campanha · 6 tarefas × 2 máquinas · participação média × participação da união das execuções")
        ys = {m: 1.6 - .78 * i for i, m in enumerate(METODOS)}
        larg = lambda v: 7.6 * v
        x0 = -4.0
        nomes = VGroup(*(text(NOME[m], 21, COR[m], bold=True).move_to(pos(x0 - .25, ys[m]), aligned_edge=RIGHT)
                         for m in METODOS))
        meta = VGroup(Line(pos(x0 + larg(1), 2.05), pos(x0 + larg(1), -2.65), color=GOLD, stroke_width=2),
                      text("fronteira provada", 17, GOLD).move_to(pos(x0 + larg(1), 2.25)))
        med = {m: D["medias"]["participacao"][m][D["instancias"][0]] for m in METODOS}
        uni = D["uniao_30"]

        def barra(m, v, op=1):
            return Rectangle(width=max(.02, larg(v)), height=.4, stroke_width=0, fill_color=COR[m], fill_opacity=op
                             ).move_to(pos(x0, ys[m]), aligned_edge=LEFT)
        base = {m: barra(m, med[m]) for m in METODOS}
        t = ValueTracker(0)
        self.play(FadeIn(nomes), FadeIn(meta), *(GrowFromEdge(b, LEFT) for b in base.values()), run_time=1.0)
        nums = {m: always_redraw(lambda m=m: left(rotulo(pt(med[m] + (uni[m] - med[m]) * t.get_value(), 2), 21, INK, True),
                                                   5.4, ys[m])) for m in METODOS}
        self.add(*nums.values())
        self.wait(.8)
        sombras = {m: barra(m, uni[m], .45) for m in NAO_EXATOS}
        for s in sombras.values():
            s.set_z_index(-1)
        self.play(t.animate.set_value(1), *(GrowFromEdge(s, LEFT) for s in sombras.values()), run_time=2.2,
                  rate_func=smooth)
        fixos = VGroup(*(n.copy().clear_updaters() for n in nums.values()))
        self.remove(*nums.values())
        self.add(fixos)
        self.play(Indicate(VGroup(sombras["age"], sombras["spea2"]), color=GOLD, scale_factor=1.02), run_time=.8)
        self.wait(1.4)
        # Quadro-base final.
        self.play(FadeOut(nomes, meta, fixos, *base.values(), *sombras.values(), shift=pos(0, .4)), run_time=.6)
        self.fontear("Instância didática · 8 tarefas · 3 máquinas · calculada com o modelo do projeto")
        barras, plan, ponto, extra = quadro_base(True)
        self.play(*(FadeIn(x) for x in (*self.base(), barras, plan, extra, ponto)), run_time=1.0)
        self.hold()
