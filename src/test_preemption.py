from generator import generate_galaxy
from graph import Graph
from models import Mission
from prediction import predict_shortages, shortages_to_missions
from scheduler import greedy_schedule, plan_score
from events import schedule_new_mission

planets, routes, ships, missions, facilities = generate_galaxy(100, 500, 50, 20)
g = Graph(planets, routes)
all_missions = missions + shortages_to_missions(
    predict_shortages(planets, horizon=120), planets)[:200]
plan, failed = greedy_schedule(g, ships, all_missions, top_k=20)

# 1) Emergjencë e pamundur (afat 1): plani NUK duhet të ndryshojë
bad = Mission(id=77777, origin=3, destination=77, cargo_type="medicine",
              cargo_amount=100, deadline=1, priority=1, importance=1.0)
all_missions.append(bad)
p2, f2 = schedule_new_mission(g, ships, all_missions, plan, failed, bad)
print("Emergjencë e pamundur:")
print("  plani i pandryshuar:", p2 == plan)
print("  e skeduluar:", any(e[0] == 77777 for e in p2))
print("  në listën e dështuar:", 77777 in f2)

# 2) Emergjencë e mundshme
ok = Mission(id=88888, origin=3, destination=77, cargo_type="medicine",
             cargo_amount=100, deadline=900, priority=1, importance=1.0)
all_missions.append(ok)
p3, f3 = schedule_new_mission(g, ships, all_missions, p2, f2, ok)
print("Emergjencë e mundshme:")
print("  e skeduluar:", any(e[0] == 88888 for e in p3))
print(f"  plani: {len(p2)} -> {len(p3)}, "
      f"pikët: {plan_score(p2, all_missions):.0f} -> {plan_score(p3, all_missions):.0f}")