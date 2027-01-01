"""Run one engine episode against a recorded LLM-OR *plan timeline* (no model).

The participant is the real ``omd_competition.llm_or.agent`` (so validation,
budget guard, executor and logging are unchanged); two seams are recorded:

* ``source._post`` returns the stored ``plan_accepted`` reply, so the request
  loop, usage accounting and ``accepted_plans`` behave as they did online;
* ``source.replay_plans.plan_at(tick)`` returns the *post-recovery* plan the
  guide executor actually received at that tick, so per-tick re-validation is
  not re-decided (``recovery_plan`` shrinks ``valid_until_tick`` and would make
  the replay diverge from the guide).

Configuration comes from ``OPENMD_LLM_OR_REPLAY`` (set by the driver):

    {"policy": "v1.3", "extra_ticks": 1200,
     "replies": [{"tick": 0, "content": "{...}"}, ...],
     "plans":   [{"tick": 0, "plan": {"schema_version": "ie-goals@1", ...}}, ...]}

``extra_ticks`` caps a replay that would otherwise never reach a terminal state.
"""
import argparse
import copy
import hashlib
import json
import os
import sys
from pathlib import Path

from .goals import parse_plan
from .resilience import normalized_plan


def load_replay():
    # The timeline exceeds the Windows 32767-char environment limit, so it is a
    # file path; the environment only points at it.
    path = os.environ.get('OPENMD_LLM_OR_REPLAY')
    if not path:
        raise SystemExit('OPENMD_LLM_OR_REPLAY is required (write a replay file first)')
    value = json.loads(Path(path).read_text(encoding="utf-8"))
    replies = sorted((r for r in value.get('replies') or [] if isinstance(r.get('tick'), int)),
                     key=lambda r: r['tick'])
    plans = sorted((r for r in value.get('plans') or [] if isinstance(r.get('tick'), int)),
                   key=lambda r: r['tick'])
    if not replies or not plans:
        raise SystemExit('replay needs both replies and plans')
    return (replies, plans, max(0, int(value.get('extra_ticks') or 0)),
            value.get('policy') or 'base')


class UnknownTick(ValueError):
    """The guide has no planner plan for this tick (beyond its horizon)."""


class ReplayPlans:
    """The guide's post-recovery plan at each tick, as a plan-source seam."""

    def __init__(self, rows, origin):
        self.rows = rows
        self.origin = origin
        self.relax_tick = 0
        self.extra_ticks = 0

    def _build(self, data, brief, obs):
        # Same two steps the live source applies to a model reply.
        repaired, changes = normalized_plan(data, brief, obs)
        return parse_plan(repaired, brief, obs)

    def plan_at(self, tick, brief, obs):
        if tick >= self.origin + self.relax_tick:
            raise UnknownTick('guide has no plan after tick %d' % self.origin)
        if self.extra_ticks and tick >= self.origin + self.extra_ticks:
            raise UnknownTick('replay exceeded the %d-tick allowance after the guide ended'
                              % self.extra_ticks)
        row = None
        for candidate in self.rows:
            if candidate['tick'] <= tick:
                row = candidate
            else:
                break
        if row is None:
            raise UnknownTick('guide has no plan at or before tick %d' % tick)
        return self._build(copy.deepcopy(row['plan']), brief, obs)

    def relax(self, tick, brief, obs):
        """Extend the last recorded plan to ``tick`` after the guide ended.

        Only the validity deadline moves; targets, permissions, reserves and
        geometry stay exactly as the guide's last instruction left them.
        """
        plan = copy.deepcopy(self.rows[-1]['plan'])
        for goal in plan['goals']:
            goal['valid_until_tick'] = max(goal.get('valid_until_tick') or 0, tick + 1)
        plan['issued_tick'] = tick
        return self._build(plan, brief, obs)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--scenario', required=True)
    parser.add_argument('--seed', type=int, required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args(argv)

    replies, plans, extra_ticks, policy = load_replay()
    log_dir = os.environ.get('OPENMD_LLM_OR_LOG_DIR')
    if not log_dir:
        raise SystemExit('OPENMD_LLM_OR_LOG_DIR is required')

    from .config import StrategyConfig
    settings = {}
    if os.environ.get('OPENMD_LLM_OR_POSTURE'):
        settings.update(json.loads(os.environ['OPENMD_LLM_OR_POSTURE']))
    StrategyConfig.parse(settings)  # fail fast on a bad variant before the engine starts

    from ..evaluate import run_episode
    from ..runtime import entry
    scenario = entry(args.scenario)
    duration = int(scenario.get('duration_ticks') or 0) or None
    digest = hashlib.sha256(json.dumps({
        'replies': [r['tick'] for r in replies], 'plans': [r['tick'] for r in plans],
        'policy': policy, 'extra_ticks': extra_ticks}, sort_keys=True).encode()).hexdigest()
    command = [sys.executable, '-B', '-m', 'omd_competition.llm_or.runner_support', str(log_dir)]
    replay_path = Path(log_dir).parent / 'replay.json'
    replay_path.write_text(json.dumps(
        {'replies': replies, 'plans': plans, 'extra_ticks': extra_ticks, 'policy': policy},
        ensure_ascii=False), encoding='utf-8')
    os.environ['OPENMD_LLM_OR_REPLAY'] = str(replay_path.resolve())
    # The API group allows 1800 s of cumulative act time per episode; the guide
    # was produced under the same budget, so keep the native limits intact.
    os.environ['OPENMD_LLM_OR_REPLAYED'] = '1'
    result = run_episode(args.scenario, 'llm-or-' + policy, args.seed, args.output,
                         command=command, submission_sha256=digest,
                         resource_group='api', max_ticks=duration,
                         replay_format='html', replay_keep=0, keep_replay=True)
    print(json.dumps({'status': result.get('status'), 'scenario': args.scenario,
                      'seed': args.seed, 'utility': result.get('utility'),
                      'task_success': result.get('task_success'),
                      'final_tick': result.get('final_tick')}, ensure_ascii=False))
    return 0 if result.get('status') == 'completed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
