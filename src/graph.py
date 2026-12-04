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
        self.planets = list(planets)
        self.n = len(self.planets)
        self.adj = [[] for _ in range(self.n)]
        self.rev_adj = [[] for _ in range(self.n)]
        self.edge = {}

        # Raporte minimale kundrejt distancës Euklidiane (për heuristikë të pranueshme multi-objektive)
        self._min_dist_ratio = math.inf
        self._min_fuel_ratio = math.inf
        self._min_time_ratio = math.inf

        for r in routes:
            self._index_route(r)

        if self._min_dist_ratio == math.inf:
            self._min_dist_ratio = 0.0
            self._min_fuel_ratio = 0.0
            self._min_time_ratio = 0.0

        self.nodes_explored = 0   # statistikë: sa nyje janë eksploruar gjithsej
        self.uncertainty = True   # kosto e pritshme me probabilitet dështimi
        self.version = 0          # rritet kur ndryshon topologjia/pesha (për invalidim cache-i)

    def _index_route(self, r: Route):
        self.adj[r.source].append(r)
        self.rev_adj[r.target].append(r)
        self.edge[(r.source, r.target)] = r
        pa, pb = self.planets[r.source], self.planets[r.target]
        euclid = math.hypot(pa.x - pb.x, pa.y - pb.y)
        if euclid > 1e-6:
            self._min_dist_ratio = min(self._min_dist_ratio, r.distance / euclid)
            self._min_fuel_ratio = min(self._min_fuel_ratio, r.fuel_cost / euclid)
            self._min_time_ratio = min(self._min_time_ratio, r.travel_time / euclid)

    def add_planet(self, planet):
        """Shton dinamikisht një planet/koloni të re në graf."""
        if planet.id == self.n:
            self.planets.append(planet)
            self.adj.append([])
            self.rev_adj.append([])
            self.n += 1
        elif planet.id < self.n:
            self.planets[planet.id] = planet
        else:
            raise ValueError(f"ID e planetit {planet.id} nuk është e njëpasnjëshme (n={self.n})")
        self.version += 1

    def add_route(self, route: Route):
        """Shton dinamikisht një rrugë të re në graf."""
        self._index_route(route)
        self.version += 1

    def set_route_available(self, u, v, available=True):
        """Bllokon ose rihap rrugën u->v."""
        r = self.edge.get((u, v))
        if r is not None:
            r.available = available
            self.version += 1
            return True
        return False

    def update_route_risk(self, u, v, risk, reliability):
        """Përditëson rrezikun dhe besueshmërinë e rrugës u->v."""
        r = self.edge.get((u, v))
        if r is not None:
            r.risk = risk
            r.reliability = reliability
            self.version += 1
            return True
        return False

    def edge_cost(self, r: Route, w):
        """Kostoja e një rruge sipas peshave w = (w1, w2, w3, w4).
        Rreziku shumëzohet me 100 që të jetë në të njëjtën shkallë me distancën.
        Me pasiguri: kostoja = kosto bazë + (1 - besueshmëria) * FAILURE_COST."""
        base = (w[0] * r.distance + w[1] * r.fuel_cost
                + w[2] * r.travel_time + w[3] * r.risk * 100)
        if self.uncertainty:
            return base + (1.0 - r.reliability) * FAILURE_COST
        return base

    def heuristic(self, a, b, w):
        """Kufiri i poshtëm i pranueshëm për A*:
        Shfrytëzon koeficientët minimalë (distancë, karburant, kohë) ndaj vijës së drejtë,
        kështu që mbetet i fortë dhe i pranueshëm edhe kur w[0] == 0 (emergjencat)."""
        pa, pb = self.planets[a], self.planets[b]
        straight = math.hypot(pa.x - pb.x, pa.y - pb.y)
        rate = (w[0] * self._min_dist_ratio
                + w[1] * self._min_fuel_ratio
                + w[2] * self._min_time_ratio)
        return rate * straight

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
        """Kërkim Dijkstra ose A* njëdrejtimësh."""
        if start == goal:
            return 0.0, [start]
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
            du = dist[u]
            for r in self.adj[u]:
                if not r.available or r.capacity < min_capacity:
                    continue
                v = r.target
                if v in done:
                    continue
                nd = du + self.edge_cost(r, w)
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

    def bidirectional_astar(self, start, goal, w, min_capacity=0.0):
        """Bidirectional A* me potencial simetrik konsistent (Ikeda et al.).
        Përdor p_f(v) = (h(v, goal) - h(start, v)) / 2 dhe p_b(v) = -p_f(v),
        duke garantuar kusht ndalimi të saktë dhe eksplorim dukshëm më të vogël."""
        if start == goal:
            return 0.0, [start]

        def pf(v):
            return 0.5 * (self.heuristic(v, goal, w) - self.heuristic(start, v, w))

        df = {start: 0.0}
        db = {goal: 0.0}
        prev_f = {}
        next_b = {}
        done_f = set()
        done_b = set()

        hf = [(pf(start), start)]
        hb = [(-pf(goal), goal)]

        mu = math.inf
        meet = None
        explored = 0

        while hf and hb:
            if hf[0][0] + hb[0][0] >= mu - 1e-9:
                break

            if len(hf) <= len(hb):
                _, u = heapq.heappop(hf)
                if u in done_f:
                    continue
                done_f.add(u)
                explored += 1
                du = df[u]
                for r in self.adj[u]:
                    if not r.available or r.capacity < min_capacity:
                        continue
                    v = r.target
                    c = self.edge_cost(r, w)
                    nd = du + c
                    if nd < df.get(v, math.inf):
                        df[v] = nd
                        prev_f[v] = u
                        heapq.heappush(hf, (nd + pf(v), v))
                        if v in db and nd + db[v] < mu:
                            mu = nd + db[v]
                            meet = v
            else:
                _, u = heapq.heappop(hb)
                if u in done_b:
                    continue
                done_b.add(u)
                explored += 1
                du = db[u]
                for r in self.rev_adj[u]:
                    if not r.available or r.capacity < min_capacity:
                        continue
                    v = r.source
                    c = self.edge_cost(r, w)
                    nd = du + c
                    if nd < db.get(v, math.inf):
                        db[v] = nd
                        next_b[v] = u
                        heapq.heappush(hb, (nd - pf(v), v))
                        if v in df and df[v] + nd < mu:
                            mu = df[v] + nd
                            meet = v

        self.nodes_explored += explored
        if meet is None:
            return math.inf, []

        path_f = [meet]
        while path_f[-1] != start:
            path_f.append(prev_f[path_f[-1]])
        path_f.reverse()

        cur = meet
        while cur != goal:
            cur = next_b[cur]
            path_f.append(cur)
        return mu, path_f

    def reverse_multi_source(self, target, source_nodes, w, min_capacity=0.0, max_cost=math.inf):
        """Një kërkim i vetëm mbrapsht nga 'target' drejt një bashkësie nyjesh 'source_nodes'.
        Ndalon sapo të gjenden të gjitha nyjet burim (ose të tejkalohet max_cost).
        Kthen {source_node: (cost, path)} për ato që arrihen."""
        remaining = set(source_nodes)
        results = {}
        if target in remaining:
            results[target] = (0.0, [target])
            remaining.remove(target)
            if not remaining:
                return results

        dist = {target: 0.0}
        nxt = {}
        done = set()
        heap = [(0.0, target)]
        explored = 0

        while heap and remaining:
            du, u = heapq.heappop(heap)
            if du > max_cost:
                break
            if u in done:
                continue
            done.add(u)
            explored += 1

            if u in remaining:
                path = [u]
                cur = u
                while cur != target:
                    cur = nxt[cur]
                    path.append(cur)
                results[u] = (du, path)
                remaining.remove(u)
                if not remaining:
                    break

            for r in self.rev_adj[u]:
                if not r.available or r.capacity < min_capacity:
                    continue
                v = r.source
                if v in done:
                    continue
                nd = du + self.edge_cost(r, w)
                if nd <= max_cost and nd < dist.get(v, math.inf):
                    dist[v] = nd
                    nxt[v] = u
                    heapq.heappush(heap, (nd, v))

        self.nodes_explored += explored
        return results

    def pareto_paths(self, start, goal, min_capacity=0.0, max_solutions=10, max_expansions=5000):
        """Multi-Objective Shortest Path (Pareto Optimization):
        Gjen rrugë jo-të-dominuara për vektorin (distancë, karburant, kohë, rrezik)."""
        if start == goal:
            return [((0.0, 0.0, 0.0, 0.0), [start])]

        labels = {start: [(0.0, 0.0, 0.0, 0.0)]}
        heap = [(0.0, (0.0, 0.0, 0.0, 0.0), start, [start])]
        solutions = []
        expansions = 0

        def dominates(a, b):
            return (a[0] <= b[0] and a[1] <= b[1] and a[2] <= b[2] and a[3] <= b[3]
                    and (a[0] < b[0] or a[1] < b[1] or a[2] < b[2] or a[3] < b[3]))

        while heap and expansions < max_expansions and len(solutions) < max_solutions:
            _, vec, u, path = heapq.heappop(heap)
            expansions += 1
            if u == goal:
                if not any(dominates(s[0], vec) for s in solutions):
                    solutions = [s for s in solutions if not dominates(vec, s[0])]
                    solutions.append((vec, path))
                continue

            for r in self.adj[u]:
                if not r.available or r.capacity < min_capacity:
                    continue
                v = r.target
                if v in path:
                    continue
                nvec = (vec[0] + r.distance, vec[1] + r.fuel_cost,
                        vec[2] + r.travel_time, vec[3] + r.risk)
                if any(dominates(s[0], nvec) for s in solutions):
                    continue
                v_labels = labels.get(v, [])
                if any(dominates(lv, nvec) for lv in v_labels):
                    continue
                v_labels = [lv for lv in v_labels if not dominates(nvec, lv)]
                v_labels.append(nvec)
                labels[v] = v_labels
                priority = nvec[0] + nvec[1] + nvec[2] + nvec[3] * 100
                heapq.heappush(heap, (priority, nvec, v, path + [v]))

        self.nodes_explored += expansions
        return solutions