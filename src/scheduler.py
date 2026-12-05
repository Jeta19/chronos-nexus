import math
import random
import time
from dataclasses import replace
from graph import WEIGHTS

# Numëruesit e punës së skedulimit (për statistikat e search-space reduction)
SCHED_STATS = {"possible": 0, "evaluated": 0, "pruned_infeasible": 0,
               "fuel_used": 0.0}


def reset_scheduler_stats():
    SCHED_STATS["possible"] = 0
    SCHED_STATS["evaluated"] = 0
    SCHED_STATS["pruned_infeasible"] = 0
    SCHED_STATS["fuel_used"] = 0.0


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


def _ship_has_capability(s, req):
    if not req or req == "cargo":
        return True
    caps = getattr(s, "capabilities", ("cargo",))
    return req in caps


def greedy_schedule(graph, ships, missions, max_missions=None, top_k=10,
                    order=None, time_sigma=1.0, cache=None, time_budget=None,
                    max_valid=None):
    """Skedulim Greedy i optimizuar me:
      1. Bidirectional A* (ose cache me graph.version) për pjesën me ngarkesë.
      2. Prerje paraprake (feasibility pruning) mbi kapacitetin, aftësitë, karburantin dhe afatin.
      3. Renditje e kandidatëve sipas kohës së pritshme të mbërritjes (free_at + dist/speed).
      4. Lower-bound pruning me Bidirectional A*: anijet me kufi të poshtëm >= best_arrive
         hidhen pa bërë asnjë kërkim në graf.

    Kthen (plani, lista e dështuara). Plani është listë me
    (mission_id, ship_id, nisja, mberritja, rruga, kostoja).
    """
    t_start = time.time() if time_budget is not None else 0.0
    plan = []
    failed = []
    free_at = {s.id: s.available_at for s in ships if s.alive}
    loc = {s.id: s.location for s in ships if s.alive}
    alive_ships = [s for s in ships if s.alive]
    if cache is None:
        cache = {}
    ver = (getattr(graph, "version", 0), getattr(graph, "uncertainty", True))
    use_bi = hasattr(graph, "bidirectional_astar")
    planets = graph.planets
    min_fuel_ratio = getattr(graph, "_min_fuel_ratio", 0.0)

    if max_valid is None and len(missions) > 1000:
        max_valid = 1

    def find_path(a, b, w, cap):
        key = (ver, a, b, w, cap)
        res = cache.get(key)
        if res is None:
            res = graph.bidirectional_astar(a, b, w, cap) if use_bi else graph.astar(a, b, w, cap)
            cache[key] = res
        return res

    if order is not None:
        todo = sorted(missions, key=lambda m: order[m.id])
    else:
        todo = sorted(missions, key=urgency)
    if max_missions:
        todo = todo[:max_missions]

    for idx, m in enumerate(todo):
        if time_budget is not None and (time.time() - t_start) >= time_budget:
            for rem in todo[idx:]:
                rem.status = "failed"
                failed.append(rem.id)
            break

        w = mission_weights(m)
        cap = m.cargo_amount
        req_cap = getattr(m, "required_capability", "cargo")

        # 1. Prerje paraprake PARA çdo kërkimi në graf (kapacitet, aftësi, afat minimal)
        eligible_cap = [
            s for s in alive_ships
            if s.cargo_capacity >= m.cargo_amount and _ship_has_capability(s, req_cap)
        ]
        SCHED_STATS["possible"] += len(eligible_cap)
        if not eligible_cap:
            failed.append(m.id)
            m.status = "failed"
            continue

        po = planets[m.origin]
        pd = planets[m.destination]
        od_straight = math.hypot(po.x - pd.x, po.y - pd.y)
        od_min_dist = 0.1 * od_straight
        od_min_fuel = min_fuel_ratio * od_straight

        pre_feasible = [
            s for s in eligible_cap
            if s.fuel_capacity >= od_min_fuel
            and free_at[s.id] + od_min_dist / s.speed <= m.deadline
        ]
        if not pre_feasible:
            SCHED_STATS["pruned_infeasible"] += len(eligible_cap)
            failed.append(m.id)
            m.status = "failed"
            continue

        # 2. Rruga me ngarkesë (origjina -> destinacioni) llogaritet 1 herë për mision
        c2, p2 = find_path(m.origin, m.destination, w, cap)
        if not p2:
            SCHED_STATS["pruned_infeasible"] += len(eligible_cap)
            failed.append(m.id)
            m.status = "failed"
            continue

        d2, f2, std2 = graph.path_travel_metrics(p2)

        feasible = []
        ox, oy = po.x, po.y
        for s in pre_feasible:
            if s.fuel_capacity < f2:
                continue
            if free_at[s.id] + d2 / s.speed + time_sigma * std2 > m.deadline:
                continue
            sloc = planets[loc[s.id]]
            straight = math.hypot(sloc.x - ox, sloc.y - oy)
            if min_fuel_ratio * straight > s.fuel_capacity:
                continue
            lb = free_at[s.id] + (0.1 * straight + d2) / s.speed + time_sigma * std2
            if lb > m.deadline:
                continue
            est_arrive = free_at[s.id] + (straight + d2) / s.speed
            feasible.append((est_arrive, lb, s))

        SCHED_STATS["pruned_infeasible"] += len(eligible_cap) - len(feasible)

        if not feasible:
            failed.append(m.id)
            m.status = "failed"
            continue

        feasible.sort(key=lambda item: item[0])
        candidates = feasible[:top_k]

        # 3. Kërkimi i rrugës boshe dhe zgjedhja e anijes me pruning dinamik
        best = None
        valid_checked = 0
        eval_count = 0
        for est, lb, s in candidates:
            if best is not None:
                if max_valid is not None and valid_checked >= max_valid:
                    break
                if lb >= best[0]:
                    continue  # Prerje e saktë: kjo anije s'mund ta mundë best[0]
            eval_count += 1
            c1, p1 = find_path(loc[s.id], m.origin, w, 0.0)
            if not p1:
                continue
            d1, f1, std1 = graph.path_travel_metrics(p1)
            # Tanku duhet të mbajë të dyja leg-ët (pickup + ngarkesë); refuel
            # supozohet në portin e origjinës (kostoja operuese e mbulon).
            if f1 + f2 > s.fuel_capacity:
                continue
            travel = (d1 + d2) / s.speed
            safety = time_sigma * math.hypot(std1, std2)
            start = free_at[s.id]
            arrive = start + travel
            if arrive + safety > m.deadline:
                continue
            valid_checked += 1
            op_cost = travel * s.operating_cost
            if best is None or arrive < best[0]:
                best = (arrive, s, start, p1, p2, c1 + c2 + op_cost)

        SCHED_STATS["evaluated"] += eval_count

        if best is None:
            failed.append(m.id)
            m.status = "failed"
            continue

        arrive, s, start, p1, p2, cost = best
        for path_part in (p1, p2):
            for a, b in zip(path_part, path_part[1:]):
                SCHED_STATS["fuel_used"] += graph.edge[(a, b)].fuel_cost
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
        score += m.importance * (6 - m.priority) * 100
        score -= cost * 0.01
    return score


def constraint_repair(graph, ships, missions, plan, failed, top_k=20,
                      time_sigma=1.0, cache=None):
    """Constraint Repair: provon të shpëtojë misionet e dështuara me rëndësi të lartë
    duke i futur te anijet në gjendjen e lirë pas planit (me top_k më të gjerë)."""
    if not failed:
        return plan, failed

    by_id = {m.id: m for m in missions}
    free_at = {s.id: s.available_at for s in ships if s.alive}
    loc = {s.id: s.location for s in ships if s.alive}
    for mid, sid, start, arrive, path, cost in sorted(plan, key=lambda e: e[3]):
        free_at[sid] = arrive
        loc[sid] = path[-1]

    tail_ships = [
        replace(s, available_at=free_at[s.id], location=loc[s.id])
        for s in ships if s.alive
    ]
    todo = [by_id[mid] for mid in failed if mid in by_id]
    for m in todo:
        m.status = "pending"
    extra_plan, still_failed = greedy_schedule(
        graph, tail_ships, todo, top_k=top_k, time_sigma=time_sigma, cache=cache
    )
    return plan + extra_plan, still_failed


def local_search(graph, ships, missions, plan, failed, rounds=3,
                 top_k=10, cache=None, time_budget=None):
    """Local Search: provon ta rindërtojë planin duke i dhënë përparësi
    misioneve të dështuara me rëndësi të lartë në vend të atyre më të dobëta."""
    t_start = time.time() if time_budget is not None else 0.0
    by_id = {m.id: m for m in missions}
    if cache is None:
        cache = {}
    best_plan, best_failed = plan, failed
    best_score = plan_score(plan, missions)
    improvements = 0

    def value(m):
        return m.importance * (6 - m.priority)

    for k_swap in [5, 10, 20][:rounds]:
        if time_budget is not None and (time.time() - t_start) >= time_budget:
            break
        rescue = sorted((by_id[i] for i in best_failed if i in by_id),
                        key=lambda m: -value(m))[:k_swap]
        if not rescue:
            break
        weak = sorted((by_id[p[0]] for p in best_plan if p[0] in by_id), key=value)[:k_swap]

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


def genetic_schedule(graph, ships, missions, pop_size=8, generations=5,
                     top_k=10, seed=42, cache=None, time_budget=None):
    """Algoritëm Gjenetik mbi renditjen (prioritetet efektive) e misioneve."""
    t_start = time.time() if time_budget is not None else 0.0
    rng = random.Random(seed)
    if cache is None:
        cache = {}

    base_order = [m.id for m in sorted(missions, key=urgency)]
    n = len(base_order)
    if n <= 1:
        p, f = greedy_schedule(graph, ships, missions, top_k=top_k, cache=cache)
        return p, f, plan_score(p, missions)

    population = [base_order]
    for _ in range(pop_size - 1):
        cand = list(base_order)
        swaps = max(2, min(15, n // 10))
        for _ in range(swaps):
            i = rng.randrange(n)
            j = max(0, min(n - 1, i + rng.randint(-15, 15)))
            cand[i], cand[j] = cand[j], cand[i]
        population.append(cand)

    best_plan = best_failed = None
    best_score = -math.inf

    def eval_chrom(chrom):
        ord_map = {mid: idx for idx, mid in enumerate(chrom)}
        for m in missions:
            m.status = "pending"
        p, f = greedy_schedule(graph, ships, missions, top_k=top_k, order=ord_map, cache=cache)
        return plan_score(p, missions), p, f

    scored = []
    for chrom in population:
        if time_budget is not None and (time.time() - t_start) >= time_budget and best_plan is not None:
            break
        sc, p, f = eval_chrom(chrom)
        scored.append((sc, chrom))
        if sc > best_score:
            best_score, best_plan, best_failed = sc, p, f

    if best_plan is None:   # buxheti mbaroi para se të vlerësohej ndonjë kromozom
        p, f = greedy_schedule(graph, ships, missions, top_k=top_k, cache=cache)
        return p, f, plan_score(p, missions)

    for _ in range(generations):
        if time_budget is not None and (time.time() - t_start) >= time_budget:
            break
        scored.sort(key=lambda x: -x[0])
        elites = [c for _, c in scored[:max(2, pop_size // 3)]]
        next_pop = list(elites)
        while len(next_pop) < pop_size:
            p1, p2 = rng.sample(elites, 2) if len(elites) >= 2 else (elites[0], elites[0])
            a, b = sorted((rng.randrange(n), rng.randrange(n)))
            mid_seg = p1[a:b + 1]
            mid_set = set(mid_seg)
            rest = [x for x in p2 if x not in mid_set]
            child = rest[:a] + mid_seg + rest[a:]
            if rng.random() < 0.5:
                i, j = rng.randrange(n), rng.randrange(n)
                child[i], child[j] = child[j], child[i]
            next_pop.append(child)

        scored = []
        for chrom in next_pop:
            if time_budget is not None and (time.time() - t_start) >= time_budget:
                break
            sc, p, f = eval_chrom(chrom)
            scored.append((sc, chrom))
            if sc > best_score:
                best_score, best_plan, best_failed = sc, p, f
        if not scored:
            break

    assigned_ids = {e[0] for e in best_plan}
    for m in missions:
        m.status = "assigned" if m.id in assigned_ids else "failed"
    return best_plan, best_failed, best_score


def hybrid_schedule(graph, ships, missions, top_k=10, iterations=12, seed=42, time_budget=18.0):
    """Algoritëm Hibrid (Advanced Challenge 2):
    Greedy Construction -> Simulated Annealing -> Local Search -> Constraint Repair.
    Respekton time_budget që të mos e kalojë buxhetin kohor në dataset-et e mëdha.
    Kthen (best_plan, best_failed, greedy_score, best_score, improvements)."""
    t_start = time.time()
    rng = random.Random(seed)
    cache = {}
    by_id = {m.id: m for m in missions}

    def value(m):
        return m.importance * (6 - m.priority)

    # 1. Zgjidhja fillestare me Greedy
    t_g0 = time.time()
    curr_plan, curr_failed = greedy_schedule(
        graph, ships, missions, top_k=top_k, cache=cache, time_budget=time_budget)
    t_greedy = max(1e-6, time.time() - t_g0)   # kosto e një kalimi të plotë (për buxhet)
    greedy_score = curr_score = best_score = plan_score(curr_plan, missions)
    best_plan, best_failed = curr_plan, curr_failed
    improvements = 0

    curr_queue = [m.id for m in sorted(missions, key=urgency)]
    temp = 300.0

    # 2. Simulated Annealing mbi renditjen (brenda 65% të buxhetit të mbetur/total)
    sa_limit = t_start + time_budget * 0.65 if time_budget is not None else math.inf
    for _ in range(iterations):
        if not curr_failed or time.time() >= sa_limit:
            break
        cand_queue = list(curr_queue)
        top_failed = sorted((by_id[i] for i in curr_failed if i in by_id),
                            key=lambda m: -value(m))[:25]
        low_planned = sorted((by_id[e[0]] for e in curr_plan if e[0] in by_id), key=value)[:25]
        if not top_failed or not low_planned:
            break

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

    # 3. Local Search (vetëm nëse mbetet buxhet për të paktën një kalim)
    rem_time = max(0.0, t_start + time_budget - time.time()) if time_budget is not None else None
    if rem_time is None:
        ls_rounds = 3
    else:
        ls_rounds = max(1, min(3, int(rem_time / t_greedy)))
    if rem_time is None or rem_time > 0.5 * t_greedy:
        best_plan, best_failed, best_score, ls_imp = local_search(
            graph, ships, missions, best_plan, best_failed,
            rounds=ls_rounds, top_k=top_k, cache=cache, time_budget=rem_time)
        improvements += ls_imp

    # 4. Constraint Repair final (vetëm nëse mbetet buxhet i mjaftueshëm)
    rem2 = max(0.0, t_start + time_budget - time.time()) if time_budget is not None else None
    if rem2 is None or rem2 > 0.5 * t_greedy:
        rep_plan, rep_failed = constraint_repair(
            graph, ships, missions, best_plan, best_failed, top_k=top_k * 2, cache=cache)
        rep_score = plan_score(rep_plan, missions)
        if rep_score > best_score:
            best_plan, best_failed, best_score = rep_plan, rep_failed, rep_score
            improvements += 1

    assigned_ids = {e[0] for e in best_plan}
    for m in missions:
        m.status = "assigned" if m.id in assigned_ids else "failed"

    return best_plan, best_failed, greedy_score, best_score, improvements