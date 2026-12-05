"""Eksperimentet krahasuese të Chronos Nexus.

Gabimet e versionit të vjetër që rregullohen këtu:
  - tracemalloc ishte aktiv gjatë skedulimit (~10x ngadalësim; kohët e
    skedulimit dhe memoria ishin të deformuara). Tani maten pa të:
    koha me time.time(), memoria me peak RSS të procesit.
  - shortages_to_missions konvertonte TË GJITHA mungesat dhe pastaj priste
    listën. Tani konvertohen vetëm 200 mungesat e para, me max_missions=200.
  - mungonte next_id, që mund të krijonte kolizione ID-sh me misionet e
    gjeneruara (proaktivët fillonin nga 10000).

Përdorimi: py experiments.py
"""
import random
import time

from events import affected_by_route, block_route, replan
from flow import allocate_greedy, allocate_mcf
from generator import SIZES, generate_galaxy
from graph import WEIGHTS, Graph
from infrastructure import (knapsack_branch_and_bound, knapsack_dp,
                            knapsack_greedy)
from main import peak_memory_mb
from models import RESOURCES
from prediction import predict_shortages, shortages_to_missions
from scheduler import (genetic_schedule, greedy_schedule, hybrid_schedule,
                       plan_score)

HORIZON = 120
MAX_PROACTIVE = 200
PENALTY = 500.0


def build(size):
    """Gjeneron datasetin një herë dhe kthen edhe kohën e gjenerimit."""
    p, r, m, s = SIZES[size]
    t0 = time.time()
    planets, routes, ships, missions, facilities = generate_galaxy(p, r, m, s)
    graph = Graph(planets, routes)
    shortages = predict_shortages(planets, horizon=HORIZON)
    next_id = (max(mm.id for mm in missions) + 1) if missions else 0
    proactive = shortages_to_missions(
        shortages[:MAX_PROACTIVE], planets,
        next_id=next_id, max_missions=MAX_PROACTIVE)
    gen_time = time.time() - t0
    return {
        "size": size, "planets": planets, "routes": routes,
        "ships": ships, "missions": missions + proactive,
        "facilities": facilities, "shortages": shortages,
        "graph": graph, "gen_time": gen_time,
    }


def reset_statuses(missions):
    for m in missions:
        m.status = "pending"


def exp_scaling(data):
    print("== 1) Shkallëzimi (Greedy) ==")
    print(f"{'dataset':8s} {'planetë':>8s} {'rrugë':>8s} {'mungesa':>8s} "
          f"{'misione':>8s} {'planif.':>8s} {'dësht.':>7s} {'nyje':>10s} "
          f"{'sked.':>8s} {'gjener.':>8s} {'memRSS':>8s}")
    for size, d in data.items():
        reset_statuses(d["missions"])
        g = d["graph"]
        n0 = g.nodes_explored
        t = time.time()
        plan, failed = greedy_schedule(g, d["ships"], d["missions"])
        sched = time.time() - t
        print(f"{size:8s} {len(d['planets']):8d} {len(d['routes']):8d} "
              f"{len(d['shortages']):8d} {len(d['missions']):8d} "
              f"{len(plan):8d} {len(failed):7d} "
              f"{g.nodes_explored - n0:10d} {sched:7.2f}s "
              f"{d['gen_time']:7.2f}s {peak_memory_mb():7.1f}MB")
    print()


def exp_schedulers(d, top_k=10):
    print("== 2) Skedulimi: Greedy vs GA vs Hybrid (small) ==")
    print(f"{'algoritmi':22s} {'planif.':>8s} {'dësht.':>7s} {'pikë':>10s} "
          f"{'nyje':>9s} {'kohë':>8s}")
    g, ships, missions = d["graph"], d["ships"], d["missions"]

    runs = [
        ("Greedy top_k=%d" % top_k,
         lambda: greedy_schedule(g, ships, missions, top_k=top_k, cache={})),
        ("GA pop=8 gen=4",
         lambda: genetic_schedule(g, ships, missions, pop_size=8, generations=4,
                                  top_k=top_k, time_budget=10.0)[:2]),
        ("Hybrid (SA+LS+Repair)",
         lambda: hybrid_schedule(g, ships, missions, top_k=top_k,
                                 time_budget=5.0)[:2]),
    ]
    for name, run in runs:
        reset_statuses(missions)
        n0 = g.nodes_explored
        t = time.time()
        plan, failed = run()
        dt = time.time() - t
        print(f"{name:22s} {len(plan):8d} {len(failed):7d} "
              f"{plan_score(plan, missions):10.0f} "
              f"{g.nodes_explored - n0:9d} {dt:7.2f}s")

    reset_statuses(missions)
    print()


def exp_path_search(d, pairs=25, min_capacity=0.0):
    print("== 3) Kërkimi i rrugës: Dijkstra vs A* vs Bidirectional A* "
          "(medium) ==")
    g = d["graph"]
    g.uncertainty = True
    planets = d["planets"]
    w = WEIGHTS["cargo"]
    methods = (("Dijkstra", g.dijkstra), ("A*", g.astar),
               ("Bidirectional A*", g.bidirectional_astar))

    stats = {name: {"t": 0.0, "nodes": 0, "cost": 0.0, "hops": 0, "ok": 0}
             for name, _ in methods}
    skipped = diff_cost = 0
    rng = random.Random(42)

    for _ in range(pairs):
        a, b = rng.sample(range(len(planets)), 2)
        got = {}
        for name, fn in methods:
            n0 = g.nodes_explored
            t = time.time()
            cost, path = fn(a, b, w, min_capacity)
            dt = time.time() - t
            got[name] = (cost, path, g.nodes_explored - n0, dt)
        if any(not got[n][1] for n, _ in methods):
            skipped += 1
            continue
        base = got["Dijkstra"][0]
        if any(abs(got[n][0] - base) > 1e-6 for n, _ in methods):
            diff_cost += 1
        for name, _ in methods:
            cost, path, nodes, dt = got[name]
            s = stats[name]
            s["t"] += dt
            s["nodes"] += nodes
            s["cost"] += cost
            s["hops"] += len(path) - 1
            s["ok"] += 1

    ok = max(1, stats["Dijkstra"]["ok"])
    print(f"{'metoda':20s} {'kosto mes.':>12s} {'hop mes.':>9s} "
          f"{'nyje mes.':>10s} {'kohë mes.':>10s}")
    for name, _ in methods:
        s = stats[name]
        print(f"{name:20s} {s['cost'] / ok:12.1f} {s['hops'] / ok:9.2f} "
              f"{s['nodes'] / ok:10.1f} {s['t'] / ok * 1e3:8.2f}ms")
    print(f"Çifte të përdorura: {ok}, të kapërcyera: {skipped}, "
          f"kosto të ndryshme: {diff_cost}")
    print()


def exp_knapsack(data, budget=5000):
    print(f"== 4) Knapsack (buxhet {budget}) ==")
    print(f"{'dataset':8s} {'algoritmi':10s} {'vlera':>10s} {'kosto':>10s} "
          f"{'objekte':>8s} {'nyje':>8s} {'kohë':>9s}")
    for size in ("small", "medium"):
        facs = data[size]["facilities"]
        runs = (
            ("DP", lambda: knapsack_dp(facs, budget) + (None,)),
            ("Greedy", lambda: knapsack_greedy(facs, budget) + (None,)),
            ("B&B", lambda: knapsack_branch_and_bound(facs, budget)),
        )
        for name, run in runs:
            t = time.time()
            value, cost, chosen, nodes = run()
            dt = time.time() - t
            print(f"{size:8s} {name:10s} {value:10.1f} {cost:10.1f} "
                  f"{len(chosen):8d} "
                  f"{('-' if nodes is None else str(nodes)):>8s} {dt * 1e3:7.2f}ms")
    print()


def _flow_run(planets, kind):
    transport = unmet = 0.0
    t = time.time()
    for res in RESOURCES:
        if kind == "Greedy":
            _, tr, un = allocate_greedy(planets, res, horizon=HORIZON)
        else:
            _, tr, un, _ = allocate_mcf(planets, res, horizon=HORIZON, k=kind)
        transport += tr
        unmet += un
    return transport, unmet, time.time() - t


def exp_flow(data):
    print("== 5) Shpërndarja: Greedy vs Min-Cost Flow ==")
    print(f"{'dataset':8s} {'metoda':14s} {'transport':>12s} "
          f"{'paplotësuar':>12s} {'TOTAL':>14s} {'kohë':>8s}")
    variants = {
        "small": ("Greedy", 5, 10, None),
        "medium": ("Greedy", 5, 10),
    }
    for size, kinds in variants.items():
        planets = data[size]["planets"]
        for kind in kinds:
            tr, un, dt = _flow_run(planets, kind)
            label = "Greedy" if kind == "Greedy" else f"MCF k={kind}"
            total = tr + PENALTY * un
            print(f"{size:8s} {label:14s} {tr:12.1f} {un:12.1f} "
                  f"{total:14.1f} {dt:7.2f}s")
    print()


def exp_uncertainty(d, pairs=20):
    print("== 6) Pasiguria në rrugë (medium, pesha balanced) ==")
    g = d["graph"]
    planets = d["planets"]
    w = WEIGHTS["balanced"]
    rng = random.Random(42)
    sample = []
    while len(sample) < pairs:
        a, b = rng.sample(range(len(planets)), 2)
        sample.append((a, b))

    print(f"{'modeli':22s} {'suksesi mes.':>12s} {'hop mes.':>9s} {'kohë':>8s}")
    for label, unc in (("pa pasiguri", False), ("me pasiguri", True)):
        g.uncertainty = unc
        prob = hops = 0.0
        t0 = time.time()
        used = 0
        for a, b in sample:
            cost, path = g.bidirectional_astar(a, b, w, 0.0)
            if not path:
                continue
            p = 1.0
            for x, y in zip(path, path[1:]):
                p *= g.edge[(x, y)].reliability
            prob += p
            hops += len(path) - 1
            used += 1
        dt = time.time() - t0
        used = max(1, used)
        print(f"{label:22s} {prob / used:12.4f} {hops / used:9.2f} {dt:7.2f}s")
    g.uncertainty = True
    print()


def exp_pareto(d, samples=3):
    print("== 7) Rrugë Pareto (small) ==")
    g = d["graph"]
    rng = random.Random(7)
    planets = d["planets"]
    for _ in range(samples):
        a, b = rng.sample(range(len(planets)), 2)
        sols = g.pareto_paths(a, b, max_solutions=8, max_expansions=5000)
        print(f"{a}->{b}: {len(sols)} zgjidhje jo-të-dominuara, "
              f"hop={[len(p) - 1 for _, p in sols]}")
        for vec, _ in sols[:3]:
            print(f"   (dist={vec[0]:.1f}, karb={vec[1]:.1f}, "
                  f"kohë={vec[2]:.1f}, rrezik={vec[3]:.2f})")
    print()


def exp_replan(d):
    print("== 8) Re-planning inkremental vs rillogaritje e plotë (small) ==")
    g, ships, missions = d["graph"], d["ships"], d["missions"]
    reset_statuses(missions)
    plan, failed = greedy_schedule(g, ships, missions)

    if not plan:
        print("Nuk ka plan për të testuar.")
        return
    # rruga më e përdorur
    counts = {}
    for e in plan:
        for a, b in zip(e[4], e[4][1:]):
            counts[(a, b)] = counts.get((a, b), 0) + 1
    (u, v), uses = max(counts.items(), key=lambda kv: kv[1])

    block_route(g, u, v)
    aff = affected_by_route(plan, u, v)

    n0 = g.nodes_explored
    t = time.time()
    inc_plan, inc_failed = replan(g, ships, missions, plan, failed, aff)
    t_inc = time.time() - t
    n_inc = g.nodes_explored - n0

    reset_statuses(missions)
    n0 = g.nodes_explored
    t = time.time()
    full_plan, full_failed = greedy_schedule(g, ships, missions)
    t_full = time.time() - t
    n_full = g.nodes_explored - n0

    violations = len(affected_by_route(inc_plan, u, v))
    print(f"Rruga {u}->{v} bllokohet (përdorej nga {uses} misione, "
          f"të prekura {len(aff)})")
    print(f"  inkremental: {len(inc_plan)} plan, {len(inc_failed)} dështuar, "
          f"{n_inc} nyje, {t_inc:.3f}s")
    print(f"  i plotë:     {len(full_plan)} plan, {len(full_failed)} dështuar, "
          f"{n_full} nyje, {t_full:.3f}s")
    print(f"  shpejtësia: {t_full / t_inc if t_inc > 0 else float('inf'):.1f}x, "
          f"shkelje (rrugë e bllokuar ende në plan): {violations}")


if __name__ == "__main__":
    random.seed(42)
    data = {"small": build("small"), "medium": build("medium")}

    exp_scaling(data)
    exp_schedulers(data["small"])
    exp_path_search(data["medium"])
    exp_knapsack(data)
    exp_flow(data)
    exp_uncertainty(data["medium"])
    exp_pareto(data["small"])
    exp_replan(data["small"])