# NOAA records for Louisiana Climate Division 2 (state 16, division 02)

Extracted on 2026-11-30 from public NOAA files. Each file holds only the rows for division 1602.

| File | Source file | Content |
|---|---|---|
| `lbda_jja_pmdi_recalib_2015_division_1602.txt` | `https://www.ncei.noaa.gov/pub/data/paleo/drought/CDiv-LBDP-Recalib-JJA-PMDI-2015.txt` | June-August Palmer Modified Drought Index by year, 997 to 2015. Tree-ring reconstruction (Living Blended Drought Atlas, Cook et al. 2010) through 1978, instrumental from 1979. Row key: division (4), element 08, year (4). |
| `climdiv_pcpndv_*` | `https://www.ncei.noaa.gov/monitoring-content/data/us/climdiv/monthly/current/climdiv-pcpndv-v1.0.0-20261105` | Monthly precipitation, inches, 1895 to 2026 |
| `climdiv_tmpcdv_*` | same directory, `tmpcdv` | Monthly mean temperature, degrees F |
| `climdiv_pdsidv_*` | same directory, `pdsidv` | Monthly Palmer Drought Severity Index |
| `climdiv_pmdidv_*` | same directory, `pmdidv` | Monthly Palmer Modified Drought Index |

Row key for the climdiv files: division (4), element code (2), year (4), then twelve monthly values. Missing values are -99.99 (2026 is incomplete and is not used).

Used by `scripts/analysis/tree_ring_climate.py`.
