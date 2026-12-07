# Candidate research questions

STAT 5200 — Applied Econometrics I, Fall 2026
Apostolos Kyratzis - 13130833

Two questions on AI, tariffs and trade are being developed in parallel, each
with an operations-management angle (sourcing, capacity, supply-network
adaptation). They came out of a literature search on recent work
(2022–2026) in three areas: AI hardware supply chains, the 2025–26 US
tariffs, and AI capital spending and the power grid. Every data source
listed under *Data and access* was tested on 19 November 2026: ✔ means a
test download or query worked. The implementation plan for both is in
section 3; other questions considered are in section 4.

| | Question | Shock | Main data | Feasibility |
|---|---|---|---|---|
| 1 | Did the 2025 tariffs on China shift AI imports to bystander countries? | US tariffs (2025) and their reversal (2026) | Census imports, Yale tariff tracker, Waugh AI flags, Comtrade | Medium–high |
| 2 | Did AI data-center spending create a bottleneck in power equipment? | US data-center construction spending | Census imports, Census construction spending | High |

---

## 1. Did the 2025 tariffs on China shift AI imports to bystander countries?

**Question.** Did the 2025 US tariffs on China raise US imports of
AI-related goods from bystander countries? Does the pattern point to
Chinese goods being rerouted through those countries, rather than
production genuinely relocating there?

**Why it matters.**
- **The replication.** Fajgelbaum et al. (2024) showed that in the
  2018–19 trade war, bystander countries raised their exports of tariffed
  products to the US. This question applies their design to the 2025–26
  tariffs and to AI products.
- **The size of AI trade.** AI-related goods were 23% of US imports in
  2025, up 73% since 2023. Mexico and Taiwan supply about half, and 69% of
  AI imports by value were on a tariff exemption list (Waugh 2026).
- **Rerouting is contested.** China's share of US imports fell from 21% in
  2017 to 9% in 2025, with Vietnam, Mexico and Taiwan gaining (Alfaro and
  Chor 2025). The countries gaining share are themselves deeply tied into
  Chinese supply chains (Freund et al. 2024). With Vietnamese firm-level
  data, only about 9% of Vietnam's gains in 2018–19 were rerouted Chinese
  goods (Iyoha et al. 2025).
- **The gap.** No study yet covers rerouting under the 2025 tariffs, or
  rerouting of AI products.
- **Operations angle.** How a supply network adapts when one source
  country is taxed: real relocation of production vs routing goods through
  a third country.

**What makes the 2025 tariffs a good shock.**
- **Every country was tariffed, not only China.** The treatment is
  therefore the tariff gap for each product: the US tariff on China minus
  the US tariff on bystander *i*. It widened most where China was hit
  hardest relative to that bystander.
- **Many AI goods were exempted.** The 11 April 2025 exemption covered
  computers and semiconductors, while power and cooling equipment stayed
  tariffed. This gives variation in the gap among AI products as well as
  between AI and non-AI products.
- **The tariffs were reversed.** On 20 February 2026 the Supreme Court
  struck down the emergency (IEEPA) tariffs, and the gap shrank. If
  bystanders' gains fall back afterwards, they were driven by the tariffs;
  if they persist, switching suppliers had lasting costs (see section 4).

**Design, step 1: did bystanders gain?**

$$
\ln M_{iht} = \beta\,\text{Gap}_{iht} + \gamma\,(\text{Gap}_{iht} \times \text{AI}_h) + \alpha_{ih} + \delta_{ht} + \mu_{it} + \varepsilon_{iht}
$$

- *M*: US imports of HS10 product *h* from bystander country *i* in month
  *t*, January 2023 – latest month (September 2026). Estimated by Poisson
  pseudo-maximum likelihood (PPML), which keeps zero flows.
- Gap: the tariff on China minus the tariff on country *i*, from the legal
  rates. The tariff actually collected (duty ÷ value) is a robustness check.
- AI: Waugh's classification of each HS10 code by relevance to AI
  infrastructure (441 high, 2,064 medium).
- δ (product × month) absorbs the AI demand boom for each product. μ
  (country × month) absorbs anything that moves all of a country's exports,
  such as exchange rates or its overall tariff.
- **β:** within the same product and month, do countries whose advantage
  over China widened more export more to the US? **γ:** is the response
  larger for AI products?
- Event study around 2 April 2025 (the "reciprocal" tariffs), 14 May 2025
  (the US–China truce) and 20 February 2026 (the ruling).
- Sample: HS10 codes with high or medium AI relevance, plus non-AI codes in
  the same chapters (mainly 84, 85 and 90) as a comparison group. All origin
  countries except China.

**Design, step 2: rerouting or relocation?**

| Signal | What rerouting would look like | Data |
|---|---|---|
| Bystander's imports from China of the same product | Rise together with its exports of that product to the US | Comtrade, as reported by the bystander |
| New export lines | Sudden US imports of products the country never supplied before | Census |
| Unit values | The bystander's price to the US close to China's former price | Census |
| Mirror gaps | What the bystander reports shipping differs from what the US records | Comtrade vs Census |

These signals are consistent with rerouting but do not prove it; genuine
relocation can produce some of the same patterns.

**Main threats.**
- **The AI boom.** Taiwan and Mexico gained AI exports because of demand,
  regardless of tariffs. Product × month fixed effects handle this only if
  the boom raised imports from all origins of a product in proportion.
- **Short window.** About 15 months of tariffs before the ruling and 7
  months after.
- **Refunds.** The struck-down tariffs are being refunded to importers who
  file claims, so collected duties overstate the final burden. Legal rates
  are the main measure.
- **Front-loading.** Imports surged in early 2025 ahead of the tariffs; the
  event study shows it, and Q1 2025 can be dropped as a check.

**Data and access.**

| Data | Source | Access | Status |
|---|---|---|---|
| Bystanders' exports to the US (US imports by origin), HS10 × country × month: value, duty collected, units | Census International Trade API, `intltrade/imports/hs` | API, Census key. One request per HS4 heading and month takes 30–50 seconds; the AI and comparison headings take a few hours in total | ✔ tested |
| Legal tariff rates by HS10 × country, daily, from January 2025 | Yale Budget Lab Tariff Rate Tracker (release v1.2, July 2026) | GitHub release zip, no key | ✔ |
| AI relevance of each HS10 code; tariff exemption lists | Waugh (2026), GitHub `tradewartracker/ai-trade-index` | Direct CSV, no key | ✔ |
| Bystanders' imports from China, HS6 × month | UN Comtrade data API (Penn premium key) | API, key in `~/.zshenv` | ✔ monthly for Mexico, Malaysia, Thailand, Singapore, Korea, India, Indonesia, Philippines, Japan, Canada, Germany |
| China's exports to bystanders (for Vietnam, the UAE and Taiwan) | UN Comtrade, China as reporter | Same | ✔ annual only, through 2025 |
| US imports from China (the counterfactual source) | Census imports API | Same as row 1 | ✔ |

**Limits.** Vietnam, the UAE and Taiwan do not report monthly to Comtrade,
so for them the China side of step 2 is annual. HS10 codes change over time
and need a concordance. Exports to the rest of the world (the replication's
third outcome) can only come from Comtrade, so they are a secondary result
for the countries that report monthly.

---

## 2. Did AI data-center spending create a bottleneck in power equipment?

**Question.** Did the AI data-center build-out create a capacity bottleneck
in grid power equipment (transformers, generator sets, switchgear, circuit
breakers)? Did US buyers absorb it through higher import prices, more and
more distant suppliers, or a larger share of the tariff burden?

**Why it matters.**
- **AI trade is mostly not chips.** A large part of the AI import boom is
  electrical and cooling equipment, not chips (Waugh 2026).
- **Lead times exploded.** Lead times for large power transformers rose
  from about 50 weeks in 2021 to 120–210 weeks, with a supply deficit of
  about 30% (NIAC 2024; Wood Mackenzie 2025).
- **The gap.** The evidence on this bottleneck is descriptive; no
  econometric study links AI demand to equipment prices or sourcing.
- **Theory.** Prices respond more than quantities when capacity binds
  (Boehm and Pandalai-Nayar 2022, convex supply curves). The 2025 tariff
  papers measure pass-through across all goods, but not under capacity
  constraints (Fajgelbaum and Khandelwal 2026; Gopinath and Neiman 2026).

**Design.**
- **Unit:** HS10 product × origin country × quarter, 2015–2026, US imports
  of power equipment. Monthly data are used for the event-study figures.
- **Comparison:** within each product family, large size classes (bought
  by data centers and utilities) against small size classes of the same
  product, which use the same inputs and factories:

  | Family | Exposed | Comparison |
  |---|---|---|
  | Liquid-filled transformers | > 650 kVA | ≤ 650 kVA |
  | Dry-type transformers | > 500 kVA | ≤ 500 kVA |
  | Diesel generator sets | > 375 kVA | ≤ 375 kVA |
  | Switchgear assemblies | > 1,000 V | ≤ 1,000 V |
  | Circuit breakers | > 1 kV | ≤ 1,000 V |

  Static converters (HS 850440) mix server power supplies, motor drives and
  solar inverters, so they are reported separately.
- **Shock:** US data-center construction spending (monthly, seasonally
  adjusted annual rate), as a 12-month average, in logs.
- **Outcomes:**
  - unit value (value per unit);
  - quantity;
  - number of origin countries and their concentration;
  - share of imports from countries that did not supply the product
    before 2022;
  - average distance to suppliers.
- **Main regression:**

  $$
  \ln UV_{pct} = \beta\,(\text{Exposed}_p \times \ln DC_t) + \alpha_{pc} + \delta_{ct} + \eta_{f(p)t} + \varepsilon_{pct}
  $$

  - α (product × country) absorbs each supplier's typical price level.
  - δ (country × quarter) absorbs exchange rates, freight and country-wide
    tariffs.
  - η (family × quarter) absorbs anything common to a product family,
    including raw-material costs and general grid demand.
- **Event study:** Exposed × year dummies, 2022 as the base year.
- **Quantities:** estimated by PPML. If prices respond much more than
  quantities, the evidence points to a capacity constraint.
- **Tariff extension (2025–26 only):** on 18 August 2025, Section 232 steel
  tariffs were extended to transformers, covering both an exposed and a
  comparison line. Did foreign suppliers cut their prices less for the
  capacity-constrained products? That would mean US buyers bore more of the
  tariff.

**Main threat.** Utilities also buy large transformers for grid upgrades and
renewables.
- **Control:** Exposed × monthly renewable and storage capacity additions
  (EIA-860M).
- **Cleaner test:** utilities rarely buy diesel generator sets, so that
  family isolates data-center demand best.
- **Robustness:** Exposed × raw-material costs (electrical steel, copper);
  hyperscaler capex instead of construction spending.

**Data and access.**

| Data | Source | Access | Status |
|---|---|---|---|
| US imports by HS10 × country × month: value, duty collected, units | Census International Trade API, `intltrade/imports/hs` | API, Census key | ✔ 2024–25 downloaded |
| Data-center construction spending, monthly, from January 2014 | Census construction spending, `privsatime.xlsx` ("Data center" column) | Direct Excel download, no key (not in the API) | ✔ |
| Electrical-equipment orders, backlog and shipments (M3, category 35C) | Census `timeseries/eits/m3` | API, Census key | ✔ |
| Generator additions by month and technology | EIA-860M | Monthly Excel files, no key | ✔ |
| Electrical-steel imports (HS 722611, 722619) | Census imports API | Same script | ✔ |
| Copper price; backlog ratio | FRED (`PCOPPUSDM`, `A35SUS`) | Direct CSV, no key | ✔ |
| AI relevance of each HS10 code (cross-check of the exposed group) | Waugh (2026), GitHub | Direct CSV | ✔ |
| Bilateral distances | CEPII GeoDist | Direct download | ✔ |
| Hyperscaler capex (robustness) | SEC EDGAR XBRL API, or Compustat (WRDS, Penn) | API, no key / WRDS login | ✔ EDGAR |

**Limits.** No net weight is reported, so unit values are per unit, and
equipment within an HS10 line varies in size. There are only about 25 HS10
lines, so standard errors need a wild cluster bootstrap.

---

## 3. Plan for both questions

The two questions share most of their infrastructure: the Census import
downloads, the HS10 concordance, Waugh's AI classification and the Yale
tariff rates. Shared work comes first.

### Folder and code layout

The layout follows the replication study. New files:

```
Project/
├── Python/
│   ├── census_download.py          extended: product lists, HS4 requests
│   ├── construction_download.py    data-center construction spending
│   ├── eia_download.py             EIA-860M monthly generator files
│   ├── fred_download.py            copper price, backlog ratio
│   ├── m3_download.py              M3 electrical-equipment orders
│   ├── tariffs_download.py         Yale tariff tracker release
│   ├── comtrade_download.py        bystanders' imports from China
│   ├── Data Processing/
│   │   ├── concordance.py          consistent HS10 codes over time
│   │   ├── imports_panel.py        cleaned US imports panel (both questions)
│   │   ├── tariffs.py              monthly legal tariffs, China gap (Q1)
│   │   ├── q1_build.py             Q1 estimation file
│   │   └── q2_build.py             Q2 estimation file
│   └── Data Analysis/
│       ├── q1_bystanders.py        Q1 figures and regressions
│       └── q2_bottleneck.py        Q2 figures and regressions
└── Data/Raw/
    ├── Product_codes/              power_equipment.csv (Q2), ai_products.csv (Q1)
    ├── Census/  Construction/  EIA/  FRED/  M3/  Tariffs/  Waugh/  Comtrade/
```

Small raw files are tracked on GitHub. Any file over 50 MB stays out of the
repository (Overleaf limit) and is rebuilt by its script, as in the
replication.

### Phase 1: shared data (both questions)

1. **Product lists.**
   - Q2: the power-equipment list, at HS10, with family, size class and
     exposure.
   - Q1: Waugh's high- and medium-relevance HS10 codes, plus every non-AI
     HS10 code in the same HS4 headings.
2. **Census imports.**
   - Extend `census_download.py` to request by HS4 heading.
   - Q2 needs 2015–2026 for the power-equipment codes, about 90 MB.
   - Q1 needs 2023–2026 for the AI headings, a few hours of requests.
   - Both are saved as served, with the download log.
3. **HS10 concordance.** Census changes HS10 codes in January and July. Map
   all codes to a stable set using the Census concordance files. This is
   essential for Q2 (12 years) and minor for Q1 (4 years).
4. **Tariffs.** Download the Yale tracker release, and aggregate daily legal
   rates to HS10 × country × month. Collected duties come from the Census
   files.
5. **Waugh classification and exemption lists.** Download from GitHub.

### Phase 2: question-specific data

| Q1: bystanders | Q2: power equipment |
|---|---|
| Comtrade monthly: bystanders' imports from China, HS6, 2023–2026 (Mexico, Malaysia, Thailand, Singapore, Korea, India, Indonesia, Philippines, Japan, Canada, Germany) | Data-center construction spending (Excel) |
| Comtrade annual: China's exports to Vietnam, the UAE and Taiwan, 2023–2025 | EIA-860M monthly generator additions |
| Policy dates: 2 April 2025, 11 April 2025 (exemptions), 14 May 2025 (US–China truce), 20 February 2026 (ruling), 24 July 2026 (Section 122 ends) | M3 orders and backlog; copper; electrical-steel imports |
| | CEPII distances |

### Phase 3: processing

- **Shared imports panel.** Drop aggregate country rows, sum over rate
  provisions, and apply the concordance. Compute:
  - unit value = value ÷ units;
  - collected tariff = duty ÷ value;
  - trim unit-value outliers (top and bottom 1% within product).
- **Q1 estimation file:** HS10 × country × month, 2023–2026, excluding
  China.
  - Gap = legal tariff on China − legal tariff on the country.
  - AI flag.
  - Rerouting signals: the country's imports from China of the same HS6;
    first-time exporter of the product; unit-value ratio to China.
- **Q2 estimation file:** HS10 × country × quarter, 2015–2026.
  - Exposure.
  - Log data-center spending (12-month average).
  - Controls.
  - Sourcing outcomes at product × quarter (number of origins,
    concentration, new-origin share, distance).

### Phase 4: analysis

| | Q1: bystanders | Q2: power equipment |
|---|---|---|
| Descriptives | US imports of AI and non-AI goods by origin; China's share; gap distribution over time | Data-center spending, M3 backlog ratio, unit values of exposed vs comparison lines |
| Main regression | PPML of imports on gap and gap × AI, with product × month and country × month fixed effects | Unit value on exposed × log data-center spending, with product × country, country × quarter and family × quarter fixed effects |
| Main figure | Event study around April 2025 and February 2026 | Event study by year, 2022 base |
| Further results | Rerouting signals (step 2); symmetry of the response to the 2026 reversal | Quantities (PPML); sourcing outcomes; tariff extension (August 2025) |
| Inference | Clustered by HS6 product and country; wild bootstrap if clusters are few | Clustered by product; wild cluster bootstrap (about 25 products) |
| Robustness | Collected instead of legal tariffs; drop Q1 2025 (front-loading); high-relevance AI codes only; drop Mexico and Canada (USMCA) | Renewable-additions control; generator sets only; hyperscaler capex shock; HS6 level; drop Mexico and Canada |

All regressions use `pyfixest` (already in `requirements.txt`).

### Order of work

1. Phase 1, which serves both questions.
2. Q2 data and analysis first: its data are small and mostly in hand, so it
   gives a working pipeline and early results.
3. Q1 data (larger download, Comtrade), then analysis.
4. Decide which question leads the final report. The other can be a
   section or an extension: the August 2025 transformer tariff links them.

### Decisions still open

- Which bystander countries Q1 covers: all countries, or the top 30 US
  suppliers of AI goods.
- Legal or collected tariffs as Q1's main measure (legal is proposed).
- Quarterly or monthly data for the Q2 price regressions (quarterly is
  proposed).
- Whether static converters (850440) enter Q2's main sample (proposed:
  reported separately).

---

## 4. Other questions considered

- **Does sourcing come back when tariffs fall?** The 2026 reversal (the
  Supreme Court ruling of 20 February, then Section 122 and Section 301
  tariffs) as a test of switching costs. It is now part of Question 1, as
  the reversal event.
- **AI chip export controls and rerouting through Southeast Asia.** US
  controls on AI chips and servers (October 2022, October 2023, December
  2024) and Malaysia's July 2025 permit rule, using monthly Comtrade mirror
  data. Set aside because China, Taiwan, Vietnam and the UAE do not report
  monthly to Comtrade.

## References

- Alfaro, L. and Chor, D. (2025). An anatomy of the great reallocation in US supply chain trade. NBER WP 34490.
- Boehm, C. and Pandalai-Nayar, N. (2022). Convex supply curves. *American Economic Review* 112(12).
- Fajgelbaum, P., Goldberg, P., Kennedy, P., Khandelwal, A. and Taglioni, D. (2024). The US–China trade war and global reallocations. *AER: Insights* 6(2):295–312.
- Fajgelbaum, P. and Khandelwal, A. (2026). Tariffs in 2025: short-run impacts on the US economy. NBER WP 35064.
- Freund, C., Mattoo, A., Mulabdic, A. and Ruta, M. (2024). Is US trade policy reshaping global supply chains? *Journal of International Economics* 152:104011.
- Gopinath, G. and Neiman, B. (2026). The incidence of tariffs: rates and reality. BFI WP 2025-151.
- Iyoha, E., Malesky, E., Wen, J. and Wu, S. (2025). Exports in disguise? Trade rerouting during the US–China trade war. CITP WP 022.
- NIAC (2024). Addressing the critical shortage of power transformers to ensure reliability of the U.S. grid.
- Waugh, M. (2026). Trade in AI-related products. Federal Reserve Bank of Minneapolis *Quarterly Review* 46(1); NBER WP 35053.
- Wood Mackenzie (2025). Untangling the US transformer supply chain crisis.

Several of these are working papers or reports; check the final versions
before citing them in the report.
