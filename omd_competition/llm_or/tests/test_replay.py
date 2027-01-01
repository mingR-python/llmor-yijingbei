"""Replay seams: a recorded plan timeline never reaches the network."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from omd_competition.llm_or.replay_runner import ReplayPlans, UnknownTick

BRIEF = {
    'scenario_id': 'unit', 'track': 'interception', 'objective_m': (0.0, 0.0),
    'duration_ticks': 720, 'defence': {},
    'own_weapon_options': {'uav-01': [{
        'weapon_ref': 'w', 'ammunition_ref': 'a', 'target_domains': ['air'],
        'minimum_range_m': 0., 'maximum_range_m': 8000., 'missile_cruise_speed_mps': 20.,
        'maximum_speed_mps': 25.}]},
}


def obs(tick):
    return {'tick': tick, 'controlled_entity_ids': ['uav-01'],
            'own_entities': [{'entity_id': 'uav-01', 'position_m': (0.0, 0.0, 2.5),
                              'heading_deg': 0, 'health': 1.0,
                              'lifecycle_state': 'active', 'ammunition': {'a': 2}}],
            'organic_contacts': [], 'shared_contacts': []}


def plan(issued, until):
    return {'schema_version': 'ie-goals@1', 'issued_tick': issued, 'goals': [{
        'unit_id': 'uav-01', 'goal_type': 'hold', 'engagement_mode': 'cease_fire',
        'valid_until_tick': until, 'target_id': None, 'position_m': [0.0, 0.0, 2.5]}]}


class ReplayTests(unittest.TestCase):
    def test_same_tick_returns_the_same_recorded_plan(self):
        replay = ReplayPlans([{'tick': 0, 'plan': plan(0, 400)}], origin=400)
        replay.relax_tick = 100
        first = replay.plan_at(37, BRIEF, obs(37))
        second = replay.plan_at(99, BRIEF, obs(99))
        self.assertEqual(first.as_dict()['goals'], second.as_dict()['goals'])

    def test_plan_before_the_first_record_is_an_error(self):
        replay = ReplayPlans([{'tick': 10, 'plan': plan(10, 400)}], origin=400)
        replay.relax_tick = 100
        with self.assertRaises(UnknownTick):
            replay.plan_at(5, BRIEF, obs(5))

    def test_horizon_cap_stops_a_runaway_replay(self):
        replay = ReplayPlans([{'tick': 0, 'plan': plan(0, 400)}], origin=50)
        replay.relax_tick = 100
        replay.extra_ticks = 50
        with self.assertRaises(UnknownTick):
            replay.plan_at(110, BRIEF, obs(110))

    def test_relax_only_moves_the_deadline(self):
        replay = ReplayPlans([{'tick': 0, 'plan': plan(0, 400)}], origin=400)
        relaxed = replay.relax(1800, BRIEF, obs(1800))
        goal = relaxed.as_dict()['goals'][0]
        self.assertGreaterEqual(goal['valid_until_tick'], 1800)
        self.assertEqual(goal['goal_type'], 'hold')
        self.assertEqual(goal['engagement_mode'], 'cease_fire')

    def test_recorded_plan_is_not_mutated(self):
        row = {'tick': 0, 'plan': plan(0, 400)}
        before = json.dumps(row['plan'], sort_keys=True)
        replay = ReplayPlans([row], origin=400)
        replay.relax(900, BRIEF, obs(900))
        self.assertEqual(json.dumps(row['plan'], sort_keys=True), before)


if __name__ == '__main__':
    unittest.main()
