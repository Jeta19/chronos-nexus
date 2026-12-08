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
| `src/flow.py` | Min-Cost Flow (Successive Shortest Path me Dijkstra dhe potencialet e Johnson), baza Greedy, `SpatialDonorIndex` |
| `src/scheduler.py` | Skedulimi: Greedy + pruning + memoizim, Local Search, Constraint Repair, Algoritëm Gjenetik, Hybrid (SA) |
| `src/infrastructure.py` | Knapsack: Dynamic Programming, Greedy, Branch and Bound |
| `src/events.py` | Ngjarjet dinamike dhe re-planning inkremental |
| `src/meta.py` | Meta-Optimizer: zgjedh algoritmin sipas madhësisë dhe buxhetit kohor |
| `src/stats.py` | Statistikat e planit (përfshirë besueshmërinë mesatare) |
| `src/main.py` | Programi kryesor me buxhet kohe dhe memorie dhe CivilizationScore |
| `src/simulation.py` | Simulim me 8 ngjarje dinamike dhe kontroll korrektësie |
| `src/experiments.py` | 8 eksperimente krahasuese (small dhe medium) |
| `src/io_data.py` | Leximi i galaktikës nga JSON dhe ruajtja e planit (`plan.json`) |
| `src/event_input.py` | Ngjarjet nga skedari JSON dhe reagimi për secilën |
| `src/events.json` | Shembull me 12 llojet e ngjarjeve (për small) |
| `src/test_asserts.py` | Teste automatike me `assert` |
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
py test_asserts.py                 # teste automatike
py main.py galaktika.json 60 1024  # galaktikë nga skedari
py main.py small 30 512 events.json  # ngjarje nga skedari
```

**Input dhe output.** Skedari JSON ka listat `planets`, `routes`, `ships`, `missions`, `facilities` me fushat e `models.py` (shih `save_galaxy` në `io_data.py`). Çdo ekzekutim i `main.py` ruan te `plan.json` caktimet e anijeve, orarin, rrugët, infrastrukturën dhe mungesat e parashikuara, planin e shpërndarjes, vendimet e ri-planifikimit dhe score-in.

**Ngjarjet.** Çdo ngjarje ka `time`, `type`, `target` dhe `severity`. Llojet: `route_blocked`, `pirate_blockade`, `wormhole_collapse`, `route_danger`, `ship_destroyed`, `mechanical_failure`, `medical_emergency`, `production_drop`, `population_increase`, `new_colony`, `resource_outage`, `new_mission` (shih `events.json`). Pa skedar, `main.py` demonstron dy ngjarje.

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
Resource Security = 100 * nevoja e mbuluar nga misionet e planifikuara / nevoja totale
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
- Koha e udhëtimit në scheduler = distanca efektive / shpejtësia e anijes (wormhole: distanca * 0.1). Afati i misioneve proaktive është `max(20, (days_left - 10) * 10)`, pra 1 ditë = 10 njësi kohe.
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
| Min-heap me potenciale | Min-Cost Flow | Dijkstra mbi kostot e reduktuara, jonegative |
| Tabela DP `dp[i][c]` | Knapsack | Rindërtimi i zgjedhjes |
| Plani si listë `(mission, ship, start, arrive, path, cost)` | Re-planning | Gjejmë lehtë cilat misione përdorin një rrugë ose anije |

## 7. Algoritmet

### 7.1 A* me kosto të ponderuar (Dijkstra si bazë krahasimi)

Dijkstra eksploron nyjet sipas kostos së grumbulluar g(n). A* e rendit sipas `f(n) = g(n) + h(n)`, ku:

```
h(n) = (w1*a + w2*b + w3*c) * distanca_euklidiane(n, destinacioni)
a, b, c = raportet minimale distancë, karburant, kohë ndaj vijës së drejtë (mbi të gjitha rrugët)
```

**Modifikimi ynë:** kostoja e skajit është multi-objektive dhe përfshin pasigurinë. Heuristika përdor raportet minimale të distancës, karburantit dhe kohës, kështu që mbetet informuese edhe kur w1 = 0. Mbi të njëjtat potenciale ndërtohet A* dypalësh.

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

**Korrektësia.** Çdo skaj kushton të paktën sa shkalla minimale shumëzuar me gjatësinë e vijës së drejtë (termat e rrezikut dhe dështimit janë jonegativë). Nga pabarazia e trekëndëshit, h është e pranueshme dhe konsistente, prandaj A* gjen rrugën optimale. A* dypalësh përdor potencialet simetrike `p_f = (h(v,goal) - h(start,v))/2` dhe `p_b = -p_f` dhe ndalon kur shuma e dy çelësave minimalë arrin zgjidhjen më të mirë të gjetur. Rrugët e bllokuara anashkalohen.

### 7.2 Pasiguria në rrugë

Çdo rrugë ka probabilitet dështimi 1 - ρ. Kostoja e pritshme shton `(1 - ρ) * 1000`. Provuam edhe modelin `base / ρ` (riprovë gjeometrike) dhe doli pa efekt praktik (eksperimenti 6, seksioni 10.2). Heuristika mbetet e pranueshme, sepse termi i ri vetëm e rrit koston.

### 7.3 Parashikimi i mungesave (proaktiv)

Për çdo planet dhe burim me `net < 0` llogaritet `days_left`. Mungesat renditen nga më urgjentja. Dërgesat e zgjedhura nga shpërndarja (7.4) kthehen në misione me `shipments_to_missions`, në pako deri 600 njësi, me prioritet 1 për ushqim, ujë, ilaçe ose kur `days_left < 15`. Shembulli i detyrës (10,000 ushqim, -400 në ditë) jep saktësisht 25.0 ditë.

### 7.4 Shpërndarja e burimeve: Min-Cost Flow

Për çdo burim ndërtohet rrjeti:

```
burimi -> dhuruesi         (kapaciteti = teprica, kosto 0)
dhuruesi -> marrësi        (kapaciteti = nevoja, kosto = largësia * 0.1)
marrësi -> shuma           (kapaciteti = nevoja, kosto 0)
burimi -> marrësi          (kapaciteti = nevoja, kosto = penalitet 500 për njësi)
```

Algoritmi është Successive Shortest Path me Dijkstra dhe potencialet e Johnson, i shkruar nga ne. Pruning: çdo marrës lidhet vetëm me `k` dhuruesit më të afërt. **Kur një burim ka mbi 250 marrës, përdoret Greedy (`allocate_greedy_fast`) në vend të Min-Cost Flow**, dhe Meta-Optimizer e shënon këtë.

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
- **Korrektësia e DP:** për çdo objekt shqyrtohen të dy rastet (merret ose jo), pra me induksion `dp[i][c]` është optimale për kostot e rrumbullakuara. **B&B:** relaksimi fraksional është kufi i sipërm, prandaj prerja nuk humb zgjidhje më të mirë.
- **Greedy:** rendit sipas `vlera/kosto`. I shpejtë, jo gjithmonë optimal.
- **Branch and Bound:** kufiri i sipërm nga relaksimi fraksional. Dega pritet nëse kufiri <= zgjidhja më e mirë e njohur. Optimal kur nuk arrin kufirin e nyjeve.

### 7.8 Re-planning inkremental

Kur ndodh një ngjarje, nuk e rillogarisim krejt planin:

```
replan(plan, ngjarja):
    affected = misionet që përdorin rrugën e ndryshuar (ose anijen e shkatërruar) + misionet pasuese të së njëjtës anije
    keep = plani pa affected
    llogarit gjendjen e anijeve pas keep (koha e lirë, vendndodhja)
    riskedulo vetëm affected me greedy mbi atë gjendje
    return keep + plani_i_ri   (lista e dështuar pa dublime)
```

**Çka rillogaritet:** vetëm misionet e prekura. **Çka mbetet:** të gjitha të tjerat. Zbulimi i misioneve të prekura bëhet duke kaluar planin, O(M * L), ku L është gjatësia e rrugës. Ngjarjet që ndryshojnë grafin kalojnë nga API i grafit (`set_route_available`, `update_route_risk`), që rrit `graph.version` dhe pavlefëson cache-in.

Ngjarje të implementuara: rrugë e bllokuar, anije e shkatërruar, prodhimi bie 60%, rrugë më e rrezikshme, mision i ri emergjent, wormhole shembet, popullsia rritet, defekt mekanik, koloni e re, burim përkohësisht i padisponueshëm. `replan` pranon kohën aktuale `now`, që misionet e përfunduara të mos preken.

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
| Shpërndarja | planetë > 20,000 | k = 10 (pa riprovim) |
| Shpërndarja | mbi 250 marrës për burim | Greedy |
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

`genetic_schedule` kodon një renditje misionesh si kromozom, përdor kryqëzim që ruan renditjen (segment nga prindi 1, pjesa tjetër nga prindi 2), mutacion me ndërrim dhe elitizëm. Fitnesi është PlanScore i skedulimit Greedy me atë renditje. Përdoret në eksperimente si bazë krahasimi (10.2), jo në Meta-Optimizer.

## 8. Pjesët NP-hard

| Pjesa | Pse është e vështirë | Çka përdorim |
|---|---|---|
| Skedulimi i misioneve me anije, afate dhe kapacitete | Lidhet me job-shop scheduling dhe vehicle routing with time windows (NP-hard) | Greedy me pruning, pastaj Hybrid: Simulated Annealing, Local Search, Constraint Repair; Algoritëm Gjenetik si krahasim |
| Knapsack i infrastrukturës | 0/1 Knapsack është NP-hard (pseudo-polinomial) | Branch and Bound (i saktë), DP si rezervë, Greedy si bazë |
| Rrugë me disa objektiva njëkohësisht | Gjetja e të gjitha rrugëve Pareto mund të jetë eksponenciale | Kosto e peshuar për skedulim; rrugë Pareto për analizë (eksperimenti 7) |
| Zgjedhja e algoritmit sipas buxhetit | Problem i përzgjedhjes së algoritmit | Meta-Optimizer me kosto të vlerësuar |

Zgjidhja e saktë e skedulimit eksploron një hapësirë eksponenciale (kombinime anije-mision-kohë), prandaj përdorim heuristika dhe metaheuristika me kufi kohor. Min-Cost Flow zgjidhet saktë në kohë polinomiale, dhe pruning-u me k donatorë e shpejton pa humbur optimumin në të dhënat tona (k=20).

## 9. Kompleksiteti

V = planetë, E = rrugë, M = misione, S = anije, K = top_k, n = objekte, B = buxheti, u = njësia e rrumbullakimit, F = augmentimet, G = kostoja e një kalimi Greedy, P = popullata, g = gjeneratat. Për Min-Cost Flow, V' dhe E' janë madhësia e rrjetit të flow-it.

| Algoritmi | Rasti më i mirë | Mesatarja (praktike) | Rasti më i keq | Hapësira |
|---|---|---|---|---|
| Dijkstra, A*, A* dypalësh | O(1) (start = cak) | vetëm nyjet e vizituara; shih 10.2 | O((V + E) log V) | O(V) |
| Min-Cost Flow | një augmentim, O((V' + E') log V') | F rreth numrit të dhuruesve dhe marrësve | O(F (V' + E') log V') | O(V' + E') |
| Greedy scheduler | O(M log M + M S) (gjithçka pritet) | O(M log M + M S + M K kërkime), më pak me cache | O(M log M + M (S + K E log V)) | O(V + M + cache) |
| Local Search | O(M log M) (asnjë dështim) | deri 3 G | O(3 G) | O(M + cache) |
| Simulated Annealing | O(1) iteracione pa dështime | deri 12 G | O(12 G) | O(M) |
| Hybrid | O(G) | i kufizuar nga buxheti kohor | rreth 17 G | O(M + cache) |
| Gjenetik | Θ(P (g+1) G) | njëlloj, përveç kur mbaron buxheti | njëlloj | O(P M) |
| Knapsack DP | Θ(n B/u) | Θ(n B/u) | Θ(n B/u) | O(n B/u) |
| Knapsack Greedy | Θ(n log n) | Θ(n log n) | Θ(n log n) | O(n) |
| Knapsack B&B | O(n^2) | pa garanci teorike; 114 nyje (n=40), 1666 (n=160) | O(n 2^n), me kufi 200,000 nyje | O(n) |
| Re-planning | O(M L) (asgjë e prekur) | vetëm misionet e prekura dhe pasueset | sa një Greedy i plotë | O(M) |

## 10. Eksperimentet

Metodologjia: dataset i gjeneruar me seed 42, matje kohe me `time.time()`, memoria me peak RSS. Mjedisi: Linux, 1 CPU, Python 3.12. Një ekzekutim për rast, pa përsëritje statistikore; kohët ndryshojnë sipas kompjuterit.

### 10.1 Programi i plotë me buxhet (`py main.py <madhësia> <koha> <memoria>`)

| Dataset | Buxheti | Misione | Të kryera | Mbulimi i mungesave | Koha | Memoria | Skedulimi | Score |
|---|---|---|---|---|---|---|---|---|
| small | 30s / 512 MB | 130 | 51 | 19.1% | 0.09s | 15 MB | Hybrid | 120.0 |
| medium | 30s / 512 MB | 1318 | 421 | 31.6% | 4.8s | 25 MB | Hybrid | -37.3 |
| medium | 5s / 512 MB | 1318 | 394 | 31.0% | 1.9s | 23 MB | Greedy | -33.1 |
| large | 60s / 1024 MB | 12,702 | 642 | 11.4% | 54.3s | 103 MB | Greedy | -361.9 |
| extreme | 120s / 4096 MB | 128,811 | 13 | rreth 0% | 108.5s | 799 MB | Greedy | -682.0 |

Të gjitha ekzekutimet respektojnë buxhetin. Mbulimi i mungesave matet nga misionet e planifikuara, jo nga plani teorik i flow-it. Score negativ do të thotë që penalitetet tejkalojnë shpërblimet. Në large dhe extreme përdoret Greedy edhe për shpërndarje (mbi 250 marrës për burim). Extreme respekton buxhetin, por praktikisht nuk e zgjidh problemin.

### 10.2 Eksperimentet krahasuese (`py experiments.py`)

Këto eksperimente përdorin deri 200 misione proaktive (small 130, medium 700 misione), ndryshe nga `main.py` që krijon misione për të gjitha dërgesat.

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

![Skedulimi](docs/schedulers.png)

**3 Kërkimi i rrugës (medium, 25 çifte, rrugët janë identike)**

| Metoda | Kosto mes. | Nyje mes. | Koha mes. |
|---|---|---|---|
| Dijkstra | 1141.2 | 549.0 | 2.45 ms |
| A* | 1141.2 | 321.5 | 1.84 ms |
| A* dypalësh | 1141.2 | 43.5 | 0.47 ms |

A* dypalësh eksploron **92% më pak nyje** se Dijkstra me të njëjtën kosto optimale.

![Kërkimi i rrugës](docs/path_search.png)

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

![Min-Cost Flow](docs/mcf_k.png)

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

Rasti me afate të pamundura është shumë i shpejtë, sepse prerja paraprake i hedh të gjitha misionet pa asnjë kërkim në graf. Rasti i pakufizuar është vetëm 1.4 herë më i ngadaltë se normali, sepse `top_k` kufizon numrin e anijeve të vlerësuara për çdo mision. Rasti më i keq real për skedulerin është numri i madh i anijeve (O(M * S) për filtrimin paraprak), siç tregon extreme në 10.1.


### 10.3 Simulimi i ngjarjeve dinamike (`py simulation.py`, small)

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
| Koloni e re (me dërgesë ushqimi) | 1 | 0.2 ms, 44 nyje | 20.8 ms, 5136 nyje | 84.7x |
| Uji i padisponueshëm te planeti 1 | n/a | mungesat 39 -> 40, pas rikthimit 39 | | |

**Gjithsej** (6 ngjarje me riplanifikim): 8.5 ms kundrejt 121.1 ms, **14.3x më shpejt**, 0 shkelje. Raporti varet nga kompjuteri. Grafiku më poshtë tregon 5 ngjarjet e para me riplanifikim.

![Re-planning](docs/replanning.png)

## 11. Kufizimet

- **Cilësia e planit:** kryhen 39% e misioneve në small, 32% në medium, 5% në large. `test_diagnose.py` (medium) tregon se vetëm 2 nga 100 dështime kanë afat të pamundur; të tjerat vijnë nga anijet e zëna ose nga kufizimi `top_k`.
- **Shkallëzimi:** extreme kryen vetëm 13 misione, sepse filtrimi i anijeve është O(M S) në Python. Do të duhej indeks hapësinor i anijeve ose implementim në C++.
- **Shpërndarja:** mbi 250 marrës për burim nuk përdoret Min-Cost Flow.
- **Multi-objective:** skeduleri përdor shumë të peshuar; rrugët Pareto përdoren vetëm për analizë.
- **Koha e ngjarjeve:** misionet në rrugë e sipër riplanifikohen nga fillimi; nuk modelohet pozicioni i ndërmjetëm i anijes.
- **Pasiguria:** nuk simulohet dështim stokastik i rrugëve gjatë ekzekutimit.
- **Kufizime fizike:** supozohet mbushje karburanti në origjinë. Kapaciteti i rrugës kontrollohet për secilin mision veç e veç (pjesa me ngarkesë), jo për përdorim të njëkohshëm.
- **Infrastruktura:** zgjidhet nga një listë globale me buxhet fiks 5000; koha e ndërtimit dhe ndikimet nuk ndryshojnë gjendjen e planetëve.
- **Algoritmi hibrid:** janë matur cilësia, koha dhe nyjet, por jo veçmas memoria dhe konvergjenca.
- **Objektivi i shpërndarjes:** optimizohen kostoja e transportit (sipas distancës) dhe penaliteti i mungesës; rreziku dhe waste nuk hyjnë në optimizim.
- **Anijet:** karburanti aktual dhe besueshmëria e anijes nuk përdoren në skedulim.
- **CivilizationScore:** peshat janë zgjedhje jonë dhe nuk janë optimizuar.

## 12. Përfundime

- A* dypalësh gjen të njëjtat rrugë optimale si Dijkstra me 92% më pak nyje (A*: 41% më pak).
- Pruning e zvogëlon hapësirën e kërkimit me 81.2% (small) dhe 91.9% (medium).
- Re-planning inkremental është shumë më i shpejtë se rillogaritja e plotë (14.3x gjithsej), me 0 shkelje.
- Min-Cost Flow me k=20 arrin në medium të njëjtin optimum si pa pruning, rreth 12 herë më shpejt.
- Hybrid përmirëson Greedy me 1 mision në small dhe 14 në medium (700 misione); Gjenetiku me 0 dhe 10.
- Modeli i pasigurisë e rrit suksesin e rrugës nga 78.6% në 84.2%.
- Pengesa kryesore është numri i kufizuar i anijeve dhe kosto e skedulerit në dataset-et e mëdha.

