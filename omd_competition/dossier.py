"""Public-dossier driven red defence planner.

Reads only the participant reset view (declared assets, declared weapon
policies, public terminal / performance contracts) and the authorized
observations. No referee state, opponent configuration, hidden seeds or replay
internals are read.

Strategy:
  * screen: air interceptors push toward the nearest confirmed air contact and
    hold a forward firing position instead of orbiting a station;
  * shoot-first: fire permission follows the public
    ``planning_minimum_hits_per_threat`` budget. A second round on the same
    contact is only spent when the declared single-shot damage cannot reach the
    public disabled threshold;
  * ground guard: the surface hull holds a standoff firing position on the
    nearest surface/land contact.

Documented assumptions (hypotheses, not engine facts):
  -the disabled threshold is ``combat_reference.disabled_health_threshold``;
  -the per-hit loss is ``nominal_health_loss_per_hit`` from the declared
    weapon policy.
"""
import json
import math
import sys

PROTOCOL = "openmd-competition@0.1"


def navigation_batch(obs, payloads, fires=()):
    tick, faction = obs["tick"], obs["observer_faction_id"]
    persistent, discrete = [], []
    for entity, payload in sorted(payloads.items()):
        payload = dict(payload)
        if payload.get('heading_deg') == 360.:
            payload['heading_deg'] = 0.
        persistent.append({"schema_version": "2.0", "entity_id": entity,
                           "faction_id": faction, "based_on_tick": tick,
                           "valid_until_tick": tick + 1,
                           "command_id": f"nav.{entity}.{tick}",
                           "command_type": "navigation", "payload": payload})
    for entity, payload in fires:
        discrete.append({"schema_version": "2.0", "entity_id": entity,
                         "faction_id": faction, "based_on_tick": tick,
                         "valid_until_tick": tick + 1,
                         "action_id": f"fire.{entity}.{tick}",
                         "action_type": "fire_weapon", "payload": payload})
    return {"schema_version": "2.0", "session_id": obs["session_id"],
            "batch_id": f"batch.{obs['controller_slot_id']}.{tick}",
            "idempotency_key": f"decision.{obs['controller_slot_id']}.{tick}",
            "faction_id": faction, "based_on_tick": tick,
            "valid_until_tick": tick + 1, "persistent_commands": persistent,
            "discrete_actions": discrete}


def domain_of(platform_ref, entity_id):
    ref = str(platform_ref or "")
    if "usv" in ref or "boat" in ref:
        return "surface"
    if "uav" in ref or "aircraft" in ref:
        return "air"
    return "land"


class DossierPlanner:
    def __init__(self, brief):
        self.brief = brief
        self.objective = tuple(brief['objective_m'])
        self.defence = brief['defence']
        self.policies = brief['own_weapon_policies']
        self.domain = {a['entity_id']: domain_of(a.get('platform_ref'), a['entity_id'])
                       for a in brief['own_assets']}
        reference = brief.get('combat_reference', {})
        self.disabled_at = float(reference.get('disabled_health_threshold', .5))
        self.rounds_per_threat = dict(reference.get('planning_minimum_hits_per_threat', {}))
        self.contact_confidence = float(self.defence.get('contact_confidence', 0.))
        self.max_contact_age = int(self.defence.get('maximum_contact_age_ticks', 8))
        self.committed = {}
        self.last_fire = {}
        self.station = {}
        self.decisions = []

    # ---------------------------------------------------------------- helpers
    def _rounds(self, own, policy):
        return own.get('ammunition', {}).get(policy['ammunition_ref'], 0)

    def rounds_allowed(self, policy):
        loss = float(policy.get('nominal_health_loss_per_hit', 1.))
        threshold = 1. - self.disabled_at
        if loss >= threshold:
            return 1
        return max(1, int(math.ceil(threshold / max(loss, 1e-6))))

    def contacts(self, obs):
        rows = {}
        for c in list(obs.get('organic_contacts') or []) + list(obs.get('shared_contacts') or []):
            if not c.get('detected') or not c.get('confirmed'):
                continue
            if not 0 <= c.get('age_ticks', 999) <= self.max_contact_age:
                continue
            if c.get('track_quality', 0) <= self.contact_confidence:
                continue
            key = c['contact_id']
            if key not in rows or c.get('age_ticks', 99) < rows[key].get('age_ticks', 99):
                rows[key] = c
        return sorted(rows.values(), key=lambda c: (
            math.dist(c['estimated_position_m'][:2], self.objective), c['contact_id']))

    # -------------------------------------------------------------- manoeuvre
    def _navigate(self, own, goal, policy, arrival=60.):
        pos = own['position_m']
        delta = (goal[0] - pos[0], goal[1] - pos[1])
        distance = math.hypot(*delta)
        if distance <= arrival:
            return {"heading_deg": own['heading_deg'], "speed_mps": 0., "altitude_m": pos[2]}
        heading = math.degrees(math.atan2(delta[0], delta[1])) % 360
        error = abs((heading - own['heading_deg'] + 180) % 360 - 180)
        speed = min(policy.get('maximum_speed_mps', 25.), max(distance, 30.) / 3.)
        if error > 45:
            speed = 0. if self.domain.get(own['entity_id']) == 'air' else min(speed, 3.)
        return {"heading_deg": heading, "speed_mps": speed, "altitude_m": pos[2]}

    def _air_move(self, own, contact):
        """Push onto the contact and hold a firing standoff in front of it."""
        policy = self.policies[own['entity_id']]
        if contact is None:
            return {"heading_deg": own['heading_deg'], "speed_mps": 0.,
                    "altitude_m": own['position_m'][2]}
        target = contact['estimated_position_m']
        distance = math.dist(own['position_m'], target)
        # Close to the declared standoff fraction of the weapon reach.
        desired = max(policy['minimum_range_m'] + 200., policy['maximum_range_m'] * 0.55)
        if distance > desired:
            return self._navigate(own, target, policy, arrival=desired)
        return {"heading_deg": own['heading_deg'], "speed_mps": 0.,
                "altitude_m": own['position_m'][2]}

    def _ground_guard(self, own, contact):
        policy = self.policies[own['entity_id']]
        if contact is None:
            keep = self.station.setdefault(own['entity_id'], list(own['position_m'][:2]))
            return self._navigate(own, [keep[0], keep[1], own['position_m'][2]], policy, arrival=80.)
        target = list(contact['estimated_position_m'])
        standoff = float(self.defence.get('surface_patrol', {}).get('intercept_standoff_m', 900.))
        delta = [target[a] - own['position_m'][a] for a in (0, 1)]
        distance = math.hypot(*delta)
        goal = [target[a] - standoff * delta[a] / max(1., distance) for a in (0, 1)]
        goal.append(own['position_m'][2])
        return self._navigate(own, goal, policy, arrival=80.)

    # ----------------------------------------------------------------- firing
    def _hull_intact(self, own):
        return float(own.get('health', 1.)) > self.disabled_at

    def _entity_safe(self, own):
        """Skip a fire request while the engine is still settling a disabled unit.

        A fire request is staged at tick T and applied at T+1. If the firing
        unit itself goes non-active in that window the engine aborts the whole
        episode, so never request a shot from a unit that is not clearly
        active here.
        """
        state = str(own.get('lifecycle_state', 'active'))
        if state not in ('active', 'degraded'):
            return False
        if float(own.get('health', 1.)) <= 0.:
            return False
        # Every control packet travels one second (one tick) and is applied at
        # the next tick boundary, so a unit is already "on the edge" when its
        # health reported here reaches the public disabled threshold: a single
        # incoming hit would land while this shot is still in flight and the
        # engine would abort the whole episode.
        if float(own.get('health', 1.)) <= self.disabled_at:
            return False
        # Keep a safety margin derived from the declared damage reference: a
        # single incoming hit must not be able to cross the disabled threshold
        # while our own request is still travelling to the engine.
        # Fuel/battery semantics are the same for every defender UAV in the
        # public energy contract, so a single incoming hit of the declared
        # magnitude always reaches the disabled threshold. A shot request is
        # therefore only safe while the hull is still physically intact; the
        # planner keeps screening while it waits for a legal moment.
        health = float(own.get('health', 1.))
        return health > self.disabled_at

    def select_fire(self, own, policy, contacts, tick):
        chosen = []
        if not self._entity_safe(own):
            return chosen
        if own.get('cooldown_ticks', {}).get(policy['weapon_ref'], 0) > 0:
            return chosen
        if not own.get('capability_flags', {}).get('weapon', False):
            return chosen
        if self._rounds(own, policy) <= 0:
            return chosen
        own_domain = self.domain.get(own['entity_id'])
        allowed = self.rounds_allowed(policy)
        for contact in contacts:
            high = contact['estimated_position_m'][2] > 50
            if high and own_domain != 'air':
                continue
            if not high and own_domain != 'surface':
                continue
            distance = math.dist(own['position_m'], contact['estimated_position_m'])
            if not policy['minimum_range_m'] <= distance <= policy['maximum_range_m']:
                continue
            if self.committed.get(contact['contact_id'], 0) >= allowed:
                continue
            key = (own['entity_id'], contact['contact_id'])
            if tick - self.last_fire.get(key, -10 ** 6) < 5:
                continue
            chosen.append((own['entity_id'], {"weapon_ref": policy['weapon_ref'],
                                             "contact_id": contact['contact_id']}))
            self.committed[contact['contact_id']] = self.committed.get(contact['contact_id'], 0) + 1
            self.last_fire[key] = tick
            break
        return chosen

    # ------------------------------------------------------------------ cycle
    def act(self, obs):
        contacts = self.contacts(obs)
        air = [c for c in contacts if c['estimated_position_m'][2] > 50]
        ground = [c for c in contacts if c['estimated_position_m'][2] <= 50]
        payloads, fires = {}, []
        for own in obs['own_entities']:
            entity = own['entity_id']
            if entity not in self.policies:
                continue
            policy = self.policies[entity]
            kind = self.domain.get(entity)
            if kind == 'air':
                payloads[entity] = self._air_move(own, air[0] if air else None)
                fires.extend(self.select_fire(own, policy, air, obs['tick']))
            elif kind == 'surface':
                payloads[entity] = self._ground_guard(own, ground[0] if ground else None)
                fires.extend(self.select_fire(own, policy, ground, obs['tick']))
        self.decisions.append({"tick": obs['tick'], "contacts": len(contacts),
                               "fires": len(fires)})
        return navigation_batch(obs, payloads, fires) if payloads or fires else None

    def close(self):
        sys.stderr.write(json.dumps({"dossier_close": True,
                                     "fires": sum(self.committed.values()),
                                     "decisions": len(self.decisions)}) + "\n")
        sys.stderr.flush()


def main():
    planner = None
    for line in sys.stdin:
        request = json.loads(line)
        if request.get('protocol') != PROTOCOL:
            raise ValueError("unsupported protocol")
        if request['type'] == 'close':
            if planner is not None:
                planner.close()
            return
        if request['type'] == 'reset':
            planner = DossierPlanner(request['public_brief'])
        if planner is None:
            raise ValueError("reset required")
        batch = planner.act(request['observation'])
        sys.stderr.write(json.dumps({"dossier": planner.decisions[-1]}
                                    if planner.decisions else {}, ensure_ascii=False) + "\n")
        sys.stderr.flush()
        # CPU group: the reply is exactly {protocol, batch}; no usage field.
        print(json.dumps({"protocol": PROTOCOL, "batch": batch},
                         ensure_ascii=False, allow_nan=False), flush=True)


if __name__ == '__main__':
    main()
