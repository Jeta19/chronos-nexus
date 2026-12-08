import sys
import time
from collections import Counter

from generator import generate_galaxy, SIZES
from io_data import load_galaxy, save_plan
from graph import Graph
from prediction import predict_shortages, shipments_to_missions
from meta import MetaOptimizer
from scheduler import SCHED_STATS, reset_scheduler_stats
from stats import (plan_statistics, population_survival, resource_waste,
                   infrastructure_scores)
from event_input import load_events, apply_event


def peak_memory_mb():
    """Memoria maksimale e procesit në MB (punon në Windows, Linux, macOS)."""
    try:
        import resource                       # Linux / macOS
        v = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return v / 1024.0 if sys.platform != "darwin" else v / 1024.0 / 1024.0
    except ImportError:
        pass
    try:                                      # Windows (pa paketa shtesë)
        import ctypes
        from ctypes import wintypes

        class PMC(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("PageFaultCount", wintypes.DWORD),
                        ("PeakWorkingSetSize", ctypes.c_size_t),
                        ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t),
                        ("PeakPagefileUsage", ctypes.c_size_t)]

        pmc = PMC()
        pmc.cb = ctypes.sizeof(PMC)
        k32 = ctypes.windll.kernel32
        k32.GetCurrentProcess.restype = wintypes.HANDLE
        ctypes.windll.psapi.GetProcessMemoryInfo.argtypes = [
            wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
        ok = ctypes.windll.psapi.GetProcessMemoryInfo(
            k32.GetCurrentProcess(), ctypes.byref(pmc), pmc.cb)
        return pmc.PeakWorkingSetSize / 1024.0 / 1024.0 if ok else 0.0
    except Exception:
        return 0.0


def main(size="small", time_budget=30.0, mem_budget_mb=512.0, events_file=None):
    t0 = time.time()
    reset_scheduler_stats()

    if size.endswith(".json"):
        planets, routes, ships, missions, facilities = load_galaxy(size)
    else:
        planets, routes, ships, missions, facilities = generate_galaxy(*SIZES[size])
    p, s = len(planets), len(ships)
    g = Graph(planets, routes)
    meta = MetaOptimizer()

    # 1. Parashikimi
    shortages = predict_shortages(planets, horizon=120)
    next_mission_id = (max(mm.id for mm in missions) + 1) if missions else 0
    total_need = sum(n for _, _, _, n in shortages) or 1.0

    # 2. Shpërndarja e burimeve (Min-Cost Flow)
    transport, unmet = meta.allocate(planets)
    shipped = sum(q for _, _, _, q in meta.shipments)
    proactive = shipments_to_missions(
        meta.shipments, planets, shortages, next_id=next_mission_id)
    all_missions = missions + proactive

    # 3. Skedulimi
    # Buxheti i skedulimit = buxheti total minus kohën e shpenzuar deri tani,
    # minus 10% rezervë për re-planning dhe statistika.
    sched_budget = max(1.0, time_budget - (time.time() - t0) - 0.1 * time_budget)
    plan, failed = meta.schedule(g, ships, all_missions, time_budget=sched_budget)

    # 4. Infrastruktura
    infra_value, infra_cost, chosen = meta.infrastructure(facilities, 5000)
    infra = infrastructure_scores(chosen)

    # 5. Ngjarje dinamike: nga skedari, ose dy ngjarje demonstruese
    if events_file:
        queue = load_events(events_file)
    else:
        queue = []
        edges = Counter()
        for e in plan:
            for a, b in zip(e[4], e[4][1:]):
                edges[(a, b)] += 1
        if edges:
            queue.append({"time": 0, "type": "route_blocked",
                          "target": list(edges.most_common(1)[0][0])})
    decisions = []

    def handle(ev):
        nonlocal plan, failed
        plan, failed, decision = apply_event(
            ev, g, planets, ships, all_missions, plan, failed, queue)
        decisions.append(decision)

    while queue:
        handle(queue.pop(0))
    if not events_file and plan:
        # anija me më shumë misione, e zgjedhur pas ngjarjes së parë
        handle({"time": 0, "type": "ship_destroyed",
                "target": Counter(e[1] for e in plan).most_common(1)[0][0]})
    replan_times = [d["koha_replan_ms"] / 1000 for d in decisions]

    # 6. Statistikat (failed rillogaritet nga plani që të mos ketë dublime)
    planned_ids = {e[0] for e in plan}
    failed = [mm.id for mm in all_missions if mm.id not in planned_ids]
    stats = plan_statistics(g, plan, all_missions)
    survival, at_risk = population_survival(planets, plan, all_missions)
    waste = resource_waste(planets, meta.shipments)
    need = {(pid, res): n for _, pid, res, n in shortages}
    by_id = {mm.id: mm for mm in all_missions}
    got = {}
    for e in plan:
        mm = by_id[e[0]]
        key = (mm.destination, mm.cargo_type)
        if key in need:
            got[key] = got.get(key, 0.0) + mm.cargo_amount
    covered = sum(min(q, need[k]) for k, q in got.items())
    produced = sum(sum(pl.production.values()) for pl in planets) * 120
    waste_pct = 100 * waste / (produced or 1.0)
    total_time = time.time() - t0
    peak_mb = peak_memory_mb()
    time_ok = total_time <= time_budget
    mem_ok = peak_mb <= mem_budget_mb

    evaluated, possible = SCHED_STATS["evaluated"], SCHED_STATS["possible"]
    reduction = 100 * (1 - evaluated / possible) if possible else 0.0
    dp_states = len(facilities) * (5000 // 10 + 1)
    delivered_total = sum(stats["burime_te_dorezuara"].values())
    avg_replan = sum(replan_times) / max(1, len(replan_times))

    # CivilizationScore (shih README, seksioni 4)
    mission_success = 100 * len(plan) / max(1, len(all_missions))
    resource_security = 100 * covered / total_need
    population_term = survival + infra["population"]
    score = (mission_success + resource_security + population_term
             + infra["economic"] + infra["scientific"] + infra["territorial"]
             - transport / 10000            # kosto transporti
             - stats["rreziku_total"] / 10  # rrezik
             - waste_pct                    # humbje (waste), në % të prodhimit
             - stats["karburanti_total"] / 10000   # energji (karburant)
             - total_time / 100)            # kosto llogaritëse (sekonda)

    save_plan("plan.json", plan, failed, chosen, shortages,
              meta.shipments, decisions, round(score, 1))
    p = len(planets)                          # mund të ketë koloni të reja
    print(f"=== CHRONOS NEXUS ({size}) ===")
    print(f"Planetë: {p}, rrugë: {len(routes)}, misione: {len(all_missions)}, anije: {s}")
    print()
    print("-- Parashikimi dhe burimet --")
    print(f"Mungesa të parashikuara: {len(shortages)}")
    print(f"Burime të dërguara (Min-Cost Flow): {shipped:.1f} nga {total_need:.1f} të nevojshme")
    print(f"Mungesa e paplotësuar në plan (flow): {unmet:.1f}")
    print(f"Mungesa të mbuluara nga anijet: {covered:.1f} ({100 * covered / total_need:.1f}%)")
    print(f"Humbje (waste): {waste:.0f} njësi ({waste_pct:.1f}% e prodhimit)")
    print(f"Burime të dorëzuara nga misionet: {delivered_total:.1f}")
    print(f"Popullsia e mbijetuar: {survival:.1f}% ({at_risk} planetë në rrezik)")
    print()
    print("-- Misionet --")
    print(f"Misione të kryera: {len(plan)}, të dështuara: {len(failed)}")
    print(f"Distanca: {stats['distanca_totale']}, karburanti: {stats['karburanti_total']}, "
          f"rreziku: {stats['rreziku_total']}")
    print(f"Kosto transporti (flow): {transport:.1f}")
    print()
    print("-- Infrastruktura --")
    print(f"{len(chosen)} objekte, vlera {infra_value:.1f}, kosto {infra_cost:.1f}")
    print("  " + ", ".join(f"{k}={v:.1f}" for k, v in infra.items()))
    print()
    print("-- Ngjarje dhe re-planning --")
    print(f"Ngjarje të trajtuara: {len(replan_times)}, "
          f"koha mesatare re-planning: {avg_replan:.3f}s")
    for d in decisions[:20]:
        print(f"  t={d['koha']} {d['lloji']} {d['objekti']}: {d['statusi']}, "
              f"prekur={len(d['misione_te_prekura'])}, "
              f"anuluar={len(d['te_anuluara'])}, shtuar={len(d['te_shtuara'])}")
    print()
    print("-- Kërkimi --")
    print(f"Nyje të eksploruara në graf: {g.nodes_explored}")
    print(f"Kandidatë anije-mision të vlerësuar: {evaluated} nga {possible} të mundshëm")
    print(f"Reduktimi i hapësirës së kërkimit (pruning): {reduction:.1f}%")
    print(f"Gjendje të Knapsack DP: {dp_states}")
    print(f"Gjendje gjithsej të eksploruara: "
          f"{g.nodes_explored + evaluated + dp_states}")
    print(f"Koha totale: {total_time:.2f}s, memoria maksimale: {peak_mb:.1f} MB")
    print(f"Buxheti: koha {total_time:.2f}s / {time_budget:.0f}s "
          f"({'OK' if time_ok else 'TEJKALUAR'}), "
          f"memoria {peak_mb:.1f} / {mem_budget_mb:.0f} MB "
          f"({'OK' if mem_ok else 'TEJKALUAR'})")
    print()
    print("Vendimet e Meta-Optimizer:")
    for comp, choice, reason in meta.log:
        print(f"  [{comp}] {choice} ({reason})")
    print(f"\nCIVILIZATION SCORE: {score:.1f}")
    print(f"  Mission Success={mission_success:.1f}  Resource Security={resource_security:.1f}  "
          f"Population={population_term:.1f}")
    print(f"  Economic={infra['economic']:.1f}  Scientific={infra['scientific']:.1f}  "
          f"Territorial={infra['territorial']:.1f}")
    print(f"  Zbritje: transport={transport / 10000:.1f}  rrezik={stats['rreziku_total'] / 10:.1f}  "
          f"waste={waste_pct:.1f}  energji={stats['karburanti_total'] / 10000:.1f}  "
          f"kohë={total_time / 100:.1f}")


if __name__ == "__main__":
    size = sys.argv[1] if len(sys.argv) > 1 else "small"
    tb = float(sys.argv[2]) if len(sys.argv) > 2 else 30.0
    mb = float(sys.argv[3]) if len(sys.argv) > 3 else 512.0
    main(size, tb, mb, sys.argv[4] if len(sys.argv) > 4 else None)