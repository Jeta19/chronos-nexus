import heapq
import math
from models import Route


# Peshat për lloje të ndryshme misionesh: (distancë, karburant, kohë, rrezik)
WEIGHTS = {
    "cargo":     (0.2, 0.6, 0.1, 0.1),   # kursen karburant
    "emergency": (0.0, 0.1, 0.5, 0.4),   # shpejt dhe i sigurt
    "balanced":  (0.25, 0.25, 0.25, 0.25),
}

# Kostoja e supozuar e një dështimi të rrugës (humbje ngarkese dhe riprovë)
FAILURE_COST = 1000


class Graph:
    def __init__(self, planets, routes):
        self.planets = planets
        self.n = len(planets)
        # Lista e fqinjësisë: adj[u] = lista e rrugëve që nisin nga u
        self.adj = [[] for _ in range(self.n)]
        for r in routes:
            self.adj[r.source].append(r)
        # Fjalor (u, v) -> rruga, për kërkim të shpejtë gjatë matjes së rrugëve
        self.edge = {(r.source, r.target): r for r in routes}
        self.nodes_explored = 0   # statistikë: sa nyje janë eksploruar gjithsej
        self.uncertainty = True   # kosto e pritshme me probabilitet dështimi

    def edge_cost(self, r: Route, w):
        """Kostoja e një rruge sipas peshave w = (w1, w2, w3, w4).
        Rreziku shumëzohet me 100 që të jetë në të njëjtën shkallë me distancën.
        Me pasiguri: kostoja = kosto bazë + (1 - besueshmëria) * FAILURE_COST,
        pra kostoja e pritshme e dështimit."""
        base = (w[0] * r.distance + w[1] * r.fuel_cost
                + w[2] * r.travel_time + w[3] * r.risk * 100)
        if self.uncertainty:
            return base + (1 - r.reliability) * FAILURE_COST
        return base

    def heuristic(self, a, b, w):
        """Vlerësim i poshtëm për A*: w1 * distanca e drejtë.
        Mbetet i pranueshëm edhe me pasiguri, sepse penaliteti i dështimit
        është >= 0, pra kostoja >= base >= w1 * distanca e drejtë."""
        pa, pb = self.planets[a], self.planets[b]
        straight = math.hypot(pa.x - pb.x, pa.y - pb.y)
        return w[0] * straight

    def path_metrics(self, path):
        """Distanca dhe karburanti total i një rruge (listë planetësh)."""
        distance = fuel = 0.0
        for a, b in zip(path, path[1:]):
            r = self.edge[(a, b)]
            distance += r.distance
            fuel += r.fuel_cost
        return distance, fuel

    def path_travel_metrics(self, path):
        """Kthen (distanca_efektive, karburanti, devijimi_std_kohes).
        Wormhole-et kanë time_factor = 0.1, prandaj udhëtohen 10x më shpejt."""
        eff_dist = fuel = time_var = 0.0
        for a, b in zip(path, path[1:]):
            r = self.edge[(a, b)]
            eff_dist += r.distance * r.time_factor
            fuel += r.fuel_cost
            time_var += r.travel_time_std ** 2
        return eff_dist, fuel, math.sqrt(time_var)

    def dijkstra(self, start, goal, w, min_capacity=0.0):
        return self._search(start, goal, w, False, min_capacity)

    def astar(self, start, goal, w, min_capacity=0.0):
        return self._search(start, goal, w, True, min_capacity)

    def _search(self, start, goal, w, use_astar, min_capacity=0.0):
        """Kthen (kostoja, rruga si listë planetësh) ose (inf, []).
        min_capacity: rrugët me kapacitet më të vogël anashkalohen
        (ngarkesa duhet të kalojë nëpër çdo rrugë)."""
        dist = {start: 0.0}
        prev = {}
        h0 = self.heuristic(start, goal, w) if use_astar else 0.0
        heap = [(h0, start)]
        done = set()
        explored = 0

        while heap:
            _, u = heapq.heappop(heap)
            if u in done:
                continue
            done.add(u)
            explored += 1
            if u == goal:
                break
            for r in self.adj[u]:
                if not r.available or r.capacity < min_capacity:
                    continue
                v = r.target
                nd = dist[u] + self.edge_cost(r, w)
                if nd < dist.get(v, math.inf):
                    dist[v] = nd
                    prev[v] = u
                    h = self.heuristic(v, goal, w) if use_astar else 0.0
                    heapq.heappush(heap, (nd + h, v))

        self.nodes_explored += explored
        if goal not in dist:
            return math.inf, []
        path = [goal]
        while path[-1] != start:
            path.append(prev[path[-1]])
        path.reverse()
        return dist[goal], path