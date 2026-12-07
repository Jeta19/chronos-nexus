# Chronos Nexus: Optimizimi i një Qytetërimi Ndëryjor

**Autorja:** Jeta Podrimcaku
**Lënda:** Dizajni i analizave te algoritmave
**Profesori:** Adrian Ymeri
**Gjuha:** Python 

## 1. Përshkrimi i problemit

Sistemi menaxhon një galaktikë me planetë, rrugë, anije dhe misione. Ai merr vendime për:

- gjetjen e rrugës më të mirë mes planetëve, me disa objektiva njëkohësisht (distancë, karburant, kohë, rrezik, besueshmëri)
- parashikimin e mungesave të burimeve dhe krijimin e misioneve proaktive
- shpërndarjen e burimeve mes planetëve me tepricë dhe planetëve me mungesë
- caktimin e anijeve dhe misioneve
- zgjedhjen e infrastrukturës që do të ndërtohet me buxhet të kufizuar
- reagimin ndaj ngjarjeve dinamike pa e rillogaritur krejt planin
- zgjedhjen automatike të algoritmit sipas madhësisë së problemit (Meta-Optimizer)

Qëllimi kryesor është të marrim vendime të mira duke eksploruar sa më pak gjendje dhe duke përdorur sa më pak kohë e memorie.

## 2. Struktura e projektit

| Skedari | Roli |
|---|---|
| `src/models.py` | Klasat: Planet, Route, Spacecraft, Mission, Facility |
| `src/generator.py` | Gjeneruesi i galaktikës (small, medium, large, extreme), me seed të fiksuar |
| `src/graph.py` | Grafi dinamik (versionim për cache), Dijkstra, A*, A* dypalësh, rrugë Pareto, pasiguri |
| `src/prediction.py` | Parashikimi i mungesave dhe misionet proaktive (me indeks hapësinor të donatorëve) |
| `src/flow.py` | Min-Cost Flow (Successive Shortest Path me SPFA), baza Greedy, `SpatialDonorIndex` |
| `src/scheduler.py` | Skedulimi: Greedy + pruning + memoizim, Local Search, Constraint Repair, Algoritëm Gjenetik, Hybrid (SA) |
| `src/infrastructure.py` | Knapsack: Dynamic Programming, Greedy, Branch and Bound |
| `src/events.py` | Ngjarjet dinamike dhe re-planning inkremental |
| `src/meta.py` | Meta-Optimizer: zgjedh algoritmin sipas madhësisë dhe buxhetit kohor |
| `src/stats.py` | Statistikat e planit (përfshirë besueshmërinë mesatare) |
| `src/main.py` | Programi kryesor me buxhet kohe dhe memorie dhe CivilizationScore |
| `src/simulation.py` | Simulim me 8 ngjarje dinamike dhe kontroll korrektësie |
| `src/experiments.py` | 8 eksperimente krahasuese (small dhe medium) |
| `src/test_*.py` | Testet dhe eksperimentet e secilit modul |

## 3. Si ekzekutohet

Kërkon Python 3.10 ose më të ri. Nuk përdoret asnjë bibliotekë e jashtme.

```
cd src
py main.py                         # small, buxhet 30s dhe 512 MB (parazgjedhur)
py main.py medium 30 512           # madhësia, buxheti kohor (s), buxheti i memories (MB)
py main.py large 60 1024
py simulation.py                   # 8 ngjarje dinamike me kontroll korrektësie
py experiments.py                  # 8 eksperimente krahasuese (small dhe medium)
py test_meta.py                    # Meta-Optimizer
py test_scheduler.py               # Greedy, Local Search, Hybrid
py test_graph.py                   # Dijkstra kundrejt A*
py test_flow.py                    # Min-Cost Flow kundrejt Greedy
py test_infrastructure.py          # Knapsack
py test_events.py                  # ngjarje dinamike
py test_events2.py
py test_prediction.py
py test_uncertainty.py
py test_constraints.py
```

Në Linux ose macOS përdor `python3` në vend të `py`. Programi raporton në fund nëse buxheti kohor dhe i memories u respektuan (`OK` ose `TEJKALUAR`). Kur buxheti kohor mbaron, skedulimi ndalon dhe misionet e mbetura shënohen si të dështuara.

## 4. Formulimi matematikor

**Grafi.** G = (V, E) është graf i drejtuar. V janë planetët. Çdo skaj e = (u, v) ka: distancë d, kohë t, karburant f, rrezik r (0 deri 1), kapacitet, besueshmëri ρ (0 deri 1) dhe disponueshmëri.

**Kostoja e një rruge.** Për një mision me pesha w = (w1, w2, w3, w4):

```
base(e, w) = w1*d + w2*f + w3*t + w4*100*r
cost(e, w) = base(e, w) + (1 - ρ) * 1000
```

Faktori 100 e sjell rrezikun (0 deri 1) në të njëjtën shkallë me distancën. Termi `(1 - ρ) * 1000` është kostoja e pritshme e dështimit (probabiliteti i dështimit shumëzuar me koston e një dështimi, vlerë e zgjedhur nga ne).

Çdo lloj misioni ka pesha të ndryshme:

| Lloji | Distancë | Karburant | Kohë | Rrezik |
|---|---|---|---|---|
| cargo | 0.2 | 0.6 | 0.1 | 0.1 |
| emergency | 0.0 | 0.1 | 0.5 | 0.4 |
| balanced | 0.25 | 0.25 | 0.25 | 0.25 |

Misionet me prioritet 1 përdorin `emergency`, ato me ngarkesë karburant, minerale ose materiale përdorin `cargo`, të tjerat `balanced`.

**Pikët e planit të skedulimit** (përdoren nga Local Search, maksimizohen):

```
PlanScore = SUM over missions done ( importance * (6 - priority) * 100 ) - 0.01 * SUM(route cost)
```

**Parashikimi.** Për planet p dhe burim r: `net = production - consumption`. Nëse net < 0, `days_left = stock / (-net)`. Mungesë konsiderohet nëse `days_left <= horizon`.

**Shpërndarja e burimeve (Min-Cost Flow).** Për çdo burim, dhuruesit kanë tepricë, marrësit kanë nevojë. Minimizojmë: kosto transporti + 500 * nevoja e paplotësuar.

**Knapsack.** Maksimizo SUM(value_i * x_i) me kusht SUM(cost_i * x_i) <= B, x_i në {0,1}.

**CivilizationScore** (funksioni global, siç llogaritet në `main.py`):

```
CivilizationScore = Mission Success + Resource Security + Population
                    + Economic + Scientific + Territorial
                    - Transport/10000 - Risk/10 - Waste% - Fuel/10000 - Time/100

Mission Success   = 100 * misione të kryera / misione gjithsej
Resource Security = 100 * (1 - nevoja e paplotësuar / nevoja totale)
Population        = popullsia e mbijetuar (%) + ndikimi i infrastrukturës (spitale)
Economic          = ndikimi i fermave, fabrikave, centraleve, minierave
Scientific        = ndikimi i stacioneve kërkimore
Territorial       = ndikimi i portave hapësinorë dhe sistemeve mbrojtëse
Transport         = kosto e Min-Cost Flow
Risk              = rreziku total i rrugëve të planit
Waste%            = humbja si përqindje e prodhimit
Fuel              = karburanti total i planit (energji)
Time              = koha totale e ekzekutimit në sekonda (kosto llogaritëse)
```

Peshat (pjesëtimet me 10000, 10, 100) i sjellin termat në një shkallë afërsisht të krahasueshme me përqindjet 0 deri 100, që asnjë të mos dominojë. Janë zgjedhje jonë dhe nuk janë optimizuar eksperimentalisht. Për këtë arsye vlera absolute e score-it (p.sh. negative në large) duhet lexuar si krahasim mes ekzekutimeve, jo si përqindje.

## 5. Supozimet

- Koordinatat janë në planin 2D dhe distanca e rrugës është largësia euklidiane mes planetëve.
- Kohën e udhëtimit në scheduler e përafrojmë si `kosto_totale / 10` (shih Kufizimet).
- Dataseti gjenerohet me seed fiks (42), pra rezultatet përsëriten.
- Popullsia është log-uniforme (shumë koloni të vogla, pak qendra të mëdha), konsumi varet nga popullsia, secili planet specializohet në 2 burime.
- 15% e planetëve kanë deficit real në një burim, për të provuar parashikimin.
- Afati i misionit varet nga largësia (`(dist/10 + 20) * slack`), prioriteti 1 është i rrallë dhe ka afat më të ngushtë.

## 6. Strukturat e të dhënave

| Struktura | Përdorimi | Pse |
|---|---|---|
| Lista e fqinjësisë `adj[u]` | Grafi | Memorie O(V + E), kalim i shpejtë i fqinjëve |
| Min-heap (`heapq`) | Dijkstra dhe A* | Nxjerrja e minimumit në O(log n) |
| Dict `dist`, `prev`, set `done` | Kërkimi i rrugës | Ruhen vetëm nyjet e vizituara, jo gjithë grafi |
| Dict cache `(version, a, b, w, cap) -> (kosto, rruga)` | Scheduler | Memoizim: asnjë rrugë nuk llogaritet dy herë; versioni i grafit e pavlefëson cache-in pas ngjarjeve |
| Dict `free_at[ship]`, `loc[ship]` | Scheduler | Gjendja e anijeve, përditësim në O(1) |
| Rrjeti i mbetur (lista skajesh me skaj të kundërt) | Min-Cost Flow | Përditësim i shpejtë i fluksit |
| Deque | SPFA në Min-Cost Flow | Radhë për nyjet që duhen rishikuar |
| Tabela DP `dp[i][c]` | Knapsack | Rindërtimi i zgjedhjes |
| Plani si listë `(mission, ship, start, arrive, path, cost)` | Re-planning | Gjejmë lehtë cilat misione përdorin një rrugë ose anije |

## 7. Algoritmet

### 7.1 A* me kosto të ponderuar (Dijkstra si bazë krahasimi)

Dijkstra eksploron nyjet sipas kostos së grumbulluar g(n). A* e rendit sipas `f(n) = g(n) + h(n)`, ku:

```
h(n) = w1 * distanca_euklidiane(n, destinacioni)
```

**Modifikimi ynë:** kostoja e skajit është multi-objektive (peshat ndryshojnë sipas llojit të misionit) dhe përfshin pasigurinë. Heuristika përdor vetëm komponentin e distancës me peshën w1 të misionit. Çdo skaj kushton të paktën `w1 * d`, ku d është largësia euklidiane mes skajeve, sepse peshat e tjera dhe termi i dështimit janë jonegative.

```
astar(start, goal, w):
    heap = [(h(start), start)]; dist[start] = 0
    while heap:
        u = pop_min(heap)
        if u in done: continue
        done.add(u)
        if u == goal: break
        for each available edge (u, v):
            nd = dist[u] + cost(edge, w)
            if nd < dist[v]:
                dist[v] = nd; prev[v] = u
                push(heap, (nd + h(v), v))
    return dist[goal], rindërto rrugën nga prev
```

**Korrektësia.** Heuristika është e pranueshme (nuk e tejkalon kurrë koston reale) dhe konsistente nga pabarazia e trekëndëshit. Për heuristikë të pranueshme dhe konsistente, A* gjen rrugën optimale. Për misionet emergjente w1 = 0, pra h = 0 dhe A* bëhet Dijkstra. Rrugët e bllokuara (`available = False`) anashkalohen.

### 7.2 Pasiguria në rrugë

Çdo rrugë ka probabilitet dështimi 1 - ρ. Kostoja e pritshme shton `(1 - ρ) * 1000`. Provuam edhe modelin `base / ρ` (riprovë gjeometrike) dhe doli pa efekt praktik (shih 10.10). Heuristika mbetet e pranueshme, sepse termi i ri vetëm e rrit koston.

### 7.3 Parashikimi i mungesave (proaktiv)

Për çdo planet dhe burim me `net < 0`, llogaritet `days_left`. Mungesat renditen nga më urgjentja. Çdo mungesë kthehet në mision dërgese nga planeti më i afërt me tepricë të burimit, me afat `max(20, (days_left - lead_time) * 10)` dhe prioritet 1 nëse `days_left < 15`. Shembulli i detyrës (10,000 ushqim, -400 në ditë) jep saktësisht 25.0 ditë.

### 7.4 Shpërndarja e burimeve: Min-Cost Flow

Për çdo burim ndërtohet rrjeti:

```
burimi -> dhuruesi         (kapaciteti = teprica, kosto 0)
dhuruesi -> marrësi        (kapaciteti = nevoja, kosto = largësia * 0.1)
marrësi -> shuma           (kapaciteti = nevoja, kosto 0)
burimi -> marrësi          (kapaciteti = nevoja, kosto = penalitet 500 për njësi)
```

Algoritmi është Successive Shortest Path me SPFA, i shkruar nga ne. Në çdo iteracion gjen rrugën më të lirë në rrjetin e mbetur dhe dërgon fluks sa pengesa më e ngushtë. Pruning: çdo marrës lidhet vetëm me `k` dhuruesit më të afërt (k = None do të thotë të gjithë).

**Korrektësia:** Successive Shortest Path gjen fluksin me kosto minimale, pasi rrjeti fillestar nuk ka cikle negative dhe çdo augmentim ruan këtë veti. Me k të kufizuar, optimaliteti vlen vetëm brenda grafit të prerë.

### 7.5 Skedulimi i misioneve: Greedy me pruning dhe memoizim

```
greedy_schedule(missions, ships, top_k, time_budget):
    sorto misionet sipas (prioriteti, afati, -rëndësia)
    for mission in misionet:
        nëse koha e buxhetit mbaroi: misionet e mbetura dështojnë
        filtro anijet: kapaciteti, aftësitë, karburanti minimal, afati minimal
        rruga me ngarkesë (origjina->destinacioni): llogaritet 1 herë, me cache (version i grafit)
        për çdo anije të mbetur: kufi i poshtëm i mbërritjes (lower bound)
        kandidatët = top_k sipas mbërritjes së vlerësuar
        për secilin: nëse kufiri i poshtëm >= më i miri deri tani: kapërce (prerje e saktë)
                     përndryshe bidirectional A* anija->origjina, kontrollo karburantin (f1 + f2)
                     dhe afatin me siguri (mbërritja + sigma * devijimi)
        cakto anijen me mbërritjen më të hershme; përditëso free_at dhe loc
```

**Search-space reduction:** filtrim paraprak (kapacitet, aftësi, karburant, afat), `top_k`, kufi i poshtëm me prerje të saktë, cache i rrugëve i lidhur me `graph.version` (çdo ngjarje që ndryshon grafin e bën cache-in të pavlefshëm), A* dypalësh.

**Pasiguria:** koha e udhëtimit ka devijim standard (`travel_time_std`). Misioni pranohet vetëm nëse `mbërritja + time_sigma * devijimi <= afati`.

**Garancitë:** heuristikë, pa garanci optimaliteti. Respekton kapacitetin e ngarkesës, aftësitë, karburantin e të dyja pjesëve të udhëtimit dhe afatin. Mund të dështojë kur anija më e mirë nuk është mes `top_k` kandidatëve sipas vlerësimit.

### 7.6 Local Search dhe Constraint Repair

**Local Search:** merr misionet e dështuara me vlerën më të lartë `importance * (6 - priority)` dhe ato të planifikuara me vlerën më të ulët, i rendit në fillim dhe në fund të radhës dhe e rillogarit skedulimin. Pranon ndryshimin vetëm nëse PlanScore rritet (hill climbing), maksimumi 3 raunde.

**Constraint Repair:** pas planit final, provon t'i fusë misionet e dështuara te anijet në gjendjen e tyre të lirë (pas planit), me `top_k` të dyfishtë.

### 7.7 Infrastruktura: Knapsack (tri qasje)

- **Dynamic Programming:** `dp[i][c] = max(dp[i-1][c], dp[i-1][c-w_i] + v_i)`. Kostot rrumbullakohen në njësi prej 10. Optimal deri te gabimi i rrumbullakimit.
- **Greedy:** rendit sipas `vlera/kosto`. I shpejtë, jo gjithmonë optimal.
- **Branch and Bound:** kufiri i sipërm nga relaksimi fraksional. Dega pritet nëse kufiri <= zgjidhja më e mirë e njohur. Optimal kur nuk arrin kufirin e nyjeve.

### 7.8 Re-planning inkremental

Kur ndodh një ngjarje, nuk e rillogarisim krejt planin:

```
replan(plan, ngjarja):
    affected = misionet që përdorin rrugën e ndryshuar (ose anijen e shkatërruar)
    keep = plani pa affected
    llogarit gjendjen e anijeve pas keep (koha e lirë, vendndodhja)
    riskedulo vetëm affected me greedy mbi atë gjendje
    return keep + plani_i_ri   (lista e dështuar pa dublime)
```

**Çka rillogaritet:** vetëm misionet e prekura. **Çka mbetet:** të gjitha të tjerat. Zbulimi i misioneve të prekura bëhet duke kaluar planin, O(M * L), ku L është gjatësia e rrugës. Ngjarjet që ndryshojnë grafin kalojnë nga API i grafit (`set_route_available`, `update_route_risk`), që rrit `graph.version` dhe pavlefëson cache-in.

Ngjarje të implementuara (8): rrugë e bllokuar, anije e shkatërruar, prodhimi i një planeti bie 60%, rrugë bëhet shumë më e rrezikshme, mision i ri emergjent (me ndërprerje të misioneve më pak të rëndësishme vetëm nëse ia vlen), wormhole shembet, popullsia rritet, defekt mekanik i anijes (shpejtësia bie dhe vonesë).

### 7.9 Meta-Optimizer

Klasa `MetaOptimizer` zgjedh algoritmin sipas madhësisë së problemit **dhe buxhetit kohor**, dhe e ruan çdo vendim me arsyen në `meta.log`:

| Komponenti | Kushti | Zgjedhja |
|---|---|---|
| Skedulimi | `15 * n * 0.0005s <= 0.8 * buxheti` | Hybrid (Greedy + SA + Local Search + Repair) |
| Skedulimi | përndryshe | Greedy me prerje |
| Skedulimi, `top_k` | misione <= 100 / <= 1000 / më shumë | 20 / 10 / 5 |
| Infrastruktura | B&B brenda 200,000 nyjeve | Branch and Bound (i saktë) |
| Infrastruktura | B&B tejkalon kufirin | Dynamic Programming |
| Shpërndarja | planetë <= 300 | Min-Cost Flow me k = None |
| Shpërndarja | planetë <= 20,000 | Min-Cost Flow me k = 10, pastaj 20, pastaj 40 derisa mungesa e paplotësuar të zhduket |
| Shpërndarja | planetë > 20,000 | Min-Cost Flow me k = 10 (pa riprovim) |
| Ngjarje | çdo | re-planning inkremental |

Konstanta `0.0005s` për mision është matur eksperimentalisht (një kalim Greedy në small, medium dhe large). Pragjet e tjera janë zgjedhje jonë dhe nuk janë optimizuar sistematikisht.

### 7.10 Algoritmi Hibrid (Advanced Challenge 2)

```
hybrid_schedule(missions, ships, top_k, time_budget):
    1. Greedy construction (respekton buxhetin)
    2. Simulated Annealing mbi renditjen e misioneve (deri 65% e buxhetit):
         zhvendos 3 deri 5 misione të dështuara me vlerë të lartë përpara misioneve të planifikuara me vlerë të ulët
         pranon përkeqësim me probabilitet exp(delta / T), T = 300, T *= 0.85
    3. Local Search me kohën e mbetur (raunde sipas kostos së një kalimi Greedy)
    4. Constraint Repair final (vetëm nëse mbetet buxhet)
    return planin më të mirë sipas PlanScore
```

### 7.11 Algoritmi Gjenetik

`genetic_schedule` kodon një renditje misionesh si kromozom, përdor kryqëzim që ruan renditjen (segment nga prindi 1, pjesa tjetër nga prindi 2), mutacion me ndërrim dhe elitizëm. Fitnesi është PlanScore i skedulimit Greedy me atë renditje. Përdoret në eksperimente si bazë krahasimi (10.15), jo në Meta-Optimizer.

## 8. Pjesët NP-hard

| Pjesa | Pse është e vështirë | Çka përdorim |
|---|---|---|
| Skedulimi i misioneve me anije, afate dhe kapacitete | Lidhet me job-shop scheduling dhe vehicle routing with time windows (NP-hard) | Greedy me pruning, pastaj Hybrid: Simulated Annealing, Local Search, Constraint Repair; Algoritëm Gjenetik si krahasim |
| Knapsack i infrastrukturës | 0/1 Knapsack është NP-hard (pseudo-polinomial) | Branch and Bound (i saktë), DP si rezervë, Greedy si bazë |
| Rrugë me disa objektiva njëkohësisht | Gjetja e të gjitha rrugëve Pareto mund të jetë eksponenciale | Kosto e peshuar për skedulim; rrugë Pareto për analizë (eksperimenti 7) |
| Zgjedhja e algoritmit sipas buxhetit | Problem i përzgjedhjes së algoritmit | Meta-Optimizer me kosto të vlerësuar |

Zgjidhja e saktë e skedulimit eksploron një hapësirë eksponenciale (kombinime anije-mision-kohë), prandaj përdorim heuristika dhe metaheuristika me kufi kohor. Min-Cost Flow zgjidhet saktë në kohë polinomiale, dhe pruning-u me k donatorë e shpejton pa humbur optimumin në të dhënat tona (k=20).

## 9. Kompleksiteti

V = planetë, E = rrugë, M = misione, S = anije, K = top_k, n = objekte, B = buxheti, u = njësia e rrumbullakimit, A = misionet e prekura, F = augmentimet e flow-it, R = llojet e burimeve, I = iteracionet e SA (maksimumi 12), P = madhësia e popullatës.

| Algoritmi | Koha (rasti më i keq) | Hapësira | Vërejtje |
|---|---|---|---|
| Dijkstra | O((V + E) log V) | O(V) | |
| A* | O((V + E) log V) | O(V) | Në praktikë 41% më pak nyje |
| A* dypalësh | O((V + E) log V) | O(V) | Në praktikë 92% më pak nyje (10.15) |
| Parashikimi me indeks hapësinor | O(S * k log k) tipike | O(P) | Rasti i keq O(D log D) |
| Min-Cost Flow (SSP + SPFA) | O(F * V' * E') | O(V' + E') | k kufizon kandidatët: rrjeti O(R * k) në vend të O(D * R) |
| Greedy scheduler | O(M log M + M * (S + K * E log V)) | O(V + M + cache) | K konstante; cache i lidhur me version |
| Local Search | O(raunde * Greedy) | njëlloj | maksimumi 3 raunde |
| Simulated Annealing | O(I * Greedy) | O(M) | I <= 12 |
| Hybrid | O((2 + I + raunde) * Greedy), maksimumi rreth 17 kalime | O(M + cache) | respekton buxhetin kohor |
| Algoritëm Gjenetik | O(P * (gjeneratat + 1) * Greedy) | O(P * M) | rreth 40 kalime me P=8, 4 gjenerata |
| Knapsack DP | O(n * B/u) | O(n * B/u) | pseudo-polinomial |
| Knapsack Greedy | O(n log n) | O(n) | |
| Knapsack B&B | O(2^n) | O(n) | në praktikë 114 nyje për n=40 (10.15) |
| Re-planning | O(M * L + A * (S + K * E log V)) | O(M) | në vend të të gjithë M |

Kompleksiteti i observuar dallon nga ai teorik: pruning-u (kufiri i poshtëm, `top_k`) dhe cache-i e ulin shumë punën reale (80.8% reduktim, seksioni 10.17). Shkallëzimi real matet në 10.14 dhe 10.15.

## 10. Eksperimentet

**Shënim:** seksionet 10.1 deri 10.13 janë nga versione më të hershme të kodit (v1 dhe v2) dhe janë mbajtur për historikun e zhvillimit. Rezultatet **aktuale** të kodit final janë në seksionet **10.14 deri 10.18** dhe ato kanë përparësi kur ka dallime.

Metodologjia: dataset i gjeneruar me seed 42, matje kohe me `time.time()`; memoria me peak RSS të procesit (jo `tracemalloc`, që e ngadalëson ndjeshëm kodin). Rezultatet janë nga një ekzekutim i vetëm, pa përsëritje statistikore. Disa eksperimente u kryen me versionin e parë të gjeneratorit (**v1**: afate dhe burime të rastësishme), të tjerat me versionin realist (**v2**). Secila tabelë e tregon versionin. Kodi i A* ndryshoi gjatë projektit (u shtua pasiguria), kështu që matjet e kohës mes eksperimenteve të ndryshme nuk janë gjithmonë të krahasueshme.

### 10.1 Dijkstra kundrejt A* (v1, 1000 planetë, 10,000 rrugë, 100 misione, pesha `cargo`)

| | Kosto totale | Nyje të eksploruara | Koha |
|---|---|---|---|
| Dijkstra | 101,644.8 | 51,222 | 0.445s |
| A* | 101,644.8 | 36,253 | 0.386s |

Kostoja është identike, pra A* gjen të njëjtën rrugë optimale, me **29% më pak nyje**.

### 10.2 Pruning në scheduler (v1, 700 misione, 1000 planetë, 100 anije)

| | Të gjitha anijet | top_k = 10 |
|---|---|---|
| Të planifikuara | 502 | 500 |
| Të dështuara | 198 | 200 |
| Nyje të eksploruara | 14,098,506 | 2,619,032 |
| Koha | rreth 132 deri 143s | 22.6s |

Pruning ul nyjet me **81%** dhe kohën rreth 6 herë, me kosto vetëm 2 misione (0.4%).

### 10.3 Local Search dhe diagnoza e dështimeve

- Në v1 (700 misione): 0 përmirësime. Diagnoza e 100 misioneve të dështuara: **97 kishin afat të pamundur** edhe me anije plotësisht të lirë, vetëm 3 dështuan për shkak të anijeve të zëna, 0 për ngarkesë tepër të madhe. Rirenditja nuk mund të zgjidhë afate të pamundura.
- Pas rregullimit të gjeneratorit (v2, afati varet nga largësia): të gjitha misionet planifikohen (510 nga 510 në small), pra Local Search nuk ka çfarë të shpëtojë (0 përmirësime).

Përfundim: Local Search me rirenditje është i dobishëm vetëm kur anijet janë pengesa. Në të dhënat tona dështimet vinin nga afatet, kështu që nuk dha përfitim. E raportojmë si kufizim, jo si rezultat pozitiv.

### 10.4 Knapsack (v2, 40 objekte, buxheti 5000)

| Algoritmi | Vlera | Kosto | Objekte | Koha | Nyje |
|---|---|---|---|---|---|
| DP | 3374.8 | 4959.2 | 11 | 0.0089s | n/a |
| Greedy | 3362.8 | 4914.8 | 11 | 0.0001s | n/a |
| B&B | 3374.8 | 4959.2 | 11 | 0.0005s | 229 |

DP dhe B&B japin të njëjtën vlerë optimale. Greedy është 0.36% nën optimumin dhe shumë më i shpejtë. B&B eksploroi 229 nyje nga 2^40 (rreth 1.1 * 10^12) kombinime të mundshme. Vërejtje: në ekzekutimet e tjera DP jep vlera pak më të ulëta (p.sh. 3283.0) sepse buxheti dhe rrumbullakimi i kostove ndryshojnë rezultatin; B&B është i saktë.

### 10.5 Re-planning inkremental (v2, 100 planetë, 50 misione)

| Ngjarja | Misione të prekura | Inkremental | Rillogaritje e plotë | Shpejtësia |
|---|---|---|---|---|
| Rrugë e bllokuar (89->73) | 11 nga 50 | 3,925 nyje, 0.033s | 16,936 nyje, 0.144s | 4.3x |
| Anije e shkatërruar (nr. 17) | 5 nga 50 | 1,397 nyje, 0.016s | 16,526 nyje, 0.148s | 9.5x |

Kontrolli i korrektësisë: pas të dyja ngjarjeve, asnjë mision nuk përdor rrugën e bllokuar ose anijen e shkatërruar (0 shkelje), dhe të 50 misionet mbeten të planifikuara. Sa më pak misione preken, aq më i madh fitimi.

### 10.6 Parashikimi

- Shembulli i detyrës: 25.0 ditë (saktë).
- v2, horizont 120 ditë: small 42 mungesa, medium 395 mungesa.
- Me horizont 60 ditë në small ka vetëm 2 mungesa, kështu që horizonti është parametër i rëndësishëm.

### 10.7 Shkallëzimi (v2, horizont 120)

| Dataset | Planetë | Rrugë | Mungesa | Misione | Planifikuar | Dështuar | Nyje | Koha e skedulimit | Memoria |
|---|---|---|---|---|---|---|---|---|---|
| small | 100 | 500 | 42 | 92 | 92 | 0 | 30,354 | 1.91s | 0.7 MB |
| medium | 1000 | 10,000 | 395 | 700 | 700 | 0 | 1,976,364 | 254.33s | 7.4 MB |

Memoria rritet afërsisht në përpjesëtim me madhësinë (10x). Koha rritet shumë më shpejt (rreth 133x), sepse çdo kërkim A* në graf më të madh eksploron më shumë nyje dhe ka më shumë misione. Large dhe extreme maten në seksionin 10.14.

### 10.8 Statistikat e një ekzekutimi (small, 52 misione, horizont 60)

Misione të kryera: 52, të dështuara: 0. Distanca totale 117,728.9. Karburanti total 105,829.8. Rreziku total 45.77. Nyje të eksploruara 18,025. Koha 1.01s. Memoria maksimale 0.5 MB.

### 10.9 Shpërndarja e burimeve: Min-Cost Flow kundrejt Greedy (v2, horizont 120, penalitet 500)

| Dataset | Metoda | Transport | Paplotësuar | TOTAL | Koha |
|---|---|---|---|---|---|
| small | Greedy | 544,565.5 | 0 | 544,565.5 | 0.003s |
| small | MCF k=5 | 455,668.9 | 2,460.9 | 1,686,105.0 | 0.010s |
| small | MCF k=10 | 544,561.7 | 0 | 544,561.7 | 0.013s |
| small | MCF k=None | 544,561.7 | 0 | 544,561.7 | 0.017s |
| medium | Greedy | 728,785.7 | 0 | 728,785.7 | 0.160s |
| medium | MCF k=5 | 640,190.3 | 12,619.7 | 6,950,056.3 | 0.679s |
| medium | MCF k=10 | 727,763.3 | 0 | 727,763.3 | 0.912s |
| medium | MCF k=20 | 727,763.8 | 0 | 727,763.8 | 1.240s |
| medium | MCF k=None | 727,763.8 | 0 | 727,763.8 | 11.820s |

MCF gjen optimumin. Me k=5 pruning-u është shumë agresiv: shumë marrës ndajnë të njëjtët dhurues të afërt, ata mbarojnë, dhe mbeten nevoja të paplotësuara. Me k=10 arrihet i njëjti optimum si pa pruning, 13 herë më shpejt në medium. Greedy është vetëm 0.14% më i keq se optimumi në këto të dhëna, ndaj përfitimi i MCF është i vogël; vlera e tij është garancia e optimalitetit.

### 10.10 Pasiguria në planifikimin e rrugës (v2, 1000 planetë, 100 misione, pesha balanced)

| Modeli | Probabiliteti mesatar i sukseshit të rrugës | Hop mesatar |
|---|---|---|
| Pa pasiguri | 0.7897 | 4.78 |
| base / ρ (riprovë gjeometrike) | 0.7892 | 4.81 |
| base + (1 − ρ) * 1000 (penalitet dështimi) | 0.8330 | 4.27 |

Modeli i parë nuk ndryshoi zgjedhjet, sepse ρ është 0.90 deri 0.999 dhe faktori 1/ρ ndryshon koston vetëm pak krahasuar me distancën dhe karburantin. Modeli i dytë ka ndikim real: rrugët zgjidhen me 4.3 pikë përqindjeje më shumë sukses, dhe hop mesatar u ul (rrugët e pabesueshme janë shpesh shkurtore). Heuristika e A* mbetet e pranueshme. Kufizim: vlera 1000 e kostos së dështimit është zgjedhje jonë, jo e matur.

### 10.11 Meta-Optimizer (v2, horizont 120)

| Dataset | Skedulimi | Infrastruktura | Shpërndarja | Planifikuar | Nyje | Koha e skedulimit |
|---|---|---|---|---|---|---|
| small | Greedy top_k=20 | DP | MCF k=None | 92 / 92 | 49,662 | 0.52s |
| medium | Greedy top_k=10 | DP | MCF k=10 | 700 / 700 | 2,251,207 | 52.67s |

Meta-Optimizer zgjedh më shumë cilësi (top_k më i madh, MCF pa pruning) kur problemi është i vogël, dhe më shumë pruning kur është i madh. Kujdes: koha 52.67s në medium nuk krahasohet drejtpërdrejt me 254.33s të 10.7, sepse kodi i A* ndryshoi mes dy matjeve (pasiguria) dhe nuk e kemi matur veçmas efektin e Meta-Optimizer. Nuk pretendojmë që Meta-Optimizer e shpejtoi sistemin. Pragjet janë zgjedhje jonë.

### 10.12 Ngjarje shtesë (v2, 100 planetë, 92 misione)

| Ngjarja | Efekti | Reagimi |
|---|---|---|
| Prodhimi i planetit 10 bie 60% | mungesa të parashikuara 42 → 44 | parashikimi rillogaritet, misione proaktive të reja |
| Rruga 56→57 bëhet shumë e rrezikshme (risk 0.5, reliability 0.6) | 9 misione të prekura nga 92 | riplanifikim inkremental, 0.044s, 0 dështime |
| Mision i ri emergjent (medicine, priority 1) | skedulohet pa e prekur planin | 321 nyje, 0.005s, plani 92 → 93 |

Në të gjitha rastet plani mbetet i vlefshëm dhe vetëm pjesa e prekur rillogaritet.

### 10.13 Programi i plotë dhe CivilizationScore (small, `py main.py`)

| Metrika | Vlera |
|---|---|
| Planetë, rrugë, misione, anije | 100, 500, 92, 20 |
| Mungesa të parashikuara | 42 |
| Misione të kryera / të dështuara | 92 / 0 |
| Burime të paplotësuara | 0.0 |
| Transport | 544,561.7 |
| Infrastruktura | 12 objekte, vlera 3283.0, kosto 4962.6 |
| Distanca, karburanti, rreziku | 204,829.3 / 183,419.8 / 77.34 |
| Ngjarje të trajtuara | 2 (rrugë e bllokuar, anije e shkatërruar) |
| Koha mesatare e re-planning | 0.162s |
| Nyje të eksploruara | 54,764 |
| Koha totale, memoria maksimale | 3.94s, 0.9 MB |
| **CivilizationScore** | **170.6** (Mission Success 100, Resource Security 100, Economic 32.8) |

Pas të dy ngjarjeve plani mbeti me 92 misione dhe 0 dështime. Transporti zbret vetëm rreth 54.5 pikë nga score-i, sepse e pjesëtuam me 10,000; ky peshim është zgjedhje jonë.

### 10.14 Programi i plotë me buxhet (kodi final, `py main.py <madhësia> <koha> <memoria>`)

| Dataset | Misione | Të kryera | Koha | Memoria (peak) | Buxheti | Skedulimi i zgjedhur | CivilizationScore |
|---|---|---|---|---|---|---|---|
| small (100 planetë, 500 rrugë) | 130 | 51 | 0.09s | 14.3 MB | 30s / 512 MB: OK | Hybrid | 200.9 |
| medium (1000, 10,000) | 700 | 300 | 4.1s | 24.2 MB | 30s / 512 MB: OK | Hybrid | 73.1 |
| medium, buxhet 5s | 700 | 285 | 1.6s | 22.3 MB | OK | Greedy (Hybrid do kërkonte ~5.3s) | 76.1 |
| large (10,000, 100,000) | 5204 | 787 | 50.6s | 101.2 MB | 60s / 1024 MB: OK | Hybrid (buxheti pothuajse i shteruar nga Greedy) | -337.1 |

| extreme (100,000, 1,000,000) | 50,200 | 9 | 108.6s | 818 MB | 120s / 4096 MB: OK | Greedy top_k=5 (Hybrid do kërkonte ~376s) | n/a |



Në të gjitha rastet mungesa e paplotësuar e burimeve është 0.0. Buxheti i kohës respektohet: me `py main.py small 0.01 1` skedulimi ndalon herët (27 misione të kryera) dhe raporti tregon `TEJKALUAR`.

**Vërejtje të ndershme:**
- Në medium, Hybrid kryen më shumë misione se Greedy (300 kundrejt 285, +5.3%), por `CivilizationScore` del pak më i ulët (73.1 kundrejt 76.1). Arsyeja: `plan_score` i skedulerit shpërblen rëndësinë e misioneve, ndërsa formula e CivilizationScore ndëshkon edhe kostot (karburant, rrezik, transport). Të dyja matin objektiva pak të ndryshëm.
- Në large, Greedy shpenzon pothuajse gjithë buxhetin (47s nga 60s), kështu që Hybrid nuk ka kohë për përmirësime: 787 misione si Greedy-only. Score negativ do të thotë që penalitetet e kostos tejkalojnë shpërblimin kur vetëm 15% e misioneve kryhen.
- Shumica e misioneve që dështojnë kanë afate të pamundura ose nuk gjejnë anije të përshtatshme brenda afatit (shih 10.3). Mission Success në small është 39%.

- **Extreme** (100,000 planetë, 1,000,000 rrugë, 50,200 misione) punon brenda buxhetit (108.6s nga 120s, 818 MB nga 4096 MB), por kryen vetëm **9 misione nga 50,200**. Fazat para skedulimit marrin rreth 16s (gjenerimi 5.7s, grafi 2.0s, Min-Cost Flow 8.0s), dhe pjesa tjetër e buxhetit shkon te skeduleri. Shkaku është kosto e skedulerit: për çdo mision filtron të gjitha 2000 anijet në Python (O(M * S), rreth 100 milionë hapa), kështu që buxheti mbaron para se të vlerësohen të gjitha misionet. Pa këtë kufi extreme kishte tejkaluar buxhetin (136s kundrejt 120s); tani skeduleri merr kohën e mbetur (buxheti total minus kohën e shpenzuar, minus 10% rezervë).

- Dataset-i extreme (100,000+ planetë) **nuk u provua**.


### 10.15 Eksperimentet krahasuese (`py experiments.py`, kodi final)

**1 Shkallëzimi (Greedy)**

| Dataset | Planetë | Rrugë | Mungesa | Misione | Planifikuar | Nyje | Koha e skedulimit | Memoria RSS |
|---|---|---|---|---|---|---|---|---|
| small | 100 | 500 | 31 | 130 | 58 | 4,678 | 0.02s | 22.3 MB |
| medium | 1000 | 10,000 | 394 | 700 | 299 | 157,554 | 1.55s | 23.4 MB |

**2 Greedy kundrejt Gjenetik kundrejt Hybrid (small, 130 misione)**

| Algoritmi | Planifikuar | Pikë | Nyje | Koha |
|---|---|---|---|---|
| Greedy top_k=10 | 58 | 9603 | 4,678 | 0.02s |
| Gjenetik (pop=8, gen=4) | 58 | 9603 | 12,742 | 0.10s |
| Hybrid (SA + LS + Repair) | 59 | 9742 | 14,772 | 0.08s |


Hybrid përmirëson Greedy me 1 mision (+1.4% pikë), me koston e 3 herë më shumë nyjeve. Gjenetiku nuk e përmirëson Greedy në small. Përfitimi në small është i vogël sepse shumica e dështimeve vijnë nga afate të pamundura, jo nga renditja e keqe; në medium përfitimi është më i madh (2b).

**2b Greedy kundrejt Gjenetik kundrejt Hybrid (medium, 700 misione, buxhet 15s)**

| Algoritmi | Planifikuar | Pikë | Nyje | Koha |
|---|---|---|---|---|
| Greedy top_k=10 | 299 | 46,544 | 157,554 | 1.55s |
| Gjenetik (pop=8, gen=4, 15s) | 309 | 47,931 | 304,865 | 4.42s |
| Hybrid (SA + LS + Repair, 15s) | 313 | 49,439 | 337,177 | 4.16s |

Në medium Hybrid përmirëson Greedy me **14 misione (+4.7%) dhe 6.2% pikë**, me rreth 2.1 herë më shumë nyje dhe 2.7 herë më shumë kohë. Gjenetiku jep +10 misione. Përfitimi i metaheuristikave rritet me madhësinë e problemit: në small +1 mision, në medium +14.

Hybrid përmirëson Greedy me 1 mision (+1.4% pikë), me koston e 3 herë më shumë nyjeve. Gjenetiku nuk e përmirëson Greedy në këto të dhëna. Përfitimi i metaheuristikave është i vogël sepse shumica e dështimeve vijnë nga afate të pamundura, jo nga renditja e keqe.


**3 Kërkimi i rrugës (medium, 25 çifte, rrugët janë identike)**

| Metoda | Kosto mes. | Nyje mes. | Koha mes. |
|---|---|---|---|
| Dijkstra | 1141.2 | 549.0 | 2.45 ms |
| A* | 1141.2 | 321.5 | 1.84 ms |
| A* dypalësh | 1141.2 | 43.5 | 0.47 ms |

A* dypalësh eksploron **92% më pak nyje** se Dijkstra me të njëjtën kosto optimale.

**4 Knapsack (buxhet 5000)**

| Dataset | Algoritmi | Vlera | Kosto | Objekte | Nyje | Koha |
|---|---|---|---|---|---|---|
| small | DP | 3580.7 | 4932.0 | 13 | n/a | 1.44 ms |
| small | Greedy | 3580.7 | 4932.0 | 13 | n/a | 0.02 ms |
| small | B&B | 3617.0 | 4996.5 | 12 | 114 | 0.08 ms |
| medium | DP | 4329.6 | 4872.4 | 18 | n/a | 5.33 ms |
| medium | Greedy | 4329.6 | 4872.4 | 18 | n/a | 0.06 ms |
| medium | B&B | 4395.8 | 4991.1 | 18 | 1666 | 0.62 ms |

B&B gjen vlerë më të lartë se DP (3617.0 kundrejt 3580.7) sepse DP rrumbullakos kostot në njësi prej 10. B&B është i saktë dhe eksploron vetëm 114 nyje nga 2^40.

**5 Shpërndarja e burimeve: Greedy kundrejt Min-Cost Flow**

| Dataset | Metoda | Transport | Paplotësuar | Total (me penalitet) | Koha |
|---|---|---|---|---|---|
| small | Greedy | 296,922 | 0 | 296,922 | 0.00s |
| small | MCF k=5, 10, None | 296,922 | 0 | 296,922 | 0.00s |
| medium | Greedy | 978,308 | 0 | 978,308 | 0.03s |
| medium | MCF k=5 | 872,213 | 10,436 | 6,090,039 | 0.11s |
| medium | MCF k=10 | 970,525 | 237 | 1,088,981 | 0.18s |
| medium | MCF k=20 | 972,469 | 0 | 972,469 | 0.21s |
| medium | MCF k=None | 972,469 | 0 | 972,469 | 2.55s |

k=20 arrin të njëjtin optimum si pa pruning, **12 herë më shpejt**, dhe është 0.6% më i lirë se Greedy. Për këtë arsye Meta-Optimizer rrit k automatikisht (10, 20, 40) derisa mungesa e paplotësuar të zhduket.

**6 Pasiguria në rrugë (medium, 20 çifte)**

| Modeli | Suksesi mesatar i rrugës | Hop mesatar |
|---|---|---|
| pa pasiguri | 0.7863 | 4.45 |
| me pasiguri | 0.8417 | 3.90 |

Modeli me pasiguri rrit probabilitetin e suksesit të rrugës nga 78.6% në 84.2%.

**7 Rrugë Pareto (small).** Për çiftin 50 -> 83 gjenden 3 rrugë jo të dominuara me kompromise të ndryshme (distancë 1928 deri 2425, rrezik 0.68 deri 0.75). Çiftet e tjera kanë 1 zgjidhje dominuese.

**8 Re-planning (small, rruga 18 -> 59 e bllokuar):** inkremental 54 misione, 1,075 nyje, 4 ms; rillogaritje e plotë 55 misione, 4,954 nyje, 19 ms; **4.6x më shpejt**, 0 shkelje.


**9 Efektiviteti i pruning-ut në skedulim (Greedy top_k=10)**

| Dataset | Çifte të mundshme anije-mision | Të vlerësuara | Të prera (infeasible) | Reduktimi |
|---|---|---|---|---|
| small | 1,831 | 345 | 971 | 81.2% |
| medium | 51,465 | 4,166 | 28,538 | **91.9%** |

Reduktimi rritet me madhësinë e problemit.

**10 Sjellja në rastin më të keq (medium, Greedy top_k=10)**

| Rasti | Planifikuar | Dështuar | Nyje | Vlerësuar / të mundshme | Koha |
|---|---|---|---|---|---|
| normale | 299 | 401 | 157,554 | 4,166 / 51,465 | 1.50s |
| afate të pamundura (0.5) | 0 | 700 | 5,246 | 0 / 51,465 | 0.05s |
| afate të pakufizuara | 591 | 109 | 208,593 | 5,808 / 51,465 | 2.12s |
| vetëm 1 anije | 7 | 693 | 8,987 | 89 / 263 | 0.09s |

Rasti me afate të pamundura është shumë i shpejtë, sepse prerja paraprake i hedh të gjitha misionet pa asnjë kërkim në graf. Rasti i pakufizuar është vetëm 1.4 herë më i ngadaltë se normali, sepse `top_k` kufizon numrin e anijeve të vlerësuara për çdo mision. Rasti më i keq real për skedulerin është numri i madh i anijeve (O(M * S) për filtrimin paraprak), siç tregon extreme në 10.14.


### 10.16 Simulim me 8 ngjarje dinamike (`py simulation.py`, small)

| Ngjarja | Misione të prekura | Inkremental | Rillogaritje e plotë | Shpejtësia |
|---|---|---|---|---|
| Rruga 18->59 bllokohet | 8 | 4.5 ms, 1075 nyje | 21.6 ms, 4954 nyje | 4.8x |
| Anija 17 shkatërrohet | 5 | 0.9 ms, 189 nyje | 18.5 ms, 4942 nyje | 21.5x |
| Rruga 75->25 bëhet e rrezikshme | 6 | 2.3 ms, 574 nyje | 18.4 ms, 4957 nyje | 8.1x |
| Mision emergjent i ri | 1 | 0.3 ms, 43 nyje | 18.2 ms, 4888 nyje | 61.7x |
| Defekt mekanik i anijes 9 | 5 | 0.7 ms, 161 nyje | 18.7 ms, 5113 nyje | 25.0x |
| Prodhimi i planetit 0 bie 60% | n/a | mungesat 31 -> 34, pa riplanifikim | | |
| Wormhole shembet | 0 (nuk përdorej) | pa riplanifikim | | |
| Popullsia e planetit 50 +50% | n/a | mungesat 34 -> 38, pa riplanifikim | | |

**Gjithsej:** inkremental 8.7 ms kundrejt 95.4 ms për rillogaritje të plotë: **11.0x më shpejt**. Kontrolli i korrektësisë pas çdo ngjarjeje: **0 shkelje** (asnjë mision nuk përdor rrugë të bllokuar ose anije të shkatërruar).

### 10.17 Efektiviteti i pruning-ut (small, `py main.py`)

Nga 30,480 çifte mundësish anije-mision, u vlerësuan vetëm 5,852: **80.8% reduktim** i hapësirës së kërkimit. Gjendje gjithsej të eksploruara: 41,997 (16,105 nyje grafi, 5,852 kandidatë, 20,040 gjendje DP).

### 10.18 Kufizimet e matjeve


Rezultatet janë nga një seed dhe një ekzekutim, pa përsëritje statistikore. Kohët varen nga kompjuteri. Large u provua me buxhet 60s dhe extreme me buxhet 120s.

Rezultatet janë nga një seed dhe një ekzekutim, pa përsëritje statistikore. Kohët varen nga kompjuteri. Large u provua me buxhet 60s; extreme nuk u provua.


## 11. Kufizimet (çka nuk bën sistemi)

Raportojmë me ndershmëri çka mungon ose është i thjeshtuar:

- **Cilësia e planit:** vetëm 39% e misioneve kryhen në small (51 nga 130), 43% në medium, 15% në large. Shumica e dështimeve janë afate të pamundura për anijet ekzistuese ose mungesë anijesh të lira. Metaheuristikat japin përfitim të vogël (1 deri 15 misione).
- **Multi-objective:** përdorim shumë të peshuar në skedulim. Rrugët Pareto gjenden (eksperimenti 7), por skeduleri nuk i përdor ato.
- **Pasiguria:** modelojmë devijim standard të kohës dhe besueshmëri të rrugës, por jo dështim stokastik të rrugëve gjatë simulimit (ngjarjet futen me dorë).
- **Kufizime fizike:** karburanti kontrollohet për të dyja pjesët e udhëtimit, por supozojmë mbushje në portin e origjinës. Kapaciteti i rrugës nuk kontrollohet gjatë skedulimit. Misionet nuk lidhen automatikisht me shpërndarjen e Min-Cost Flow (llogaritet si komponent i veçantë).
- **Infrastruktura:** Knapsack zgjedh nga një listë globale objektesh me buxhet fiks 5000, jo për planetë të veçantë.
- **Pruning gjeometrik:** `top_k` anijet sipas vlerësimit mund ta humbasin anijen më të mirë.
- **Meta-Optimizer:** zgjedh sipas madhësisë dhe kostos së vlerësuar, jo sipas matjes në kohë reale. Konstanta e kostos është kalibruar në këtë kompjuter.
- **Plan score dhe CivilizationScore** nuk maten njësoj (shih 10.14): më shumë misione nuk do të thotë gjithmonë score më i lartë.

- **Shkallëzimi:** large punon brenda buxhetit (50.6s, 101 MB), por me cilësi të ulët (15% misione). Extreme (100,000 planetë) punon brenda buxhetit, por kryen vetëm 9 nga 50,200 misione, sepse filtrimi i anijeve për çdo mision është O(M * S) në Python. Do të duheshin optimizime shtesë: indeks hapësinor i anijeve, A* me ALT, implementim në C++, ndarje e galaktikës në rajone.

- **Shkallëzimi:** large punon brenda buxhetit (50.6s, 101 MB), por me cilësi të ulët (15% misione). Extreme (100,000+ planetë) nuk u provua; Python do të kërkonte optimizime shtesë (A* me ALT, implementim në C++, ndarje e galaktikës në rajone).

- **CivilizationScore** mbulon termat Mission Success, Resource Security, Population, Economic, Scientific, Territorial dhe zbritjet (transport, rrezik, waste, energji, kohë), por peshat janë zgjedhje jonë dhe nuk janë të justifikuara me eksperimente.
- Rezultatet janë nga një seed dhe një ekzekutim; seksionet 10.1 deri 10.13 janë nga versione më të vjetra të kodit.

## 12. Përfundime

- A* dypalësh gjen të njëjtat rrugë optimale si Dijkstra me **92% më pak nyje** (A* i thjeshtë: 41% më pak).

- Pruning në scheduler zvogëlon hapësirën e kërkimit me **81.2%** në small dhe **91.9%** në medium.
- Re-planning inkremental është **4.8x deri 61.7x** më i shpejtë se rillogaritja e plotë (11.0x gjithsej në 8 ngjarje), me 0 shkelje.
- Min-Cost Flow me k=20 arrin optimumin 12 herë më shpejt se pa pruning; Meta-Optimizer e zgjedh k automatikisht.
- Knapsack: B&B është i saktë dhe eksploron shumë pak nyje; DP humb pak vlerë nga rrumbullakimi.
- Hybrid (Greedy + Simulated Annealing + Local Search + Repair) përmirëson Greedy me 1 mision në small dhe me 14 misione (+4.7%, +6.2% pikë) në medium, por jo nëse buxheti shteron para tij (large). Gjenetiku jep +10 misione në medium dhe asnjë në small.
- Modeli i pasigurisë rrit suksesin e rrugës nga 78.6% në 84.2%.
- Sistemi respekton buxhetin kohor dhe të memories në small, medium, large (50.6s, 101 MB) dhe extreme (108.6s, 818 MB), por në extreme kryen vetëm 9 nga 50,200 misione.

- Pruning në scheduler zvogëlon hapësirën e kërkimit me **80.8%** në small.
- Re-planning inkremental është **4.8x deri 61.7x** më i shpejtë se rillogaritja e plotë (11.0x gjithsej në 8 ngjarje), me 0 shkelje.
- Min-Cost Flow me k=20 arrin optimumin 12 herë më shpejt se pa pruning; Meta-Optimizer e zgjedh k automatikisht.
- Knapsack: B&B është i saktë dhe eksploron shumë pak nyje; DP humb pak vlerë nga rrumbullakimi.
- Hybrid (Greedy + Simulated Annealing + Local Search + Repair) përmirëson Greedy me 1 deri 15 misione (+1.4% deri +5.3%), por jo nëse buxheti shteron para tij (large). Gjenetiku nuk dha përmirësim.
- Modeli i pasigurisë rrit suksesin e rrugës nga 78.6% në 84.2%.
- Sistemi respekton buxhetin kohor dhe të memories në small, medium dhe large (50.6s, 101 MB).

