from generator import generate_galaxy
from graph import Graph
from prediction import predict_shortages, shortages_to_missions
from scheduler import greedy_schedule

planets, routes, ships, missions, facilities = generate_galaxy(100, 500, 50, 20)
g = Graph(planets, routes)
all_missions = missions + shortages_to_missions(
    predict_shortages(planets, horizon=120), planets)[:200]
plan, failed = greedy_schedule(g, ships, all_missions, top_k=20)
by_id = {m.id: m for m in all_missions}

late = cargo = fuel = cap = 0
for mid, sid, start, arrive, path, cost in plan:
    m, s = by_id[mid], ships[sid]
    i = path.index(m.origin)
    empty_leg, loaded_leg = path[:i + 1], path[i:]
    if arrive > m.deadline:
        late += 1
    if s.cargo_capacity < m.cargo_amount:
        cargo += 1
    if (g.path_metrics(empty_leg)[1] > s.fuel_capacity
            or g.path_metrics(loaded_leg)[1] > s.fuel_capacity):
        fuel += 1
    if any(g.edge[(a, b)].capacity < m.cargo_amount
           for a, b in zip(loaded_leg, loaded_leg[1:])):
        cap += 1

print(f"Planifikuar: {len(plan)}, dështuar: {len(failed)}")
print(f"Shkelje afati: {late}")
print(f"Shkelje kapaciteti të anijes: {cargo}")
print(f"Shkelje karburanti: {fuel}")
print(f"Shkelje kapaciteti të rrugës: {cap}")