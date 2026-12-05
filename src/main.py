import sys
import time
import tracemalloc
from collections import Counter

from generator import generate_galaxy, SIZES
from graph import Graph
from prediction import predict_shortages, shortages_to_missions
from meta import MetaOptimizer
from scheduler import SCHED_STATS, reset_scheduler_stats
from stats import (plan_statistics, population_survival, resource_waste,
                   infrastructure_scores)
from events import block_route, affected_by_route, affected_by_ship, replan


def main(size="small"):
    p, r, m, s = SIZES[size]
    tracemalloc.start()
    t0 = time.time()
    reset_scheduler_stats()

    planets, routes, ships, missions, facilities = generate_galaxy(p, r, m, s)
    g = Graph(planets, routes)
    meta = MetaOptimizer()

    # 1. Parashikimi
    shortages = predict_shortages(planets, horizon=120)
    next_mission_id = (max(mm.id for mm in missions) + 1) if missions else 0
    proactive = shortages_to_missions(
        shortages[:200], planets, next_id=next_mission_id, max_missions=200)
    all_missions = missions + proactive
    total_need = sum(n for _, _, _, n in shortages) or 1.0

    # 2. Shpërndarja e burimeve (Min-Cost Flow)
    transport, unmet = meta.allocate(planets)
    shipped = sum(q for _, _, _, q in meta.shipments)

    # 3. Skedulimi
    plan, failed = meta.schedule(g, ships, all_missions)

    # 4. Infrastruktura
    infra_value, infra_cost, chosen = meta.infrastructure(facilities, 5000)
    infra = infrastructure_scores(chosen)

    # 5. Ngjarje dinamike
    replan_times = []
    edges = Counter()
    for e in plan:
        for a, b in zip(e[4], e[4][1:]):
            edges[(a, b)] += 1
    if edges:
        (u, v), _ = edges.most_common(1)[0]
        block_route(g, u, v)
        aff = affected_by_route(plan, u, v)
        t = time.time()
        plan, failed = replan(g, ships, all_missions, plan, failed, aff)
        replan_times.append(time.time() - t)
    if plan:
        sid = Counter(e[1] for e in plan).most_common(1)[0][0]
        for sh in ships:
            if sh.id == sid:
                sh.alive = False
                break
        aff = affected_by_ship(plan, sid)
        t = time.time()
        plan, failed = replan(g, ships, all_missions, plan, failed, aff)
        replan_times.append(time.time() - t)

    # 6. Statistikat (failed rillogaritet nga plani që të mos ketë dublime)
    planned_ids = {e[0] for e in plan}
    failed = [mm.id for mm in all_missions if mm.id not in planned_ids]
    stats = plan_statistics(g, plan, all_missions)
    survival, at_risk = population_survival(planets, plan, all_missions)
    waste = resource_waste(planets, meta.shipments)
    produced = sum(sum(pl.production.values()) for pl in planets) * 120
    waste_pct = 100 * waste / produced
    _, peak = tracemalloc.get_traced_memory()
    total_time = time.time() - t0

    evaluated, possible = SCHED_STATS["evaluated"], SCHED_STATS["possible"]
    reduction = 100 * (1 - evaluated / possible) if possible else 0.0
    dp_states = len(facilities) * (5000 // 10 + 1)
    delivered_total = sum(stats["burime_te_dorezuara"].values())
    avg_replan = sum(replan_times) / max(1, len(replan_times))

    # CivilizationScore (shih README, seksioni 4)
    mission_success = 100 * len(plan) / max(1, len(all_missions))
    resource_security = 100 * (1 - min(1.0, unmet / total_need))
    population_term = survival + infra["population"]
    score = (mission_success + resource_security + population_term
             + infra["economic"] + infra["scientific"] + infra["territorial"]
             - transport / 10000            # kosto transporti
             - stats["rreziku_total"] / 10  # rrezik
             - waste_pct                    # humbje (waste), në % të prodhimit
             - stats["karburanti_total"] / 10000   # energji (karburant)
             - total_time / 100)            # kosto llogaritëse (sekonda)

    print(f"=== CHRONOS NEXUS ({size}) ===")
    print(f"Planetë: {p}, rrugë: {len(routes)}, misione: {len(all_missions)}, anije: {s}")
    print()
    print("-- Parashikimi dhe burimet --")
    print(f"Mungesa të parashikuara: {len(shortages)}")
    print(f"Burime të dërguara (Min-Cost Flow): {shipped:.1f} nga {total_need:.1f} të nevojshme")
    print(f"Mungesa e paplotësuar: {unmet:.1f}")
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
    print()
    print("-- Kërkimi --")
    print(f"Nyje të eksploruara në graf: {g.nodes_explored}")
    print(f"Kandidatë anije-mision të vlerësuar: {evaluated} nga {possible} të mundshëm")
    print(f"Reduktimi i hapësirës së kërkimit (pruning): {reduction:.1f}%")
    print(f"Gjendje të Knapsack DP: {dp_states}")
    print(f"Gjendje gjithsej të eksploruara: "
          f"{g.nodes_explored + evaluated + dp_states}")
    print(f"Koha totale: {total_time:.2f}s, memoria maksimale: {peak / 1024 / 1024:.1f} MB")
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
    main(sys.argv[1] if len(sys.argv) > 1 else "small")