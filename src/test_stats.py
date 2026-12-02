import time
import tracemalloc
from generator import generate_galaxy
from graph import Graph
from prediction import predict_shortages, shortages_to_missions
from scheduler import greedy_schedule
from stats import plan_statistics

tracemalloc.start()
t0 = time.time()

planets, routes, ships, missions, facilities = generate_galaxy(100, 500, 50, 20)
g = Graph(planets, routes)
shortages = predict_shortages(planets, horizon=120)
proactive = shortages_to_missions(shortages, planets)[:200]
all_missions = missions + proactive

plan, failed = greedy_schedule(g, ships, all_missions)
stats = plan_statistics(g, plan, all_missions)

current, peak = tracemalloc.get_traced_memory()
total = time.time() - t0

print("=== STATISTIKAT ===")
print("Mungesa të parashikuara:", len(shortages))
print("Misione gjithsej:", len(all_missions))
print("Misione të kryera:", stats["misione_te_kryera"])
print("Misione të dështuara:", len(failed))
print("Distanca totale:", stats["distanca_totale"])
print("Karburanti total:", stats["karburanti_total"])
print("Rreziku total:", stats["rreziku_total"])
print("Burime të dorëzuara:", stats["burime_te_dorezuara"])
print("Nyje të eksploruara:", g.nodes_explored)
print(f"Koha totale: {total:.2f}s")
print(f"Memoria maksimale: {peak / 1024 / 1024:.1f} MB")

CRITICAL = ("food", "water", "medicine")

# Kategoritë e infrastrukturës për termat e CivilizationScore
CATEGORY = {
    "Farm": "economic", "Factory": "economic", "Energy Plant": "economic",
    "Mining Facility": "economic",
    "Research Station": "scientific",
    "Spaceport": "territorial", "Defense System": "territorial",
    "Hospital": "population",
}


def population_survival(planets, plan, missions, horizon=120):
    """Përqindja e popullsisë që nuk mbetet pa burim kritik (ushqim, ujë, ilaçe).
    Një planet 'rrezikohet' nëse mungesa e parashikuar e një burimi kritik nuk
    mbulohet nga misionet e kryera drejt tij. Kthen (përqindja, planetë në rrezik)."""
    by_id = {m.id: m for m in missions}
    delivered = {}
    for mid, sid, start, arrive, path, cost in plan:
        m = by_id[mid]
        key = (m.destination, m.cargo_type)
        delivered[key] = delivered.get(key, 0.0) + m.cargo_amount
    at_risk = set()
    for p in planets:
        for res in CRITICAL:
            net = p.production[res] - p.consumption[res]
            if net >= 0 or p.stock[res] / (-net) > horizon:
                continue
            need = (-net) * horizon - p.stock[res]
            if delivered.get((p.id, res), 0.0) < need - 1e-9:
                at_risk.add(p.id)
    total = sum(p.population for p in planets) or 1
    lost = sum(planets[i].population for i in at_risk)
    return 100.0 * (1 - lost / total), len(at_risk)


def resource_waste(planets, shipments, horizon=120):
    """Teprica që tejkalon magazinimin brenda horizontit dhe nuk dërgohet askund.
    waste = SUM max(0, stock + net*horizon - storage - dërguar nga ky planet)."""
    sent = {}
    for res, donor, receiver, qty in shipments:
        sent[(donor, res)] = sent.get((donor, res), 0.0) + qty
    waste = 0.0
    for p in planets:
        for res in p.production:
            net = p.production[res] - p.consumption[res]
            if net <= 0:
                continue
            overflow = p.stock[res] + net * horizon - p.storage_capacity
            waste += max(0.0, overflow - sent.get((p.id, res), 0.0))
    return waste


def infrastructure_scores(chosen):
    """Vlera e infrastrukturës e ndarë sipas kategorisë (vlera / 100)."""
    out = {"economic": 0.0, "scientific": 0.0, "territorial": 0.0, "population": 0.0}
    for f in chosen:
        out[CATEGORY[f.name]] += f.value / 100
    return out