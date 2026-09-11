# Distance-Decay Test Results

## Data Sources

All artifact counts are drawn from Webb (1968, 1982) as documented in
the verified claims files (`docs/references/claims/webb_1968_claims.md`
and `docs/references/claims/webb_1982_claims.md`).

## Archaeological Data

| Material | Distance (km) | Count | Source |
|----------|--------------|-------|--------|
| Novaculite | 250 | 785 | Webb 1982 Table 9; Webb 1968 p. 311 |
| Quartz crystals | 300 | 395 | Webb 1982 Table 17, p. 64 |
| Hematite/magnetite plummets | 400 | 2,790 | Webb 1982 p. 56 |
| Galena | 800 | 740 | Webb 1982 Claim 44 |
| Steatite | 900 | 4,945 | Webb 1982 p. 45 |
| Copper | 1600 | 155 | Webb 1982 Table 14 |

### Notes on counts

**Novaculite (785 items):** Calculated from Webb 1982 Table 9 material
percentages applied to assemblage totals. Projectile points: 6.40% of
10,214 total = 654 (Webb 1968 p. 311). Microflints: 0.57% of ~23,000
= ~131 (Webb 1968 p. 312). Total: ~785. Source: Ouachita Mountains,
AR (~250 km).

**Quartz crystals (395):** Raw material count from Webb 1982 Table 17
(p. 64). Source: Arkansas near Hot Springs (~300 km; Webb 1956 p. 104).

**Hematite/magnetite plummets (2,790):** Webb 1982 p. 56, Claim 36.
78% hematite, 22% magnetite. Sources are multiple locations; conservative
distance estimate ~400 km. Webb interprets as bola weights; Lipo (2012)
suggests loom weights. Included as clearly non-local material requiring
long-distance acquisition of heavy iron ores.

**Galena (740):** 702 masses + 38 finished objects. Webb 1982 Claim 44.
Source: Potosi, Missouri (~800 km), confirmed by trace element analysis
(Webb 1982 Claim 45).

**Steatite (4,945):** Total fragments: 2,221 from general midden + 2,724
from cache west of Mound A. Webb 1982 p. 45, Claim 41. Source: NE Alabama /
NW Georgia (~900 km), confirmed by mineralogical analysis (Webb 1982 Claim 42).
The cache may represent a single depositional event, so a midden-only analysis
(2,221 fragments) is also reported.

**Copper (155):** Webb 1982 Table 14, Claim 43. Source: Great Lakes region
(~1,600 km).

## Model Fit: Full Dataset (all steatite)

- Fitted lambda: 1085 km (SE: 1348 km)
- 95% CI for lambda: [-1558, 3727] km
- R-squared: 0.1392
- Scale parameter A: 1706

### Hypothesis test (H0: lambda = 500 km)

- t-statistic: 0.940
- p-value: 0.4002
- Reject at alpha = 0.05: No

### Predicted vs observed counts (full dataset)

| Material | Distance (km) | Observed | Predicted (fitted) | Predicted (lambda=500) |
|----------|--------------|----------|-------------------|----------------------|
| Novaculite | 250 | 785 | 1,355 | 1,035 |
| Quartz crystals | 300 | 395 | 1,294 | 937 |
| Hematite/magnetite plummets | 400 | 2,790 | 1,180 | 767 |
| Galena | 800 | 740 | 816 | 345 |
| Steatite | 900 | 4,945 | 744 | 282 |
| Copper | 1600 | 155 | 390 | 70 |

## Model Fit: Steatite Midden-Only (excluding cache)

- Fitted lambda: 963 km (SE: 846 km)
- 95% CI for lambda: [-696, 2621] km
- R-squared: 0.2443
- Scale parameter A: 1622

### Hypothesis test (H0: lambda = 500 km)

- t-statistic: 1.052
- p-value: 0.3521
- Reject at alpha = 0.05: No

## Assessment

The relationship between artifact count and source distance does not follow
a simple exponential distance-decay pattern. The most conspicuous deviation
is steatite, which at 900 km has the highest count of any exotic material
(4,945 fragments, or 2,221 excluding the cache). Similarly, hematite/magnetite
plummets at ~400 km have very high counts (2,790), while quartz crystals at
300 km have relatively few (395).

These deviations indicate that raw artifact counts are governed by multiple
factors beyond transport distance:

1. **Material utility**: Steatite served a practical cooking vessel function,
   driving demand independent of signaling value. Plummets had utilitarian
   functions (bola weights or loom weights).
2. **Fragmentation**: Steatite vessels break into many fragments; a single
   vessel may contribute dozens of sherds to the count. Copper objects are
   small and durable.
3. **Source abundance**: Steatite outcrops in the southern Appalachians are
   extensive; native copper deposits are geographically constrained.
4. **Depositional events**: The 2,724-fragment steatite cache may represent
   a single ritual or storage deposit.

The exponential decay model p(d) = exp(-d/500) is better understood as a
model of acquisition *probability* per interaction event, not as a predictor
of raw artifact counts. To properly test the distance-decay prediction,
counts would need to be normalized by estimated source abundance, vessel
fragmentation rates, material durability, and utilitarian demand. With only
six data points and substantial confounds, the archaeological data neither
confirm nor refute the lambda = 500 km assumption.
