from models import Mission

CRITICAL_RES = {"food", "water", "medicine"}


def predict_shortages(planets, horizon=60, scheduled_deliveries=None):
    """Gjen çdo planet dhe burim që do të mbarojë brenda 'horizon' ditëve.
    Merr parasysh edhe dërgesat e planifikuara më parë nëse jepet 'scheduled_deliveries'.
    Kthen listë me (dite_deri_ne_mungese, planet_id, burimi, sasia_qe_mungon),
    e renditur nga më urgjentja."""
    scheduled = scheduled_deliveries or {}
    shortages = []
    for p in planets:
        for res in p.stock:
            if res not in p.production or res not in p.consumption:
                continue
            net = p.production[res] - p.consumption[res]   # ndryshimi ditor
            if net >= 0:
                continue                                    # nuk po pakësohet
            effective_stock = p.stock[res] + scheduled.get((p.id, res), 0.0)
            days_left = effective_stock / (-net)
            if days_left <= horizon:
                needed = (-net) * horizon - effective_stock
                if needed > 1e-6:
                    shortages.append((days_left, p.id, res, needed))
    shortages.sort()                                        # më urgjentet së pari
    return shortages


def _required_cap(res, chunk, days_left):
    if res == "medicine" and days_left < 15:
        return "medical"
    if chunk > 650:
        return "heavy"
    return "cargo"


def shortages_to_missions(shortages, planets, next_id=10000, lead_time=10, max_chunk=600):
    """Kthen mungesat e parashikuara në misione dërgese (duke ruajtur gjendjen e tepricave të donorëve)."""
    surplus = {}
    avail = {}
    for p in planets:
        for res in p.production:
            if res in p.consumption:
                net = p.production[res] - p.consumption[res]
                if net > 0:
                    surplus.setdefault(res, []).append(p)
                    avail[(p.id, res)] = net * 120.0

    missions = []
    for days_left, pid, res, needed in shortages:
        target = planets[pid]
        donors = surplus.get(res, [])
        if not donors:
            continue
        rem = needed
        near_donors = sorted(
            donors,
            key=lambda d: (d.x - target.x) ** 2 + (d.y - target.y) ** 2,
        )
        for donor in near_donors:
            if rem <= 1.0:
                break
            d_avail = avail.get((donor.id, res), 0.0)
            if d_avail <= 1e-9:
                continue
            take = min(rem, d_avail)
            avail[(donor.id, res)] -= take
            rem -= take
            while take > 1.0:
                chunk = min(take, max_chunk)
                missions.append(Mission(
                    id=next_id,
                    origin=donor.id,
                    destination=pid,
                    cargo_type=res,
                    cargo_amount=chunk,
                    deadline=max(20.0, (days_left - lead_time) * 10),
                    priority=1 if (days_left < 15 or res in CRITICAL_RES) else 2,
                    importance=target.importance,
                    required_capability=_required_cap(res, chunk, days_left),
                ))
                next_id += 1
                take -= chunk
    return missions


def shipments_to_missions(shipments, planets, shortages, next_id=10000,
                          lead_time=10, max_chunk=600, max_missions=None):
    """Kthen dërgesat optimale të Min-Cost Flow (res, donor, receiver, qty)
    në misione konkrete për anijet, duke i renditur sipas urgjencës dhe duke
    i ndarë ngarkesat në pako <= max_chunk."""
    urgency_map = {}
    for days_left, pid, res, _ in shortages:
        key = (pid, res)
        if key not in urgency_map or days_left < urgency_map[key]:
            urgency_map[key] = days_left

    def sort_key(sh):
        res, _, receiver_id, _ = sh
        days = urgency_map.get((receiver_id, res), 999.0)
        crit_boost = 0 if res in CRITICAL_RES else 1
        return (crit_boost, days)

    ordered = sorted(shipments, key=sort_key)

    missions = []
    for res, donor_id, receiver_id, qty in ordered:
        days_left = urgency_map.get((receiver_id, res), 60.0)
        target = planets[receiver_id]
        rem = qty
        while rem > 1.0:
            if max_missions is not None and len(missions) >= max_missions:
                return missions
            chunk = min(rem, max_chunk)
            missions.append(Mission(
                id=next_id,
                origin=donor_id,
                destination=receiver_id,
                cargo_type=res,
                cargo_amount=chunk,
                deadline=max(20.0, (days_left - lead_time) * 10),
                priority=1 if (days_left < 15 or res in CRITICAL_RES) else 2,
                importance=target.importance,
                required_capability=_required_cap(res, chunk, days_left),
            ))
            next_id += 1
            rem -= chunk
    return missions