import math

CRITICAL = ("food", "water", "medicine")

# Kategoritë e infrastrukturës për termat e CivilizationScore
CATEGORY = {
    "Farm": "economic", "Factory": "economic", "Energy Plant": "economic",
    "Mining Facility": "economic",
    "Research Station": "scientific",
    "Spaceport": "territorial", "Defense System": "territorial",
    "Hospital": "population",
}


def plan_statistics(graph, plan, missions):
    """Llogarit statistikat e planit duke ndjekur çdo rrugë të zgjedhur.
    Përdor drejtpërdrejt graph.edge (pa e rindërtuar) dhe kthen edhe
    besueshmërinë mesatare gjeometrike për këmbë të planit."""
    by_id = {m.id: m for m in missions}
    edge = graph.edge

    distance = fuel = time_total = 0.0
    log_reliability = 0.0            # shuma e log(besueshmëri) për mesataren gjeometrike
    legs = 0
    zero_reliability = False
    risk_sum = 0.0
    delivered = {}

    for entry in plan:
        mid, sid, start, arrive, path, cost = entry
        m = by_id.get(mid)
        if m is None:
            continue
        delivered[m.cargo_type] = delivered.get(m.cargo_type, 0.0) + m.cargo_amount
        for a, b in zip(path, path[1:]):
            r = edge.get((a, b))
            if r is None:
                continue
            distance += r.distance
            fuel += r.fuel_cost
            time_total += r.travel_time
            risk_sum += r.risk
            legs += 1
            if r.reliability > 0.0:
                log_reliability += math.log(r.reliability)
            else:
                zero_reliability = True

    if legs == 0:
        reliability = 1.0
    elif zero_reliability:
        reliability = 0.0
    else:
        reliability = math.exp(log_reliability / legs)

    return {
        "misione_te_kryera": len(plan),
        "distanca_totale": round(distance, 1),
        "karburanti_total": round(fuel, 1),
        "koha_totale_udhetimit": round(time_total, 1),
        "rreziku_total": round(risk_sum, 2),
        "besueshmeria_mesatare": round(reliability, 4),
        "burime_te_dorezuara": {k: round(v, 1) for k, v in delivered.items()},
    }


def population_survival(planets, plan, missions, horizon=120):
    """Përqindja e popullsisë që nuk mbetet pa burim kritik (ushqim, ujë, ilaçe).
    Një planet 'rrezikohet' nëse mungesa e parashikuar e një burimi kritik nuk
    mbulohet nga misionet e kryera drejt tij. Kthen (përqindja, planetë në rrezik).
    Burimet që mungojnë në fjalorët e planetit trajtohen si zero."""
    by_id = {m.id: m for m in missions}

    delivered = {}
    for mid, sid, start, arrive, path, cost in plan:
        m = by_id.get(mid)
        if m is None:
            continue
        key = (m.destination, m.cargo_type)
        delivered[key] = delivered.get(key, 0.0) + m.cargo_amount

    total_pop = 0.0
    lost_pop = 0.0
    at_risk = set()

    for p in planets:
        total_pop += p.population
        for res in CRITICAL:
            net = p.production.get(res, 0.0) - p.consumption.get(res, 0.0)
            if net >= 0:
                continue
            stock = p.stock.get(res, 0.0)
            if stock / (-net) > horizon:
                continue
            need = (-net) * horizon - stock
            if delivered.get((p.id, res), 0.0) < need - 1e-9:
                at_risk.add(p.id)
                lost_pop += p.population
                break

    total = total_pop or 1.0
    return 100.0 * (1.0 - lost_pop / total), len(at_risk)


def resource_waste(planets, shipments, horizon=120):
    """Teprica që tejkalon magazinimin brenda horizontit dhe nuk dërgohet askund.
    waste = SUM max(0, stock + net*horizon - storage - dërguar nga ky planet).
    shipments pritet si (burimi, donatori, marrësi, sasia) — formati i meta.shipments."""
    sent = {}
    for res, donor, receiver, qty in shipments:
        sent[(donor, res)] = sent.get((donor, res), 0.0) + qty

    waste = 0.0
    for p in planets:
        for res, prod in p.production.items():
            net = prod - p.consumption.get(res, 0.0)
            if net <= 0:
                continue
            overflow = p.stock.get(res, 0.0) + net * horizon - p.storage_capacity
            waste += max(0.0, overflow - sent.get((p.id, res), 0.0))
    return waste


def infrastructure_scores(chosen):
    """Vlera e infrastrukturës e ndarë sipas kategorisë (vlera / 100)."""
    out = {"economic": 0.0, "scientific": 0.0, "territorial": 0.0, "population": 0.0}
    for f in chosen:
        cat = CATEGORY.get(f.name)
        if cat is not None:
            out[cat] += f.value / 100
    return out