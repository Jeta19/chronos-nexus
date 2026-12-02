import math
from generator import generate_galaxy
from graph import Graph
from prediction import predict_shortages, shortages_to_missions
from scheduler import greedy_schedule, mission_weights

planets, routes, ships, missions, facilities = generate_galaxy(1000, 10000, 500, 100)
g = Graph(planets, routes)
proactive = shortages_to_missions(predict_shortages(planets, horizon=120), planets)[:200]
all_missions = missions + proactive

plan, failed = greedy_schedule(g, ships, all_missions)
by_id = {m.id: m for m in all_missions}

sample = failed[:100]
too_big = no_cap_path = no_fuel = impossible_deadline = 0

for mid in sample:
    m = by_id[mid]
    eligible = [s for s in ships if s.cargo_capacity >= m.cargo_amount]
    if not eligible:
        too_big += 1
        continue
    cap = math.ceil(m.cargo_amount / 100) * 100
    _, path = g.astar(m.origin, m.destination, mission_weights(m), cap)
    if not path:
        no_cap_path += 1
        continue
    d2, f2 = g.path_metrics(path)
    fuel_ok = [s for s in eligible if s.fuel_capacity >= f2]
    if not fuel_ok:
        no_fuel += 1
        continue
    max_speed = max(s.speed for s in fuel_ok)
    if d2 / max_speed > m.deadline:
        impossible_deadline += 1

other = len(sample) - too_big - no_cap_path - no_fuel - impossible_deadline
print(f"Planifikuar: {len(plan)} | Dështuar: {len(failed)}")
print(f"Nga {len(sample)} të dështuara:")
print("  ngarkesa më e madhe se çdo anije:", too_big)
print("  asnjë rrugë me kapacitet të mjaftueshëm:", no_cap_path)
print("  karburanti i rrugës > kapaciteti i anijeve:", no_fuel)
print("  afati i pamundur edhe me anijen më të shpejtë:", impossible_deadline)
print("  të tjera (anijet të zëna / top_k pruning):", other)