import time
from scheduler import greedy_schedule, hybrid_schedule
from infrastructure import knapsack_dp, knapsack_branch_and_bound
from flow import allocate_mcf
from models import RESOURCES


class MetaOptimizer:
    """Zgjedh algoritmin sipas madhësisë së problemit.
    Çdo vendim ruhet në self.log për raport."""

    def __init__(self):
        self.log = []
        self.shipments = []

    def _note(self, component, choice, reason):
        self.log.append((component, choice, reason))

    def choose_top_k(self, n_missions):
        if n_missions <= 100:
            return 20
        if n_missions <= 1000:
            return 10
        return 5

    def schedule(self, graph, ships, missions, time_budget=10.0):
        n = len(missions)
        k = self.choose_top_k(n)
        if n <= 300:
            self._note("skedulimi", f"Hybrid (Greedy+SA+LS+Repair) me top_k={k}",
                       f"{n} misione, mjaftueshëm i vogël për metaheuristikë")
            plan, failed, *_ = hybrid_schedule(
                graph, ships, missions, top_k=k, time_budget=time_budget)
            return plan, failed
        self._note("skedulimi", f"Greedy me top_k={k}",
                   f"{n} misione, shumë i madh për metaheuristikë brenda buxhetit")
        return greedy_schedule(graph, ships, missions, top_k=k,
                               time_budget=time_budget)

    def infrastructure(self, facilities, budget, max_nodes=200000):
        """Knapsack: Branch and Bound është i saktë dhe zakonisht shumë i shpejtë
        (pruning me kufi nga relaksimi fraksional). Nëse arrin kufirin e nyjeve
        (zgjidhja mund të mos jetë optimale), kalojmë te Dynamic Programming."""
        v, c, ch, nodes = knapsack_branch_and_bound(facilities, budget, max_nodes)
        if nodes <= max_nodes:
            self._note("infrastruktura", "Branch and Bound",
                       f"{len(facilities)} objekte, {nodes} nyje (zgjidhje e saktë)")
            return v, c, ch
        self._note("infrastruktura", "Dynamic Programming",
                   f"B&B tejkaloi {max_nodes} nyje, kalojmë te DP")
        return knapsack_dp(facilities, budget)

    def allocate(self, planets, horizon=120):
        k = None if len(planets) <= 300 else 10
        self._note("shpërndarja", f"Min-Cost Flow me k={k}",
                   f"{len(planets)} planetë")
        total_tr = total_un = 0.0
        self.shipments = []          # (burimi, donori, marrësi, sasia)
        for res in RESOURCES:
            ship, tr, un, _ = allocate_mcf(planets, res, horizon=horizon, k=k)
            self.shipments += [(res, d, r, q) for d, r, q in ship]
            total_tr += tr
            total_un += un
        return total_tr, total_un