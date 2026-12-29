"""Compare scalar and paired development screens on the same seven synthetic tables.

Run with Python 3.10+ from a source checkout. No downloads, credentials or extra packages.
The optional --previous argument must point to a local trusted copy of the 3.5.0 skill.
All studies live in a temporary directory.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parents[1]
CASES = (
    ('opposite', (.12, -.04), 'park'),
    ('partial', (.01, .07), 'park'),
    ('missing', (.12, -.04), 'inspect'),
    ('budget', (.12, -.04), 'inspect'),
    ('wrong_mean', (-.05, -.07), 'inspect'),
    ('clear_gain', (.03, .05), 'pass'),
    ('clear_loss', (-.01, -.04), 'drop'),
)


def sample(case, diffs):
    pairs = [dict(condition=g, unit=u, baseline=.6, candidate=round(.6 + d, 7),
                  baseline_cost=1, candidate_cost=1)
             for g, d in zip(('clear', 'haze'), diffs) for u in ('a', 'b')]
    if case == 'budget':
        pairs[1]['candidate_cost'] = 3
    if case == 'missing':
        pairs.pop()
    return dict(gain=.14 if case == 'wrong_mean' else sum(diffs) / 2, astra_pairs=pairs)


def screen(skill, root, name, data, paired):
    def ask(*args):
        cmd = [sys.executable, '-B', str(skill / 'scripts' / 'research.py'), *args]
        p = subprocess.run(cmd, cwd=root, stdin=subprocess.DEVNULL, timeout=60, capture_output=True,
                           encoding='utf-8', env={**os.environ, 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'})
        if p.returncode != 0 and not (p.returncode == 4 and args[0] == 'screen'):
            raise RuntimeError(p.stdout + p.stderr)
        return json.loads(p.stdout)

    def write(rel, obj):
        (project / rel).write_text(obj if isinstance(obj, str) else json.dumps(obj), encoding='utf8')

    project = Path(ask('start', '--topic', 'Fixture ' + name, '--root', str(root), '--mode', 'discover', '--new')['project'])
    write('data/scores.json', data)
    write('src/pilot.py', "import os,shutil\nshutil.copyfile('data/scores.json',os.environ['ASTRA_RESULT'])\n")
    rule = dict(script='src/pilot.py', inputs=['data/scores.json'], metric='gain', op='>=', threshold=.02)
    if paired:
        rule['paired'] = dict(conditions=['clear', 'haze'], units=['a', 'b'], bounds=[0, 1], budget=1)
    option = dict(question='Switch both conditions?', decision='Select a common policy', gap='Subgroups unseen',
                  prediction='Both conditions gain', rival='Composition drives the mean', probe='Matched cases',
                  reject_if='One condition misses target', risk='Conditions differ', control='Keep inputs fixed',
                  why='Small reproducible check', test=rule)
    write('batch.json', dict(lens='counterexample', files=['data/scores.json'], basis='Synthetic', options=[option]))
    ask('ideas', '--project', str(project), '--file', 'batch.json')
    result = ask('screen', '--project', str(project), '--allow', 'I001')
    if paired and name == 'opposite':
        log = project / 'events.jsonl'
        before = log.read_bytes()
        trace = ask('recall', '--project', str(project), '--idea', 'I001', '--limit', '2')
        if not trace['events'][0]['conditions']['reversed'] or log.read_bytes() != before:
            raise RuntimeError('Unexpected history for the reversal')
    return result['trials'][0]['outcome']


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--previous', type=Path)
    args = parser.parse_args()
    current = HERE / 'skills' / 'astra-research'
    comparison = args.previous.resolve() if args.previous else current
    print('case          scalar  paired')
    with tempfile.TemporaryDirectory(prefix='pilot-check-') as tmp:
        for name, diffs, expected in CASES:
            data = sample(name, diffs)
            one = screen(comparison, Path(tmp), name, data, False)
            two = screen(current, Path(tmp), name, data, True)
            print(f'{name:13} {one:7} {two}', flush=True)
            if one != ('drop' if name == 'clear_loss' else 'pass') or two != expected:
                raise RuntimeError(f'Unexpected outcome for {name}')
    print('PASS 7 synthetic contrasts. Development checks only.')


if __name__ == '__main__':
    main()
