import json
from dataclasses import asdict
from models import Planet, Route, Spacecraft, Mission, Facility

TYPES = {"planets": Planet, "routes": Route, "ships": Spacecraft,
         "missions": Mission, "facilities": Facility}


def save_galaxy(path, planets, routes, ships, missions, facilities):
    data = dict(zip(TYPES, (planets, routes, ships, missions, facilities)))
    with open(path, "w", encoding="utf-8") as f:
        json.dump({k: [asdict(x) for x in v] for k, v in data.items()}, f)


def load_galaxy(path):
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    out = {k: [cls(**d) for d in data[k]] for k, cls in TYPES.items()}
    for s in out["ships"]:
        s.capabilities = tuple(s.capabilities)
    assert all(p.id == i for i, p in enumerate(out["planets"])), "id duhet 0..n-1"
    return tuple(out[k] for k in TYPES)


def save_plan(path, plan, failed, chosen, shortages, shipments=(),
              replans=(), score=None):
    with open(path, "w", encoding="utf-8") as f:
        json.dump({
            "score": score,
            "shperndarja": [{"burimi": r, "nga": a, "te": b, "sasia": round(q, 1)}
                            for r, a, b, q in shipments],
            "riplanifikimet": list(replans),
            "misionet": [{"mision": m, "anija": s, "nisja": round(a, 2),
                          "mberritja": round(b, 2), "rruga": p, "kosto": round(c, 2)}
                         for m, s, a, b, p, c in plan],
            "te_deshtuara": failed,
            "infrastruktura": [{"id": x.id, "emri": x.name, "planeti": x.planet_id,
                                "kosto": round(x.cost, 1)} for x in chosen],
            "mungesat": [{"dite": round(d, 1), "planeti": p, "burimi": r,
                          "sasia": round(q, 1)} for d, p, r, q in shortages],
        }, f, ensure_ascii=False, indent=1)