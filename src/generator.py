import math
import random
from models import Planet, Route, Spacecraft, Mission, Facility, RESOURCES

# Sa konsumon 1000 banorë në ditë (vlera realiste sipas llojit të burimit)
PER_CAPITA = {
    "food": 0.5, "water": 1.0, "energy": 0.8, "fuel": 0.2,
    "medicine": 0.05, "minerals": 0.1, "materials": 0.15,
}

# Llojet e anijeve: (emri, kapaciteti, karburanti, shpejtësia, kosto operimi, aftësitë)
SHIP_TYPES = [
    ("scout",  (200, 350),  (1500, 2500), (12, 15), (1, 3),  ("cargo", "medical", "recon")),
    ("cargo",  (400, 700),  (2500, 4000), (8, 12),  (3, 6),  ("cargo", "medical")),
    ("heavy",  (700, 1000), (4000, 6000), (5, 8),   (6, 10), ("cargo", "heavy")),
]

FACILITY_TYPES = [
    # (emri, kosto, koha e ndërtimit, vlera strategjike)
    ("Farm",             (150, 300),  (10, 20), (80, 200)),
    ("Hospital",         (300, 600),  (20, 35), (150, 350)),
    ("Factory",          (400, 800),  (25, 45), (200, 400)),
    ("Energy Plant",     (500, 900),  (30, 50), (250, 450)),
    ("Defense System",   (600, 1000), (30, 50), (150, 500)),
    ("Research Station", (350, 700),  (25, 40), (120, 380)),
    ("Spaceport",        (700, 1000), (40, 60), (300, 500)),
    ("Mining Facility",  (250, 500),  (15, 30), (100, 250)),
]


def _facility_impacts(name, rng):
    """Gjeneron impaktet reale të infrastrukturës mbi planetin ku ndërtohet."""
    res_imp = {}
    pop_imp = 0.0
    energy_imp = 0.0
    def_imp = 0
    stor_imp = 0.0
    tech_imp = 0

    if name == "Farm":
        res_imp = {"food": rng.uniform(80, 200), "water": rng.uniform(30, 80)}
        energy_imp = -rng.uniform(10, 25)
    elif name == "Hospital":
        res_imp = {"medicine": rng.uniform(15, 40)}
        pop_imp = rng.uniform(0.02, 0.06)
        energy_imp = -rng.uniform(15, 30)
    elif name == "Factory":
        res_imp = {"materials": rng.uniform(50, 120)}
        energy_imp = -rng.uniform(25, 50)
    elif name == "Energy Plant":
        res_imp = {"energy": rng.uniform(120, 280), "fuel": rng.uniform(20, 60)}
        energy_imp = res_imp["energy"]
    elif name == "Defense System":
        def_imp = rng.randint(2, 4)
        energy_imp = -rng.uniform(20, 40)
    elif name == "Research Station":
        tech_imp = rng.randint(1, 2)
        energy_imp = -rng.uniform(20, 45)
    elif name == "Spaceport":
        stor_imp = rng.uniform(5000, 15000)
        res_imp = {"fuel": rng.uniform(30, 70)}
        energy_imp = -rng.uniform(20, 40)
    elif name == "Mining Facility":
        res_imp = {"minerals": rng.uniform(50, 140), "materials": rng.uniform(30, 80)}
        energy_imp = -rng.uniform(15, 35)

    return res_imp, pop_imp, energy_imp, def_imp, stor_imp, tech_imp


def generate_galaxy(num_planets, num_routes, num_missions, num_ships, seed=42):
    """Krijon një galaktikë realiste. Me të njëjtin seed del gjithmonë e njëjta."""
    rng = random.Random(seed)

    # 1. Planetët, kolonitë dhe stacionet hapësinore
    planets = []
    for i in range(num_planets):
        kind = rng.choices(["planet", "colony", "station"], weights=[60, 25, 15])[0]
        if kind == "station":
            pop = int(math.exp(rng.uniform(math.log(500), math.log(50_000))))
        elif kind == "colony":
            pop = int(math.exp(rng.uniform(math.log(1000), math.log(150_000))))
        else:
            pop = int(math.exp(rng.uniform(math.log(5000), math.log(1_000_000))))

        consumption = {r: pop / 1000 * PER_CAPITA[r] * rng.uniform(0.8, 1.2)
                       for r in RESOURCES}
        specialties = rng.sample(RESOURCES, 2)
        production = {}
        for r in RESOURCES:
            if r in specialties:
                production[r] = consumption[r] * rng.uniform(1.5, 3.0)
            else:
                production[r] = consumption[r] * rng.uniform(0.6, 1.1)

        # 15% e vendeve kanë deficit real në një burim (që të provohet parashikimi)
        if rng.random() < 0.15:
            r = rng.choice(RESOURCES)
            production[r] = consumption[r] * rng.uniform(0.3, 0.7)

        stock = {r: consumption[r] * rng.uniform(20, 120) for r in RESOURCES}
        storage_mult = 2.5 if kind == "station" else 1.5
        planets.append(Planet(
            id=i,
            x=rng.uniform(0, 1000),
            y=rng.uniform(0, 1000),
            population=pop,
            production=production,
            consumption=consumption,
            stock=stock,
            storage_capacity=max(stock.values()) * storage_mult,
            tech_level=rng.randint(1, 10),
            defense=rng.randint(1, 10),
            importance=min(1.0, 0.1 + pop / 1_000_000 * 0.6 + rng.uniform(0, 0.3)),
            kind=kind,
        ))

    # 2. Rrugët (zinxhir + wormhole-e + rrugë të rastësishme)
    routes = []
    seen = set()

    def add_route(a, b, wormhole=False):
        if a == b or (a, b) in seen:
            return
        seen.add((a, b))
        pa, pb = planets[a], planets[b]
        dist = math.hypot(pa.x - pb.x, pa.y - pb.y)
        if wormhole:
            tf = 0.1
            tt = dist * tf / rng.uniform(8, 14)
            fuel = dist * 0.2
            risk = rng.uniform(0.15, 0.35)
            rel = rng.uniform(0.85, 0.95)
        else:
            tf = 1.0
            tt = dist / rng.uniform(8, 14)
            fuel = dist * rng.uniform(0.5, 1.5)
            risk = min(0.5, 0.02 + dist / 5000 + rng.uniform(0, 0.1))
            rel = rng.uniform(0.90, 0.999)
        routes.append(Route(
            source=a, target=b,
            distance=dist,
            travel_time=tt,
            fuel_cost=fuel,
            risk=risk,
            capacity=rng.uniform(200, 1000),
            reliability=rel,
            time_factor=tf,
            wormhole=wormhole,
            travel_time_std=tt * rng.uniform(0.10, 0.25),
        ))

    for i in range(num_planets - 1):
        add_route(i, i + 1)
        add_route(i + 1, i)

    # Rreth 2% e rrugëve janë wormhole (10x më të shpejta, por me rrezik më të lartë)
    wormhole_goal = min(num_routes, len(routes) + max(2, num_routes // 50))
    tries = 0
    while len(routes) < wormhole_goal and tries < num_planets * 5:
        a, b = rng.randrange(num_planets), rng.randrange(num_planets)
        add_route(a, b, wormhole=True)
        if len(routes) < wormhole_goal:
            add_route(b, a, wormhole=True)
        tries += 1

    while len(routes) < num_routes:
        add_route(rng.randrange(num_planets), rng.randrange(num_planets))

    # 3. Anijet (3 lloje me aftësi të ndryshme)
    ships = []
    for i in range(num_ships):
        stype, cap, fuel, speed, cost, caps = rng.choice(SHIP_TYPES)
        fuel_cap = rng.uniform(*fuel)
        ships.append(Spacecraft(
            id=i,
            location=rng.randrange(num_planets),
            cargo_capacity=rng.uniform(*cap),
            fuel_capacity=fuel_cap,
            fuel=fuel_cap,
            speed=rng.uniform(*speed),
            reliability=rng.uniform(0.92, 0.999),
            operating_cost=rng.uniform(*cost),
            ship_type=stype,
            capabilities=caps,
        ))

    # 4. Misionet
    missions = []
    for i in range(num_missions):
        a = rng.randrange(num_planets)
        b = rng.randrange(num_planets)
        while b == a:
            b = rng.randrange(num_planets)
        pa, pb = planets[a], planets[b]
        dist = math.hypot(pa.x - pb.x, pa.y - pb.y)
        priority = rng.choices([1, 2, 3, 4, 5], weights=[5, 15, 30, 30, 20])[0]
        cargo = "medicine" if priority == 1 and rng.random() < 0.6 else rng.choice(RESOURCES)
        slack = rng.uniform(2, 4) if priority == 1 else rng.uniform(4, 12)
        amount = rng.uniform(50, 600) if priority > 1 else rng.uniform(50, 300)
        if cargo == "medicine" and priority == 1:
            req_cap = "medical"
        elif amount > 650:
            req_cap = "heavy"
        else:
            req_cap = "cargo"
        missions.append(Mission(
            id=i, origin=a, destination=b,
            cargo_type=cargo,
            cargo_amount=amount,
            deadline=(dist / 10 + 20) * slack,
            priority=priority,
            importance=min(1.0, rng.uniform(0.1, 0.7) + (6 - priority) * 0.06),
            required_capability=req_cap,
        ))

    # 5. Infrastruktura (e lidhur me planetët dhe me impakte reale)
    facilities = []
    fid = 0
    rounds = max(5, min(20, num_planets // 50))
    for _ in range(rounds):
        for name, cost, btime, value in FACILITY_TYPES:
            res_imp, pop_imp, energy_imp, def_imp, stor_imp, tech_imp = _facility_impacts(name, rng)
            facilities.append(Facility(
                id=fid,
                name=name,
                cost=rng.uniform(*cost),
                build_time=rng.uniform(*btime),
                value=rng.uniform(*value),
                planet_id=rng.randrange(num_planets),
                resource_impact=res_imp,
                population_impact=pop_imp,
                energy_impact=energy_imp,
                defense_impact=def_imp,
                storage_impact=stor_imp,
                tech_impact=tech_imp,
            ))
            fid += 1

    return planets, routes, ships, missions, facilities


SIZES = {
    "small":   (100, 500, 50, 20),
    "medium":  (1000, 10000, 500, 100),
    "large":   (10000, 100000, 5000, 500),
    "extreme": (100000, 1000000, 50000, 2000),
}