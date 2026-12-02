import math
import random
from graph import WEIGHTS

# Numëruesit e punës së skedulimit (për statistikat e search-space reduction)
SCHED_STATS = {"possible": 0, "evaluated": 0}


def reset_scheduler_stats():
    SCHED_STATS["possible"] = 0
    SCHED_STATS["evaluated"] = 0


def mission_weights(m):
    """Zgjedh peshat e rrugës sipas llojit të misionit."""
    if m.priority == 1:
        return WEIGHTS["emergency"]
    if m.cargo_type in ("fuel", "minerals", "materials"):
        return WEIGHTS["cargo"]
    return WEIGHTS["balanced"]


def urgency(m):
    """Sa më e vogël vlera, aq më urgjent misioni."""
    return (m.priority, m.deadline, -m.importance)


def greedy_schedule(graph, ships, missions, max_missions=None, top_k=10,
                    order=None, time_sigma=1.0, cache=None):
    """Greedy me pruning: çdo mision provon vetëm top_k anijet më të afërta.

    Kufizimet fizike që respektohen:
      - kapaciteti i ngarkesës së anijes
      - kapaciteti i çdo rruge në pjesën me ngarkesë
      - karburanti: çdo pjesë (anija -> origjina, origjina -> destinacioni)
        nuk e kalon kapacitetin e karburantit (furnizim në nisje dhe ngarkim)
      - afati me pasiguri: start + travel + time_sigma * std <= deadline
        (wormhole-et kanë time_factor = 0.1)

    Kthen (plani, lista e dështuara). Plani është listë me
    (mission_id, ship_id, nisja, mberritja, rruga, kostoja).
    """
    plan = []
    failed = []
    free_at = {s.id: s.available_at for s in ships if s.alive}
    loc = {s.id: s.location for s in ships if s.alive}
    if cache is None:
        cache = {}                               # memoizim i rrugëve

    def path_cost(a, b, w, cap=0.0):
        key = (a, b, w, cap)
        if key not in cache:
            cache[key] = graph.astar(a, b, w, cap)
        return cache[key]

    if order is not None:
        todo = sorted(missions, key=lambda m: order[m.id])
    else:
        todo = sorted(missions, key=urgency)
    if max_missions:
        todo = todo[:max_missions]

    for m in todo:
        w = mission_weights(m)
        best = None

        # Pruning: vetëm top_k anijet më të afërta (me vijë të drejtë)
        ox = graph.planets[m.origin].x
        oy = graph.planets[m.origin].y
        eligible = [s for s in ships
                    if s.alive and s.cargo_capacity >= m.cargo_amount]
        candidates = sorted(
            eligible,
            key=lambda s: (graph.planets[loc[s.id]].x - ox) ** 2
                          + (graph.planets[loc[s.id]].y - oy) ** 2,
        )[:top_k]
        SCHED_STATS["possible"] += len(eligible)     # pa pruning
        SCHED_STATS["evaluated"] += len(candidates)  # me pruning

        # kapaciteti minimal i rrugës (në shkallë prej 100, konservativ)
        cap = math.ceil(m.cargo_amount / 100) * 100

        for s in candidates:
            c1, p1 = path_cost(loc[s.id], m.origin, w)           # anija boshe
            if not p1:
                continue
            c2, p2 = path_cost(m.origin, m.destination, w, cap)  # me ngarkesë
            if not p2:
                continue
            d1, f1, std1 = graph.path_travel_metrics(p1)
            d2, f2, std2 = graph.path_travel_metrics(p2)
            # karburanti: anija furnizohet në çdo planet ku ndalon (nisje dhe ngarkim)
            if f1 > s.fuel_capacity or f2 > s.fuel_capacity:
                continue
            travel = (d1 + d2) / s.speed
            safety = time_sigma * math.hypot(std1, std2)
            start = free_at[s.id]
            arrive = start + travel
            if arrive + safety > m.deadline:  # afati me margjinë pasigurie
                continue
            if best is None or arrive < best[0]:
                best = (arrive, s, start, p1, p2, c1 + c2)

        if best is None:
            failed.append(m.id)
            m.status = "failed"
            continue

        arrive, s, start, p1, p2, cost = best
        free_at[s.id] = arrive
        loc[s.id] = m.destination
        m.status = "assigned"
        plan.append((m.id, s.id, start, arrive, p1[:-1] + p2, cost))

    return plan, failed


def plan_score(plan, missions):
    """Pikët e planit: rëndësia e misioneve të kryera, minus kostoja e vogël."""
    by_id = {m.id: m for m in missions}
    score = 0.0
    for mid, sid, start, arrive, path, cost in plan:
        m = by_id[mid]
        score += m.importance * (6 - m.priority) * 100   # prioriteti 1 vlen më shumë
        score -= cost * 0.01                             # kosto e vogël ndëshkuese
    return score


def local_search(graph, ships, missions, plan, failed, rounds=3,
                 top_k=10, cache=None):
    """Local Search: provon ta rindërtojë planin duke i dhënë përparësi
    disa misioneve të dështuara me rëndësi të lartë në vend të atyre të dobëta."""
    by_id = {m.id: m for m in missions}
    if cache is None:
        cache = {}
    best_plan, best_failed = plan, failed
    best_score = plan_score(plan, missions)
    improvements = 0

    def value(m):
        return m.importance * (6 - m.priority)

    for k_swap in [5, 10, 20][:rounds]:
        rescue = sorted((by_id[i] for i in best_failed),
                        key=lambda m: -value(m))[:k_swap]
        if not rescue:
            break
        weak = sorted((by_id[p[0]] for p in best_plan), key=value)[:k_swap]

        rescue_ids = {m.id for m in rescue}
        weak_ids = {m.id for m in weak}

        middle = sorted((m for m in missions
                         if m.id not in rescue_ids and m.id not in weak_ids),
                        key=urgency)
        reordered = rescue + middle + weak
        order = {m.id: i for i, m in enumerate(reordered)}

        for m in missions:
            m.status = "pending"
        new_plan, new_failed = greedy_schedule(
            graph, ships, missions, top_k=top_k, order=order, cache=cache)
        new_score = plan_score(new_plan, missions)

        if new_score > best_score:
            best_plan, best_failed, best_score = new_plan, new_failed, new_score
            improvements += 1

    assigned_ids = {e[0] for e in best_plan}
    for m in missions:
        m.status = "assigned" if m.id in assigned_ids else "failed"

    return best_plan, best_failed, best_score, improvements


def hybrid_schedule(graph, ships, missions, top_k=10, iterations=15, seed=42):
    """Algoritëm Hibrid (Advanced Challenge 2):
    Greedy Construction -> Simulated Annealing (me cache të përbashkët) -> Local Search.
    Kthen (best_plan, best_failed, greedy_score, best_score, improvements)."""
    rng = random.Random(seed)
    cache = {}
    by_id = {m.id: m for m in missions}

    def value(m):
        return m.importance * (6 - m.priority)

    # 1. Zgjidhja fillestare me Greedy
    curr_plan, curr_failed = greedy_schedule(
        graph, ships, missions, top_k=top_k, cache=cache)
    greedy_score = curr_score = best_score = plan_score(curr_plan, missions)
    best_plan, best_failed = curr_plan, curr_failed
    improvements = 0

    curr_queue = [m.id for m in sorted(missions, key=urgency)]
    temp = 300.0

    # 2. Simulated Annealing mbi renditjen e misioneve (shfrytëzon cache-in)
    for _ in range(iterations):
        if not curr_failed:
            break
        cand_queue = list(curr_queue)
        top_failed = sorted((by_id[i] for i in curr_failed),
                            key=lambda m: -value(m))[:25]
        low_planned = sorted((by_id[e[0]] for e in curr_plan), key=value)[:25]
        if not top_failed or not low_planned:
            break

        # Shkëmbejmë 3-5 misione të dështuara me vlerë të lartë me misione të dobëta
        k = min(rng.randint(3, 5), len(top_failed), len(low_planned))
        f_pick = rng.sample(top_failed, k)
        p_pick = rng.sample(low_planned, k)
        pos = {mid: idx for idx, mid in enumerate(cand_queue)}
        for fm, pm in zip(f_pick, p_pick):
            i, j = pos[fm.id], pos[pm.id]
            cand_queue[i], cand_queue[j] = cand_queue[j], cand_queue[i]
            pos[fm.id], pos[pm.id] = j, i

        order = {mid: idx for idx, mid in enumerate(cand_queue)}
        new_plan, new_failed = greedy_schedule(
            graph, ships, missions, top_k=top_k, order=order, cache=cache)
        new_score = plan_score(new_plan, missions)

        delta = new_score - curr_score
        if delta > 0 or (temp > 1e-6 and rng.random() < math.exp(delta / temp)):
            curr_queue = cand_queue
            curr_plan, curr_failed, curr_score = new_plan, new_failed, new_score
            if new_score > best_score:
                best_plan, best_failed, best_score = new_plan, new_failed, new_score
                improvements += 1
        temp *= 0.85

    # 3. Pastrimi final me Local Search
    best_plan, best_failed, best_score, ls_imp = local_search(
        graph, ships, missions, best_plan, best_failed,
        rounds=3, top_k=top_k, cache=cache)
    improvements += ls_imp

    return best_plan, best_failed, greedy_score, best_score, improvements