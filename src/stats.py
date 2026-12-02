def plan_statistics(graph, plan, missions):
    """Llogarit statistikat e planit duke ndjekur çdo rrugë të zgjedhur."""
    by_id = {m.id: m for m in missions}
    edge = {}
    for u in range(graph.n):
        for r in graph.adj[u]:
            edge[(r.source, r.target)] = r

    distance = fuel = time_total = 0.0
    survive = 1.0                    # probabiliteti që të gjitha rrugët të mos dështojnë
    risk_sum = 0.0
    delivered = {}
    for mid, sid, start, arrive, path, cost in plan:
        m = by_id[mid]
        delivered[m.cargo_type] = delivered.get(m.cargo_type, 0.0) + m.cargo_amount
        for a, b in zip(path, path[1:]):
            r = edge[(a, b)]
            distance += r.distance
            fuel += r.fuel_cost
            time_total += r.travel_time
            risk_sum += r.risk
            survive *= r.reliability
    return {
        "misione_te_kryera": len(plan),
        "distanca_totale": round(distance, 1),
        "karburanti_total": round(fuel, 1),
        "koha_totale_udhetimit": round(time_total, 1),
        "rreziku_total": round(risk_sum, 2),
        "burime_te_dorezuara": {k: round(v, 1) for k, v in delivered.items()},
    }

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