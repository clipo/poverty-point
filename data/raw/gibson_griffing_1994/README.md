# Gibson and Griffing 1994, Table 2

Source: Gibson, Jon L., and David L. Griffing. 1994. Only a Stone's Throw Away: Exchange in the Poverty Point Hinterland. *Louisiana Archaeology* 17 (for 1990):207-250. Table 2, "Breakdown of cherts/flints in all chipped stone categories", printed p. 224.

`table2_chipped_stone.csv` is a transcription of the printed table. Every cell was checked against the page image on 2026-12-01.

Columns: LPC, local pebble chert; NOV, novaculite; NGF, northern gray flint; WHI, white or Crescent Hills chert; OTEX, other exotic flint. The class key is the table's own. `distance_km` is the table's D (KM), which the text says is measured from Mound A (p. 232).

Notes on the transcription.

- Cells are as printed. The Poverty Point distance is the source's dash. The Locality 2 novaculite cell is the source's `~`, which the table footnote explains: counts for novaculite and white cherts are combined there and listed under WHI.
- The Alexander Point cells sum to 1,089 and the printed total is 1,119. Every other row sums to its printed total. Shares computed in this project use cell sums.
- The Poverty Point row is a sample assembled from published tables (p. 225), not a site total.
- `source_group` is added by this project from the source's text (pp. 228-229): SCOT is Stockland, Copes, and Terral Lewis; WHOAA is West of Neeley, Hendrix, Owens, Arledge, and Aaron. Insley is in neither group. It is not a column of the printed table.
- The table key spells the site "West of Neely".
- The division of the classes into local (LPC) and non-local (the other four) is the source's and has not been checked against geological sourcing.

Use. `scripts/analysis/gibson_griffing_table2_shares.py` computes the non-local share of each row for the descriptive table in Supplemental section S14. The shares describe the composition of samples. They do not measure the amount of non-local stone at a site, and no model is fitted to them.
