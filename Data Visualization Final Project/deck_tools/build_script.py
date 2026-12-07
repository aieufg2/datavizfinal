"""
Build "Final Scripts v3.docx" (speaker script for deck v5) from deck_facts.json,
reusing the formatting of "Final Scripts v2.docx".

    python deck_tools/build_script.py
"""
import copy
import json
from pathlib import Path

import docx
from docx.text.paragraph import Paragraph

ROOT = Path(__file__).resolve().parents[1]
J = json.loads((Path(__file__).parent / "deck_facts.json").read_text())
F, D, X = J["facts"], J["display"], J["data"]
y0, y1 = X["y0"], X["y1"]
M = json.loads((ROOT / "chicago_visionzero_final/data/gold_model_metrics.json").read_text())
ped_rr = [r for r in X["drivers"] if r["Feature"] == "Pedestrian involved"][0]["Relative_Risk"]
vv = {v["Vehicle_Tier"]: v["KSI_per_1000_Units"] for v in X["vehicles"]}

SCRIPT = [
    ("Slide 1: Title & Overview (~0:45)",
     f"Good morning, everyone. We are Noah Fisher and Joe Hu, and today we are presenting the Chicago Vision Zero Tri-Dataset "
     f"Multi-Modal Crash Analytics briefing for CDOT, CPD and City leadership. Safety analyses usually look at crash locations, vehicle "
     f"types or injury reports in separate silos. We linked all three City of Chicago tables for {y0} through {y1}: {D['crashes']} crashes, "
     f"{D['vehicles']} vehicle units and {D['people']} person records. Our headline: one in five of Chicago's severe crashes happens on just "
     f"{D['cap_corridors']} arterials, and a {D['cap_capex']} corridor portfolio could avoid an estimated {D['cap_saved_yr']} severe crashes a year."),
    ("Slide 2: Executive Summary (~1:05)",
     f"Slide 2 summarizes the findings. In {y1}, Chicago recorded {D[f'total_{y1}']} crashes and {D[f'ksi_cr_{y1}']} crashes that killed or seriously "
     f"injured someone, which we call KSI. That is {abs(F['ksi_cr_change']):.0f} percent fewer KSI crashes than in {y0}, so progress is real. "
     f"But the burden is two-sided. Vehicle occupants, {D[f'ksi_drivers_{y1}']} drivers and {D[f'ksi_passengers_{y1}']} passengers, are "
     f"{D['occ_share_y1']} of the {D[f'ksi_pp_{y1}']} people killed or seriously injured in {y1}. Pedestrians and cyclists are {D['vru_share_y1']}, "
     f"yet per person involved they face about {D['vru_multiplier'].replace('×', ' times')} the occupant risk. Across the three tables, darkness "
     f"raises the fatal-crash rate {F['rr_fatal_dark']:.1f} times and posted limits of 35 miles per hour or more raise it {F['rr_fatal_speed35']:.1f} times; "
     f"motorcycles show about {F['moto_vs_car']:.0f} times the per-vehicle severity of cars; and unrestrained occupants are {F['unres_mult']:.1f} times "
     f"likelier to be killed or seriously injured than belted ones. Our {D['cap_capex']} plan across {D['cap_corridors']} corridors avoids an estimated "
     f"{D['cap_saved_yr']} severe crashes a year, a planning estimate with a {D['cap_bcr'].replace('×', ' times')} benefit-cost ratio."),
    ("Slide 3: Data Engineering Architecture (~0:45)",
     f"Slide 3 shows the data foundation. The Bronze layer pulls the three Socrata tables through the SODA API with paging, resume and "
     f"date-coverage checks: {D['crashes']} crashes, {D['vehicles']} vehicle units and {D['people']} people. The Silver layer cleans and joins them on "
     f"CRASH_RECORD_ID: it flags bad coordinates, repairs posted speeds, standardizes driver, passenger, pedestrian and cyclist roles, and builds a "
     f"feature store of vehicle-type, left-turn, restraint and darkness flags. Crashes are matched to our {D['cap_corridors']} priority arterials by street "
     f"name. The Gold layer writes the clean CSVs that feed our LightGBM model, the Streamlit app and Tableau, and every rule is logged so any "
     f"number traces back to the raw data."),
    ("Slide 4: Citywide Severity Landscape (~0:50)",
     f"Slide 4 is the citywide picture. On the left, KSI people by road user from {y0} to {y1}: the total fell from {D[f'ksi_pp_{y0}']} to "
     f"{D[f'ksi_pp_{y1}']}. Total crashes fell only {abs(F['total_change']):.1f} percent over the same period, while KSI crashes fell "
     f"{abs(F['ksi_cr_change']):.1f} percent. On the right is the reason we design for vulnerability as well as volume: per person involved, a "
     f"pedestrian has a {D['rate_pedestrian']} chance of being killed or seriously injured and a cyclist {D['rate_cyclist']}, against "
     f"{D['rate_driver']} for drivers and {D['rate_passenger']} for passengers."),
    ("Slide 5: Vehicles Dataset (68nd-jvt3) (~0:45)",
     f"Slide 5 brings in the Vehicles table, and it corrected one of our assumptions. Per 1,000 vehicle units, motorcycles appear in KSI crashes "
     f"{vv['Motorcycle / moped']:.0f} times, against {vv['Passenger car']:.0f} for passenger cars, nearly ten times as often. SUVs, pickups and commercial "
     f"trucks are not more severe per unit than cars in Chicago's data. On the right, straight-ahead movement is present in {D['straight_share']} of "
     f"multi-vehicle KSI crashes, and a left-turning vehicle in {D['left_share']}; crashes involving a left turn carry a {F['rr_ksi_left']:.1f} times "
     f"higher KSI rate, which is why protected left-turn phasing is in our plan."),
    ("Slide 6: People Dataset (u6pd-qa9d) (~0:50)",
     f"Slide 6 adds the People table and the clock. Belted occupants were killed or seriously injured {D['belted_rate']} of the time, against "
     f"{D['unres_rate']} for unrestrained occupants: {F['unres_mult']:.1f} times the risk. One caution: restraint is unknown for {D['restraint_unknown']} "
     f"of occupants, and a deployed airbag signals a harder crash. On the right, severe crashes peak between 3 and 9 PM, {D['eve_share']} of all KSI "
     f"crashes and {D['eve_y1']} in {y1}. The late-night window from 9 PM to 3 AM is smaller, at {D['night_share']}, but deadlier: at 3 AM the "
     f"fatal-crash rate is {F['fatal_peak_idx']:.1f} times the all-hour average."),
    ("Slide 7: Spatial Hotspot Analysis (~0:40)",
     f"Slide 7 shows where. Our {D['cap_corridors']} priority streets carry {D['corr_ksi_count']} KSI crashes from {y0} to {y1}, {D['corr_ksi_share']} of the "
     f"city total, against {D['corr_crash_share']} of all crashes. Severe harm concentrates on them more than crash volume does. The bars show why "
     f"engineering must be tailored: on Western, Ashland, Cicero and Pulaski, vehicle occupants are {D['big4_occ_min']} to {D['big4_occ_max']} of KSI "
     f"people, while on Milwaukee Avenue cyclists are {D['milwaukee_cyc']}. One caveat: these figures cover the entire street name, not only the "
     f"named segment."),
    ("Slide 8: Predictive Risk Modeling (LightGBM) (~0:50)",
     f"On Slide 8 we bring the three tables together in a LightGBM model trained on {M['n_train']:,} crashes and tested on {D['n_test']} held-out "
     f"crashes. Using the Crashes table alone, the ROC-AUC is {D['auc_base']}; adding the Vehicles and People tables lifts it to {D['auc_tri']}, a gain "
     f"of {F['auc_gain']:.1f} points in how well the model separates severe crashes from minor ones. The bars show which factors move predicted risk the "
     f"most, measured by SHAP: the number of vehicles involved, intersection location and hit-and-run status lead, followed by posted speed and "
     f"darkness. The labels give the plain relative risk; for example, crashes involving a pedestrian are {ped_rr:.1f} times as likely to be severe. "
     f"That lets CDOT score locations before severe injuries accumulate."),
    ("Slide 9: Dual Interactive Systems: Tableau + Streamlit (~0:45, then live demo ~3:00)",
     "Slide 9 shows how leadership uses this day to day. System A is our Tableau Macro Monitor for the board: KPI bullet graphs compare each "
     "corridor's severe crashes with its 68 percent target and 85 percent alert threshold, next to a filterable hotspot map. System B is our "
     "Streamlit Decision Engine for planners: six tabs that mirror this deck, live scoring with the LightGBM model, and a capital optimizer. Both "
     "read the same Gold files, rebuilt with one command. Let me show you. "
     f"[DEMO 1, Hotspots tab: switch on 'Pedestrian / cyclist crashes only' and point to the corridors above their alert threshold.] "
     f"[DEMO 2, Risk model tab: set 35 mph, dark, pedestrian involved; note the predicted KSI probability, then switch lighting off and watch it fall.] "
     f"[DEMO 3, Capital & ROI tab: drag the budget from {D['cap_capex']} to $15M. The engine keeps the {D['cap15_n']} best-value corridors, about "
     f"{D['cap15_saved']} severe crashes a year avoided at a {D['cap15_bcr'].replace('×', ' times')} benefit-cost ratio.]"),
    ("Slide 10: Strategic Action Plan (~0:45)",
     f"Slide 10 is the capital plan: {D['cap_corridors']} corridor packages costing {D['cap_capex']}. Each street's baseline is its average number of "
     f"severe crashes per year from {y0} to {y1}, {F['cap_base']} in total, measured on the entire street name. Each package pairs that baseline with "
     f"an intervention and a planning crash-reduction factor of 26 to 36 percent, for example lighting and a road diet on Pulaski, speed cameras and "
     f"LED lighting on Cicero, and a concrete-protected bikeway on Milwaukee. Together they avoid an estimated {D['cap_saved_yr']} severe crashes a "
     f"year, {D['cap_pct']} on these streets. These are planning estimates, which we will validate at the mid-point audit."),
    ("Slide 11: Financial & Safety ROI (~0:40)",
     f"Slide 11 shows the return, using exactly the assumptions in the app. Funding the corridors in benefit-cost order takes the {F['cap_base']} "
     f"severe crashes a year down to about {F['cap_base'] - F['cap_saved_yr']:.0f}. We value each severe crash at {D['cap_val']}, a 6 percent fatal share "
     f"at the federal FHWA cost of 15.99 million dollars per fatal crash plus 94 percent at 655 thousand per serious-injury crash. Over five years "
     f"at a 3 percent discount rate, that is {D['cap_pv']} of avoided crash costs, a {D['cap_bcr'].replace('×', ' times')} benefit-cost ratio. Even if "
     f"the treatments work only half as well, the ratio is still {D['cap_bcr_half'].replace('×', ' times')}. All of these benefits are planning estimates."),
    ("Slide 12: Execution & BI Governance (~1:10)",
     f"Finally, Slide 12 lays out a 24-month rollout in three phases. Months 1 to 6 are quick wins: leading pedestrian intervals and protected left "
     f"turns at the top intersections, speed cameras and signal retiming on Cicero, Pulaski, Western and Ashland, a seatbelt and nighttime impairment "
     f"blitz, and publishing the Gold data to Tableau and Streamlit. Months 7 to 18 deliver the core capital work: LED lighting, protected bike lanes "
     f"on Milwaukee, Halsted and Roosevelt, intersection geometry, and a mid-point audit that re-scores every corridor from a fresh pipeline run. "
     f"Months 19 onward scale what works to second-tier arterials, add a motorcycle-safety program given its roughly ten-times severity, and report an "
     f"annual scorecard to City Council, with the goal of meeting the 68 percent severe-crash benchmark on funded corridors by Year 5."),
    ("Slide 13: Advisory Team · Questions & Live Demo (~0:15)",
     "We are Noah Fisher and Joe Hu. Everything you have seen is reproducible: one pipeline feeds this deck, the Tableau monitor and the Streamlit "
     "decision engine. We are happy to take your questions, or to run any scenario live in the app."),
]

d = docx.Document(Path(__file__).parent / "template_script.docx")   # formatting template
paras = [p for p in d.paragraphs if p.text.strip()]
head_t, body_t = paras[0], paras[1]
body = d.element.body
for p in list(d.paragraphs):                       # clear, keep section properties
    p._element.getparent().remove(p._element)
sect = body.find("{http://schemas.openxmlformats.org/wordprocessingml/2006/main}sectPr")
for head, text in SCRIPT:
    for tmpl, t in [(head_t, head), (body_t, f"“{text}”")]:
        el = copy.deepcopy(tmpl._element)
        (sect.addprevious(el) if sect is not None else body.append(el))
        p = Paragraph(el, d._body)
        for r in p.runs[1:]:
            r._element.getparent().remove(r._element)
        p.runs[0].text = t
out = ROOT / "Final Scripts v3.docx"
d.save(out)
words = sum(len(t.split()) for _, t in SCRIPT)
print(f"wrote {out} · {words} words ≈ {words / 140:.1f} min at 140 wpm (+ ~3 min live demo)")
