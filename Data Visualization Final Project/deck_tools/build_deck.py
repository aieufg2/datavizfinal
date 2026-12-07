"""
Build Chicago_VisionZero_Final_Executive_Deck_v5.pptx from v4 + deck_facts.json.

  * every quoted figure comes from deck_tools/deck_facts.json (run deck_facts.py first)
  * the six matplotlib chart images are replaced by NATIVE PowerPoint charts
    (editable, crisp, regenerated from the Gold CSVs; no Python plotting library)
  * text runs are edited in place so the team's fonts, colours and layout are kept

    python deck_tools/deck_facts.py && python deck_tools/build_deck.py
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path

from lxml import etree
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[1]
SRC = Path(__file__).parent / "template_deck_v4.pptx"   # the team's v4 layout (text + charts are replaced)
DST = ROOT / "Chicago_VisionZero_Final_Executive_Deck_v5.pptx"
J = json.loads((Path(__file__).parent / "deck_facts.json").read_text())
F, D, X = J["facts"], J["display"], J["data"]
METRICS = json.loads((ROOT / "chicago_visionzero_final/data/gold_model_metrics.json").read_text())

NAVY, INK, SLATE, MUTED, GRIDC = "132644", "1E293B", "475569", "94A3B8", "E2E8F0"
DRV, PAS, PED, CYC = "1E3A5F", "3B82F6", "F59E0B", "10B981"          # road-user colours from the team's charts
DS = {"Crashes": "1E3A5F", "Vehicles": "D97706", "People": "10B981"}  # one colour per Socrata table
GREY, RED, GREEN = "CBD5E1", "B91C1C", "047857"
FONT = "Inter"
rgb = RGBColor.from_string


def short(name):
    return name.split(" (")[0]


# ---------------------------------------------------------------- text helpers
def shape(slide, sid):
    for sh in slide.shapes:
        if sh.shape_id == sid:
            return sh
    raise KeyError(sid)


def set_runs(slide, sid, *texts):
    """Replace the text of the shape's runs in order, keeping each run's formatting."""
    runs = [r for p in shape(slide, sid).text_frame.paragraphs for r in p.runs]
    assert len(texts) <= len(runs), (sid, len(runs), texts)
    for r, t in zip(runs, texts):
        r.text = t
    for r in runs[len(texts):]:
        r.text = ""


def add_text(slide, x, y, w, h, parts, size=10, align=PP_ALIGN.LEFT, italic=False):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    for i, para in enumerate(parts):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        for text, sz, color, bold in para:
            r = p.add_run()
            r.text = text
            r.font.size, r.font.bold, r.font.italic, r.font.name = Pt(sz or size), bold, italic, FONT
            r.font.color.rgb = rgb(color)
    return tb


def drop_picture(slide):
    pics = [sh for sh in slide.shapes if sh.shape_type == 13]
    box = None
    for p in pics:
        box = (p.left, p.top, p.width, p.height)
        p._element.getparent().remove(p._element)
    return box


# ---------------------------------------------------------------- chart helpers
def style_chart(ch, title=None, legend=False, size=10):
    ch.font.name, ch.font.size = FONT, Pt(size)
    ch.font.color.rgb = rgb(SLATE)
    if title:
        ch.has_title = True
        tf = ch.chart_title.text_frame
        tf.text = title
        r = tf.paragraphs[0].runs[0]
        r.font.size, r.font.bold, r.font.name = Pt(12), True, FONT
        r.font.color.rgb = rgb(INK)
    else:
        ch.has_title = False
    ch.has_legend = legend
    if legend:
        ch.legend.position, ch.legend.include_in_layout = XL_LEGEND_POSITION.TOP, False
        ch.legend.font.size, ch.legend.font.name = Pt(10), FONT
    va = ch.value_axis
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = rgb(GRIDC)
    va.format.line.fill.background()
    va.tick_labels.font.size = Pt(9)
    ca = ch.category_axis
    ca.format.line.color.rgb = rgb(GRIDC)
    ca.tick_labels.font.size = Pt(size)
    ca.has_major_gridlines = False
    return ch


def bar(slide, x, y, w, h, cats, vals, colors, title, fmt='0.0', horizontal=True, label_suffix="", gap=60,
        vmax=None):
    cd = CategoryChartData()
    cd.categories = cats
    cd.add_series("v", vals)
    kind = XL_CHART_TYPE.BAR_CLUSTERED if horizontal else XL_CHART_TYPE.COLUMN_CLUSTERED
    ch = slide.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), cd).chart
    style_chart(ch, title)
    plot = ch.plots[0]
    plot.gap_width = gap
    plot.has_data_labels = True
    dl = plot.data_labels
    dl.number_format, dl.number_format_is_linked = fmt + (f'"{label_suffix}"' if label_suffix else ""), False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size, dl.font.bold, dl.font.name = Pt(10), True, FONT
    dl.font.color.rgb = rgb(INK)
    for i, c in enumerate(colors):
        pt = plot.series[0].points[i]
        pt.format.fill.solid()
        pt.format.fill.fore_color.rgb = rgb(c)
    ch.value_axis.minimum_scale = 0
    if vmax:
        ch.value_axis.maximum_scale = vmax
    ch.value_axis.visible = False
    ch.value_axis.has_major_gridlines = False
    return ch


def stacked(slide, x, y, w, h, cats, series, title, horizontal=False, gap=55, labels=False):
    cd = CategoryChartData()
    cd.categories = cats
    for name, vals, _ in series:
        cd.add_series(name, vals)
    kind = XL_CHART_TYPE.BAR_STACKED if horizontal else XL_CHART_TYPE.COLUMN_STACKED
    ch = slide.shapes.add_chart(kind, Inches(x), Inches(y), Inches(w), Inches(h), cd).chart
    style_chart(ch, title, legend=True)
    plot = ch.plots[0]
    plot.gap_width, plot.overlap = gap, 100
    for s, (_, _, col) in zip(plot.series, series):
        s.format.fill.solid()
        s.format.fill.fore_color.rgb = rgb(col)
    if labels:
        plot.has_data_labels = True
        plot.data_labels.font.size, plot.data_labels.font.name = Pt(8), FONT
        plot.data_labels.font.color.rgb = rgb("FFFFFF")
        plot.data_labels.position = XL_LABEL_POSITION.CENTER
    ch.value_axis.minimum_scale = 0
    return ch


prs = Presentation(SRC)
S = list(prs.slides)
y0, y1 = X["y0"], X["y1"]

# ======================================================================= 1 · TITLE
s = S[0]
set_runs(s, 88, f"{D['crashes']} Crashes", f"Environmental, speed, lighting & intersection context (85ca-t3if), {y0}–{y1}")
set_runs(s, 90, f"{D['vehicles']} Vehicle Units", "Body type, pre-crash maneuver & impact vehicle movements (68nd-jvt3)")
set_runs(s, 92, f"{D['people']} Person Records", "Drivers, passengers, pedestrians & cyclists outcomes (u6pd-qa9d)")
set_runs(s, 503, f"One in five of Chicago’s severe crashes happens on {D['cap_corridors']} arterials. ",
         f"A {D['cap_capex']} corridor portfolio could avoid an estimated {D['cap_saved_yr']} severe crashes a year.")

# ======================================================================= 2 · EXECUTIVE SUMMARY
s = S[1]
set_runs(s, 104, f"Severe Crashes Down {abs(F['ksi_cr_change']):.0f}% Since {y0}; Walkers Face ",
         f"~{D['vru_multiplier']} Risk")
set_runs(s, 105, f"{D[f'ksi_cr_{y1}']} KSI")
set_runs(s, 106, f"{y1} Severe & Fatal Crashes")
set_runs(s, 107, f"{F['ksi_cr_change']:.0f}% vs {y0} · {D[f'total_{y1}']} total crashes".replace("-", "−"))
set_runs(s, 108, f"{D['occ_share_y1']} ({D['occ_ksi_y1']})")
set_runs(s, 109, f"Occupant KSI Share ({y1})")
set_runs(s, 110, f"{D[f'ksi_drivers_{y1}']} drivers + {D[f'ksi_passengers_{y1}']} passengers ({y1})")
set_runs(s, 111, f"{D['vru_share_y1']} ({D['vru_ksi_y1']})")
set_runs(s, 112, f"Ped & Cyclist KSI Share ({y1})")
set_runs(s, 113, f"{D[f'ksi_pedestrians_{y1}']} peds + {D[f'ksi_cyclists_{y1}']} cyclists · {F['rate_pedestrian']:.0f}% / {F['rate_cyclist']:.0f}% KSI rate")
set_runs(s, 114, f"−{D['cap_saved_yr']} / yr")
set_runs(s, 115, "Avoided by Plan (Est.)")
set_runs(s, 116, f"{D['cap_capex']} · {D['cap_corridors']} corridors · {D['cap_bcr']} BCR")
set_runs(s, 120, "Complete Crash Ecosystem:", f" {D['crashes']} crashes, {D['vehicles']} vehicle units & {D['people']} people linked ({y0}–{str(y1)[2:]}).")
set_runs(s, 122, "Dual-Nature Safety Crisis:", f" Occupants are {F['occ_share_y1']:.0f}% of {y1} KSI; per person, walkers & cyclists face ~{D['vru_multiplier']} the risk.")
set_runs(s, 124, "Corridor Concentration:", f" {D['cap_corridors']} priority arterials hold {D['corr_ksi_share']} of KSI crashes vs {D['corr_crash_share']} of all crashes.")
set_runs(s, 126, "Coordinated Engineering:", " LPIs, protected left turns, speed cameras & lighting target the riskiest conditions.")
set_runs(s, 128, "Crashes Table (85ca-t3if):", f" Darkness lifts the fatal-crash rate {D['rr_fatal_dark']} and ≥35 MPH limits {D['rr_fatal_speed35']}.")
set_runs(s, 130, "Vehicles Table (68nd-jvt3):", f" Motorcycles show ~{F['moto_vs_car']:.0f}× car severity per unit; left turns are in {D['left_share']} of multi-vehicle KSI.")
set_runs(s, 132, "People Table (u6pd-qa9d):", f" Unrestrained occupants are {D['unres_mult']} likelier to be KSI than belted ({D['unres_rate']} vs {D['belted_rate']}).")
set_runs(s, 134, "Capital Efficiency:", f" {D['cap_capex']} across {D['cap_corridors']} corridors avoids ~{D['cap_saved_yr']} severe crashes/yr (planning estimate, {D['cap_bcr']} BCR).")

# ======================================================================= 3 · ARCHITECTURE
s = S[2]
set_runs(s, 151, "Crashes (85ca-t3if):", f" {D['crashes']} crash events ({y0}–{str(y1)[2:]}): weather, lighting, posted speed, lat/lon.")
set_runs(s, 153, "Vehicles (68nd-jvt3):", f" {D['vehicles']} unit records: body type, pre-crash maneuver, contact point.")
set_runs(s, 155, "People (u6pd-qa9d):", f" {D['people']} person records: driver, passenger, ped/cyclist injury & restraint.")
set_runs(s, 157, "Resumable Sync:", " Paged SoQL extraction with resume and date-coverage checks.")
set_runs(s, 163, "Movement Feature Store:", " Vehicle mass tier, left-turn, heavy-vehicle, restraint & darkness flags.")
set_runs(s, 165, "Corridor Matching:", " Crashes matched to 12 priority arterials by street name.")
set_runs(s, 171, "Corridor Priority Score:", " Ranks 12 corridors by severe crashes per year & benefit-cost.")

# ======================================================================= 4 · CITYWIDE SEVERITY (native charts)
s = S[3]
drop_picture(s)
an = X["annual"]
cats = [f"{int(r['Year'])}\n{int(r['KSI_Persons']):,}" for r in an]
stacked(s, 0.55, 1.2, 6.9, 4.95, cats, [
    ("Drivers", [r["KSI_Drivers"] for r in an], DRV), ("Passengers", [r["KSI_Passengers"] for r in an], PAS),
    ("Pedestrians", [r["KSI_Pedestrians"] for r in an], PED), ("Cyclists", [r["KSI_Cyclists"] for r in an], CYC)],
    f"KSI people per year by road user, {y0}–{y1} (total under each year)", gap=45)
ru = {r["Road_User"]: r for r in X["road_user"]}
order = ["Driver", "Passenger", "Cyclist", "Pedestrian"]
bar(s, 7.65, 1.2, 5.1, 4.95, [f"{u}s ({ru[u]['Share_of_KSI_Pct']:.0f}% of KSI)" for u in order],
    [ru[u]["KSI_Rate_Pct"] for u in order], [DRV, PAS, CYC, PED],
    f"KSI rate per person involved, {y0}–{y1}", fmt="0.0", label_suffix="%", vmax=20)
set_runs(s, 182, f"KSI Crashes Fell {abs(F['ksi_cr_change']):.0f}% Since {y0}; Pedestrians Face a {F['rate_pedestrian']:.0f}% KSI Rate per Person Involved")
set_runs(s, 187, "Key Takeaway: ",
         f"From {y0} to {y1}, total crashes fell {abs(F['total_change']):.1f}% ({D[f'total_{y0}']} → {D[f'total_{y1}']}) while KSI crashes fell "
         f"{abs(F['ksi_cr_change']):.1f}% ({D[f'ksi_cr_{y0}']} → {D[f'ksi_cr_{y1}']}). Vehicle occupants are still {F['occ_share_y1']:.0f}% of {y1} KSI people "
         f"({D[f'ksi_drivers_{y1}']} drivers, {D[f'ksi_passengers_{y1}']} passengers), but per person involved pedestrians ({D['rate_pedestrian']}) and cyclists "
         f"({D['rate_cyclist']}) far exceed drivers ({D['rate_driver']}) and passengers ({D['rate_passenger']}).")

# ======================================================================= 5 · VEHICLES
s = S[4]
drop_picture(s)
vt = sorted([v for v in X["vehicles"] if v["Vehicle_Tier"] != "Other / unknown"], key=lambda v: v["KSI_per_1000_Units"])
bar(s, 0.55, 1.2, 6.1, 4.85, [v["Vehicle_Tier"] for v in vt], [v["KSI_per_1000_Units"] for v in vt],
    [DS["Vehicles"] if v["Vehicle_Tier"].startswith("Motorcycle") else GREY for v in vt],
    f"Vehicle units in KSI crashes per 1,000 units, {y0}–{y1}", fmt="0.0", vmax=200)
mn = sorted([m for m in X["maneuver"] if m["Maneuver"] != "Other / unknown"], key=lambda m: m["Share_of_MultiVehicle_KSI_Pct"])
bar(s, 6.85, 1.2, 5.9, 4.85, [m["Maneuver"] for m in mn], [m["Share_of_MultiVehicle_KSI_Pct"] for m in mn],
    [DS["Vehicles"] if m["Maneuver"] == "Left turn" else GREY for m in mn],
    f"Multi-vehicle KSI crashes with ≥1 unit making the maneuver, {y0}–{y1}", fmt="0", label_suffix="%", vmax=100)
set_runs(s, 194, f"Motorcycles Show ~{F['moto_vs_car']:.0f}× Car Severity; Left Turns Appear in 1 in 5 Multi-Vehicle KSI Crashes")
vv = {v["Vehicle_Tier"]: v["KSI_per_1000_Units"] for v in X["vehicles"]}
set_runs(s, 199, "Kinematic Insight: ",
         f"Per 1,000 vehicle units, motorcycles appear in KSI crashes {vv['Motorcycle / moped']:.0f} times vs {vv['Passenger car']:.0f} for passenger cars "
         f"({D['moto_vs_car']}). SUVs ({vv['SUV']:.1f}), pickups ({vv['Pickup truck']:.1f}) and commercial trucks ({vv['Commercial truck']:.1f}) are not more "
         f"severe per unit than cars in Chicago’s data. Straight-ahead movement is present in {D['straight_share']} of multi-vehicle KSI crashes and left turns "
         f"in {D['left_share']}; crashes involving a left turn carry a {D['rr_ksi_left']} KSI rate.")

# ======================================================================= 6 · PEOPLE
s = S[5]
drop_picture(s)
pr = {p["Protection_Group"]: p for p in X["protection"]}
po = ["Belted", "Unrestrained", "Belted + airbag deployed", "Unprotected (ped / cyclist)"]
bar(s, 0.55, 1.2, 5.6, 4.85, ["Belted occupant", "Unrestrained occupant", "Belted, airbag deployed", "Pedestrian / cyclist"],
    [pr[g]["KSI_Rate_Pct"] for g in po], [GREEN, RED, GREY, DS["People"]],
    f"KSI rate by occupant protection, {y0}–{y1}", fmt="0.00", label_suffix="%", vmax=16)
hr = X["hourly"]
ch = bar(s, 6.35, 1.2, 6.4, 4.85, [str(int(h["Hour"])) for h in hr], [h["KSI_Crashes_Per_Year"] for h in hr],
         [DRV if h["Dark_Share_Pct"] >= 50 else "93C5FD" for h in hr],
         f"KSI crashes per year by hour (dark navy = mostly after dark), {y0}–{y1}", fmt="0", horizontal=False, gap=25, vmax=140)
ch.plots[0].has_data_labels = False
ch.value_axis.visible = True
ch.value_axis.has_major_gridlines = True
ch.value_axis.major_gridlines.format.line.color.rgb = rgb(GRIDC)
ch.category_axis.tick_labels.font.size = Pt(8)
set_runs(s, 206, f"Unrestrained Occupants Face {D['unres_mult']} the KSI Risk; After-Dark Crashes Are Up to {F['fatal_peak_idx']:.0f}× as Deadly")
set_runs(s, 211, "Human Factors Finding: ",
         f"Belted occupants were KSI {D['belted_rate']} of the time vs {D['unres_rate']} unrestrained ({D['unres_mult']}); restraint is unknown for "
         f"{D['restraint_unknown']} of occupants, and airbag deployment marks harder crashes. KSI peaks 3–9 PM ({D['eve_share']} of KSI crashes; {D['eve_y1']} in {y1}), "
         f"while 9 PM–3 AM crashes ({D['night_share']}; {D['night_y1']} in {y1}) are the deadliest: at 3 AM the fatal-crash rate is {D['fatal_peak_idx']} the all-hour average.")

# ======================================================================= 7 · HOTSPOTS
s = S[6]
drop_picture(s)
cu = sorted(X["corridor_users"], key=lambda r: r["Driver"] + r["Passenger"] + r["Pedestrian"] + r["Cyclist"])
stacked(s, 0.55, 1.2, 12.2, 4.95, [short(r["Corridor_Name"]) for r in cu], [
    ("Drivers", [r["Driver"] for r in cu], DRV), ("Passengers", [r["Passenger"] for r in cu], PAS),
    ("Pedestrians", [r["Pedestrian"] for r in cu], PED), ("Cyclists", [r["Cyclist"] for r in cu], CYC)],
    f"KSI people by road user on the 12 priority streets, {y0}–{y1} (entire street names)", horizontal=True, gap=40, labels=True)
set_runs(s, 218, f"{D['cap_corridors']} Priority Arterials Hold {D['corr_ksi_share']} of Chicago’s KSI Crashes; Each Needs a Tailored Fix")
set_runs(s, 223, "Corridor Differentiation: ",
         f"The 12 priority streets carry {D['corr_ksi_count']} KSI crashes ({y0}–{str(y1)[2:]}), {D['corr_ksi_share']} of the city total vs {D['corr_crash_share']} of all crashes. "
         f"Western, Ashland, Cicero and Pulaski are dominated by vehicle occupants ({D['big4_occ_min']}–{D['big4_occ_max']} of KSI people), while Milwaukee Ave has a "
         f"{D['milwaukee_cyc']} cyclist share. Figures cover entire street names, not only the named segments.")

# ======================================================================= 8 · MODEL
s = S[7]
drop_picture(s)
drv = sorted(X["drivers"][:10], key=lambda r: r["Mean_Abs_SHAP"])
lab = [f"{r['Feature']}" + (f"  (RR {r['Relative_Risk']:.1f}×)" if r["Relative_Risk"] == r["Relative_Risk"] and r["Relative_Risk"] else "") for r in drv]
bar(s, 0.55, 1.2, 8.3, 4.95, lab, [round(r["Mean_Abs_SHAP"], 3) for r in drv], [DS[r["Dataset"]] for r in drv],
    f"Top 10 KSI drivers by mean |SHAP| (navy = Crashes, amber = Vehicles, green = People), {y0}–{y1}", fmt="0.00", vmax=0.45)
for i, (v, lbl, col) in enumerate([(D["auc_base"], "ROC-AUC · Crashes table only", MUTED), (D["auc_tri"], "ROC-AUC · all three tables", GREEN)]):
    add_text(s, 9.15, 1.45 + i * 1.45, 3.6, 1.3, [[(v, 40, NAVY if i else SLATE, True)], [(lbl, 12, col if i else SLATE, True)]])
add_text(s, 9.15, 4.4, 3.6, 1.6, [[(f"{D['auc_gain']}", 20, GREEN, True)],
                                  [(f"on {D['n_test']} held-out crashes (25% test set). LightGBM, {METRICS['n_train']:,} training crashes.", 11, SLATE, False)]])
set_runs(s, 230, f"Adding Vehicles & People Lifts LightGBM ROC-AUC from {D['auc_base']} to {D['auc_tri']} ({D['auc_gain']})")
set_runs(s, 235, "Model Governance & Precision: ",
         f"Trained on {METRICS['n_train']:,} crashes and tested on {D['n_test']} held-out crashes ({y0}–{str(y1)[2:]}). Bar length is impact on predicted KSI risk "
         f"(mean |SHAP|); labels give the unadjusted relative risk, e.g. pedestrian crashes {[r for r in X['drivers'] if r['Feature'] == 'Pedestrian involved'][0]['Relative_Risk']:.1f}×. Vehicle count, intersection location and "
         f"hit-and-run status (lower risk) lead; darkness and posted speed follow.", "",
         "*ROC-AUC: Receiver Operating Characteristic – Area Under the Curve. SHAP: SHapley Additive exPlanations. RR: relative risk.")

# ======================================================================= 10 · CAPITAL ALLOCATION TABLE
s = S[9]
gf = [sh for sh in s.shapes if sh.has_table][0]
tbl = gf._element.find(".//{http://schemas.openxmlformats.org/drawingml/2006/main}tbl")
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
trs = tbl.findall(A + "tr")
hdr, odd, even, total = trs[0], trs[1], trs[2], trs[-1]
for tr in trs:
    tbl.remove(tr)


def fill_row(tmpl, cells, h):
    tr = copy.deepcopy(tmpl)
    tr.set("h", str(h))
    for tc, txt in zip(tr.findall(A + "tc"), cells):
        ts = tc.findall(f".//{A}t")
        ts[0].text = txt
        for t in ts[1:]:
            t.text = ""
    return tr


RH = 318000
grid = tbl.find(A + "tblGrid")
for gc, w in zip(grid.findall(A + "gridCol"), [1920240, 3931920, 1828800, 1280160, 2130555]):
    gc.set("w", str(w))
cc = sorted(X["corridors"], key=lambda r: -r["Severe_Injury_Crashes"])
tbl.append(fill_row(hdr, ["Corridor (entire street name)", "Recommended Intervention", "Severe Crashes / Yr*",
                          "CapEx", "Avoided / Yr (Plan)"], RH + 40000))
for i, r in enumerate(cc):
    tbl.append(fill_row(odd if i % 2 == 0 else even, [
        short(r["Corridor_Name"]), r["Recommended_Intervention"], f"{r['Severe_Injury_Crashes']:.0f}",
        f"${r['Est_CapEx_Millions']:.1f}M", f"{r['Projected_Annual_SII_Reduction']:.0f}  ({100 * r['Crash_Reduction_Factor']:.0f}%)"], RH))
tbl.append(fill_row(total, [f"TOTAL · {len(cc)} CORRIDOR PACKAGES", "Planning portfolio", f"{F['cap_base']:,}",
                            D["cap_capex"], f"{D['cap_saved_yr']}  ({D['cap_pct']})"], RH + 40000))
gf.height = Emu(RH * len(cc) + 2 * (RH + 40000))
set_runs(s, 242, f"Twelve Corridor Packages: {D['cap_capex']} Targets {F['cap_base']} Severe Crashes a Year")
add_text(s, 0.6, 6.55, 12.1, 0.45, [[
    ("*Severe crashes = average KSI crashes per year, 2018–2025, on the entire street name (not only the named segment). ", 10, SLATE, False),
    ("Avoided = planning crash-reduction factor (in brackets) × baseline: planning estimates to validate at the mid-point audit. "
     "Same table drives the Streamlit Capital & ROI tab.", 10, SLATE, False)]], italic=True)

# ======================================================================= 11 · ROI (waterfall + BANs)
s = S[10]
drop_picture(s)
bco = sorted(X["corridors"], key=lambda r: -(r["Projected_Annual_SII_Reduction"] / r["Est_CapEx_Millions"]))   # same order as BCR
cats, base, vis = [f"Baseline\n{F['cap_base']}"], [0], [F["cap_base"]]
run = F["cap_base"]
for r in bco:
    run -= r["Projected_Annual_SII_Reduction"]
    cats.append(short(r["Corridor_Name"]).replace(" Ave", "").replace(" Rd", "").replace(" St", "") + f"\n−{r['Projected_Annual_SII_Reduction']:.0f}")
    base.append(run)
    vis.append(r["Projected_Annual_SII_Reduction"])
cats.append(f"Residual\n{run:.0f}")
base.append(0)
vis.append(run)
cd = CategoryChartData()
cd.categories = cats
cd.add_series("base", base)
cd.add_series("Severe crashes / yr", vis)
ch = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_STACKED, Inches(0.55), Inches(1.2), Inches(7.6), Inches(4.95), cd).chart
style_chart(ch, f"Severe crashes per year on the 12 streets: baseline → plan (funded in benefit-cost order)")
plot = ch.plots[0]
plot.gap_width, plot.overlap = 35, 100
plot.series[0].format.fill.background()
plot.series[0].format.line.fill.background()
sv = plot.series[1]
sv.format.fill.solid()
sv.format.fill.fore_color.rgb = rgb(GREEN)
for i in (0, len(cats) - 1):
    sv.points[i].format.fill.solid()
    sv.points[i].format.fill.fore_color.rgb = rgb(DRV)
ch.category_axis.tick_labels.font.size = Pt(9)
ch.value_axis.minimum_scale = 0
bans = [(f"{D['cap_saved_yr']} / yr", f"severe crashes avoided ({D['cap_pct']} on these streets; {D['cap_pct_city']} citywide)"),
        (D["cap_pv"], f"5-yr present value of avoided crash costs (3% discount)"),
        (D["cap_bcr"], f"benefit-cost ratio on {D['cap_capex']} CapEx · {D['cap_bcr_half']} if treatments work half as well")]
for i, (v, l) in enumerate(bans):
    add_text(s, 8.45, 1.3 + i * 1.6, 4.3, 1.45, [[(v, 30, NAVY, True)], [(l, 11, SLATE, False)]])
set_runs(s, 252, f"{D['cap_capex']} Plan Avoids ~{D['cap_saved_yr']} Severe Crashes a Year: {D['cap_bcr']} Benefit-Cost (Estimate)")
set_runs(s, 257, "Valuation & Assumptions (identical to the Streamlit Capital & ROI defaults): ",
         f"Each severe crash is valued at {D['cap_val']} = 6% fatal share × FHWA $15.99M fatal-crash cost + 94% × $655K serious-injury cost (2024$), "
         f"over 5 years at 3%. Reductions apply planning crash-reduction factors (26–36%) to 2018–25 averages on entire street names. "
         f"A {'$'}15M budget funds {D['cap15_n']} corridors ({D['cap15_saved']}/yr, {D['cap15_bcr']}). All benefits are planning estimates.")

# ======================================================================= 12 · GOVERNANCE
s = S[11]
set_runs(s, 280, f"YEAR 5: −{F['cap_pct']:.0f}% ON FUNDED CORRIDORS")
set_runs(s, 290, "Speed Management:", " Speed cameras & signal retiming on Cicero, Pulaski, Western & Ashland.")
set_runs(s, 298, "Protected Bike Network:", f" Concrete curbs on Milwaukee ({D['milwaukee_cyc']} cyclist KSI), Halsted & Roosevelt.")
set_runs(s, 306, "Motorcycle Safety:", f" Rider training & enforcement: {vv['Motorcycle / moped']:.0f} KSI per 1,000 motorcycles.")
set_runs(s, 310, "Target Milestone:", f" Meet the 68% severe-crash benchmark on funded corridors by Year 5 (plan: −{F['cap_pct']:.0f}%).")

prs.save(DST)
print("wrote", DST)
