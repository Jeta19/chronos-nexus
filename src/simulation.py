
import random
import sys
import time
from collections import Counter

from generator import SIZES, generate_galaxy
from graph import Graph
from models import Mission
from prediction import predict_shortages, shortages_to_missions
from scheduler import greedy_schedule
from events import (affected_by_route, affected_by_ship, block_route,
                    collapse_wormhole, increase_risk, mechanical_failure,
                    population_spike, reduce_production, replan,
                    schedule_new_mission, new_colony, resource_outage,
                    restore_resource)
from models import Planet, Route


class Simulation:
    def __init__(self, size="small", seed=7):
        random.seed(seed)
        p, r, m, s = SIZES[size]
        self.planets, routes, self.ships, missions, _ = generate_galaxy(p, r, m, s)
        self.graph = Graph(self.planets, routes)

        shortages = predict_shortages(self.planets, horizon=120)
        next_id = (max(mm.id for mm in missions) + 1) if missions else 0
        proactive = shortages_to_missions(
            shortages[:200], self.planets, next_id=next_id, max_missions=200)
        self.missions = missions + proactive

        self.plan, self.failed = [], []
        self.blocked = set()
        self.dead = set()
        self.rows = []
        self.total_inc_t = self.total_full_t = 0.0
        self.total_affected = 0

    # ---------- matja dhe kontrolli ----------

    def _recompute(self):
        for m in self.missions:
            m.status = "pending"
        n0 = self.graph.nodes_explored
        t = time.time()
        plan, failed = greedy_schedule(self.graph, self.ships, self.missions)
        return plan, failed, self.graph.nodes_explored - n0, time.time() - t

    def restore_statuses(self):
        planned = {e[0] for e in self.plan}
        for m in self.missions:
            m.status = "assigned" if m.id in planned else "failed"

    def _violations(self):
        planned = {e[0] for e in self.plan}
        bad = []
        if len(self.failed) != len(set(self.failed)):
            bad.append("dublime në listën e dështuar")
        both = planned & set(self.failed)
        if both:
            bad.append(f"{len(both)} misione njëkohësisht në plan dhe të dështuar")
        for u, v in self.blocked:
            if affected_by_route(self.plan, u, v):
                bad.append(f"rruga {u}->{v} ende përdoret")
        for sid in self.dead:
            if affected_by_ship(self.plan, sid):
                bad.append(f"anija {sid} ende ka misione")
        return bad

    def _bench(self, name, affected, worker):
        """worker() kthen (plan, failed); masim kohën/nyjet inkrementale dhe
        pastaj rillogaritjen e plotë për krahasim."""
        n0 = self.graph.nodes_explored
        t = time.time()
        self.plan, self.failed = worker()
        t_inc = time.time() - t
        n_inc = self.graph.nodes_explored - n0

        full_plan, full_failed, n_full, t_full = self._recompute()
        self.restore_statuses()

        bad = self._violations()
        speed = t_full / t_inc if t_inc > 1e-9 else float("inf")
        self.rows.append((name, len(affected), len(self.plan), t_inc, n_inc,
                          len(full_plan), t_full, n_full, speed, bad))
        self.total_inc_t += t_inc
        self.total_full_t += t_full
        self.total_affected += len(affected)

        verdict = "OK" if not bad else "SHKELJE: " + "; ".join(bad)
        print(f"{name}\n"
              f"   prekur={len(affected):3d} | inkremental "
              f"{t_inc * 1e3:7.1f}ms/{n_inc:5d} nyje, plan={len(self.plan)} | "
              f"plotë {t_full * 1e3:7.1f}ms/{n_full:6d} nyje, "
              f"plan={len(full_plan)} | {speed:5.1f}x | {verdict}")

    # ---------- ngjarjet ----------

    def _busiest_route(self):
        edges = Counter()
        for e in self.plan:
            for a, b in zip(e[4], e[4][1:]):
                edges[(a, b)] += 1
        return edges

    def run(self):
        t = time.time()
        self.plan, self.failed = greedy_schedule(
            self.graph, self.ships, self.missions)
        print(f"Plani fillestar: {len(self.plan)} planifikuar, "
              f"{len(self.failed)} dështuar, {len(self.missions)} misione, "
              f"{len(self.ships)} anije ({time.time() - t:.3f}s)\n")

        g, ships, allm = self.graph, self.ships, self.missions

        # 1) rruga më e përdorur bllokohet
        edges = self._busiest_route()
        if edges:
            (u, v), uses = edges.most_common(1)[0]
            block_route(g, u, v)
            self.blocked.add((u, v))
            self._bench(f"1) Rruga {u}->{v} bllokohet (përdorej {uses} herë)",
                        affected_by_route(self.plan, u, v),
                        lambda: replan(g, ships, allm, self.plan,
                                       self.failed, affected_by_route(self.plan, u, v)))

        # 2) anija me më shumë misione shkatërrohet
        counts = Counter(e[1] for e in self.plan)
        if counts:
            sid, k = counts.most_common(1)[0]
            for sh in ships:
                if sh.id == sid:
                    sh.alive = False
                    break
            self.dead.add(sid)
            aff = affected_by_ship(self.plan, sid)
            self._bench(f"2) Anija {sid} shkatërrohet (kishte {k} misione)",
                        aff, lambda: replan(g, ships, allm, self.plan,
                                            self.failed, aff))

        # 3) prodhimi i një planeti bie 60% (ndikim te parashikimi)
        target = next((pl for pl in self.planets if pl.production), None)
        if target is not None:
            before = len(predict_shortages(self.planets, horizon=120))
            reduce_production(target)
            after = len(predict_shortages(self.planets, horizon=120))
            print(f"3) Prodhimi i planetit {target.id} bie 60%: "
                  f"mungesa {before} -> {after} (pa riplanifikim)\n")

        # 4) rruga më e përdorur bëhet e rrezikshme
        edges = self._busiest_route()
        if edges:
            (u, v), uses = edges.most_common(1)[0]
            increase_risk(g, u, v)
            self._bench(f"4) Rruga {u}->{v} bëhet e rrezikshme "
                        f"(përdorej {uses} herë)",
                        affected_by_route(self.plan, u, v),
                        lambda: replan(g, ships, allm, self.plan,
                                       self.failed, affected_by_route(self.plan, u, v)))

        # 5) mision i ri emergjent mbi një rrugë që ekziston në plan
        nid = (max(m.id for m in allm) + 1) if allm else 0
        if self.plan:
            origin, dest = self.plan[0][4][0], self.plan[0][4][-1]
        else:
            origin = self.planets[0].id
            dest = self.planets[-1].id if len(self.planets) > 1 else origin
        new = Mission(id=nid, origin=origin, destination=dest,
                      cargo_type="medicine", cargo_amount=60.0,
                      deadline=1000.0, priority=1, importance=1.0)
        allm.append(new)
        self._bench(f"5) Mision i ri emergjent {nid}: {origin}->{dest}",
                    {nid}, lambda: schedule_new_mission(
                        g, ships, allm, self.plan, self.failed, new))
        print(f"   i skeduluar={any(e[0] == nid for e in self.plan)}\n")

        # 6) wormhole shembet
        wh = collapse_wormhole(g)
        if wh:
            self.blocked.add(wh)
            aff = affected_by_route(self.plan, wh[0], wh[1])
            if aff:
                self._bench(f"6) Wormhole {wh[0]}->{wh[1]} shembet",
                            aff, lambda: replan(g, ships, allm, self.plan,
                                                self.failed, aff))
            else:
                print(f"6) Wormhole {wh[0]}->{wh[1]} shembet: "
                      f"nuk përdorej në plan (pa riplanifikim)\n")

        # 7) popullsia rritet +50% (ndikim te parashikimi)
        pl = self.planets[len(self.planets) // 2]
        before = len(predict_shortages(self.planets, horizon=120))
        population_spike(pl)
        after = len(predict_shortages(self.planets, horizon=120))
        print(f"7) Popullsia e planetit {pl.id} rritet +50%: "
              f"mungesa {before} -> {after} (pa riplanifikim)\n")

        # 8) defekt mekanik në anijen më të ngarkuar
        if self.plan:
            sid = Counter(e[1] for e in self.plan).most_common(1)[0][0]
            ship = next((sh for sh in ships if sh.id == sid), None)
            if ship is not None:
                aff = affected_by_ship(self.plan, sid)
                mechanical_failure(ship)
                self._bench(f"8) Defekt mekanik i anijes {sid} "
                            f"(shpejtësi -40%, vonesë +30)",
                            aff, lambda: replan(g, ships, allm, self.plan,
                                                self.failed, aff))

        # 9) zbulohet një koloni e re me mungesë ushqimi
        base = self.planets[0]
        cid = len(self.planets)
        colony = Planet(id=cid, x=base.x + 30, y=base.y + 40, population=5000,
                        production={"food": 1.0}, consumption={"food": 5.0},
                        stock={"food": 100.0}, storage_capacity=1000.0,
                        tech_level=1, defense=1, importance=0.8, kind="colony")
        links = [Route(a, b, 50.0, 5.0, 50.0, 0.05, 700.0, 0.98)
                 for a, b in ((base.id, cid), (cid, base.id))]
        before = len(predict_shortages(self.planets, horizon=120))
        new_colony(g, self.planets, colony, links)
        after = len(predict_shortages(self.planets, horizon=120))
        nid = max(m.id for m in allm) + 1
        supply = Mission(id=nid, origin=base.id, destination=cid,
                         cargo_type="food", cargo_amount=380.0,
                         deadline=1000.0, priority=1, importance=0.8)
        allm.append(supply)
        self._bench(f"9) Koloni e re {cid}: mungesa {before} -> {after}",
                    {nid}, lambda: schedule_new_mission(
                        g, ships, allm, self.plan, self.failed, supply))
        print(f"   dërgesa e skeduluar={any(e[0] == nid for e in self.plan)}\n")

        # 10) uji bëhet përkohësisht i padisponueshëm në një planet
        pl = self.planets[1]
        before = len(predict_shortages(self.planets, horizon=120))
        old = resource_outage(pl, "water")
        during = len(predict_shortages(self.planets, horizon=120))
        restore_resource(pl, "water", old)
        after = len(predict_shortages(self.planets, horizon=120))
        print(f"10) Uji i padisponueshëm në planetin {pl.id}: mungesa "
              f"{before} -> {during}, pas rikthimit {after}\n")

        self.summary()

    def summary(self):
        print("=== Përmbledhje ===")
        for name, aff, npl, t_inc, n_inc, nfpl, t_full, n_nodes, speed, bad in self.rows:
            print(f"{name:48s} prekur={aff:3d}  "
                  f"inkr={t_inc * 1e3:7.1f}ms/{n_inc:5d} nyje, plan={npl:3d}  "
                  f"plotë={t_full * 1e3:7.1f}ms/{n_nodes:6d} nyje, plan={nfpl:3d}  "
                  f"{speed:5.1f}x")
        if self.total_full_t > 0:
            print(f"\nTotali: inkremental {self.total_inc_t * 1e3:.1f}ms vs "
                  f"plotë {self.total_full_t * 1e3:.1f}ms -> "
                  f"{self.total_full_t / max(self.total_inc_t, 1e-9):.1f}x më shpejt "
                  f"({self.total_affected} misione të riplanifikuara)")
        print(f"Plani final: {len(self.plan)} planifikuar, "
              f"{len(self.failed)} dështuar")
        bad = [v for row in self.rows for v in row[9]]
        print("Kontrolli i korrektësisë:",
              "0 shkelje" if not bad else "; ".join(bad))


if __name__ == "__main__":
    size = sys.argv[1] if len(sys.argv) > 1 else "small"
    Simulation(size).run()