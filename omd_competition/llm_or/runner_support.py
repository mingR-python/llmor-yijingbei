"""Child entry for replay LLM-OR episodes (stdin/stdout protocol unchanged).

``omd_competition.llm_or.agent`` builds a ``BudgetedSource`` in ``Participant``.
For a replay this entry keeps that participant but sets the two recording
seams from ``replay_runner``: ``_post`` answers from the stored replies and
``replay_plans`` returns the stored per-tick plan. No socket is opened.

    python -B -m omd_competition.llm_or.runner_support <log-dir>
"""
import json
import os
import sys
from pathlib import Path

MAX_LINE = 8 * 1024 * 1024


def make_participant(config, log_dir):
    from .agent import Participant
    from .replay_runner import ReplayPlans, load_replay

    replies, plans, extra_ticks, _policy = load_replay()
    # Replay never opens a socket; this placeholder only satisfies the API
    # source's construction check so the rest of the participant is untouched.
    os.environ.setdefault('OPENMD_LLM_API_KEY', 'replay-no-network')
    participant = Participant(config, Path(log_dir))
    source = participant.source
    rows = iter(replies)
    current = {'row': None}

    def recorded_post(payload, timeout=None):
        # The request loop advances one stored reply per request, exactly like
        # one HTTP call per request; the content is the recorded model text.
        row = next(rows, None)
        if row is None:
            # Past the guide's last accepted plan the guide had no refresh
            # either; hold its final plan rather than failing the request.
            row = replies[-1]
        current['row'] = row
        return {'id': 'replay:%d' % row['tick'], 'model': 'recorded',
                'usage': {'prompt_tokens': 0, 'completion_tokens': 0},
                'choices': [{'message': {'content': row['content']}}]}

    source._post = recorded_post
    source.replay_rows = current
    # The plan source only checks the deadline and returns the stored plan, so
    # the brief is empty here; the GoAgent's own brief drives the executor.
    origin = plans[-1]['tick']
    replay = ReplayPlans(plans, origin)
    replay.extra_ticks = extra_ticks
    replay.relax_tick = max(r['tick'] for r in replies) - min(r['tick'] for r in plans)
    source.replay_plans = replay
    return participant


def main(log_dir):
    from ..transport import PROTOCOL, strict_loads
    from .config import StrategyConfig

    settings = {}
    if os.environ.get('OPENMD_LLM_OR_POSTURE'):
        settings.update(json.loads(os.environ['OPENMD_LLM_OR_POSTURE']))
    participant = make_participant(StrategyConfig.parse(settings), log_dir)
    for stream in (sys.stdin, sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='strict')
    try:
        while True:
            line = sys.stdin.buffer.readline(MAX_LINE + 1)
            if not line:
                break
            if len(line) > MAX_LINE:
                raise ValueError('Participant request exceeds the protocol line limit')
            request = strict_loads(line.decode('utf-8'))
            if type(request) is not dict or request.get('protocol') != PROTOCOL:
                raise ValueError('Unsupported participant request')
            if request.get('type') == 'close':
                break
            print(json.dumps(participant.act(request), ensure_ascii=False, allow_nan=False), flush=True)
    finally:
        participant.close()
    return 0


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('usage: python -m omd_competition.llm_or.runner_support <log-dir>')
    raise SystemExit(main(sys.argv[1]))
