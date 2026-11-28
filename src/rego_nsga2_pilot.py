"""Build the supplementary C++ NSGA-II and audit a small comparison pilot."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import statistics
import subprocess
import time

from experiments.adapters import nondominated
from experiments.metrics import hypervolume_2d, normalize
from problem import PROJECT_ROOT, read_instance
from schedule import ScheduleValidationError, evaluate_schedule


SOURCE = PROJECT_ROOT / "original-article-source/src"
OUTPUT = PROJECT_ROOT / "data/output/rego_nsga2_piloto"
INSTANCES = ("6_2_1439_3_S_1-9", "10_2_1439_3_S_1-9")
SEEDS = (1001, 1002, 1003)
ARCHIVE = PROJECT_ROOT / "data/output/experiments"
REVISED_VNS = PROJECT_ROOT / "data/output/experiments_vns_new"
CPP = ("common_basic", "gasolution", "genetic_basic", "instance", "main",
       "nsgaii", "run_algorithm", "set_solution", "solution")
EXPORT_SCHEDULES = r'''
    std::ofstream schedules(alg_data.param.file_solution + ".schedules.tsv");
    if (!schedules) throw std::runtime_error("cannot open schedule export");
    schedules << std::setprecision(17);
    schedules << "point\tmachine\tjob\tmode\tstart\tend\tmakespan\ttec\n";
    for (size_t point = 0; point < nd_set_solution.size(); ++point) {
        const auto *solution = nd_set_solution[point];
        for (unsigned machine = 1; machine <= Instance::num_machine; ++machine) {
            for (unsigned job : solution->scheduling[machine]) {
                schedules << point << '\t' << machine << '\t' << job << '\t'
                          << solution->job_mode_op[job] << '\t' << solution->H1[job] << '\t'
                          << solution->job_end_time1[job] << '\t' << solution->makeSpan
                          << '\t' << solution->TEC << '\n';
            }
        }
    }
'''


def build(source: Path, work: Path, vcvars: Path, *, transform=None):
    work.mkdir(parents=True, exist_ok=True)
    for stem in CPP:
        text = (source / f"{stem}.cpp").read_text(encoding="utf-8-sig")
        if stem == "run_algorithm":
            # Leave the NSGA-II loop, initialization, and objective calculations as supplied.
            begin = text.index("    MonoSolution * my_solution;")
            end = text.index("\n}\n", begin)
            text = text[:begin] + '    throw std::runtime_error("Gurobi is excluded from this build");' + text[end:]
            text = text.replace('    //Eliminar soluções que estão fora', EXPORT_SCHEDULES + '\n    //Eliminar soluções que estão fora', 1)
            text = '#include <stdexcept>\n' + text
        if transform is not None:
            text = transform(stem, text)
        (work / f"{stem}.cpp").write_text(text, encoding="utf-8")
    header = (source / "run_algorithm.h").read_text(encoding="utf-8-sig")
    (work / "run_algorithm.h").write_text(header.replace('#include "math_model.h"', ''), encoding="utf-8")

    # Use the installed MSVC toolchain without installing packages or editing the source drop.
    setup = subprocess.check_output(f'cmd.exe /d /c call "{vcvars}" >nul && set',
                                    encoding="mbcs", errors="replace")
    env = dict(os.environ)
    for line in setup.splitlines():
        key, sep, value = line.partition("=")
        if sep and key:
            env[key.upper()] = value
    executable = work / "rego_nsga2.exe"
    compiler = shutil.which("cl.exe", path=env["PATH"])
    if compiler is None:
        raise FileNotFoundError(f"No MSVC compiler found after running {vcvars}")
    command = [compiler, "/nologo", "/O2", "/EHsc", "/std:c++14", "/utf-8",
               f"/I{work}", f"/I{source}", f"/I{Path(__file__).resolve().parent}",
               f"/Fe:{executable}", *(f"{stem}.cpp" for stem in CPP)]
    subprocess.run(command, cwd=work, env=env, check=True, capture_output=True, text=True)
    return executable


def score_front(instance, export, factor, reference):
    points = defaultdict(list)
    with export.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            points[int(row["point"])].append(row)

    validated, rejected = [], 0
    for jobs in points.values():
        schedule = [[] for _ in range(instance.m)]
        ends = [0] * instance.m
        for row in jobs:
            machine, job, mode = (int(row[k]) - 1 for k in ("machine", "job", "mode"))
            start = int(row["start"]) * factor
            sequence = schedule[machine]
            setup = instance.setup[machine][sequence[-1][0]][job] if sequence else 0
            wait = start - ends[machine] - setup
            sequence.append((job, mode, wait))
            ends[machine] = start + instance.duration(job, machine, mode)
        try:
            validated.append(evaluate_schedule(instance, schedule).objective_key)
        except ScheduleValidationError:
            rejected += 1
    front = nondominated(validated)
    return dict(exported=len(points), valid=len(validated), rejected=rejected, points=front,
                hv=hypervolume_2d(normalize(front, reference["ideal"], reference["nadir"])) if front else None)


def write_csv(path, rows):
    with path.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def export_comparison(output: Path):
    protocol = json.loads((output / "protocolo.json").read_text(encoding="utf-8"))
    references = json.loads((ARCHIVE / "metrics/reference_fronts.json").read_text(encoding="utf-8"))
    rows = []
    for stem in INSTANCES:
        samples = [r for r in protocol["runs"] if r["instancia"] == stem]
        groups = {"rego_nsga2": [(r["hv_comum"], r["tempo_relogio_codigo_s"]) for r in samples]}
        specs = (("exact_dp", ARCHIVE, (1,)), ("ociosidade", ARCHIVE, (1,)),
                 ("age", ARCHIVE, (1, 2, 3)), ("spea2", ARCHIVE, (1, 2, 3)),
                 ("moead", ARCHIVE, (1, 2, 3)), ("vns_vnd_new", REVISED_VNS, (1, 2, 3)))
        reference = references[f"{stem}.dat"]
        for algorithm, archive, ids in specs:
            folder = "vns_vnd" if algorithm == "vns_vnd_new" else algorithm
            runs = [json.loads((archive / "runs" / folder / stem / f"run_{run_id:02}.json").read_text(encoding="utf-8"))
                    for run_id in ids]
            groups[algorithm] = [
                (hypervolume_2d(normalize(run["points"], reference["ideal"], reference["nadir"]))
                 if run["points"] else None, run["wall_seconds"])
                for run in runs
            ]
        for algorithm, runs in groups.items():
            hv = [value for value, _ in runs if value is not None]
            rows.append(dict(instancia=stem, algoritmo=algorithm, n=len(runs), n_com_frente=len(hv),
                             hv_media=statistics.fmean(hv) if hv else None,
                             hv_desvio_padrao=statistics.stdev(hv) if len(hv) > 1 else None,
                             hv_minimo=min(hv) if hv else None, hv_maximo=max(hv) if hv else None,
                             tempo_medio_s=statistics.fmean(seconds for _, seconds in runs),
                             protocolo="C++ original, grade de 10 min, limite de tempo"
                             if algorithm == "rego_nsga2" else "campanha local, grade de 1 min"))
    write_csv(output / "comparacao_descritiva.csv", rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    parser.add_argument("--vcvars", type=Path, required=True)
    args = parser.parse_args()
    source, output = args.source.resolve(), args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    if (output / "execucoes.csv").exists():
        parser.error("use a new --output-dir for a fresh pilot")
    try:
        executable = build(source, PROJECT_ROOT / ".rego_nsga2_build", args.vcvars.resolve())
    except subprocess.CalledProcessError as error:
        raise SystemExit("\n".join(s for s in (error.stdout, error.stderr) if s)) from error

    references = json.loads((ARCHIVE / "metrics/reference_fronts.json").read_text(encoding="utf-8"))
    rows, details = [], []
    for stem in INSTANCES:
        input_path = PROJECT_ROOT / "data/input/set1" / f"{stem}.dat"
        instance = read_instance(input_path)
        reference = references[input_path.name]
        for seed in SEEDS:
            solution = output / f"GA_{stem}_{seed}.sol"
            if solution.exists():
                parser.error(f"output already exists: {solution}")
            cmd = [str(executable), input_path.parent.as_posix() + "/", stem, ".dat", str(seed),
                   "GA", output.as_posix() + "/", "1000", "110", "5"]
            started = time.perf_counter()
            subprocess.run(cmd, cwd=executable.parent, check=True, timeout=60)
            wall = time.perf_counter() - started
            elapsed_ms = next(line.split(":", 1)[1] for line in solution.read_text().splitlines()
                              if line.startswith("Elapsed_time:"))
            result = score_front(instance, solution.with_suffix(".sol.schedules.tsv"), 10, reference)
            row = dict(instancia=stem, algoritmo="rego_nsga2", seed=seed, tempo_processo_s=wall,
                       tempo_relogio_codigo_s=float(elapsed_ms) / 1000,
                       candidatos_exportados=result["exported"], escalonamentos_validos=result["valid"],
                       escalonamentos_rejeitados=result["rejected"], pontos_reavaliados=len(result["points"]),
                       hv_comum=result["hv"])
            rows.append(row)
            details.append(dict(**row, instance_sha256=instance.digest, points=result["points"]))
            print(f"{stem} seed={seed} N={len(result['points'])} HV={result['hv']} time={wall:.2f}s", flush=True)

    write_csv(output / "execucoes.csv", rows)
    (output / "protocolo.json").write_text(json.dumps(dict(
        time_factor=1000, population=110, mutation_percent=5, discretization_minutes=10,
        seeds=SEEDS, source=str(source),
        source_sha256={p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(source.glob("*"))
                       if p.suffix in (".cpp", ".h") and p.is_file()},
        hv_reference_file="data/output/experiments/metrics/reference_fronts.json",
        hv_box=[1.1, 1.1], runs=details), indent=2) + "\n", encoding="utf-8")
    export_comparison(output)


if __name__ == "__main__":
    main()
