"""Resume a interpretação final para o deck. Só lê resultados arquivados; nenhum solver é executado."""

import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import platform
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path[:0] = [str(HERE.parent), str(HERE)]

import interpretacao_final as base  # noqa: E402
from analysis import analyze_instance, load_campaigns  # noqa: E402
from experiments.config import INSTANCES  # noqa: E402
from experiments.metrics import HV_REFERENCE, normalize  # noqa: E402

SAIDA = HERE / "data" / "trace_interpretacao.json"
PEQUENA, GIGANTE = "6_2_1439_3_S_1-9", "750_10_1439_5_S_1-9"
EXECUCAO = 1  # primeira execução (seed 1001 nos estocásticos)


def conferir_csv(nome, linhas):
    """As tabelas publicadas precisam coincidir com o recálculo."""
    caminho = base.DESTINO / nome
    raw = caminho.read_bytes().replace(b"\r\n", b"\n")
    publicadas = list(csv.DictReader(raw.decode("utf-8").splitlines()))
    assert len(publicadas) == len(linhas), nome
    for publicada, linha in zip(publicadas, linhas):
        for chave, valor in linha.items():
            lido = publicada[chave]
            if isinstance(valor, float):
                assert abs(float(lido) - valor) < 1e-9, (nome, chave, lido, valor)
            else:
                assert lido == ("" if valor is None else str(valor)), (nome, chave, lido, valor)
    return sha256(raw).hexdigest()


def pontos(lista, ref):
    return [list(p) for p in normalize(sorted(lista), ref["ideal"], ref["nadir"])]


def instancia(campanhas, refs, nome):
    execucoes = [e for e in campanhas[nome] if e.algorithm in base.ALGORITMOS]
    resumo, registros, camadas = analyze_instance(execucoes, refs[nome])
    ref = refs[nome]
    melhor = sorted(p for p, c in camadas.items() if c == 1)
    metodos = {}
    for e, r in zip(execucoes, registros):
        if e.run_id != EXECUCAO or not e.points:
            continue
        assert (e.algorithm, e.run_id) == (r["algorithm"], r["run_id"])
        metodos[e.algorithm] = dict(
            seed=e.seed, points=pontos(e.points, ref), hv=r["HV"], participacao=r["Purity"], z=r["Eq36"],
            em_p=[int(p in set(e.points)) for p in melhor],
            camadas={str(k): v for k, v in sorted(Counter(camadas[p] for p in e.points).items())})
        assert sum(metodos[e.algorithm]["em_p"]) == round(r["Purity"] * len(melhor))
    ordem = sorted(camadas)
    return dict(R=resumo["rank_count"], P=pontos(melhor, ref), metodos=metodos,
                uniao=[[*q, camadas[p]] for p, q in zip(ordem, pontos(ordem, ref))],
                nuvem={a: pontos({p for e in execucoes if e.algorithm == a for p in e.points}, ref)
                       for a in base.ALGORITMOS})


def calcular():
    por_execucao, por_instancia, unioes = base.calcular()
    geral = base.ranking_geral(por_instancia)
    hashes = {n: conferir_csv(n, l) for n, l in (
        ("por_execucao.csv", por_execucao), ("por_instancia.csv", por_instancia),
        ("ranking_geral.csv", geral), ("uniao_30.csv", unioes))}
    campanhas, refs, _ = load_campaigns()
    medias = {m: {} for m in base.METRICAS}
    for l in por_instancia:
        if l["escopo"] == "todos":
            medias[l["metrica"]].setdefault(l["algoritmo"], {})[l["instancia"]] = l["media"]
    posicoes = {e: {m: {} for m in base.METRICAS} for e in ("nao_exatos", "com_exato")}
    for l in geral:
        if l["porte"] == "todos":
            posicoes[l["escopo"]][l["metrica"]][l["algoritmo"]] = dict(
                posicao=l["posicao_media"], vitorias=l["vitorias"], instancias=l["instancias"])
    return dict(execucao=EXECUCAO, hv_reference=list(HV_REFERENCE) if hasattr(HV_REFERENCE, "__iter__") else HV_REFERENCE,
                instancias=[s.path.stem for s in INSTANCES],
                pequena=instancia(campanhas, refs, PEQUENA),
                gigante={k: v for k, v in instancia(campanhas, refs, GIGANTE).items() if k in ("P", "nuvem", "R")},
                medias=medias, posicoes=posicoes,
                comprovadas=sorted({l["instancia"] for l in por_instancia if l["comprovada"]}),
                uniao_30={u["algoritmo"]: u["participacao"] for u in unioes if u["instancia"] == PEQUENA},
                sha256=hashes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    dados = json.loads(json.dumps(calcular()))
    if args.check:
        salvo = json.loads(SAIDA.read_text(encoding="utf-8"))
        ruins = [k for k in sorted(set(dados) | set(salvo)) if dados.get(k) != salvo.get(k)]
        if ruins:
            raise SystemExit(f"Trace difere dos arquivos em: {', '.join(ruins)}")
        print(f"Trace confere com {len(dados['sha256'])} tabelas (Python {platform.python_version()}).")
    else:
        SAIDA.write_text(json.dumps(dados, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
        print(SAIDA, SAIDA.stat().st_size)


if __name__ == "__main__":
    main()
