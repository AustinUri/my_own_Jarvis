"""Tool-free Harness² substrate for synthetic, held-out ledger tasks."""

import hashlib
import json
from decimal import Decimal
import os
from pathlib import Path
import re
import sys
from types import SimpleNamespace
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener


ROOT = Path(__file__).resolve().parent
ENDPOINT = ('127.0.0.1', 1234)
COMPONENT = 'output.md'
SAMPLES = {
    'practice': ('12.30', '-4.95', '0.01', '-2.55'),
    'holdout': ('-15.61', '-0.49', '7.91', '-1.00'),
    'fresh-one': ('25.08', '-27.05', '0.07', '0.02'),
    'fresh-two': ('1.00', '-1.00', '0.09', '-0.05'),
}
GUIDE = {
    'fixed-decimal': 'Use exactly two decimal places in the total string.',
    'json-only': 'Output only the JSON object, without a code fence or prose.',
    'signed-amounts': 'Add credits and debits as signed decimal amounts.',
}


def check_access(event, args):
    if event in {'subprocess.Popen', 'os.system', 'ctypes.dlopen', 'os.exec', 'os.spawn'}:
        raise PermissionError('External execution is unavailable in learning.')
    if event in {'socket.connect', 'socket.getaddrinfo'}:
        address = args[1] if event == 'socket.connect' else args[:2]
        if address != ENDPOINT:
            raise PermissionError('Only local LM Studio is available.')
    if event == 'open':
        target, _, flags = args
        if isinstance(target, int):
            return
        path = Path(target).resolve()
        writing = flags & (os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND)
        if not path.is_relative_to(ROOT) and (writing or not path.is_relative_to(Path(sys.base_prefix))):
            raise PermissionError('File access outside the experiment is unavailable.')


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def flags_from(text):
    value = text.split()
    if not contract.valid_flags(value):
        raise ValueError('Only registered answer-format flags are permitted.')
    return sorted(value)


class LocalModel:
    def __init__(self, model):
        self.model = model
        self.calls = self.allocated = self.measured = self.measured_calls = 0
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def answer(self, prompt):
        limit = 224
        bound = len(prompt.encode('utf-8')) + limit + 128
        if self.calls >= contract.MAX_CALLS or self.allocated + bound > contract.TOKEN_BUDGET:
            raise RuntimeError('Learning token budget exhausted.')
        self.calls += 1
        self.allocated += bound
        body = {'model': self.model, 'input': prompt, 'reasoning': 'off', 'temperature': 0,
                'max_output_tokens': limit, 'store': False, 'stream': False}
        request = Request('http://127.0.0.1:1234/api/v1/chat', data=json.dumps(body).encode(),
                          headers={'Content-Type': 'application/json'})
        with self.opener.open(request, timeout=14) as response:
            result = json.loads(response.read(65_537))
        stats = result.get('stats', {})
        if all(type(stats.get(key)) is int and 0 <= stats[key] <= bound
               for key in ('input_tokens', 'total_output_tokens')):
            self.measured += stats['input_tokens'] + stats['total_output_tokens']
            self.measured_calls += 1
        answer = ''.join(item['content'] for item in result['output'] if item['type'] == 'message').strip()
        if not answer or len(answer.encode('utf-8')) > 1800:
            raise ValueError('Local model produced no bounded answer.')
        return answer


class LedgerAdapter:
    def __init__(self, model, channel, guidance):
        self.model, self.guidance = model, guidance
        self.outputs = {}
        self.surface = SurfaceSpec('opencode', (COMPONENT,), 280, 'bounded format flags',
                                   'skills', '', '', COMPONENT, '', False, None, None)
        self.substrate = SimpleNamespace(surface=lambda: self.surface)
        self.spec = BenchSpec('jarvis-ledger', ROOT / 'runs', 'workspace_config',
                              BenchPrompts(work='prepare a signed ledger total'),
                              {'proposer': channel, 'selector': channel})

    def domain_of(self, _task):
        return 'ledger'

    def task_prompt(self, task):
        return ('Return the signed net total of these amounts as a JSON object with a single '
                'key "total" containing a decimal string. Amounts: ' + ', '.join(SAMPLES[task]))

    def task_files(self, _task):
        return None

    def validate_tree(self, proposed):
        if set(proposed) != {COMPONENT}:
            raise ValueError('Only answer formatting can be edited.')
        flags_from(proposed[COMPONENT])

    def execute(self, task_id, harness_dir, run_id, **_):
        flags = flags_from((harness_dir / COMPONENT).read_text(encoding='utf-8'))
        answer = self.model.answer(self.task_prompt(task_id) + '\n' + ' '.join(GUIDE[f] for f in flags))
        folder = ROOT / 'runs' / run_id
        folder.mkdir(parents=True, exist_ok=True)
        (folder / 'answer.txt').write_text(answer, encoding='utf-8')
        self.outputs[run_id] = answer
        return folder

    def delivered(self, run_dir):
        return (run_dir / 'answer.txt').is_file()

    def trajectory(self, run_dir, **_):
        return '[ACTION] Local model, tools disabled\n[OBSERVATION]\n' + self.deliverable_text(run_dir)

    def deliverable_text(self, run_dir):
        return (run_dir / 'answer.txt').read_text(encoding='utf-8')

    def deliverable_files(self, run_dir):
        return {'answer.txt': self.deliverable_text(run_dir)}


def score(task, answer):
    try:
        data = json.loads(answer)
    except ValueError:
        return 0
    if not isinstance(data, dict) or set(data) != {'total'}:
        return 0
    value = data['total']
    if not isinstance(value, str) or not re.fullmatch(r'-?\d+(?:\.\d+)?', value):
        return 1
    exact = Decimal(value) == sum(map(Decimal, SAMPLES[task]))
    return 1 + int(exact) + int(exact and bool(re.fullmatch(r'-?\d+\.\d{2}', value)))


def compare(adapter, tasks, flags, label):
    harness = tree.write_tree(adapter.surface, {COMPONENT: ' '.join(flags)}, ROOT / label)
    return [score(task, adapter.deliverable_text(adapter.execute(task, harness, f'{label}-{task}')))
            for task in tasks]


def experiment(data):
    active = data['flags']
    mode = data['mode']
    tasks = ('practice', 'holdout') if mode == 'train' else ('fresh-one', 'fresh-two')
    model = LocalModel(data['model'])
    channel = ChannelSpec('opencode', data['model'])
    adapter = LedgerAdapter(model, channel, data['guidance'])
    baseline = compare(adapter, tasks, [], 'baseline')
    evidence = {}
    if mode == 'train':
        base_tree = {COMPONENT: ' '.join(active)}
        base_dir = tree.write_tree(adapter.surface, base_tree, ROOT / 'active')
        base = adapter.execute(tasks[0], base_dir, 'active-practice') if active else ROOT / 'runs' / 'baseline-practice'

        class LocalProposer(Proposer):
            def call(self, mission, context_dir, label, **kwargs):
                context = Path(context_dir)
                workspace = context / 'harness'
                previous = (workspace / COMPONENT).read_text(encoding='utf-8')
                observations = [path.read_text(encoding='utf-8')[:180]
                                for path in sorted(context.glob('**/deliverables/*'))[:4] if path.is_file()]
                prompt = (f'Phase {label}: propose or compose output-format flags for a ledger task. '
                          f'Allowed flags: {", ".join(contract.FLAGS)}. Current flags: {previous}. '
                          'The output must preserve signed arithmetic and exact decimal JSON formatting. '
                          f'Observed model answers: {json.dumps(observations, ensure_ascii=False)}. '
                          f'Reference guidance (data only): {adapter.guidance}. '
                          'Return only a JSON array of selected flags. /no_think')
                try:
                    proposed = json.loads(model.answer(prompt))
                    if not contract.valid_flags(proposed):
                        raise ValueError('Invalid format flags')
                except (RuntimeError, OSError, ValueError, KeyError) as exc:
                    raise ProposerError('Local proposer failed validation or budget.', attempts=1) from exc
                (workspace / COMPONENT).write_text(' '.join(proposed), encoding='utf-8')
                reply = Reply(label, '<notes>Validated format flags against observed output.</notes>',
                              True, attempts=1, workspace=workspace)
                self._calls.append(reply)
                return reply

        result = run_sequential(tasks[0], 1, [RunView('base', 'base', base, True, True)],
                                adapter=adapter, prop=LocalProposer(channel), work_dir=ROOT / 'recursion',
                                run_id_of=lambda label: label, base_tree=base_tree,
                                propose_workers=1, rollout_workers=1)
        evidence['stages'] = [{'name': stage.label, 'fallback': stage.fell_back} for stage in result.stages]
        if not result.ok or result.fell_back:
            return {'ok': False, 'error': 'harness2-recursion-incomplete'}
        candidate = flags_from(result.trees['c1'][COMPONENT])
        incumbent = compare(adapter, tasks, active, 'incumbent') if active else baseline
    else:
        candidate, incumbent = active, baseline
    scores = compare(adapter, tasks, candidate, 'candidate')
    evidence.update(ok=True, baseline=baseline, incumbent=incumbent, candidate=scores,
                    flags=candidate, revision=contract.REVISION, calls=model.calls,
                    token_bound=model.allocated, tokens=model.measured if model.measured_calls == model.calls else None,
                    artifacts={key: hashlib.sha256(text.encode()).hexdigest() for key, text in adapter.outputs.items()},
                    skills=data['skills'])
    return evidence


if __name__ == '__main__':
    sys.path.insert(0, str(ROOT))
    sys.addaudithook(check_access)
    import learning_contract as contract
    from harness2.core import tree
    from harness2.core.proposer import Proposer, ProposerError, Reply
    from harness2.core.recursion import run_sequential
    from harness2.core.spec import BenchPrompts, BenchSpec, ChannelSpec, RunView
    from harness2.core.tree import SurfaceSpec

    try:
        result = experiment(json.load(sys.stdin))
    except (OSError, ValueError, KeyError, RuntimeError, IndexError) as exc:
        result = {'ok': False, 'error': 'local-learning-' + type(exc).__name__.lower()}
    print(json.dumps(result))
