from dataclasses import replace
from scheduler import greedy_schedule, plan_score


def _normalize_failed(plan, failed_ids):
    """Lista e dështuar pa dublime dhe pa misione që gjenden në plan."""
    planned = {e[0] for e in plan}
    out, seen = [], set()
    for mid in failed_ids:
        if mid not in planned and mid not in seen:
            seen.add(mid)
            out.append(mid)
    return out


def block_route(graph, u, v):
    """Ngjarje: rruga u->v bllokohet. Kthen True nëse rruga ekziston.
    Përdor API-n e grafut, që rrit graph.version dhe e bën të pavlefshëm
    cache-in e rrugëve (scheduler e kyç cache-in me version)."""
    return graph.set_route_available(u, v, False)


def collapse_wormhole(graph):
    """Ngjarje: një wormhole aktiv shembet. Kthen (u, v) ose None."""
    for r in list(graph.edge.values()):
        if r.wormhole and r.available:
            graph.set_route_available(r.source, r.target, False)
            return (r.source, r.target)
    return None


def affected_by_route(plan, u, v):
    """Gjen misionet e planit që e përdorin rrugën u->v."""
    bad = set()
    for entry in plan:
        path = entry[4]
        for a, b in zip(path, path[1:]):
            if a == u and b == v:
                bad.add(entry[0])
                break
    return bad


def affected_by_ship(plan, ship_id):
    """Gjen misionet e planit që i kryen një anije e caktuar."""
    return {entry[0] for entry in plan if entry[1] == ship_id}


def _cascade_affected(plan, affected_ids):
    """Nëse një anije humbet një mision në kohën t, edhe misionet e saj
    të mëvonshme nuk janë më të vlefshme (sepse anija nuk mbërrin në atë planet)."""
    cut_time = {}
    for mid, sid, start, arrive, path, cost in plan:
        if mid in affected_ids:
            if sid not in cut_time or start < cut_time[sid]:
                cut_time[sid] = start

    all_affected = set(affected_ids)
    for mid, sid, start, arrive, path, cost in plan:
        if sid in cut_time and start >= cut_time[sid]:
            all_affected.add(mid)
    return all_affected


def _ship_state(ships, plan):
    """Gjendja e anijeve pas misioneve të një plani: (koha e lirë, vendndodhja)."""
    state = {s.id: (s.available_at, s.location) for s in ships}
    for e in sorted(plan, key=lambda e: e[3]):
        state[e[1]] = (e[3], e[4][-1])
    return [replace(s, available_at=state[s.id][0], location=state[s.id][1])
            for s in ships]


def replan(graph, ships, missions, plan, failed, affected_ids, now=0.0):
    """Re-planning inkremental: mban misionet e pa prekura dhe riplanifikon
    vetëm ato të prekura (përfshirë misionet pasuese në të njëjtat anije),
    duke filluar nga gjendja e anijeve pas pjesës së mbajtur.

    Kthen (plani_i_ri, lista_e_dështuar_e_re).
    """
    by_id = {m.id: m for m in missions}
    done = {e[0] for e in plan if e[3] <= now}      # të përfunduara: nuk preken
    all_affected = _cascade_affected(plan, set(affected_ids) - done) - done
    keep = [e for e in plan if e[0] not in all_affected]
    temp_ships = _ship_state(ships, keep)
    for s in temp_ships:
        s.available_at = max(s.available_at, now)

    todo = [by_id[i] for i in all_affected if i in by_id]
    for m in todo:
        m.status = "pending"
    new_plan, new_failed = greedy_schedule(graph, temp_ships, todo)
    merged = keep + new_plan
    return merged, _normalize_failed(merged, failed + new_failed)


def reduce_production(planet, factor=0.4):
    """Ngjarje: prodhimi i planetit bie 60% (mbetet 40%). Ndikon te parashikimi."""
    for res in planet.production:
        planet.production[res] *= factor


def population_spike(planet, factor=1.5):
    """Ngjarje: popullsia e planetit rritet +50%, duke rritur konsumin ditor."""
    planet.population = int(planet.population * factor)
    for res in planet.consumption:
        planet.consumption[res] *= factor


def mechanical_failure(ship, delay=30.0, speed_factor=0.6):
    """Ngjarje: defekt mekanik i anijes (ngadalësohet dhe vonohet)."""
    ship.speed = max(1e-6, ship.speed * speed_factor)
    ship.available_at += delay


def increase_risk(graph, u, v, new_risk=0.5, new_reliability=0.6):
    """Ngjarje: rruga u->v bëhet shumë më e rrezikshme. Kthen True nëse ekziston.
    Përdor API-n e grafut, që rrit graph.version (cache-i i rrugëve pavlefshëm)."""
    return graph.update_route_risk(u, v, new_risk, new_reliability)


def schedule_new_mission(graph, ships, missions, plan, failed, new_mission):
    """Mision i ri. Plani ekzistues mbahet dhe misioni i ri skedulohet mbi
    gjendjen aktuale të anijeve. Nëse nuk gjen vend, provojmë ndërprerjen
    (preemption): misionet me prioritet më të ulët riplanifikohen bashkë me të,
    misioni i ri sipas urgjencës.
    Ndërprerja pranohet vetëm nëse misioni i ri skedulohet dhe pikët e planit
    rriten; përndryshe plani mbetet i pandryshuar (pa humbje pa fitim).
    Kthen (plani_i_ri, lista_e_dështuar_e_re)."""
    temp_ships = _ship_state(ships, plan)
    new_plan, new_failed = greedy_schedule(graph, temp_ships, [new_mission])
    if new_plan:
        merged = plan + new_plan
        return merged, _normalize_failed(merged, failed + new_failed)

    all_missions = list(missions)
    if all(m.id != new_mission.id for m in all_missions):
        all_missions.append(new_mission)
    by_id = {m.id: m for m in all_missions}
    victims = {e[0] for e in plan
               if by_id.get(e[0]) is not None
               and by_id[e[0]].priority > new_mission.priority}
    victims.add(new_mission.id)
    cand_plan, cand_failed = replan(graph, ships, all_missions, plan, failed, victims)
    scheduled = any(e[0] == new_mission.id for e in cand_plan)
    if scheduled and plan_score(cand_plan, all_missions) > plan_score(plan, all_missions):
        return cand_plan, cand_failed

    # Ndërprerja nuk ia vlen: ruaj planin origjinal dhe rikthe statuset,
    # përfshirë misionet e kaskadës që replan i pati kaluar në "pending".
    plan_ids = {e[0] for e in plan}
    failed_set = set(failed)
    for m in all_missions:
        if m.id in plan_ids:
            m.status = "assigned"
        elif m.id == new_mission.id or m.id in failed_set:
            m.status = "failed"
        else:
            m.status = "pending"
    return plan, _normalize_failed(plan, failed + [new_mission.id])


def new_colony(graph, planets, planet, routes):
    """Ngjarje: zbulohet një koloni e re (planet.id duhet të jetë len(planets))."""
    planets.append(planet)
    graph.add_planet(planet)
    for r in routes:
        graph.add_route(r)


def resource_outage(planet, res):
    """Ngjarje: burimi bëhet përkohësisht i padisponueshëm.
    Kthen prodhimin e vjetër, që të rikthehet më vonë."""
    old = planet.production[res]
    planet.production[res] = 0.0
    return old


def restore_resource(planet, res, old):
    planet.production[res] = old