"""Ngjarjet dinamike si input: lexim nga JSON dhe reagim për secilën.

Formati: [{"time": 50, "type": "route_blocked", "target": [18, 59], "severity": 1}, ...]
"""
import json
import math
import time

from events import (block_route, increase_risk, affected_by_route,
                    affected_by_ship, replan, new_colony, resource_outage,
                    restore_resource, reduce_production, population_spike)
from models import Mission, Planet, Route
from prediction import predict_shortages
from scheduler import plan_score


def load_events(path):
    with open(path, encoding="utf-8") as f:
        return sorted(json.load(f), key=lambda e: e["time"])


def _shortages(planet):
    return {res: (days, need)
            for days, _, res, need in predict_shortages([planet], horizon=120)}


def _supply(planets, missions, pid, res, amount, deadline, priority=1):
    """Krijon mision furnizimi nga planeti më i afërt me tepricë."""
    target = planets[pid]
    donors = [p for p in planets if p.id != pid and
              p.production.get(res, 0) > p.consumption.get(res, 0)]
    if not donors:
        return None
    donor = min(donors, key=lambda p: math.hypot(p.x - target.x, p.y - target.y))
    mid = max((m.id for m in missions), default=-1) + 1
    missions.append(Mission(id=mid, origin=donor.id, destination=pid,
                            cargo_type=res, cargo_amount=min(amount, 600.0),
                            deadline=deadline, priority=priority,
                            importance=target.importance))
    return mid


def _schedule_new(graph, ships, missions, plan, failed, mid, now):
    """Fut misionin e ri; nëse s'ka vend, provon ndërprerjen e misioneve
    me prioritet më të ulët që ende s'kanë nisur."""
    new_plan, new_failed = replan(graph, ships, missions, plan, failed, {mid}, now)
    if any(e[0] == mid for e in new_plan):
        return new_plan, new_failed
    by_id = {m.id: m for m in missions}
    victims = {e[0] for e in plan
               if e[2] >= now and by_id[e[0]].priority > by_id[mid].priority}
    if victims:
        cand, cand_failed = replan(graph, ships, missions, plan, failed,
                                   victims | {mid}, now)
        if (any(e[0] == mid for e in cand)
                and plan_score(cand, missions) > plan_score(plan, missions)):
            return cand, cand_failed
    return new_plan, new_failed


def apply_event(ev, graph, planets, ships, missions, plan, failed, queue):
    """Zbaton një ngjarje dhe riplanifikon. Kthen (plani, të_dështuarat, vendimi)."""
    now, kind = ev["time"], ev["type"]
    target, sev = ev.get("target"), ev.get("severity", 1.0)
    old = {e[0]: e[1] for e in plan}
    started = time.time()
    affected, new_ids, status = set(), [], "trajtuar"
    ship = next((s for s in ships if s.id == target), None)

    if kind in ("route_blocked", "pirate_blockade", "wormhole_collapse",
                "route_danger"):
        u, v = target
        if kind == "route_danger":
            found = increase_risk(graph, u, v, new_risk=sev,
                                  new_reliability=max(0.05, 1 - sev))
        else:
            found = block_route(graph, u, v)
        if found:
            affected = affected_by_route(plan, u, v)
        else:
            status = "u injorua: rruga nuk ekziston"
    elif kind in ("ship_destroyed", "mechanical_failure"):
        if ship is None:
            status = "u injorua: anija nuk ekziston"
        else:
            if kind == "ship_destroyed":
                ship.alive = False
            else:
                ship.speed *= max(0.05, 1 - sev)
            affected = affected_by_ship(plan, target)
    elif kind == "medical_emergency":
        mid = _supply(planets, missions, target, "medicine", sev, now + 200)
        new_ids = [] if mid is None else [mid]
    elif kind == "new_mission":
        mid = max((m.id for m in missions), default=-1) + 1
        missions.append(Mission(id=mid, **target))
        new_ids = [mid]
    elif kind in ("production_drop", "population_increase", "new_colony",
                  "resource_outage"):
        before = {}
        if kind == "new_colony":            # target = planeti fqinj
            base, pid = planets[target], len(planets)
            colony = Planet(
                id=pid, x=base.x + 30, y=base.y + 40, population=int(sev),
                production={"food": 1.0}, consumption={"food": sev / 1000},
                stock={"food": 100.0}, storage_capacity=1000.0,
                tech_level=1, defense=1, importance=0.8, kind="colony")
            links = [Route(a, b, 50.0, 5.0, 50.0, 0.05, 700.0, 0.98)
                     for a, b in ((base.id, pid), (pid, base.id))]
            new_colony(graph, planets, colony, links)
        else:
            pid = target[0] if kind == "resource_outage" else target
            before = _shortages(planets[pid])
            if kind == "production_drop":
                reduce_production(planets[pid], 1 - sev)
            elif kind == "population_increase":
                population_spike(planets[pid], 1 + sev)
            else:                            # severity = kohëzgjatja
                res = target[1]
                value = resource_outage(planets[pid], res)
                queue.append({"time": now + sev, "type": "resource_restored",
                              "target": [pid, res], "severity": value})
                queue.sort(key=lambda e: e["time"])
        for res, (days, need) in _shortages(planets[pid]).items():
            if res not in before or need > before[res][1]:
                extra = need - before.get(res, (0, 0))[1]
                mid = _supply(planets, missions, pid, res, extra,
                              now + max(20.0, (days - 10) * 10))
                if mid is not None:
                    new_ids.append(mid)
    elif kind == "resource_restored":
        restore_resource(planets[target[0]], target[1], sev)
    else:
        status = "u injorua: lloj i panjohur"

    if affected:
        plan, failed = replan(graph, ships, missions, plan, failed, affected, now)
    for mid in new_ids:
        plan, failed = _schedule_new(graph, ships, missions, plan, failed, mid, now)

    new = {e[0]: e[1] for e in plan}
    decision = {
        "koha": now, "lloji": kind, "objekti": target, "statusi": status,
        "misione_te_prekura": sorted(affected),
        "ndryshim_anije": [{"mision": m, "nga": old[m], "te": new[m]}
                           for m in old if m in new and old[m] != new[m]],
        "te_anuluara": sorted(m for m in old if m not in new),
        "te_shtuara": [{"mision": m, "anija": new.get(m)} for m in new_ids],
        "koha_replan_ms": round((time.time() - started) * 1000, 2),
    }
    return plan, failed, decision
