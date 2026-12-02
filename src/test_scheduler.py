import time
from generator import generate_galaxy
from graph import Graph
from prediction import predict_shortages, shortages_to_missions
from scheduler import greedy_schedule, hybrid_schedule, plan_score

planets, routes, ships, missions, facilities = generate_galaxy(1000, 10000, 500, 100)
g = Graph(planets, routes)

proactive = shortages_to_missions(predict_shortages(planets, horizon=120), planets)[:200]
all_missions = missions + proactive

print("=== 1. Greedy Construction ===")
t0 = time.time()
plan, failed = greedy_schedule(g, ships, all_missions)
t_greedy = time.time() - t0
n_greedy = g.nodes_explored
s_greedy = plan_score(plan, all_missions)
print(f"Misione gjithsej : {len(all_missions)}")
print(f"Të planifikuara  : {len(plan)} | Të dështuara: {len(failed)}")
print(f"Pikët (Greedy)   : {s_greedy:.1f}")
print(f"Nyje / Koha      : {n_greedy} nyje, {t_greedy:.2f}s")

print("\n=== 2. Hybrid (Greedy + Simulated Annealing + Local Search) ===")
g.nodes_explored = 0
for m in all_missions:
    m.status = "pending"
t1 = time.time()
plan_h, failed_h, _, s_hybrid, imp = hybrid_schedule(g, ships, all_missions)
t_hybrid = time.time() - t1
print(f"Të planifikuara  : {len(plan_h)} | Të dështuara: {len(failed_h)}")
print(f"Pikët (Hybrid)   : {s_hybrid:.1f} (përmirësim: +{s_hybrid - s_greedy:.1f}, hapa: {imp})")
print(f"Nyje / Koha      : {g.nodes_explored} nyje, {t_hybrid:.2f}s")