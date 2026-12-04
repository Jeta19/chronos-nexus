import heapq
import math

INF = float("inf")


class MinCostFlow:
    """Min-Cost Flow me Successive Shortest Path (Dijkstra + Potencialet e Johnson).
    Kompleksiteti: O(F * (V + E) log V), dukshëm më i shpejtë se SPFA O(F * V * E)
    në grafikë të mëdhenj dhe pa cikle nga gabimet float."""

    def __init__(self, n):
        self.n = n
        self.g = [[] for _ in range(n)]

    def add_edge(self, u, v, cap, cost):
        """Shton skaj të drejtuar u -> v dhe skajin e kundërt rezidual. Kthen indeksin në g[u]."""
        self.g[u].append([v, cap, cost, len(self.g[v])])
        self.g[v].append([u, 0.0, -cost, len(self.g[u]) - 1])
        return len(self.g[u]) - 1

    def solve(self, s, t, max_flow=INF, max_augmentations=None):
        flow = cost = 0.0
        augmentations = 0
        pot = [0.0] * self.n
        g = self.g
        n = self.n

        while flow < max_flow - 1e-9:
            if max_augmentations is not None and augmentations >= max_augmentations:
                break

            dist = [INF] * n
            dist[s] = 0.0
            prev_u = [-1] * n
            prev_i = [-1] * n
            pq = [(0.0, s)]

            while pq:
                d, u = heapq.heappop(pq)
                if d > dist[u]:
                    continue
                if u == t:
                    break
                pu = pot[u]
                for i, (v, cap, c, _) in enumerate(g[u]):
                    if cap > 1e-9:
                        rc = c + pu - pot[v]
                        if rc < 0.0:
                            rc = 0.0
                        nd = d + rc
                        if nd < dist[v]:
                            dist[v] = nd
                            prev_u[v] = u
                            prev_i[v] = i
                            heapq.heappush(pq, (nd, v))

            dt = dist[t]
            if dt == INF:
                break

            for v in range(n):
                dv = dist[v]
                pot[v] += dv if dv < dt else dt

            f = max_flow - flow
            v = t
            while v != s:
                u = prev_u[v]
                i = prev_i[v]
                cap = g[u][i][1]
                if cap < f:
                    f = cap
                v = u

            v = t
            while v != s:
                u = prev_u[v]
                i = prev_i[v]
                e = g[u][i]
                e[1] -= f
                g[v][e[3]][1] += f
                v = u

            flow += f
            cost += f * pot[t]
            augmentations += 1

        return flow, cost, augmentations


class SpatialDonorIndex:
    """Grid hapësinor 2D për gjetjen e k donorëve më të afërt në O(1) mesatarisht,
    duke eliminuar sortimin O(R * D log D) në dataset-et Large/Extreme."""

    def __init__(self, donors, bounds=1000.0):
        self.donors = donors
        n = len(donors)
        if n == 0:
            self.grid = {}
            self.cell = bounds
            self.max_c = 0
            return
        cells_per_axis = max(1, min(100, int(math.sqrt(n / 8.0)) or 1))
        self.cell = bounds / cells_per_axis
        self.max_c = cells_per_axis + 2
        self.grid = {}
        for idx, (p, _) in enumerate(donors):
            cx = int(p.x // self.cell)
            cy = int(p.y // self.cell)
            self.grid.setdefault((cx, cy), []).append(idx)

    def k_nearest(self, rp, k):
        if k is None or k >= len(self.donors):
            return list(range(len(self.donors)))
        if not self.donors:
            return []

        cx0 = int(rp.x // self.cell)
        cy0 = int(rp.y // self.cell)
        candidates = []
        max_ring = self.max_c

        for ring in range(max_ring):
            if ring == 0:
                candidates.extend(self.grid.get((cx0, cy0), ()))
            else:
                for dx in range(-ring, ring + 1):
                    candidates.extend(self.grid.get((cx0 + dx, cy0 - ring), ()))
                    candidates.extend(self.grid.get((cx0 + dx, cy0 + ring), ()))
                for dy in range(-ring + 1, ring):
                    candidates.extend(self.grid.get((cx0 - ring, cy0 + dy), ()))
                    candidates.extend(self.grid.get((cx0 + ring, cy0 + dy), ()))
            if len(candidates) >= k:
                dists = sorted(
                    ((self.donors[i][0].x - rp.x) ** 2 + (self.donors[i][0].y - rp.y) ** 2, i)
                    for i in candidates
                )
                kth_dist = math.sqrt(dists[k - 1][0])
                ring_min_dist = max(0.0, (ring - 0.5) * self.cell)
                if ring_min_dist >= kth_dist:
                    return [i for _, i in dists[:k]]

        dists = sorted(
            ((self.donors[i][0].x - rp.x) ** 2 + (self.donors[i][0].y - rp.y) ** 2, i)
            for i in candidates
        )
        return [i for _, i in dists[:k]]


def _collect(planets, res, horizon):
    donors, receivers = [], []
    for p in planets:
        if res not in p.production or res not in p.consumption:
            continue
        net = p.production[res] - p.consumption[res]
        if net > 0:
            donors.append((p, net * horizon))
        elif net < 0 and p.stock.get(res, 0.0) / (-net) <= horizon:
            need = -net * horizon - p.stock.get(res, 0.0)
            if need > 0:
                receivers.append((p, need))
    return donors, receivers


def _dist(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


def allocate_mcf(planets, res, horizon=120, k=5, unit_cost=0.1, penalty=500.0,
                 graph=None, max_mcf_receivers=250):
    """Shpërndarja e një burimi me Min-Cost Flow.
    - Përdor SpatialDonorIndex për gjetjen e k donorëve më të afërt në O(1) mesatarisht.
    - Filtron vetëm donorët aktivë që lidhen me të paktën një marrës (zvogëlon grafin 2-3x).
    - Kur jepet 'graph' dhe len(planets) <= 300, përdor koston reale të rrugëve në graf.
    - Për grafikë gjigantë (Extreme), kalon te allocate_greedy_fast kur marrësit > max_mcf_receivers.
    Kthen (dërgesat, kosto_transporti, mungesa_e_paplotësuar, augmentime)."""
    donors, receivers = _collect(planets, res, horizon)
    if not donors or not receivers:
        return [], 0.0, sum(n for _, n in receivers), 0

    if len(receivers) > max_mcf_receivers:
        return allocate_greedy_fast(donors, receivers, k=k or 10,
                                    unit_cost=unit_cost, penalty=penalty)

    donor_index = SpatialDonorIndex(donors)
    use_real_graph = graph is not None and len(planets) <= 300
    w_flow = (0.5, 0.5, 0.0, 0.0)

    near_per_rec = []
    active_donor_ids = set()
    for rp, _ in receivers:
        near = donor_index.k_nearest(rp, k)
        near_per_rec.append(near)
        active_donor_ids.update(near)

    active_list = sorted(active_donor_ids)
    remap = {old_i: new_i for new_i, old_i in enumerate(active_list)}

    S, T = 0, 1
    d_off = 2
    r_off = 2 + len(active_list)
    net = MinCostFlow(2 + len(active_list) + len(receivers))

    for new_i, old_i in enumerate(active_list):
        net.add_edge(S, d_off + new_i, donors[old_i][1], 0.0)

    ship_edges = []
    pen_edges = []
    total_need = 0.0

    for j, (rp, need) in enumerate(receivers):
        total_need += need
        near = near_per_rec[j]

        if use_real_graph:
            cand_pids = [donors[i][0].id for i in near]
            rev = graph.reverse_multi_source(rp.id, cand_pids, w_flow)
            for i in near:
                did = donors[i][0].id
                if did not in rev:
                    continue
                _, path = rev[did]
                d_real, _ = graph.path_metrics(path)
                ni = remap[i]
                idx = net.add_edge(d_off + ni, r_off + j, need, d_real * unit_cost)
                ship_edges.append((d_off + ni, idx, did, rp.id))
        else:
            for i in near:
                dp = donors[i][0]
                ni = remap[i]
                idx = net.add_edge(d_off + ni, r_off + j, need,
                                   _dist(dp, rp) * unit_cost)
                ship_edges.append((d_off + ni, idx, dp.id, rp.id))

        net.add_edge(r_off + j, T, need, 0.0)
        pen_edges.append((net.add_edge(S, r_off + j, need, penalty), j))

    _, _, aug = net.solve(S, T, total_need)

    shipments = []
    transport = 0.0
    for u, idx, did, rid in ship_edges:
        e = net.g[u][idx]
        sent = net.g[e[0]][e[3]][1]
        if sent > 1e-6:
            shipments.append((did, rid, sent))
            transport += sent * e[2]

    unmet = 0.0
    for idx, j in pen_edges:
        used = receivers[j][1] - net.g[S][idx][1]
        unmet += max(0.0, used)

    return shipments, transport, unmet, aug


def allocate_greedy_fast(donors, receivers, k=10, unit_cost=0.1, penalty=500.0):
    """Shpërndarje e shpejtë me SpatialDonorIndex për dataset-e Extreme."""
    donor_index = SpatialDonorIndex(donors)
    avail = [a for _, a in donors]
    shipments = []
    transport = unmet = 0.0

    order = sorted(range(len(receivers)), key=lambda j: receivers[j][1], reverse=True)
    for j in order:
        rp, need = receivers[j]
        near = donor_index.k_nearest(rp, k)
        for i in near:
            if need <= 1e-9:
                break
            if avail[i] <= 1e-9:
                continue
            take = min(need, avail[i])
            avail[i] -= take
            need -= take
            dp = donors[i][0]
            shipments.append((dp.id, rp.id, take))
            transport += take * _dist(dp, rp) * unit_cost
        if need > 1e-9:
            tried = set(near)
            for i in donor_index.k_nearest(rp, k * 3):
                if need <= 1e-9:
                    break
                if i in tried or avail[i] <= 1e-9:
                    continue
                take = min(need, avail[i])
                avail[i] -= take
                need -= take
                dp = donors[i][0]
                shipments.append((dp.id, rp.id, take))
                transport += take * _dist(dp, rp) * unit_cost
        unmet += need
    return shipments, transport, unmet, 0


def allocate_greedy(planets, res, horizon=120, unit_cost=0.1, penalty=500.0):
    """Baza e krahasimit: çdo marrës (më urgjenti i pari) merr nga dhuruesi më i afërt."""
    donors, receivers = _collect(planets, res, horizon)
    avail = {p.id: a for p, a in donors}
    dmap = {p.id: p for p, _ in donors}
    donor_index = SpatialDonorIndex(donors)
    shipments, transport, unmet = [], 0.0, 0.0
    receivers.sort(key=lambda x: x[0].stock[res]
                   / max(1e-9, x[0].consumption[res] - x[0].production[res]))
    for rp, need in receivers:
        near_idx = donor_index.k_nearest(rp, min(20, len(donors)))
        tried = set()
        for i in near_idx:
            if need <= 1e-9:
                break
            did = donors[i][0].id
            tried.add(did)
            take = min(need, avail[did])
            if take <= 1e-9:
                continue
            avail[did] -= take
            need -= take
            shipments.append((did, rp.id, take))
            transport += take * _dist(dmap[did], rp) * unit_cost
        if need > 1e-9 and len(tried) < len(donors):
            for did in sorted(avail, key=lambda i: _dist(dmap[i], rp)):
                if did in tried:
                    continue
                if need <= 1e-9:
                    break
                take = min(need, avail[did])
                if take <= 1e-9:
                    continue
                avail[did] -= take
                need -= take
                shipments.append((did, rp.id, take))
                transport += take * _dist(dmap[did], rp) * unit_cost
        unmet += need
    return shipments, transport, unmet