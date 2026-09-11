#!/usr/bin/env python3
"""
Create Figure: Regional Chronological Synthesis

Shows the revised chronological framework from Kidder & Grooms 2024,
Grooms et al. 2023, Kidder Henry & Arco 2018, and Saunders et al. 2005.

Two panels:
A. Regional timeline showing Watson Brake, Jaketown, and Poverty Point
   occupation spans with construction events, exchange networks, and
   the flood/collapse event.
B. Expanded view of the construction window (3500-3000 BP) showing
   convergence of construction events and the flood termination.

Formatting follows CLAUDE.md requirements:
- Sans-serif font
- Colorblind-safe palette (Okabe-Ito derived)
- 300 DPI, 7 inch width
- No titles on figures

Author: Generated for Poverty Point JAS manuscript
"""

import numpy as np
import matplotlib.pyplot as plt
import matplotlib as mpl
from matplotlib.patches import FancyArrowPatch, Rectangle, Patch
from matplotlib.gridspec import GridSpec
import os

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUTPUT_DIR = os.path.join(PROJECT_ROOT, 'figures', 'manuscript')
os.makedirs(OUTPUT_DIR, exist_ok=True)

# Publication formatting
plt.rcParams['font.family'] = 'sans-serif'
plt.rcParams['font.size'] = 10
plt.rcParams['axes.labelsize'] = 10
plt.rcParams['axes.titlesize'] = 11
plt.rcParams['legend.fontsize'] = 8
plt.rcParams['xtick.labelsize'] = 9
plt.rcParams['ytick.labelsize'] = 9

# Colorblind-safe palette
CB = {
    'blue': '#0173B2',
    'orange': '#DE8F05',
    'green': '#029E73',
    'red': '#D55E00',
    'purple': '#CC78BC',
    'brown': '#CA9161',
    'gray': '#949494',
    'yellow': '#ECE133',
    'light_blue': '#56B4E9',
    'dark_gray': '#555555',
}

# ============================================================
# Data from processed papers (all dates in cal BP)
# ============================================================

# Watson Brake (Saunders et al. 2005)
wb_occupation = (5500, 4800)  # approximate occupation span
wb_construction = [(5500, 5300), (5100, 4900)]  # episodic, with 200+ yr hiatuses
wb_label = 'Watson Brake'

# Frenchman's Bend (Saunders et al. 2005; Greenlee personal communication 2026)
# Most dates have large SDs (+/-120 to +/-230); two reliable dates
# (Campeloma shell +/-40; charcoal +/-60) span 5600-5320 BP (2sigma)
fmb_occupation = (5600, 5320)
fmb_label = "Frenchman's Bend"

# Lower Jackson (Saunders et al. 2001; conventional MA assignment provisional
# under Kidder and Grooms 2024 chronological hygiene criteria: submound,
# multi-entity sample)
lj_event = 5500  # single isolated mound, single-event construction
lj_label = 'Lower Jackson'

# Jaketown (Grooms et al. 2023; Ward et al. 2022)
jt_phase1 = (4570, 3820)   # initial occupation with PPOs and imports
jt_phase2 = (3585, 3395)   # intensive occupation, Appalachian soapstone
jt_phase3 = (3425, 3365)   # earthwork construction
jt_phase4 = (3245, 2455)   # post-flood reoccupation
jt_feasting = 3430          # fall feasting episode before mound construction
jt_flood = 3310             # crevasse splay (Kidder Henry Arco 2018)
jt_label = 'Jaketown'

# Poverty Point (Kidder & Grooms 2024)
pp_occupation = (3650, 3050)    # type-site occupation (Table 1; ca. 1700-1100 BCE)
pp_construction = (3300, 3225)  # active construction window (micromorphology)
pp_moundA = 3261                # mean date for Mound A (Ortmann & Kidder 2013)
pp_rw3 = 3280                   # approximate Ridge West 3 (Kidder et al. 2021)
pp_label = 'Poverty Point'

# Key events
gap_wb_pp = (4700, 3650)  # 1050-year gap: Watson Brake abandonment to PP emergence
flood_event = 3310
abandonment_end = 2780

# ============================================================
# Figure
# ============================================================

# constrained layout with no tight savefig bbox, so the saved canvas is
# exactly the declared 7 in (2100 px at 300 dpi). It was 2,236 px because
# bbox_inches='tight' with pad_inches=0.2 added padding beyond the figsize.
fig = plt.figure(figsize=(7, 6), layout='constrained')
# figure=fig so constrained layout manages this grid; without it the
# long site tick labels are clipped at the canvas edge.
gs = GridSpec(2, 1, height_ratios=[1, 1.2], figure=fig)

# ------ Panel A: Full regional timeline ------
ax1 = fig.add_subplot(gs[0])

y_positions = {
    "Frenchman's Bend": 4.5,
    'Lower Jackson': 3.5,
    'Watson Brake': 2.5,
    'Jaketown': 1.5,
    'Poverty Point': 0.5,
}
bar_height = 0.6

# Frenchman's Bend (Middle Archaic; two reliable dates span 5600-5320 BP,
# many other dates have large SDs in this range or older). Solid band shows
# the reliable cluster; light extension to older dates indicates the broader
# uncertainty envelope.
ax1.barh(y_positions[fmb_label], 400, left=5350, height=bar_height,
         color=CB['purple'], alpha=0.18, edgecolor='none')
ax1.barh(y_positions[fmb_label], fmb_occupation[0] - fmb_occupation[1],
         left=fmb_occupation[1], height=bar_height, color=CB['purple'],
         alpha=0.7, edgecolor=CB['purple'], linewidth=1.0)

# Lower Jackson (single isolated mound construction event; provisional MA
# chronology under Kidder and Grooms 2024 hygiene criteria)
ax1.plot(lj_event, y_positions[lj_label], marker='D', color=CB['gray'],
         markersize=10, markeredgecolor='black', markeredgewidth=0.8, zorder=6)
ax1.errorbar(lj_event, y_positions[lj_label], xerr=150, fmt='none',
             ecolor=CB['gray'], capsize=4, linewidth=1, alpha=0.7, zorder=5)

# Watson Brake
ax1.barh(y_positions[wb_label], wb_occupation[0] - wb_occupation[1],
         left=wb_occupation[1], height=bar_height, color=CB['brown'],
         alpha=0.4, edgecolor=CB['brown'], linewidth=0.8)
for cs, ce in wb_construction:
    ax1.barh(y_positions[wb_label], cs - ce, left=ce, height=bar_height,
             color=CB['brown'], alpha=0.8, edgecolor='black', linewidth=0.5)

# Jaketown: occupation 4000-3000 BP (Table 1; Grooms et al. 2023; Ward et al.
# 2022) with the earthwork-construction sub-block. Phase detail is in Panel B.
jt_occupation_A = (4000, 3000)
ax1.barh(y_positions[jt_label], jt_occupation_A[0] - jt_occupation_A[1],
         left=jt_occupation_A[1], height=bar_height, color=CB['blue'],
         alpha=0.3, edgecolor=CB['blue'], linewidth=0.8)
ax1.barh(y_positions[jt_label], jt_phase3[0] - jt_phase3[1],
         left=jt_phase3[1], height=bar_height, color=CB['blue'],
         alpha=0.85, edgecolor='black', linewidth=0.8)

# Poverty Point
ax1.barh(y_positions[pp_label], pp_occupation[0] - pp_occupation[1],
         left=pp_occupation[1], height=bar_height, color=CB['orange'],
         alpha=0.4, edgecolor=CB['orange'], linewidth=0.8)
ax1.barh(y_positions[pp_label], pp_construction[0] - pp_construction[1],
         left=pp_construction[1], height=bar_height, color=CB['orange'],
         alpha=0.85, edgecolor='black', linewidth=0.8)

# Flood event line (limited to the LA period y-range; the flood marks
# the end of LA at PP and Jaketown but is irrelevant to the MA sites above)
ax1.axvline(x=flood_event, color=CB['red'], linewidth=2, linestyle='-',
            alpha=0.8, zorder=5, ymin=0.03, ymax=0.39)
ax1.text(flood_event - 30, 2.05, 'Flood\n3310 BP', fontsize=7,
         color=CB['red'], ha='right', va='bottom', fontweight='bold')

# Watson-Brake-to-Poverty-Point gap annotation (1,050 yr). Drawn in the
# channel between the Jaketown row (1.5) and the Watson Brake row (2.5) so
# it does not read as belonging to Jaketown.
gap_mid = (gap_wb_pp[0] + gap_wb_pp[1]) / 2
ax1.annotate('', xy=(gap_wb_pp[1], 1.99), xytext=(gap_wb_pp[0], 1.99),
             arrowprops=dict(arrowstyle='<->', color=CB['gray'],
                             lw=1.0, ls='--'))
ax1.text(gap_mid, 2.04, '~1,050 yr gap', fontsize=7, ha='center',
         color=CB['gray'], style='italic')

# Labels
ax1.set_yticks([0.5, 1.5, 2.5, 3.5, 4.5])
ax1.set_yticklabels(['Poverty Point', 'Jaketown', 'Watson Brake',
                     'Lower Jackson', "Frenchman's Bend"])
ax1.set_xlabel('Calendar years BP')
ax1.set_xlim(5800, 2200)
ax1.invert_xaxis()
ax1.set_xlim(2200, 5800)  # re-enforce after invert; ensures FMB at 5600 is visible
ax1.set_ylim(-0.1, 5.4)
ax1.spines['top'].set_visible(False)
ax1.spines['right'].set_visible(False)

# Legend for Panel A
legend_elements = [
    Patch(facecolor=CB['gray'], alpha=0.25, edgecolor='gray',
          label='Occupation'),
    Patch(facecolor=CB['gray'], alpha=0.85, edgecolor='black',
          label='Earthwork construction'),
    plt.Line2D([0], [0], color=CB['red'], linewidth=2,
               label='Crevasse splay (3310 BP)'),
]
ax1.legend(handles=legend_elements, loc='upper left', framealpha=0.9,
           fontsize=7, ncol=2)

ax1.text(0.98, 0.95, '(A)', transform=ax1.transAxes, fontsize=13,
         fontweight='bold', va='top', ha='right')

# ------ Panel B: Expanded construction window ------
ax2 = fig.add_subplot(gs[1])

# Shaded background zones
ax2.axvspan(3535, 3135, color=CB['orange'], alpha=0.08,
            label='PP occupation (95.4% hpd)')

# Jaketown phases in detail
ax2.barh(3, jt_phase2[0] - jt_phase2[1], left=jt_phase2[1], height=0.5,
         color=CB['blue'], alpha=0.4, edgecolor=CB['blue'])
ax2.barh(3, jt_phase3[0] - jt_phase3[1], left=jt_phase3[1], height=0.5,
         color=CB['blue'], alpha=0.85, edgecolor='black', linewidth=0.8)

# Jaketown feasting event (Grooms et al. 2023:1464, citing Ward et al.
# 2022:769). Marker sits on the Jaketown row (y=3) at 3430 cal BP, just
# before Jaketown earthwork construction (jt_phase3, 3425-3365 cal BP).
# set_xlim(3700, 2700) followed by invert_xaxis() leaves BP increasing left
# to right, so 'jt_feasting + 20' moved the label RIGHT, onto the phase-2
# occupation bar, and the comment that used to sit here claimed the
# opposite. The label now drops into the empty channel between the Jaketown
# and Poverty Point rows, offset in display points so the inverted axis
# cannot flip it again, with a short leader keeping the attribution clear.
ax2.plot(jt_feasting, 3, marker='v', color=CB['green'], markersize=10,
         zorder=5)
ax2.annotate('Fall feasting\n(Jaketown)', xy=(jt_feasting, 3),
             xytext=(0, -19), textcoords='offset points',
             fontsize=7, color=CB['green'], ha='center', va='top',
             fontweight='bold', linespacing=1.05,
             arrowprops=dict(arrowstyle='-', color=CB['green'], lw=0.6,
                             shrinkA=0, shrinkB=3))

# Poverty Point occupation
ax2.barh(2, pp_occupation[0] - pp_occupation[1], left=pp_occupation[1],
         height=0.5, color=CB['orange'], alpha=0.3, edgecolor=CB['orange'])

# PP construction window
ax2.barh(2, pp_construction[0] - pp_construction[1],
         left=pp_construction[1], height=0.5, color=CB['orange'],
         alpha=0.85, edgecolor='black', linewidth=0.8)

# Individual construction events
ax2.plot(pp_moundA, 1, marker='s', color=CB['orange'], markersize=10,
         zorder=5, markeredgecolor='black', markeredgewidth=0.5)
ax2.annotate('Mound A\n(3261 BP, <90 days)', xy=(pp_moundA, 1.0),
             xytext=(11, 0), textcoords='offset points',
             fontsize=7, color=CB['dark_gray'], ha='left', va='center')

ax2.plot(pp_rw3, 0.5, marker='D', color=CB['orange'], markersize=8,
         zorder=5, markeredgecolor='black', markeredgewidth=0.5)
ax2.annotate('Ridge West 3\n(days to weeks)', xy=(pp_rw3, 0.5),
             xytext=(11, 0), textcoords='offset points',
             fontsize=7, color=CB['dark_gray'], ha='left', va='center')

# Flood event
ax2.axvline(x=flood_event, color=CB['red'], linewidth=2.5, alpha=0.8,
            zorder=5)

# Abandonment zone
ax2.axvspan(flood_event, abandonment_end, color=CB['red'], alpha=0.08)
ax2.text((flood_event + abandonment_end) / 2, 3.7,
         '530-year abandonment', fontsize=8, ha='center',
         color=CB['red'], style='italic')

# Arrow showing convergence
ax2.annotate('', xy=(3300, 3.9), xytext=(3425, 3.9),
             arrowprops=dict(arrowstyle='->', color=CB['purple'],
                             lw=1.5))
ax2.annotate('', xy=(3300, 3.65), xytext=(3535, 3.65),
             arrowprops=dict(arrowstyle='->', color=CB['purple'],
                             lw=1.5))
ax2.text(3620, 3.77, 'Convergence', fontsize=8, color=CB['purple'],
         fontweight='bold', ha='left')

# Exchange network annotations
ax2.annotate('Soapstone exchange begins', xy=(3585, 2.7),
             fontsize=7, color=CB['blue'], ha='center',
             style='italic')

# Post-flood annotation
ax2.text(2900, 0.2,
         'Post-flood: no monuments,\nno exchange, no lapidary art',
         fontsize=7, color=CB['red'], ha='center', va='center',
         bbox=dict(boxstyle='round,pad=0.3', facecolor='white',
                   edgecolor=CB['red'], alpha=0.8))

# Labels
ax2.set_yticks([0.5, 1, 2, 3])
ax2.set_yticklabels(['Ridge West 3', 'Mound A', 'Poverty Point\n(occupation)',
                     'Jaketown'])
ax2.set_xlabel('Calendar years BP')
ax2.set_xlim(3700, 2700)
ax2.invert_xaxis()
ax2.set_ylim(-0.2, 4.2)
ax2.spines['top'].set_visible(False)
ax2.spines['right'].set_visible(False)

ax2.text(0.02, 0.95, '(B)', transform=ax2.transAxes, fontsize=13,
         fontweight='bold', va='top')

# Save
plt.savefig(os.path.join(OUTPUT_DIR, 'figure_10_regional_chronology.png'),
            dpi=300, facecolor='white')
plt.savefig(os.path.join(OUTPUT_DIR, 'figure_10_regional_chronology.pdf'),
            facecolor='white')
plt.close()

print("Figure saved to figures/manuscript/figure_10_regional_chronology.png")
print("Figure saved to figures/manuscript/figure_10_regional_chronology.pdf")
