"""Gera as figuras para o artigo a partir das campanhas arquivadas.

Não executa solvers. Saída padrão: graficos/ na raiz do projeto.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from hashlib import sha256
import inspect
import json
import math
from pathlib import Path
import statistics as st

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from problem import PROJECT_ROOT, read_instance, energy_scale
from experiments.config import INSTANCES, DEFAULT_RUNS
from experiments.metrics import hypervolume_2d, normalize, HV_REFERENCE

ALG = ['exact_dp', 'ociosidade', 'age', 'spea2', 'moead', 'vns_vnd_new']
NAMES = ['PD', 'Ociosidade', 'AGE', 'SPEA2', 'MOEA/D', 'VNS/VND']
COLORS = ['#333333', '#00796b', '#7b3294', '#d95f02', '#2869a6', '#bb3654']


def rank_layers(points):
    """Ordenação por não dominância de pares objetivos distintos (minimização)."""
    left = sorted(set(map(tuple, points)))
    layers, rank = {}, 0
    while left:
        rank += 1
        rest, best = [], math.inf
        for point in left:
            if point[1] < best:
                layers[point] = rank
                best = point[1]
            else:
                rest.append(point)
        left = rest
    return layers, rank


def indicators(points, layers, rank_count, reference):
    """Frente vazia é ausência de indicador, não um zero de qualidade."""
    if not points:
        return dict(hv=None, participacao=None, z=None)
    first = {p for p, layer in layers.items() if layer == 1}
    return dict(
        hv=hypervolume_2d(normalize(points, reference['ideal'], reference['nadir'])),
        participacao=len(first.intersection(points)) / len(first),
        z=st.fmean(rank_count + 1 - layers[p] for p in points),
    )


def read_json(path):
    try:
        return json.loads(path.read_text(encoding='utf-8-sig'))
    except FileNotFoundError as exc:
        raise ValueError(f'Arquivo necessário não encontrado: {path}') from exc


def load_data():
    root = PROJECT_ROOT
    ref_path = root / 'data/output/experiments/metrics/reference_fronts.json'
    references = read_json(ref_path)
    runs, scales, info = [], {}, {}
    sources = {ref_path.relative_to(root).as_posix(): sha256(ref_path.read_bytes()).hexdigest()}
    for spec in INSTANCES:
        instance = read_instance(spec.path)
        name = spec.path.stem
        scales[name] = energy_scale(instance)[0]
        raw = spec.path.read_bytes().replace(b'\r\n', b'\n')
        accepted = {sha256(raw).hexdigest(), sha256(raw.replace(b'\n', b'\r\n')).hexdigest()}
        sources[spec.path.relative_to(root).as_posix()] = sha256(spec.path.read_bytes()).hexdigest()
        reference = references.get(spec.path.name)
        if reference is None:
            raise ValueError(f'Referência de HV ausente para {spec.path.name}')
        selected = []
        for algorithm in ALG:
            revised = algorithm == 'vns_vnd_new'
            folder = 'experiments_vns_new' if revised else 'experiments'
            method = 'vns_vnd' if revised else algorithm
            directory = root / 'data/output' / folder / 'runs' / method / name
            expected = 1 if algorithm in ('exact_dp', 'ociosidade') else DEFAULT_RUNS
            paths = sorted(directory.glob('run_*.json'))
            if len(paths) != expected:
                raise ValueError(f'{directory}: esperados {expected} registros, encontrados {len(paths)}. Nenhum solver será executado.')
            ids = []
            for path in paths:
                d = read_json(path)
                if d.get('algorithm') != method or d.get('instance') != spec.path.name:
                    raise ValueError(f'Identidade divergente em {path}')
                if d.get('instance_sha256') not in accepted:
                    raise ValueError(f'Hash da entrada incompatível em {path}')
                ids.append(d['run_id'])
                points = sorted(set(map(tuple, d['points'])))
                if len(points) != len(d['points']) or len(points) != d['nds']:
                    raise ValueError(f'Pontos duplicados ou cardinalidade divergente em {path}')
                if points and rank_layers(points)[1] != 1:
                    raise ValueError(f'A saída contém pontos dominados em {path}')
                if any(not 0 <= p[0] <= instance.horizon for p in points):
                    raise ValueError(f'Makespan fora do horizonte em {path}')
                relative = path.relative_to(root).as_posix()
                sources[relative] = sha256(path.read_bytes()).hexdigest()
                selected.append(dict(instancia=name, algoritmo=algorithm, execucao=d['run_id'],
                    seed=d['seed'], status=d['status'], points=points, pontos=len(points),
                    proven=d.get('pareto_proven', False), wall_s=d.get('wall_seconds'), fonte=relative))
            if sorted(ids) != list(range(1, expected + 1)):
                raise ValueError(f'IDs de execução incompletos ou repetidos em {directory}')
        layers, rank_count = rank_layers(p for run in selected for p in run['points'])
        first = {p for p, layer in layers.items() if layer == 1}
        if not first:
            raise ValueError(f'Nenhuma frente disponível para {name}')
        for run in selected:
            if run['proven'] and set(run['points']) != first:
                raise ValueError(f'A união contradiz a frente certificada: {run["fonte"]}')
            run.update(indicators(run['points'], layers, rank_count, reference))
        runs.extend(selected)
        info[name] = dict(R=rank_count, P=len(first), front=sorted(first),
                          proven=any(r['proven'] for r in selected))
        print(f'Conferido: {name} ({len(selected)} registros, {rank_count} camadas)', flush=True)
    manifest = dict(algorithms=ALG, sources_sha256=sources,
        hv_reference=HV_REFERENCE, hv_normalization='Referência histórica de experiments, incluindo VNS original',
        layers='União dos métodos listados por instância, com VNS revisto e sem VNS original',
        score='z = mean(R + 1 - camada), sem divisão por R',
        selection='HV mais próximo da mediana, desempate pela menor semente',
        matplotlib_version=matplotlib.__version__)
    return runs, scales, info, manifest


def render(runs, scales, info, output):
    F = output
    D = output / 'dados'
    D.mkdir(parents=True, exist_ok=True)
    INST = list(info)
    groups = defaultdict(list)
    for run in runs:
        groups[run['instancia'], run['algoritmo']].append(run)
    horizontal = ({'orientation': 'horizontal'} if 'orientation' in inspect.signature(plt.Axes.boxplot).parameters
                  else {'vert': False})
    def short(i):
        p=i.split('_'); return f'{p[0]}_{p[1]}_{p[5]}'+('*' if 'derivada' in i else '')
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':8,'axes.titlesize':8,'axes.labelsize':8,
     'xtick.labelsize':7,'ytick.labelsize':7,'pdf.fonttype':42,'axes.spines.top':False,'axes.spines.right':False})
    def save(fig,name):
        fig.savefig(F/(name+'.pdf'),bbox_inches='tight')
        fig.savefig(F/(name+'.png'),dpi=180,bbox_inches='tight')
        plt.close(fig)
    def values(i,a,m):return [float(r[m]) for r in groups[i,a] if r[m] not in ('',None)]
    def boxes(metric,name):
        fig,axs=plt.subplots(3,3,figsize=(7.2,6.3),layout='constrained')
        for ax,i in zip(axs.flat,INST):
            for j,a in enumerate(ALG):
                v=values(i,a,metric)
                if len(v)>1:
                    b=ax.boxplot(v,positions=[j],**horizontal,widths=.55,manage_ticks=False,patch_artist=True,
                        showmeans=True,meanprops={'marker':'o','markerfacecolor':'white','markeredgecolor':'black','markersize':2.7},
                        medianprops={'color':'black','linewidth':.8},flierprops={'markersize':2,'marker':'.'})
                    b['boxes'][0].set(facecolor=COLORS[j],alpha=.7)
                elif v: ax.scatter(v,[j],marker='D',s=18,color=COLORS[j],zorder=4)
                else: ax.text(.02,j,'sem frente',transform=ax.get_yaxis_transform(),fontsize=6,color='#666666')
            ax.set_yticks(range(6),NAMES); ax.set_ylim(5.6,-.6)
            ax.set_title(short(i)+(f'  (R={info[i]["R"]})' if metric=='z' else ''),loc='left')
            ax.grid(axis='x',alpha=.2);ax.set_axisbelow(True)
            ax.set_xlabel('HV' if metric=='hv' else 'Escore z')
            if metric=='z':ax.set_xlim(0,info[i]['R']*1.05)
            else:ax.margins(x=.12)
        save(fig,name)
    boxes('hv','hipervolume')
    boxes('z','escore_miranda')

    mat=np.array([[st.fmean(values(i,a,'participacao'))*100 if values(i,a,'participacao') else np.nan for a in ALG] for i in INST])
    fig,ax=plt.subplots(figsize=(7.2,3.8),layout='constrained')
    cmap=plt.get_cmap('Blues').copy();cmap.set_bad('#eeeeee')
    im=ax.imshow(mat,cmap=cmap,vmin=0,vmax=100,aspect='auto')
    for y,i in enumerate(INST):
        for x in range(6):
            v=mat[y,x];txt='—' if np.isnan(v) else ('<0,1' if 0<v<.1 else f'{v:.1f}'.replace('.',','))
            ax.text(x,y,txt,ha='center',va='center',color='white' if v>55 else 'black',fontsize=8)
    ax.set_xticks(range(6),NAMES)
    ax.set_yticks(range(len(INST)),[short(i)+f'  (|F₁|={info[i]["P"]})' for i in INST])
    fig.colorbar(im,ax=ax,label='Participação média (%)',shrink=.85)
    save(fig,'participacao')

    selected=[INST[0],next(i for i in INST if i.startswith('250_20')),next(i for i in INST if i.startswith('750_20'))]
    fig,axs=plt.subplots(1,3,figsize=(7.2,2.9),layout='constrained')
    chosen=[]
    for ax,i in zip(axs,selected):
        front=info[i]['front'];scale=scales[i]
        ax.plot([p[0] for p in front],[p[1]/scale for p in front],color='#999999',lw=2,alpha=.6,label='Referência')
        for j,a in enumerate(ALG):
            candidates=[r for r in groups[i,a] if r['points']]
            if not candidates:continue
            # At HV ties, use seed, preserving deterministic and declared selection.
            med=st.median(float(r['hv']) for r in candidates)
            r=min(candidates,key=lambda r:(abs(float(r['hv'])-med),int(r['seed'] or 0)))
            pts=sorted(r['points']);chosen.append({'instance':i,'algorithm':a,'seed':r['seed'],'hv':r['hv'],'source':r['fonte']})
            ax.plot([p[0] for p in pts],[p[1]/scale for p in pts],color=COLORS[j],lw=.7,marker='.',markersize=2,label=NAMES[j])
        ax.set_title(short(i),loc='left');ax.set_xlabel('Makespan (min)');ax.set_ylabel('TEC (u.m.)');ax.grid(alpha=.2)
    handles,labels=axs[0].get_legend_handles_labels()
    fig.legend(handles,labels,loc='outside upper center',ncol=7,fontsize=6.5,handlelength=1)
    save(fig,'frentes')
    (D/'selecao_frentes.json').write_text(json.dumps(chosen,indent=2),encoding='utf-8')

    summary={}
    for i in INST:
        summary[i]={'R':info[i]['R'],'P':info[i]['P'],'proven':info[i]['proven'],'algorithms':{}}
        for a in ALG:
            e={}
            for metric in ['hv','participacao','z','wall_s']:
                vv=values(i,a,metric) if metric!='wall_s' else [float(r['wall_s']) for r in groups[i,a] if r['points'] and r['wall_s'] is not None]
                e[metric]={'n':len(vv),'mean':st.fmean(vv),'median':st.median(vv),'sd':st.stdev(vv) if len(vv)>1 else None} if vv else None
            summary[i]['algorithms'][a]=e
    (D/'resumo_verificado.json').write_text(json.dumps(summary,indent=2),encoding='utf-8')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=PROJECT_ROOT / 'graficos',
                        help='Pasta de destino (padrão: graficos/ na raiz do projeto).')
    args = parser.parse_args(argv)
    try:
        runs, scales, info, manifest = load_data()
        output = args.output_dir.resolve()
        if output == PROJECT_ROOT or output == PROJECT_ROOT / 'src' or output.is_relative_to(PROJECT_ROOT / 'data'):
            raise ValueError('Escolha uma pasta de gráficos separada das fontes e dos dados de entrada.')
        render(runs, scales, info, output)
        (output / 'dados/manifesto.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding='utf-8')
        print(f'Quatro figuras em PDF e PNG salvas em: {output}')
    except (ValueError, KeyError, OSError) as exc:
        parser.exit(1, f'Erro ao gerar gráficos: {exc}\n')


if __name__ == '__main__':
    main()
