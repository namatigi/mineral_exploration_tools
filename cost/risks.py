# -*- coding: utf-8 -*-
"""
Project risk register for the CIP Au-Cu concentrator: 5x5 likelihood x consequence scoring (inherent and residual), mitigations,
owners, quantified cost / schedule exposure, NPV impacts linked to the financial-model sensitivities, and a Monte Carlo
quantitative risk analysis (QRA) of discrete risk events compared with the capital contingency.

RISKS + monte_carlo() are pure python (also used by drawings/tools/make_risks.py on FreeCAD's python);
add_risks(wb, h) writes the 'Risk Register' and 'Risk Summary' sheets with live formulas.
"""
import random

LIKELIHOOD = [(1, "Rare", "< 5 %", 0.03), (2, "Unlikely", "5-20 %", 0.12), (3, "Possible", "20-50 %", 0.35),
              (4, "Likely", "50-80 %", 0.65), (5, "Almost certain", "> 80 %", 0.90)]
CONSEQUENCE = [
    (1, "Insignificant", "< US$1 M", "< 2 weeks", "First aid; no lasting environmental effect", "Local, short-lived"),
    (2, "Minor", "US$1-5 M", "2-4 weeks", "Medical treatment; minor contained spill", "Local media"),
    (3, "Moderate", "US$5-20 M", "1-3 months", "Lost-time injury; reportable incident", "Regional concern"),
    (4, "Major", "US$20-50 M", "3-6 months", "Permanent disability; serious off-site harm", "National media; regulator action"),
    (5, "Catastrophic", "> US$50 M", "> 6 months", "Fatality; major environmental disaster", "International; licence to operate"),
]
THRESH = (5, 10, 16)          # Medium >= 5, High >= 10, Extreme >= 16
DELAY_COST = 2.5              # US$ M per month of delay to first gold (EPCM, indirects, owner's team, standby)
CATEGORIES = {"GEO": "Geology & resource", "MET": "Metallurgy & process", "MKT": "Markets & prices", "CAP": "Capital cost",
              "SCH": "Schedule", "INF": "Infrastructure & utilities", "ENV": "Environment & social", "HSE": "Health & safety",
              "FIS": "Fiscal & regulatory", "OPS": "Operations", "MIN": "Mining (outside plant scope)", "CLO": "Closure"}

# id, title, cause -> event -> impact, phase, L, C, mitigation, owner, rL, rC, cost (min, ml, max US$M) or None,
# delay (min, ml, max months to first gold) or None, NPV link (variable, step index) or None, next action
RISKS = [
    ("GEO-01", "Head grades below the assumed 1.3-1.6 g/t Au / 0.8-1.1 % Cu",
     "No resource model yet; drilling returns lower grades; revenue and NPV fall (-10 % grade = NPV impact shown)", "Study", 4, 5,
     "Resource drilling & model before PFS; grade control; size plant to mine plan; stage-gate investment", "Geology manager", 3, 4,
     None, None, ("fG", 1), "Infill drilling programme 2027"),
    ("GEO-02", "Ore-type mix differs from 30/50/20 % (more oxide ore)",
     "Poorly defined oxide/sulphide boundaries; more mode C feed; higher acid use, lower Cu recovery", "Study", 3, 4,
     "Geometallurgical model; ore-type mapping; blending stockpiles; flexible mode switching", "Geology manager", 2, 3,
     None, None, None, "Geomet sampling with resource drilling"),
    ("MET-01", "Gold recovery below 90 %",
     "Preg-robbing / refractory gold or Cu-cyanide competition; lower gold revenue (~ -10 % recovery shown)", "Study", 3, 4,
     "Variability & diagnostic leach testwork; gravity + ILR; cold-cyanide Cu pre-strip; carbon management", "Process manager", 2, 3,
     None, None, ("fAu", 1), "Variability testwork by ore type"),
    ("MET-02", "Cyanide consumption higher due to soluble copper",
     "Cyanide-soluble Cu minerals report to leach; high NaCN cost and WAD CN in tails", "Operations", 4, 3,
     "Flotation ahead of leach; SART cyanide regeneration; leach testwork with Cu speciation", "Process manager", 2, 3,
     None, None, None, "Cu speciation in testwork"),
    ("MET-03", "Cu concentrate grade or penalty elements (As, F) outside offtake terms",
     "Mineralogy; penalties or lower payables; marketability risk", "Operations", 3, 3,
     "Mineralogy studies; cleaner + column flotation; blending; offtake terms negotiated early", "Commercial manager", 2, 2,
     None, None, None, "Concentrate assays in PFS"),
    ("MET-04", "Ore harder than design (comminution)",
     "Higher SMC / BWi; throughput below 125 t/h or higher power", "Operations", 3, 4,
     "Comminution variability testing; pebble crushing; VSD mills; design margin", "Process manager", 2, 3,
     None, None, None, "SMC / BWi on all ore types"),
    ("MET-05", "Acid consumption in oxide leach higher than 25 kg/t",
     "Gangue acid consumers; mode C cost increase", "Operations", 3, 3,
     "Acid consumption tests; mode C cut-off grade; acid supply contract", "Process manager", 2, 2, None, None, None,
     "Column / bottle-roll acid tests"),
    ("MET-06", "SX organic losses, crud and cathode quality",
     "Entrainment, crud formation; higher reagent cost, off-grade cathode", "Operations", 3, 2,
     "Proven extractant; crud treatment; electrolyte filtration; operator training", "Process manager", 2, 2, None, None, None,
     "SX pilot run in DFS"),
    ("MKT-01", "Gold price below US$2,800/oz",
     "Market cycle; revenue and NPV fall (-20 % price shown)", "Operations", 3, 5,
     "Price scenarios in decisions; hedging at financing; low-cost design; phased options", "CFO", 3, 4,
     None, None, ("fAu", 0), "Board price deck review"),
    ("MKT-02", "Copper price below US$9,500/t",
     "Market cycle; Cu revenue falls (-20 % price shown)", "Operations", 3, 4,
     "Offtake with price protection; cost focus; by-product credit scenarios", "CFO", 3, 3, None, None, ("fCu", 0),
     "Offtake discussions"),
    ("MKT-03", "Concentrate TC/RC and offtake terms worse than assumed",
     "Smelter market tightness; lower NSR", "Operations", 3, 3,
     "Early offtake tender; multiple smelters; quality management", "Commercial manager", 2, 2, None, None, None,
     "Offtake term sheets in DFS"),
    ("CAP-01", "Capital cost estimate uncertainty (Class 5, -30/+50 %)",
     "Concept-level design and pricing; capital overrun (+10 % shown); covered by contingency, not by the QRA", "Execution", 4, 5,
     "PFS/DFS with vendor quotes (Class 4/3); scope control; 25 % contingency; EPCM model", "Project director", 3, 4,
     None, None, ("fCap", 2), "PFS estimate with budget quotes"),
    ("CAP-02", "Equipment price escalation and FX movements",
     "Inflation and currency shifts between estimate and award", "Execution", 4, 3,
     "Early long-lead orders; escalation clauses; FX hedging at FID", "Procurement manager", 3, 3, (5, 12, 25), None, None,
     "Escalation forecast in DFS"),
    ("CAP-03", "Remote-site logistics, freight and customs delays",
     "Port congestion, road access, customs; higher freight and late deliveries", "Execution", 3, 3,
     "Logistics study; port & customs agreements; freight forwarder; early shipping", "Logistics manager", 2, 3, (2, 5, 12),
     (0.5, 1, 3), None, "Logistics route survey"),
    ("CAP-04", "Construction labour availability, productivity and rates",
     "Skills shortage, remote site, competing projects; overruns and delays", "Execution", 4, 4,
     "Camp built first; contractor prequalification; labour agreements; local training", "Construction manager", 3, 3,
     (5, 15, 35), (1, 2, 5), None, "Contractor market sounding"),
    ("SCH-01", "Permitting / ESIA approval delay",
     "Regulator capacity, stakeholder objections; FID and first gold delayed", "Study", 3, 4,
     "Early baseline studies; regulator workshops; complete ESIA; permit tracker", "Environment manager", 2, 4, (1, 2, 4),
     (2, 4, 9), None, "ESIA scoping 2027"),
    ("SCH-02", "Project financing delay",
     "Market conditions, lender due diligence; FID delayed", "Study", 3, 4,
     "Early lender engagement; bankable DFS; offtake-linked financing; equity options", "CFO", 2, 3, (1, 2, 4), (2, 4, 8), None,
     "Financial adviser appointment"),
    ("SCH-03", "Long-lead mills and transformers delivered late",
     "Fabricator backlog; mills (14 months) on near-critical path", "Execution", 3, 4,
     "Order at FID (or earlier under LNTP); expediting & inspection; delivery penalties", "Procurement manager", 2, 3, (1, 3, 6),
     (1, 2, 4), None, "Vendor capacity check"),
    ("SCH-04", "Wet season and extreme weather disrupt earthworks and TSF",
     "Rain delays bulk earthworks, TSF embankment and concrete", "Execution", 4, 3,
     "Schedule earthworks in dry season; drainage; all-weather roads; float on TSF", "Construction manager", 3, 2, (1, 3, 8),
     (0.5, 1.5, 3), None, "Climate data in DFS"),
    ("SCH-05", "Commissioning and ramp-up slower than 9 months",
     "Process issues, inexperienced crews; delayed revenue, extra costs", "Execution", 4, 4,
     "Operational readiness; vendor support; pre-commissioning; ramp-up curve (85 % Y1) in model", "Operations manager", 3, 3,
     (2, 6, 15), None, None, "Operational readiness plan"),
    ("INF-01", "132 kV grid connection: route, capacity or utility timing",
     "25 km line assumed; utility constraints; late power or higher cost", "Execution", 3, 5,
     "Grid study & connection agreement in PFS; route survey; gensets / temporary power as backup", "Electrical manager", 2, 4,
     (3, 8, 20), (1, 3, 8), None, "Utility engagement 2027"),
    ("INF-02", "Bore field yield insufficient for raw water",
     "Hydrogeology uncertain; water shortage limits throughput", "Execution", 3, 4,
     "Hydrogeological drilling & pump tests; water balance; TSF water recovery; storage", "Environment manager", 2, 3, (1, 3, 8),
     (0, 1, 3), None, "Bore drilling programme"),
    ("INF-03", "Power tariff higher or supply unreliable",
     "Utility tariff increases or outages; higher operating cost, lost production", "Operations", 3, 3,
     "Power purchase agreement; emergency gensets; power-factor correction", "Electrical manager", 2, 3, None, None, None,
     "PPA negotiation"),
    ("INF-04", "Airstrip certification and FIFO logistics",
     "Aviation authority approval delays; charter availability", "Execution", 2, 3,
     "Early engagement with civil aviation authority; Code 3C design; interim road transport", "Project director", 1, 3,
     None, None, None, "CAA pre-application"),
    ("ENV-01", "TSF embankment instability or failure",
     "Design, construction or operating deficiency; catastrophic release", "Operations", 2, 5,
     "GISTM-compliant design; independent review panel; Engineer of Record; monitoring; lined facility", "TSF engineer", 1, 5,
     None, None, None, "Geotechnical investigation"),
    ("ENV-02", "Cyanide spill or release (transport, storage, process)",
     "Handling failure; environmental harm, regulatory action", "Operations", 3, 5,
     "Cyanide Code (ICMC) certification; bunding; detox to WAD CN < 50 mg/L; emergency response", "Environment manager", 2, 4,
     None, None, None, "Cyanide management plan"),
    ("ENV-03", "Community opposition, land access or resettlement",
     "Inadequate engagement or benefits; delays or stoppages", "Study", 3, 4,
     "Stakeholder engagement plan; local employment & procurement; grievance mechanism; benefit sharing", "Community manager", 2, 4,
     (1, 3, 8), (1, 3, 9), None, "Stakeholder mapping"),
    ("ENV-04", "Seepage or contaminated water discharge",
     "Liner defect, uncontrolled discharge; groundwater contamination", "Operations", 2, 4,
     "Lined TSF & ponds; underdrain; monitoring bores; zero-discharge water balance", "Environment manager", 1, 4,
     None, None, None, "Groundwater baseline"),
    ("ENV-05", "Artisanal / illegal mining on the lease",
     "Socio-economic pressure; security, safety and community conflict", "Operations", 3, 3,
     "Security plan; formalisation programmes; community engagement", "Security manager", 2, 3, None, None, None,
     "Lease security survey"),
    ("HSE-01", "Fatality or serious injury during construction",
     "Work at height, heavy lifts, traffic; harm to people, stoppage", "Execution", 3, 5,
     "HSE management system; critical risk controls; contractor prequalification; supervision", "HSE manager", 2, 5,
     None, None, None, "Construction HSE plan"),
    ("HSE-02", "HCN gas exposure or acid burns in operations",
     "Low pH in cyanide circuits, acid handling; injury or fatality", "Operations", 3, 5,
     "HCN monitors; ventilation; SART scrubber; pH interlocks; PPE; training", "HSE manager", 1, 5, None, None, None,
     "HAZOP in DFS"),
    ("HSE-03", "Gold room or dore security breach",
     "Theft, armed robbery; loss of product, harm to staff", "Operations", 2, 4,
     "Secure gold room; CCTV; dual access; armoured transport; vetting", "Security manager", 1, 4, None, None, None,
     "Security risk assessment"),
    ("FIS-01", "Fiscal regime change (royalty, tax, export rules)",
     "Government policy change; lower after-tax returns", "Operations", 3, 4,
     "Stability agreement; fiscal scenario modelling; government engagement", "CFO", 2, 4, None, None, None,
     "Fiscal review"),
    ("FIS-02", "Import duties and VAT on capital goods not recoverable",
     "Mining code interpretation; higher capital cost", "Execution", 3, 3,
     "Duty exemption under the mining code; tax advice; VAT recovery process", "CFO", 2, 3, (3, 8, 18), None, None,
     "Tax adviser review"),
    ("OPS-01", "Skilled operations workforce availability and retention",
     "Remote FIFO site, competition; vacancies, lower availability", "Operations", 4, 3,
     "Training academy; competitive packages; local recruitment; camp quality", "HR manager", 3, 2, None, None, None,
     "Workforce plan"),
    ("OPS-02", "Reagent and consumable supply chain disruption",
     "Single suppliers for NaCN, acid, grinding media; production loss", "Operations", 3, 3,
     "Multiple suppliers; 30-60 days site storage; long-term contracts", "Supply manager", 2, 2, None, None, None,
     "Supply market study"),
    ("MIN-01", "Contract mining cost or strip ratio higher than assumed",
     "No pit design yet (outside plant scope); higher cost per tonne ore (+10 % opex shown)", "Study", 3, 4,
     "Pit optimisation and mine plan in PFS; contractor tender; owner-mining option", "Mining manager", 2, 3,
     None, None, ("fOp", 2), "Mining study in PFS"),
    ("CLO-01", "Closure cost higher or larger financial assurance",
     "Stricter closure standards; higher provision", "Operations", 3, 3,
     "Progressive rehabilitation; closure plan from DFS; provisioning", "Environment manager", 2, 2, None, None, None,
     "Closure concept in PFS"),
]
SENS_CELL = {("fAu", 0): ("B", 7), ("fAu", 1): ("C", 7), ("fCu", 0): ("B", 8), ("fG", 1): ("C", 9), ("fCap", 2): ("E", 10),
             ("fOp", 2): ("E", 11)}


def rating(score):
    return "Extreme" if score >= THRESH[2] else ("High" if score >= THRESH[1] else ("Medium" if score >= THRESH[0] else "Low"))


def prob(lv):
    return LIKELIHOOD[lv - 1][3]


def tri_mean(t):
    return sum(t) / 3.0


def monte_carlo(n=20000, seed=20261208):
    """discrete-risk QRA: each quantified risk occurs with its residual probability; cost & delay triangular.
    Delays add (conservative); each month of delay costs DELAY_COST. Returns percentiles."""
    rnd = random.Random(seed)
    costs, delays = [], []
    for _ in range(n):
        c = d = 0.0
        for r in RISKS:
            cost, dly = r[10], r[11]
            if cost is None and dly is None:
                continue
            if rnd.random() < prob(r[8]):
                if cost:
                    c += rnd.triangular(cost[0], cost[2], cost[1])
                if dly:
                    d += rnd.triangular(dly[0], dly[2], dly[1])
        costs.append(c + d * DELAY_COST)
        delays.append(d)
    costs.sort()
    delays.sort()

    def pc(arr, q):
        return arr[min(len(arr) - 1, int(q * len(arr)))]
    return {"n": n, "seed": seed, "cost": {p: round(pc(costs, p / 100.0), 2) for p in (10, 50, 80, 90)},
            "delay": {p: round(pc(delays, p / 100.0), 2) for p in (10, 50, 80, 90)},
            "mean_cost": round(sum(costs) / n, 2), "mean_delay": round(sum(delays) / n, 2),
            "hist": [round(x, 2) for x in costs[::max(1, n // 400)]], "hist_delay": [round(x, 2) for x in delays[::max(1, n // 400)]]}


def add_risks(wb, h):
    from openpyxl.styles import PatternFill, Font, Alignment
    from openpyxl.formatting.rule import FormulaRule
    put, head, title = h["put"], h["head"], h["title"]
    fb, fn, fi, fl, ft, fs = h["f_bold"], h["f_norm"], h["f_input"], h["f_link"], h["f_total"], h["f_sub"]
    fill_key, fill_tot, fill_head, fhead = h["fill_key"], h["fill_tot"], h["fill_head"], h["f_head"]
    USD, NUM, NUM1, PCT = h["USD"], h["NUM"], h["NUM1"], h["PCT"]
    MUSD = '$#,##0.0,,"M";($#,##0.0,,"M");"-"'
    COL = {"Low": "C6EFCE", "Medium": "FFEB9C", "High": "F8CBAD", "Extreme": "FF7C80"}
    ws_s = wb.create_sheet("Risk Summary")
    ws = wb.create_sheet("Risk Register")

    # ------------------------------------------------------------------ Risk Summary: scales & inputs (referenced by the register)
    title(ws_s, "Risk summary - scales, heat maps, exposure and quantitative risk analysis (QRA)",
          "5 x 5 likelihood x consequence matrix. Blue = input. Counts and exposures are live formulas over the Risk Register sheet.")
    head(ws_s, 4, ["Likelihood", "Descriptor", "Probability band", "QRA probability"], None)
    for i, (lv, d, band, p) in enumerate(LIKELIHOOD):
        rr = 5 + i
        put(ws_s, "A%d" % rr, lv, fb)
        put(ws_s, "B%d" % rr, d)
        put(ws_s, "C%d" % rr, band)
        put(ws_s, "D%d" % rr, p, fi, PCT)
    PROB_RNG = "'Risk Summary'!$D$5:$D$9"
    put(ws_s, "F4", "Consequence", fhead, fill=fill_head)
    for j, lab in enumerate(["Descriptor", "Cost", "Schedule", "Health, safety & environment", "Reputation / social"]):
        put(ws_s, "%s4" % "GHIJK"[j], lab, fhead, fill=fill_head)
    for i, row_ in enumerate(CONSEQUENCE):
        rr = 5 + i
        put(ws_s, "F%d" % rr, row_[0], fb)
        for j, v in enumerate(row_[1:]):
            put(ws_s, "%s%d" % ("GHIJK"[j], rr), v)
    for col, w in zip("ABCDEFGHIJK", (12, 16, 16, 15, 3, 13, 14, 14, 14, 44, 30)):
        ws_s.column_dimensions[col].width = w
    put(ws_s, "A11", "Rating thresholds (score = likelihood x consequence)", fb, border=False)
    put(ws_s, "A12", "Medium from")
    put(ws_s, "B12", THRESH[0], fi, NUM)
    put(ws_s, "A13", "High from")
    put(ws_s, "B13", THRESH[1], fi, NUM)
    put(ws_s, "A14", "Extreme from")
    put(ws_s, "B14", THRESH[2], fi, NUM)
    put(ws_s, "A15", "Delay cost (US$ per month to first gold)")
    put(ws_s, "B15", DELAY_COST * 1e6, fi, USD, fill_key)
    put(ws_s, "C15", "EPCM, indirects, owner's team & standby", fs, border=False)
    TH = ("'Risk Summary'!$B$12", "'Risk Summary'!$B$13", "'Risk Summary'!$B$14")

    def rating_f(cell):
        return '=IF(%s>=%s,"Extreme",IF(%s>=%s,"High",IF(%s>=%s,"Medium","Low")))' % (cell, TH[2], cell, TH[1], cell, TH[0])

    # ------------------------------------------------------------------ register
    title(ws, "Project risk register (inherent and residual), with quantified exposure",
          "Score = likelihood x consequence (scales on Risk Summary). Residual = after the listed mitigation. Expected cost / delay = "
          "residual probability x mean of the triangular range. NPV impact is linked to the Sensitivity sheet.")
    cols = ["ID", "Category", "Risk", "Cause -> event -> impact", "Phase", "Inherent L", "Inherent C", "Inherent score", "Inherent rating",
            "Mitigation / controls", "Owner", "Residual L", "Residual C", "Residual score", "Residual rating", "Residual probability",
            "Cost min (US$ M)", "Cost most likely (US$ M)", "Cost max (US$ M)", "Expected cost (US$ M)", "Delay min (months)",
            "Delay most likely (months)", "Delay max (months)", "Expected delay (months)", "NPV impact of downside case (US$)",
            "Next action"]
    head(ws, 5, cols, [9, 20, 40, 52, 10, 9, 9, 9, 10, 60, 20, 9, 9, 9, 10, 10, 9, 10, 9, 11, 9, 10, 9, 11, 15, 30])
    ws.row_dimensions[5].height = 45
    py_rows = []
    for i, r in enumerate(RISKS):
        rr = 6 + i
        rid, tit, desc, phase, L, C, mit, own, rL, rC, cost, dly, npv, act = r
        put(ws, "A%d" % rr, rid, fb)
        put(ws, "B%d" % rr, CATEGORIES[rid[:3]])
        put(ws, "C%d" % rr, tit)
        put(ws, "D%d" % rr, desc)
        put(ws, "E%d" % rr, phase)
        put(ws, "F%d" % rr, L, fi, NUM)
        put(ws, "G%d" % rr, C, fi, NUM)
        put(ws, "H%d" % rr, "=F%d*G%d" % (rr, rr), fb, NUM)
        put(ws, "I%d" % rr, rating_f("H%d" % rr), fb)
        put(ws, "J%d" % rr, mit)
        put(ws, "K%d" % rr, own)
        put(ws, "L%d" % rr, rL, fi, NUM)
        put(ws, "M%d" % rr, rC, fi, NUM)
        put(ws, "N%d" % rr, "=L%d*M%d" % (rr, rr), fb, NUM)
        put(ws, "O%d" % rr, rating_f("N%d" % rr), fb)
        put(ws, "P%d" % rr, "=INDEX(%s,L%d)" % (PROB_RNG, rr), fn, PCT)
        for j, col in enumerate("QRS"):
            put(ws, "%s%d" % (col, rr), cost[j] if cost else None, fi, NUM1)
        put(ws, "T%d" % rr, "=IF(COUNT(Q%d:S%d)=0,0,P%d*(Q%d+R%d+S%d)/3)" % (rr, rr, rr, rr, rr, rr), fn, NUM1)
        for j, col in enumerate("UVW"):
            put(ws, "%s%d" % (col, rr), dly[j] if dly else None, fi, NUM1)
        put(ws, "X%d" % rr, "=IF(COUNT(U%d:W%d)=0,0,P%d*(U%d+V%d+W%d)/3)" % (rr, rr, rr, rr, rr, rr), fn, '0.00')
        if npv:
            col, srow = SENS_CELL[npv]
            put(ws, "Y%d" % rr, "=Sensitivity!%s%d-Sensitivity!$D$%d" % (col, srow, srow), fl, MUSD)
        else:
            put(ws, "Y%d" % rr, None)
        put(ws, "Z%d" % rr, act)
        for col in "CDJZ":
            ws["%s%d" % (col, rr)].alignment = Alignment(wrap_text=True, vertical="top")
        ws.row_dimensions[rr].height = 42
        py_rows.append(dict(id=rid, L=L, C=C, s=L * C, rating=rating(L * C), rL=rL, rC=rC, rs=rL * rC, rrating=rating(rL * rC),
                            p=prob(rL), ecost=prob(rL) * tri_mean(cost) if cost else 0.0, edelay=prob(rL) * tri_mean(dly) if dly else 0.0,
                            npv=npv))
    last = 5 + len(RISKS)
    for col in ("I", "O"):
        rng = "%s6:%s%d" % (col, col, last)
        for lab, colr in COL.items():
            ws.conditional_formatting.add(rng, FormulaRule(formula=['%s6="%s"' % (col, lab)], fill=PatternFill("solid", fgColor=colr)))
    put(ws, "S%d" % (last + 1), "Total", fb)
    put(ws, "T%d" % (last + 1), "=SUM(T6:T%d)" % last, ft, NUM1, fill_tot)
    put(ws, "X%d" % (last + 1), "=SUM(X6:X%d)" % last, ft, '0.00', fill_tot)
    ws.freeze_panes = "D6"
    ws.auto_filter.ref = "A5:Z%d" % last

    # ------------------------------------------------------------------ heat maps
    RR = "'Risk Register'!"
    zone = lambda s: COL[rating(s)]  # noqa: E731
    for k, (lab, lc, cc, col0) in enumerate((("INHERENT RISK - number of risks", "F", "G", 1), ("RESIDUAL RISK - number of risks", "L", "M", 9))):
        top = 18
        c0 = col0
        from openpyxl.utils import get_column_letter as gcl
        put(ws_s, "%s%d" % (gcl(c0), top), lab, fb, border=False)
        put(ws_s, "%s%d" % (gcl(c0), top + 1), "L \\ C", fhead, fill=fill_head)
        for cc_ in range(1, 6):
            put(ws_s, "%s%d" % (gcl(c0 + cc_), top + 1), cc_, fhead, NUM, fill_head)
        for li in range(5, 0, -1):
            rr = top + 2 + (5 - li)
            put(ws_s, "%s%d" % (gcl(c0), rr), li, fhead, NUM, fill_head)
            for cc_ in range(1, 6):
                cell = "%s%d" % (gcl(c0 + cc_), rr)
                put(ws_s, cell, "=COUNTIFS(%s$%s$6:$%s$%d,%d,%s$%s$6:$%s$%d,%d)" % (RR, lc, lc, last, li, RR, cc, cc, last, cc_), fb, NUM,
                    PatternFill("solid", fgColor=zone(li * cc_)))
    # counts by rating
    put(ws_s, "A27", "Risks by rating", fhead, fill=fill_head)
    put(ws_s, "B27", "Inherent", fhead, fill=fill_head)
    put(ws_s, "C27", "Residual", fhead, fill=fill_head)
    for j, lab in enumerate(["Extreme", "High", "Medium", "Low"]):
        rr = 28 + j
        put(ws_s, "A%d" % rr, lab, fb, fill=PatternFill("solid", fgColor=COL[lab]))
        put(ws_s, "B%d" % rr, '=COUNTIF(%s$I$6:$I$%d,"%s")' % (RR, last, lab), fn, NUM)
        put(ws_s, "C%d" % rr, '=COUNTIF(%s$O$6:$O$%d,"%s")' % (RR, last, lab), fn, NUM)
    put(ws_s, "A32", "Total", fb, fill=fill_tot)
    put(ws_s, "B32", "=SUM(B28:B31)", fb, NUM, fill_tot)
    put(ws_s, "C32", "=SUM(C28:C31)", fb, NUM, fill_tot)
    # by category
    put(ws_s, "F27", "Risks by category", fhead, fill=fill_head)
    put(ws_s, "G27", "Count", fhead, fill=fill_head)
    put(ws_s, "H27", "High + Extreme (residual)", fhead, fill=fill_head)
    for j, (code, name) in enumerate(CATEGORIES.items()):
        rr = 28 + j
        put(ws_s, "F%d" % rr, name)
        put(ws_s, "G%d" % rr, '=COUNTIF(%s$B$6:$B$%d,F%d)' % (RR, last, rr), fn, NUM)
        put(ws_s, "H%d" % rr, '=COUNTIFS(%s$B$6:$B$%d,F%d,%s$O$6:$O$%d,"High")+COUNTIFS(%s$B$6:$B$%d,F%d,%s$O$6:$O$%d,"Extreme")' % (
            RR, last, rr, RR, last, RR, last, rr, RR, last), fn, NUM)
    # exposure vs contingency
    e0 = 42
    put(ws_s, "A%d" % e0, "QUANTIFIED EXPOSURE (discrete risk events, residual)", fhead, fill=fill_head)
    put(ws_s, "B%d" % e0, "", fhead, fill=fill_head)
    put(ws_s, "C%d" % e0, "", fhead, fill=fill_head)
    lines = [
        ("Expected cost of risk events (sum of P x mean)", "=%s$T$%d*1000000" % (RR, last + 1), USD),
        ("Expected delay to first gold (months, additive)", "=%s$X$%d" % (RR, last + 1), '0.0'),
        ("Expected delay cost", "=B%d*$B$15" % (e0 + 2), USD),
        ("Total expected risk exposure", "=B%d+B%d" % (e0 + 1, e0 + 3), USD),
        ("Capital contingency (CAPEX Summary)", "='CAPEX Summary'!$C$31", USD),
        ("Contingency remaining for estimate uncertainty", "=B%d-B%d" % (e0 + 5, e0 + 4), USD),
    ]
    for j, (lab, f, fmt) in enumerate(lines):
        rr = e0 + 1 + j
        put(ws_s, "A%d" % rr, lab, fb if "Total" in lab else fn)
        put(ws_s, "B%d" % rr, f, fl if "CAPEX" in lab else (fb if "Total" in lab else fn), fmt)
    ws_s.column_dimensions["A"].width = 46
    mc = h["mc"]
    m0 = e0 + 9
    put(ws_s, "A%d" % m0, "MONTE CARLO QRA (%d iterations, seed %d) - values from cost/risks.py; re-run make_cost_estimate.py to refresh" % (
        mc["n"], mc["seed"]), fb, border=False)
    put(ws_s, "A%d" % (m0 + 1), "Percentile", fhead, fill=fill_head)
    put(ws_s, "B%d" % (m0 + 1), "Risk cost incl. delay (US$)", fhead, fill=fill_head)
    put(ws_s, "C%d" % (m0 + 1), "Delay to first gold (months)", fhead, fill=fill_head)
    for j, p in enumerate((10, 50, 80, 90)):
        rr = m0 + 2 + j
        put(ws_s, "A%d" % rr, "P%d" % p, fb)
        put(ws_s, "B%d" % rr, mc["cost"][p] * 1e6, fi, USD)
        put(ws_s, "C%d" % rr, mc["delay"][p], fi, '0.0')
    put(ws_s, "A%d" % (m0 + 6), "P80 risk cost as share of contingency")
    put(ws_s, "B%d" % (m0 + 6), "=IF(B%d=0,0,B%d/B%d)" % (e0 + 5, m0 + 4, e0 + 5), fb, PCT)
    put(ws_s, "A%d" % (m0 + 8), "Notes: QRA covers discrete events with cost/schedule ranges (execution phase). Estimate uncertainty (CAP-01) is "
                                "covered by the 25 % contingency; market and grade risks act on NPV (see register column Y). Delays are "
                                "treated as additive (conservative).", fs, border=False)

    exp_cost = sum(r["ecost"] for r in py_rows)
    exp_delay = sum(r["edelay"] for r in py_rows)
    return {"rows": py_rows, "exp_cost": exp_cost, "exp_delay": exp_delay, "exp_delay_cost": exp_delay * DELAY_COST,
            "n_inh": {k: sum(1 for r in py_rows if r["rating"] == k) for k in ("Extreme", "High", "Medium", "Low")},
            "n_res": {k: sum(1 for r in py_rows if r["rrating"] == k) for k in ("Extreme", "High", "Medium", "Low")}, "mc": mc}
