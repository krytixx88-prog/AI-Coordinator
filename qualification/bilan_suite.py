"""Summarize durable phase journals, including incomplete runs. No subprocesses."""
from collections import Counter
import argparse
import json
from pathlib import Path
import statistics


def report(folder):
    files = sorted(folder.glob('*.jsonl'))
    plan = json.loads((folder / 'plan.json').read_text(encoding='utf8'))
    rows, elapsed, calls, durations, by_test = [], Counter(), Counter(), Counter(), Counter()
    for path in files:
        for line in path.read_text(encoding='utf8').splitlines():
            row = json.loads(line)
            rows.append(row)
            elapsed[path.stem] += row['seconds']
            by_test[row['id']] += row['seconds']
            for name, (count, seconds) in row['metrics'].items():
                calls[name] += count
                durations[name] += seconds
    finished = [r for r in rows if r['phase'] == 'teardown']
    git = [k for k in calls if k.startswith('git.')]
    parallel = [v for k, v in elapsed.items() if k != '-1']
    return {
        'planned': len(plan), 'finished': len(finished),
        'failed': [r['id'] for r in rows if r['status'] == 'failed'],
        'groups_s': {k: round(v, 2) for k, v in elapsed.items()},
        'imbalance_s': round(max(parallel) - statistics.mean(parallel), 2) if parallel else 0,
        'git': [sum(calls[k] for k in git), round(sum(durations[k] for k in git), 2)],
        'metrics': {k: [calls[k], round(v, 2)] for k, v in durations.most_common()},
        'slowest': [(k, round(v, 2)) for k, v in by_test.most_common(12)],
        'phases_s': {phase: round(sum(r['seconds'] for r in rows if r['phase'] == phase), 2)
                     for phase in ('setup', 'call', 'teardown')},
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('folder', type=Path)
    print(json.dumps(report(parser.parse_args().folder), ensure_ascii=False, indent=2))

