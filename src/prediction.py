from models import Mission


def predict_shortages(planets, horizon=60):
    """Gjen çdo planet dhe burim që do të mbarojë brenda 'horizon' ditëve.

    Kthen listë me (dite_deri_ne_mungese, planet_id, burimi, sasia_qe_mungon),
    e renditur nga më urgjentja.
    """
    shortages = []
    for p in planets:
        for res in p.stock:
            if res not in p.production or res not in p.consumption:
                continue
            net = p.production[res] - p.consumption[res]   # ndryshimi ditor
            if net >= 0:
                continue                                    # nuk po pakësohet
            days_left = p.stock[res] / (-net)
            if days_left <= horizon:
                needed = (-net) * horizon - p.stock[res]    # sa duhet për horizontin
                shortages.append((days_left, p.id, res, needed))
    shortages.sort()                                        # më urgjentet së pari
    return shortages


def shortages_to_missions(shortages, planets, next_id=10000, lead_time=10):
    """Kthen mungesat e parashikuara në misione dërgese.
    Burimi merret nga planeti më i afërt që ka teprica të këtij burimi."""
    surplus = {}
    for p in planets:
        for res in p.production:
            if res in p.consumption and p.production[res] > p.consumption[res]:
                surplus.setdefault(res, []).append(p)

    missions = []
    for days_left, pid, res, needed in shortages:
        target = planets[pid]
        donors = surplus.get(res, [])
        if not donors:
            continue
        donor = min(donors, key=lambda d: (d.x - target.x) ** 2 + (d.y - target.y) ** 2)
        missions.append(Mission(
            id=next_id, origin=donor.id, destination=pid,
            cargo_type=res, cargo_amount=min(needed, 800),
            deadline=max(20.0, (days_left - lead_time) * 10),
            priority=1 if days_left < 15 else 2,
            importance=target.importance,
        ))
        next_id += 1
    return missions


def shipments_to_missions(shipments, planets, shortages, next_id=10000,
                          lead_time=10, max_chunk=600):
    """Kthen dërgesat optimale të Min-Cost Flow (res, donor, receiver, qty)
    në misione konkrete për anijet, duke i ndarë sasitë e mëdha në pako <= max_chunk."""
    urgency_map = {}
    for days_left, pid, res, _ in shortages:
        key = (pid, res)
        if key not in urgency_map or days_left < urgency_map[key]:
            urgency_map[key] = days_left

    ordered = sorted(
        shipments,
        key=lambda sh: urgency_map.get((sh[2], sh[0]), 999.0),
    )

    missions = []
    for res, donor_id, receiver_id, qty in ordered:
        days_left = urgency_map.get((receiver_id, res), 60.0)
        target = planets[receiver_id]
        rem = qty
        while rem > 1.0:
            chunk = min(rem, max_chunk)
            missions.append(Mission(
                id=next_id, origin=donor_id, destination=receiver_id,
                cargo_type=res, cargo_amount=chunk,
                deadline=max(20.0, (days_left - lead_time) * 10),
                priority=1 if days_left < 15 else 2,
                importance=target.importance,
            ))
            next_id += 1
            rem -= chunk
    return missions