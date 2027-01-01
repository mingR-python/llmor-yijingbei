"""Paired multi-seed comparison of LLM-OR variants (base vs opening guidance).

The single-seed comparisons showed the same configuration can score 0.88 and
0.26 on the same seed, so a change is only judged on a seed set. This runner
toggles the preflight at build time via ``OPENMD_LLM_OR_PREFLIGHT`` and runs:

    python -B tools/runs/multiseed_or.py local-results/multiseed-20261231

Layout::

    <root>/base/<scene>/<seed>/         original executor
    <root>/opening/<scene>/<seed>/      opening guidance + flight-report preflight
    <root>/assigned.jsonl               planned jobs
    <root>/status.jsonl                 start/end per job
    <root>/summary.md                   paired means and spread
"""
import argparse, json, os, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SCENES = ('IE-01-SINGLE-TARGET', 'IE-S10-TWO-AXIS')
SEEDS = (2026150061, 2026150062, 2026150063)
VARIANTS = ('base', 'timing')
THREAD_ENV = {k: '1' for k in ('OPENBLAS_NUM_THREADS', 'OMP_NUM_THREADS', 'MKL_NUM_THREADS',
                              'TI_NUM_THREADS', 'TI_CPU_MAX_NUM_THREADS')}


def jobs(root):
    rows = []
    for variant in VARIANTS:
        for scene in SCENES:
            for seed in SEEDS:
                out = root / variant / scene / str(seed)
                rows.append({'variant': variant, 'scene': scene, 'seed': seed, 'out': out})
    return rows


def write_plan(root, rows):
    (root / 'assigned.jsonl').write_text(
        ''.join(json.dumps({'variant': r['variant'], 'scene': r['scene'], 'seed': r['seed'],
                            'out': str(r['out'])}) + '\n' for r in rows), encoding='utf-8')


def event(root, kind, row, extra=None):
    line = {'event': kind, 'variant': row['variant'], 'scene': row['scene'],
            'seed': row['seed'], 'at': time.strftime('%H:%M:%S')}
    line.update(extra or {})
    with (root / 'status.jsonl').open('a', encoding='utf-8') as f:
        f.write(json.dumps(line) + '\n')


def run(root, key):
    rows = jobs(root)
    write_plan(root, rows)
    for row in rows:
        if (row['out'] / 'result.json').is_file():
            continue
        if row['out'].exists():
            import shutil
            shutil.rmtree(row['out'])
        env = dict(os.environ)
        env.update(THREAD_ENV)
        env['PYTHONPATH'] = os.pathsep.join([str(ROOT), env.get('PYTHONPATH', '')])
        env['OPENMD_LLM_API_KEY'] = key
        env['OPENMD_LLM_OR_PREFLIGHT'] = '0' if row['variant'] == 'base' else '1'
        cmd = [sys.executable, '-B', 'run_llm_or.py', '--config', 'configs/llm-or.local.json',
               '--scenario', row['scene'], '--seed', str(row['seed']),
               '--output', str(row['out']), '--replay-format', 'html']
        began = time.monotonic()
        event(root, 'start', row)
        proc = subprocess.run(cmd, cwd=ROOT, env=env, stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL)
        result = (row['out'] / 'result.json')
        event(root, 'end', row, {'code': proc.returncode,
                                 'seconds': round(time.monotonic() - began, 1),
                                 'has_result': result.is_file()})
    return 0


def summarize(root):
    rows = []
    for row in jobs(root):
        path = row['out'] / 'result.json'
        if not path.is_file():
            rows.append({**{k: (str(v) if k == 'out' else v) for k, v in row.items()},
                         'status': 'missing'})
            continue
        data = json.loads(path.read_text(encoding='utf-8'))
        rows.append({'variant': row['variant'], 'scene': row['scene'], 'seed': row['seed'],
                     'status': data.get('status'), 'utility': data.get('utility'),
                     'task_success': data.get('task_success'), 'final_tick': data.get('final_tick'),
                     'red_executed': (data.get('combat_audit') or {}).get('red', {}).get('executed'),
                     'red_rejected': (data.get('combat_audit') or {}).get('red', {}).get('rejected')})
    (root / 'summary.json').write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding='utf-8')
    lines = ['# LLM-OR 多 seed 对照', '', '| 场景 | 版本 | utility（三 seed） | 均值 | 极差 | 任务成功 | red 执行/被拒 |',
             '| --- | --- | --- | --- | --- | --- | --- |']
    for scene in SCENES:
        for variant in VARIANTS:
            vals = [r for r in rows if r['scene'] == scene and r['variant'] == variant
                    and r.get('utility') is not None]
            shown = ', '.join(f"{r['utility']:.4f}" for r in vals) or '—'
            mean = sum(r['utility'] for r in vals) / len(vals) if vals else float('nan')
            spread = (max(r['utility'] for r in vals) - min(r['utility'] for r in vals)) if vals else float('nan')
            wins = sum(int(bool(r['task_success'])) for r in vals)
            execs = '/'.join(f"{r['red_executed']}/{r['red_rejected']}" for r in vals)
            lines.append(f'| {scene} | {variant} | {shown} | {mean:.4f} | {spread:.4f} | {wins}/{len(vals)} | {execs} |')
    lines += ['', '读法：同 seed 配对，均值和极差一起看；极差大于版本差时不能下结论。']
    (root / 'summary.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
    print(json.dumps({'rows': len(rows), 'file': str(root / 'summary.md')}, ensure_ascii=False))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    p_run = sub.add_parser('run')
    p_run.add_argument('root', type=Path)
    p_sum = sub.add_parser('summarize')
    p_sum.add_argument('root', type=Path)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    root.mkdir(parents=True, exist_ok=True)
    if args.command == 'run':
        key = os.environ.get('OPENMD_LLM_API_KEY')
        if not key:
            raise SystemExit('OPENMD_LLM_API_KEY required')
        run(root, key)
        summarize(root)
        return 0
    summarize(root)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
