from scheduler import greedy_schedule, hybrid_schedule
from infrastructure import knapsack_dp, knapsack_branch_and_bound
from flow import allocate_mcf
from models import RESOURCES

# Kosto e vlerësuar (sekonda) e një kalimi Greedy për çdo mision, e matur
# eksperimentalisht (small/medium/large). Hybrid kryen ~15 kalime të tilla.
GREEDY_SEC_PER_MISSION = 0.0005
HYBRID_PASSES = 15
SAFETY = 0.8          # përdorim maksimumi 80% të buxhetit për vlerësimin


class MetaOptimizer:
    """Zgjedh algoritmin sipas madhësisë së problemit dhe buxhetit kohor.
    Çdo vendim ruhet në self.log për raport."""

    def __init__(self):
        self.log = []
        self.shipments = []

    def _note(self, component, choice, reason):
        self.log.append((component, choice, reason))

    def choose_top_k(self, n_missions):
        """Sa anije kandidate vlerësohen për çdo mision (më shumë = më cilësor)."""
        if n_missions <= 100:
            return 20
        if n_missions <= 1000:
            return 10
        return 5

    # ---------------------------------------------------------------- skedulimi
    def schedule(self, graph, ships, missions, time_budget=10.0):
        """Zgjedh Hybrid (Greedy+SA+LS+Repair) kur kostoja e vlerësuar hyn në
        buxhet, përndryshe Greedy me prerje. Kthen (plani, të dështuarat)."""
        n = len(missions)
        k = self.choose_top_k(n)
        est_greedy = n * GREEDY_SEC_PER_MISSION
        est_hybrid = HYBRID_PASSES * est_greedy

        if est_hybrid <= SAFETY * time_budget:
            self._note("skedulimi", f"Hybrid (Greedy+SA+LS+Repair) me top_k={k}",
                       f"{n} misione, kosto e vlerësuar {est_hybrid:.1f}s "
                       f"përshtatet në buxhetin {time_budget:.0f}s")
            plan, failed, *_ = hybrid_schedule(
                graph, ships, missions, top_k=k, time_budget=time_budget)
            return plan, failed

        self._note("skedulimi", f"Greedy me top_k={k}",
                   f"{n} misione, Hybrid do kërkonte ~{est_hybrid:.1f}s "
                   f"(buxheti {time_budget:.0f}s)")
        return greedy_schedule(graph, ships, missions, top_k=k,
                               time_budget=time_budget)

    # ------------------------------------------------------------ infrastruktura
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

    # ---------------------------------------------------------------- shpërndarja
    def _run_mcf(self, planets, horizon, k):
        total_tr = total_un = 0.0
        shipments = []
        self.greedy_used = 0
        for res in RESOURCES:
            ship, tr, un, aug = allocate_mcf(planets, res, horizon=horizon, k=k)
            shipments += [(res, d, r, q) for d, r, q in ship]
            total_tr += tr
            total_un += un
            if ship and aug == 0:        # allocate_mcf kaloi te Greedy
                self.greedy_used += 1
        return shipments, total_tr, total_un

    def allocate(self, planets, horizon=120):
        """Min-Cost Flow me kandidatë të kufizuar (k donatorë më të afërt).
        Nëse mbetet nevojë e paplotësuar, k dyfishohet (10 -> 20 -> 40) derisa
        mungesa të zhduket; planetët e vegjël përdorin grafin e plotë (k=None)."""
        n = len(planets)
        if n <= 300:
            ladder = [None]
        elif n <= 20000:
            ladder = [10, 20, 40]
        else:
            ladder = [10]          

        for i, k in enumerate(ladder):
            shipments, tr, un = self._run_mcf(planets, horizon, k)
            last = (i == len(ladder) - 1)
            if un <= 1e-6 or last:
                reason = (f"{n} planetë" if len(ladder) == 1 else
                          f"{n} planetë, k={k} (provë {i + 1}/{len(ladder)}), "
                          f"e paplotësuar={un:.1f}")
                name = f"Min-Cost Flow me k={k}"
                if self.greedy_used:
                    name = (f"Greedy për {self.greedy_used} burime (mbi 250 marrës), "
                            f"MCF për të tjerat, k={k}")
                self._note("shpërndarja", name, reason)
                self.shipments = shipments
                return tr, un