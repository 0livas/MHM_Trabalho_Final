"""Run the supplementary NSGA-II with the local model and an evaluation budget."""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import shutil
import statistics
import subprocess
import tempfile
import time

from experiments.adapters import nondominated
from experiments.config import INSTANCES
from experiments.metrics import hypervolume_2d, normalize
from presentation.analysis import load_campaigns
from problem import PROJECT_ROOT, atomic_json, energy_scale, read_instance
from rego_nsga2_pilot import SOURCE, build, write_csv
from schedule import evaluate_schedule


OUTPUT = PROJECT_ROOT / "data/output/rego_nsga2_comum"
BUDGET = 10_000
POPULATION = 110
MUTATION_PERCENT = 5


def replace(text, old, new):
    if old not in text:
        raise ValueError(f"Unsupported supplementary source. Expected {old!r}")
    return text.replace(old, new)


def body(text, signature, replacement):
    start = text.index("{", text.index(signature)) + 1
    end = text.index("\n}", start)
    return text[:start] + "\n" + replacement + text[end:]


def adapt(stem, text):
    if stem == "run_algorithm":
        text = '#include "rego_comum.h"\nCommonModel common_model;\n' + text
        text = replace(text, "    t1->start();\n", "")
        text = replace(text, "    //Make trace log", "    t1->start();\n\n    //Make trace log")
        text = replace(text, "Discretize(10);", "common_model.load();")
        text = replace(text, "    //Eliminar soluções que estão fora",
                       '    std::cout << "evaluations " << common_model.attempts'
                       ' << " rejected " << common_model.rejected << "\\n";\n    //Eliminar soluções que estão fora')
        text = replace(text, "        const auto *solution = nd_set_solution[point];",
                       "        const auto *solution = nd_set_solution[point];\n"
                       "        if (solution->makeSpan > common_model.horizon) continue;")
        return replace(text, "aux.second = it->TEC*Instance::discretization_factor;",
                       "aux.second = it->TEC / common_model.scale;")
    if stem == "solution":
        text = '#include "rego_comum.h"\n' + text
        text = body(text, "void Solution::CalculateObjective()", "    common_model.evaluate(*this);")
        text = body(text, "double Solution::CalcPECToJob(",
                    "    return static_cast<double>(common_model.cost(machine, job, job_mode_op[job], h)) / common_model.scale;")
        duration = (r"ceil\(double\(Instance::m_processing_time\[(\w+)\]\[([^\]]+)\]\)\s*/\s*"
                    r"double\(Instance::v_speed_factor\[((?:job_mode_op\[[^\]]+\]|\w+))\]\)\)")
        text, count = re.subn(duration, r"common_model.duration(\1, \2, \3)", text)
        if not count or re.search(r"ceil\(double\(Instance::m_processing_time", text):
            raise ValueError("Unsupported duration expression in the supplementary source")
        return replace(text, "floor(job_end_time1[*j]/(double)Instance::num_planning_horizon)",
                       "std::min(job_end_time1[*j] / common_model.slots, Instance::num_days - 1)")
    if stem == "genetic_basic":
        text = '#include "rego_comum.h"\n' + text
        text = replace(text, "i < population_size/2; ++i)",
                       "i < population_size/2 && common_model.attempts < common_model.budget; ++i)")
        text = replace(text, "        new_population.push_back(offspring2);",
                       "        if (common_model.attempts < common_model.budget) {\n"
                       "            offspring2->CalculateObjective();\n"
                       "            new_population.push_back(offspring2);\n"
                       "        } else {\n"
                       "            delete offspring2;\n"
                       "        }")
        text = replace(text, "    offspring2->CalculateObjective();\n\n    o1.clear();",
                       "\n    o1.clear();")
        start = text.index("void Mutation(")
        return text[:start] + replace(text[start:], "i < population.size(); ++i)",
                                      "i < population.size() && common_model.attempts < common_model.budget; ++i)")
    if stem == "nsgaii":
        text = '#include "rego_comum.h"\n' + text
        text = replace(text, "t1->getElapsedTimeInMilliSec() < alg_data.time_limit",
                       "common_model.attempts < common_model.budget")
        text = replace(text, "P.size() + F[i].size() < alg_data.param.u_population_size && i < F.size()",
                       "i < F.size() && P.size() + F[i].size() < alg_data.param.u_population_size")
        text = replace(text, "k < F[i].size() && i < F.size()", "i < F.size() && k < F[i].size()")
        text = replace(text, "unsigned size, f_max, f_min;", "unsigned size;\n    double f_max, f_min;")
        return replace(text, "i < size-1; i++)", "i < size-1 && f_max > f_min; i++)")
    return text


def write_model(instance, path):
    scale, costs = energy_scale(instance)
    max_cost = max(max(on, off) for _, _, on, off in costs)
    if max_cost * instance.horizon * instance.m >= 2**53:
        raise ValueError(f"Energy cost cannot be represented exactly in C++ fitness for {instance.path.name}")
    with path.open("w", encoding="ascii") as stream:
        stream.write(f"{instance.slots_per_day} {scale}\n")
        for machine in range(instance.m):
            for job in range(instance.n):
                stream.write(" ".join(str(instance.duration(job, machine, mode)) for mode in range(instance.modes)) + "\n")
        for _, _, on, off in costs:
            stream.write(f"{on} {off}\n")


def validate_front(instance, path):
    exported = defaultdict(list)
    with path.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            exported[int(row["point"])].append(row)
    points = []
    for rows in exported.values():
        schedule = [[] for _ in range(instance.m)]
        ends = [0] * instance.m
        for row in rows:
            machine, job, mode = (int(row[key]) - 1 for key in ("machine", "job", "mode"))
            start = int(row["start"])
            sequence = schedule[machine]
            setup = instance.setup[machine][sequence[-1][0]][job] if sequence else 0
            sequence.append((job, mode, start - ends[machine] - setup))
            ends[machine] = start + instance.duration(job, machine, mode)
            if ends[machine] != int(row["end"]):
                raise ValueError(f"Reported duration differs from the local model in {path}")
        score = evaluate_schedule(instance, schedule).objective_key
        if score != (int(rows[0]["makespan"]), int(float(rows[0]["tec"]))):
            raise ValueError(f"Reported fitness differs from the local model in {path}")
        points.append(score)
    return nondominated(points)


def execute(executable, instance, model, seed, reference, work):
    with tempfile.TemporaryDirectory(dir=work) as scratch:
        scratch = Path(scratch)
        stem = instance.path.stem
        result_file = scratch / f"GA_{stem}_{seed}.sol"
        command = [str(executable), instance.path.parent.as_posix() + "/", stem, ".dat", str(seed),
                   "GA", scratch.as_posix() + "/", "0", str(POPULATION), str(MUTATION_PERCENT)]
        env = dict(os.environ, REGO_COMMON_MODEL=str(model), REGO_COMMON_BUDGET=str(BUDGET))
        start = time.perf_counter()
        completed = subprocess.run(command, cwd=scratch, env=env, check=True, capture_output=True, text=True, timeout=3600)
        elapsed = time.perf_counter() - start
        counts = re.search(r"evaluations (\d+) rejected (\d+)", completed.stdout)
        if counts is None or int(counts[1]) != BUDGET:
            raise ValueError(f"Evaluation budget not verified for {stem}, seed {seed}")
        points = validate_front(instance, result_file.with_suffix(".sol.schedules.tsv"))
        elapsed_ms = next(line.split(":", 1)[1] for line in result_file.read_text().splitlines()
                          if line.startswith("Elapsed_time:"))
        return dict(instancia=stem, algoritmo="rego_nsga2_comum", seed=seed, avaliacoes=BUDGET,
                    inviaveis=int(counts[2]), pontos=len(points),
                    HV=hypervolume_2d(normalize(points, reference["ideal"], reference["nadir"])) if points else None,
                    tempo_s=float(elapsed_ms) / 1000, tempo_processo_s=elapsed,
                    instance_sha256=instance.digest, front=points)


def export_results(output, records, campaigns, references):
    write_csv(output / "execucoes.csv", [{k: v for k, v in entry.items() if k != "front"} for entry in records])
    aggregates = []
    for spec in INSTANCES:
        stem = spec.path.stem
        groups = defaultdict(list)
        for entry in records:
            if entry["instancia"] == stem:
                groups[entry["algoritmo"]].append((entry["HV"], entry["tempo_s"]))
        ref = references[stem]
        for run in campaigns[stem]:
            if run.algorithm == "vns_vnd":
                continue
            hv = hypervolume_2d(normalize(run.points, ref["ideal"], ref["nadir"])) if run.points else None
            wall = run.wall_s if not (run.stop_reason or "").startswith("exceeds_max_jobs") else None
            groups[run.algorithm].append((hv, wall))
        for algorithm, runs in groups.items():
            hv = [value for value, _ in runs if value is not None]
            times = [seconds for _, seconds in runs if seconds is not None]
            aggregates.append(dict(instancia=stem, algoritmo=algorithm, n=len(runs), n_com_frente=len(hv),
                                   HV_media=statistics.fmean(hv) if hv else None,
                                   HV_desvio=statistics.stdev(hv) if len(hv) > 1 else None,
                                   HV_minimo=min(hv) if hv else None, HV_maximo=max(hv) if hv else None,
                                   tempo_medio_s=statistics.fmean(times) if times else None))
    write_csv(output / "comparacao.csv", aggregates)


def visual_studio():
    installer = Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)"))
    vswhere = installer / "Microsoft Visual Studio/Installer/vswhere.exe"
    if vswhere.is_file():
        result = subprocess.check_output(
            [str(vswhere), "-latest", "-products", "*", "-requires", "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
             "-find", "VC/Auxiliary/Build/vcvars64.bat"], text=True,
        ).splitlines()
        if result:
            return Path(result[0])
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    parser.add_argument("--vcvars", type=Path)
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--estimate-only", action="store_true")
    args = parser.parse_args()
    vcvars = args.vcvars or visual_studio()
    if not vcvars or not vcvars.is_file() or not 1 <= args.runs <= 30:
        parser.error("Use --runs 1..30 and an installed MSVC toolchain or explicit --vcvars")
    source, output = args.source.resolve(), args.output_dir.resolve()
    output.mkdir(parents=True, exist_ok=True)
    runs_dir = output / "runs"
    runs_dir.mkdir(exist_ok=True)
    instances = [read_instance(spec.path) for spec in INSTANCES]
    paths = sorted([*source.glob("*.cpp"), *source.glob("*.h"), Path(__file__),
                    Path(__file__).with_name("rego_comum.h"), Path(__file__).with_name("rego_nsga2_pilot.py")])
    protocol = dict(evaluations=BUDGET, population=POPULATION, mutation_percent=MUTATION_PERCENT,
                    first_seed=1001, instances={i.path.name: i.digest for i in instances},
                    sources={p.name: sha256(p.read_bytes()).hexdigest() for p in paths})
    manifest = output / "protocolo.json"
    if manifest.exists() and any(runs_dir.glob("*.json")) and json.loads(manifest.read_text(encoding="utf-8")) != protocol:
        parser.error("Existing results use another protocol. Pick a new --output-dir.")
    atomic_json(manifest, protocol)
    campaigns, references, _ = load_campaigns()
    with tempfile.TemporaryDirectory(prefix=".rego_comum_", dir=PROJECT_ROOT) as directory:
        work = Path(directory)
        try:
            executable = build(source, work, vcvars.resolve(), transform=adapt)
        except subprocess.CalledProcessError as error:
            raise SystemExit("\n".join(s for s in (error.stdout, error.stderr) if s)) from error
        models = {instance.path.stem: work / f"{instance.path.stem}.model" for instance in instances}
        for instance in instances:
            write_model(instance, models[instance.path.stem])
        records = []
        seeds = range(1001, 1002 if args.estimate_only else 1001 + args.runs)
        for seed in seeds:
            for instance in instances:
                stem = instance.path.stem
                path = runs_dir / f"{stem}__{seed}.json"
                if path.exists():
                    row = json.loads(path.read_text(encoding="utf-8"))
                else:
                    row = execute(executable, instance, models[stem], seed, references[stem], work)
                    atomic_json(path, row)
                    print(f"{stem} seed={seed} {row['tempo_s']:.3f}s points={row['pontos']} "
                          f"rejected={row['inviaveis']}", flush=True)
                records.append(row)
            export_results(output, records, campaigns, references)
            if seed == 1001:
                forecast = [dict(instancia=r["instancia"], piloto_s=r["tempo_processo_s"],
                                 replicas=args.runs, estimativa_s=r["tempo_processo_s"] * args.runs) for r in records]
                write_csv(output / "estimativa.csv", forecast)
                seconds = math.fsum(r["estimativa_s"] for r in forecast)
                print(f"Sequential estimate for {len(instances) * args.runs} runs: {seconds:.1f}s ({seconds/3600:.2f}h)", flush=True)


if __name__ == "__main__":
    main()
