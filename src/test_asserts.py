from generator import generate_galaxy, SIZES
from graph import Graph, WEIGHTS
from scheduler import greedy_schedule
from events import block_route, affected_by_route, replan

planets, routes, ships, missions, _ = generate_galaxy(*SIZES["small"])
g = Graph(planets, routes)

# 1. A* dypalësh jep të njëjtën kosto si Dijkstra
for a in range(0, 100, 7):
    for w in WEIGHTS.values():
        x = g.dijkstra(a, 99 - a, w)[0]
        y = g.bidirectional_astar(a, 99 - a, w)[0]
        assert x == y or abs(x - y) < 1e-6


# 2. Plani respekton kufizimet
def check(plan):
    by_id = {m.id: m for m in missions}
    for mid, sid, start, arrive, path, cost in plan:
        assert arrive <= by_id[mid].deadline + 1e-6
        assert by_id[mid].cargo_amount <= ships[sid].cargo_capacity
        assert all(g.edge[e].available for e in zip(path, path[1:]))


plan, failed = greedy_schedule(g, ships, missions)
check(plan)

# 3. Pas bllokimit të rrugës plani mbetet i vlefshëm
u, v = plan[0][4][:2]
block_route(g, u, v)
plan, failed = replan(g, ships, missions, plan, failed, affected_by_route(plan, u, v))
check(plan)
print("TË GJITHA TESTET KALUAN")