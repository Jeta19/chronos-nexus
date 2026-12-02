import random
from generator import generate_galaxy
from graph import Graph, WEIGHTS
from prediction import predict_shortages, shortages_to_missions
from scheduler import greedy_schedule

planets, routes, ships, missions, facilities = generate_galaxy(1000, 10000, 500, 100)
g = Graph(planets, routes)
w = WEIGHTS["balanced"]
by_rel = {(r.source, r.target): r.reliability for u in range(g.n) for r in g.adj[u]}


def path_stats(path):
    surv = 1.0
    for a, b in zip(path, path[1:]):
        surv *= by_rel[(a, b)]
    return surv


print("=== 1. Pasiguria e dështimit të rrugës ===")
for label, flag in [("pa pasiguri", False), ("me pasiguri", True)]:
    g.uncertainty = flag
    surv_sum = hops = 0.0
    n = 0
    for m in missions[:100]:
        cost, path = g.astar(m.origin, m.destination, w)
        if path:
            surv_sum += path_stats(path)
            hops += len(path) - 1
            n += 1
    print(f"{label:12s}: suksesi mesatar={surv_sum / n:.4f}, "
          f"hop mesatar={hops / n:.2f}")


print("\n=== 2. Pasiguria e kohës së udhëtimit (Monte Carlo, 100 prova) ===")
sp, sr, ss, sm, _ = generate_galaxy(100, 500, 50, 20)
sg = Graph(sp, sr)
all_m = sm + shortages_to_missions(predict_shortages(sp, horizon=120), sp)[:200]
by_id = {m.id: m for m in all_m}

for sigma in [0.0, 1.5]:
    for m in all_m:
        m.status = "pending"
    plan, failed = greedy_schedule(sg, ss, all_m, time_sigma=sigma)
    rng = random.Random(123)
    on_time = total_sim = 0
    for _ in range(100):
        free = {s.id: s.available_at for s in ss}
        for mid, sid, start, arrive, path, cost in sorted(plan, key=lambda e: e[2]):
            s = ss[sid]
            dur = sum(
                max(0.1, rng.gauss(
                    sg.edge[(a, b)].distance * sg.edge[(a, b)].time_factor / s.speed,
                    sg.edge[(a, b)].travel_time_std,
                ))
                for a, b in zip(path, path[1:])
            )
            arr = free[sid] + dur
            free[sid] = arr
            total_sim += 1
            if arr <= by_id[mid].deadline:
                on_time += 1
    rate = 100.0 * on_time / max(1, total_sim)
    print(f"time_sigma={sigma:.1f} | planifikuar={len(plan):2d} | "
          f"në afat në simulim={rate:.1f}%")