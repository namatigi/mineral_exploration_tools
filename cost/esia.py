# -*- coding: utf-8 -*-
"""
Environmental & social (E&S) impact summary for the CIP Au-Cu concentrator - concept / scoping level, structured on the
IFC Performance Standards (2012) and the World Bank Group EHS Guidelines.

  * quantified footprint (land, water balance, energy & GHG, tailings, hazardous materials, workforce, revenues) with live
    formulas linked to the OPEX sheets and the financial model;
  * impact assessment: magnitude (1-4) x receptor sensitivity (1-3) before and after mitigation;
  * management plans (ESMP), monitoring programme and permits / approvals.

Data + python mirror are pure python (also used by drawings/tools/make_esia.py on FreeCAD's python).
add_esia(wb, h) writes the 'E&S Summary', 'E&S Impacts' and 'E&S Management' sheets.
"""
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)

SIG = (3, 6, 8)        # Minor >= 3, Moderate >= 6, Major >= 8 (score = magnitude 1-4 x sensitivity 1-3)
MAGNITUDE = [(1, "Negligible", "Barely detectable; within natural variation"),
             (2, "Small", "Local, short-term or reversible; within standards"),
             (3, "Medium", "Beyond the footprint or lasting years; standards at risk"),
             (4, "Large", "Regional, long-term or irreversible; standards exceeded")]
SENSITIVITY = [(1, "Low", "Abundant or resilient receptor"),
               (2, "Medium", "Valued receptor with some capacity to adapt"),
               (3, "High", "Protected, scarce or vulnerable receptor; health or livelihoods")]


def tsf_stage1_mm3():
    """Stage 1 TSF capacity from the model's equipment list (950-TSF-001 size string)."""
    try:
        for ln in open(os.path.join(ROOT, "CIP_Au_Cu_equipment_list.csv")):
            if ln.startswith("950-TSF-001"):
                return float(re.search(r"~([\d.]+) Mm3", ln).group(1))
    except (IOError, AttributeError):
        pass
    return 2.3


# key, label, value (number, or 'L:<link>'), unit, basis, format, key assumption
ES_INPUTS = [
    ("sec", "Energy and greenhouse gas"),
    ("mwh", "Grid electricity use (steady state)", "L:mwh", "MWh/a", "OPEX Power total", "num", False),
    ("ef_grid", "Grid emission factor", 0.45, "t CO2e/MWh", "Assumed; replace with the host-country grid factor (IEA / UNFCCC)", "num2", True),
    ("dsl_plant", "Diesel - plant (elution heater, kiln, plant mobile equipment)", "L:dsl", "L/a", "OPEX Consumables", "num", False),
    ("ore", "Ore milled (steady state)", "L:ore", "t/a", "OPEX Inputs", "num", False),
    ("strip", "Strip ratio (waste : ore)", "L:strip", "t/t", "Financial Inputs (mining is outside the plant scope)", "num2", False),
    ("dsl_mine", "Diesel - contract mining fleet", 0.40, "L/t moved", "Assumed short-haul truck & shovel fleet; confirm with the mining contractor",
     "num2", False),
    ("ef_dsl", "Diesel emission factor", 2.68, "kg CO2e/L", "IPCC 2006 default, diesel combustion", "num2", False),
    ("sec", "Water and tailings (detail on the Water Balance sheet)"),
    ("rho_d", "Tailings settled dry density", "L:rho_d", "t/m3", "Water Balance (TSF design basis)", "num2", False),
    ("moist_conc", "Cu concentrate moisture (filter cake)", "L:moist", "w/w", "Financial Inputs", "pct", False),
    ("dmt", "Cu concentrate produced (steady state)", "L:dmt", "dmt/a", "Financial Model, production year 2", "num", False),
    ("head", "Operations workforce", "L:head", "people", "OPEX Labour", "num", False),
    ("onsite", "Share of the workforce on site", "L:onsite", "of headcount", "OPEX Inputs (roster)", "pct", False),
    ("sec", "Land"),
    ("allow", "Construction disturbance allowance (laydown, borrow, topsoil stockpiles)", 0.20, "of footprint", "Assumed", "pct", False),
    ("sec", "Tailings"),
    ("tsf1", "TSF Stage 1 storage capacity", "PY:tsf1", "Mm3", "Model 950-TSF-001 (18 m embankment)", "num1", False),
    ("lom_ore", "Life-of-mine ore milled", "L:lom_ore", "t", "Financial Model", "num", False),
    ("lom_dmt", "Life-of-mine Cu concentrate", "L:lom_dmt", "dmt", "Financial Model", "num", False),
    ("sec", "Social and economic"),
    ("fifo", "Share of the workforce on fly-in fly-out", "L:fifo", "of headcount", "OPEX Inputs", "pct", False),
    ("expat", "Expatriate or senior-national roles", "L:expat", "people", "OPEX Labour (roles noted 'Expatriate')", "num", False),
    ("payroll", "Annual payroll (fully loaded)", "L:payroll", "US$/a", "OPEX Labour", "usd", False),
    ("con_peak", "Construction workforce at peak", 1100, "people", "Assumed for a 25-month EPCM build; confirm in the PFS execution plan",
     "num", True),
    ("roy", "Life-of-mine royalty to government", "L:roy", "US$", "Financial Model", "usd", False),
    ("tax", "Life-of-mine corporate income tax", "L:tax", "US$", "Financial Model", "usd", False),
    ("clos", "Closure & rehabilitation provision", "L:clos", "US$", "Financial Inputs", "usd", False),
    ("aueq", "Gold-equivalent production (steady state)", "L:aueq", "oz/a", "Financial Model year 2: (Au + Cu payable revenue) / gold price",
     "num", False),
    ("reag", "Reagents & grinding media delivered (kg/t items)", "L:reag", "t/a", "OPEX Consumables", "num", False),
    ("payload", "Road truck payload", 30.0, "t/load", "Assumed side-tipper / tanker", "num", False),
]

# facility, E from, E to, N from, N to (plant grid, m) or None + (length, width), category
FOOTPRINT = [
    ("Process plant north - crushing, stockpile, grinding, gravity (100-170)", -130, 0, 60, 175, None, "Process plant"),
    ("Process plant south - flotation to SX-EW, reagents, water, MCC (200-820, 900)", -130, 90, -65, 60, None, "Process plant"),
    ("Main substation & 132 kV switchyard (850)", 97, 160, -20, 45, None, "Infrastructure"),
    ("Admin, workshop, warehouse, laydown, laboratory (910-940)", 98, 215, 57, 138, None, "Infrastructure"),
    ("Camp village (960)", 216, 306, 101, 190, None, "Camp"),
    ("TSF Stage 1 incl. embankment (950)", -314, 286, -560, -110, None, "TSF & water"),
    ("Return water pond (950-PD-001)", 106, 174, -104, -71, None, "TSF & water"),
    ("Airstrip graded strip & runway end safety areas (970)", -960, 1160, 305, 455, None, "Airstrip"),
    ("Airstrip apron, taxiway, terminal, ARFF & fuel facility (970)", 230, 400, 195, 292, None, "Airstrip"),
    ("Site roads, TSF perimeter track & pipeline corridors", None, None, None, None, (2500.0, 10.0), "Roads & corridors"),
]
LAND_CATS = ["Process plant", "Infrastructure", "Camp", "TSF & water", "Airstrip", "Roads & corridors"]

# label, OPEX Consumables items, hazard / control
HAZMAT = [
    ("Sodium cyanide (NaCN)", ["Sodium cyanide (net of SART recycle)"], "Acutely toxic; ICMC transport, storage and use; SART recycle"),
    ("Sulphuric acid (98 %)", ["Sulphuric acid - SART acidification", "Sulphuric acid - acid leach (mode C)"], "Corrosive; bunded tanks, acid leach & SART"),
    ("Quicklime (CaO)", ["Quicklime (CaO)"], "Corrosive dust; silo with dust filter"),
    ("Sodium hydrosulphide (NaHS)", ["NaHS - sulphidisation (modes B & C)", "NaHS - SART precipitation"], "Releases H2S with acid; segregated store"),
    ("Sodium metabisulphite (SMBS)", ["Sodium metabisulphite (SO2 source)"], "SO2 source for cyanide detox"),
    ("Hydrochloric acid", ["Hydrochloric acid (acid wash)"], "Corrosive fumes; carbon acid wash"),
    ("Caustic soda (NaOH)", ["Caustic soda"], "Corrosive; elution and HCN scrubber"),
    ("PAX xanthate", ["PAX collector"], "Flammable; CS2 on decomposition"),
]

# id, topic, IFC PS, phase, potential impact ({placeholders} from the footprint), nature, magnitude, sensitivity,
# key mitigation / enhancement, residual magnitude, management plan, monitoring, linked risks
IMPACTS = [
    ("E-01", "Air quality - dust", "PS3", "C, O",
     "Dust (TSP, PM10) from earthworks, crushing, the stockpile, haul and site roads and dry TSF beaches, at the camp and nearest receptors",
     "Negative", 3, 2, "Dust collectors at crusher and transfer points; stockpile and road sprays; sealed roads near the camp; TSF beach wetting; "
     "speed limits", 2, "Air quality, dust & noise plan", "Dust deposition gauges and PM10 at camp, boundary, community", ""),
    ("E-02", "Air quality - process emissions", "PS3", "O",
     "HCN from leach, CIP and detox tanks; acid mist at elution and SX-EW; SO2 from detox; fume and mercury from kiln, calciner and furnace",
     "Negative", 3, 2, "Leach pH > 10.5; HCN detectors and alarms; scrubbers on elution, gold room and kiln off-gas; mercury retort / "
     "condenser; stack testing", 1, "Air quality, dust & noise plan; cyanide plan", "Fixed HCN monitors; stack tests", "HSE-02"),
    ("E-03", "Noise & vibration", "PS3, PS4", "C, O",
     "Crusher, mills, conveyors, construction plant and aircraft; the camp is ~90 m from the main substation and ~340 m from the crusher",
     "Negative", 2, 2, "Clad mill and crusher buildings; acoustic enclosures on gensets; camp screened by the admin buildings; daylight "
     "construction blasting / piling; no night flights", 1, "Air quality, dust & noise plan", "Noise surveys at camp and community", ""),
    ("E-04", "Surface water", "PS3", "C, O, Cl",
     "Erosion and sediment from {land:.0f} ha of cleared ground; contaminated runoff from process, reagent and TSF areas; spills reaching drainage",
     "Negative", 3, 3, "Bunds at 110 % of the largest tank; clean / dirty water separation; sediment ponds; zero process discharge; TSF "
     "freeboard for the design storm; spill response kits", 1, "Water management plan; spill response", "Up / downstream sampling, monthly "
     "and after storms", "ENV-04"),
    ("E-05", "Groundwater - abstraction", "PS3, PS4", "O",
     "Bore field supplies ~{raw_mm3:.2f} Mm3/a ({raw_h:.0f} m3/h) of raw water; drawdown may affect community wells and springs",
     "Negative", 3, 3, "Pump tests and groundwater model before siting; bore field away from community sources; licensed abstraction limit; "
     "maximise TSF return water; make-good water supply commitment", 2, "Water management plan", "Bore field levels and volumes; community "
     "wells", "INF-02"),
    ("E-06", "Groundwater - seepage", "PS3", "O, Cl",
     "Cyanide- and metal-bearing seepage from the TSF, return water pond and process area",
     "Negative", 3, 3, "HDPE-lined TSF and ponds; underdrain and seepage sump; detox to WAD CN < 50 mg/L; 8 monitoring bores with "
     "trigger levels", 1, "TSF OMS manual; water management plan", "Bores 950-MB-001..008, quarterly (WAD CN monthly)", "ENV-04"),
    ("E-07", "Land & soils", "PS3, PS6", "C, Cl",
     "Clearing of ~{land:.0f} ha (plant scope); topsoil loss, erosion, compaction; hydrocarbon or reagent contamination",
     "Negative", 3, 2, "Minimise footprint; strip and stockpile topsoil for rehabilitation; erosion control; progressive rehabilitation; "
     "bunded fuel and oil stores", 2, "Erosion & sediment control; closure plan", "Rehabilitation and soil sampling", "CLO-01"),
    ("E-08", "Biodiversity & habitats", "PS6", "C, O",
     "Habitat loss and fragmentation (~{land:.0f} ha); wildlife drinking at the TSF pond; road kill; light spill; weeds",
     "Negative", 3, 2, "Two-season baseline; avoid critical habitat; biodiversity action plan with no-net-loss offset if needed; WAD CN "
     "< 50 mg/L at the TSF pond (ICMC); fencing; speed limits", 2, "Biodiversity action plan", "TSF wildlife register; fauna & flora surveys", ""),
    ("E-09", "Climate change (GHG)", "PS3", "O",
     "Scope 1 + 2 emissions ~{ghg_kt:.0f} kt CO2e/a ({ghg_oz:.2f} t/oz AuEq), {grid_pct:.0f} % from grid electricity",
     "Negative", 2, 2, "VSD and high-efficiency drives; power factor correction; solar PV or renewable PPA option at PFS; fleet efficiency; "
     "annual GHG inventory (> 25 kt CO2e/a, PS3)", 2, "Energy & GHG management plan", "Monthly energy and diesel; annual inventory", "INF-03"),
    ("E-10", "Hazardous materials & cyanide", "PS3, PS4", "C, O",
     "Transport, storage and use of ~{nacn:.0f} t/a NaCN, ~{acid:,.0f} t/a sulphuric acid, NaHS, lime and SMBS; spill or exposure",
     "Negative", 4, 3, "ICMC certification; bunded cyanide make-up area (700); isotainer delivery; SART cuts NaCN use; escorted convoys; "
     "emergency response with communities", 2, "Cyanide management plan; hazmat plan", "Stock reconciliation; transport incidents", "ENV-02"),
    ("E-11", "Waste", "PS3", "C, O",
     "Domestic and construction waste; hazardous waste (used oil, batteries, contaminated liners, carbon fines, lab and medical waste, "
     "STP sludge)", "Negative", 2, 2, "Waste hierarchy and segregation; engineered landfill; oil recycling; medical waste incinerator; "
     "licensed hazardous waste contractor", 1, "Waste management plan", "Waste register; landfill inspections", ""),
    ("E-12", "Tailings storage facility", "PS4", "O, Cl",
     "Embankment failure or overtopping releasing tailings; dust from beaches; long-term stability ({lom_mm3:.1f} Mm3 over the mine life)",
     "Negative", 4, 3, "GISTM conformance: Engineer of Record, independent review, PMF spillway and freeboard, piezometers and prisms, "
     "trigger action response plan, dam-break study and emergency plan", 2, "Tailings OMS manual (GISTM)", "Piezometers, prisms, "
     "freeboard; annual dam safety inspection", "ENV-01"),
    ("E-13", "Visual & lighting", "PS4", "C, O",
     "18 m TSF embankment, plant buildings, night lighting and airstrip lights visible from nearby receptors",
     "Negative", 2, 2, "Low-profile layout; earth-tone cladding; shielded downward lighting; progressive rehabilitation of embankment "
     "faces", 1, "Closure plan", "Complaints register", ""),
    ("S-01", "Employment & skills", "PS2", "C, O",
     "~{con_peak:,.0f} construction jobs at peak and {head:.0f} permanent jobs (payroll ~US$ {payroll_m:.1f} M/a); training and skills transfer",
     "Positive", 3, 3, "Local hiring targets ({local:.0f} % host community, rising); apprenticeships; national succession for the "
     "{expat:.0f} expatriate roles", 3, "Local employment & content plan", "Local hire and training KPIs", ""),
    ("S-02", "Local economy & procurement", "PS1", "C, O",
     "Purchase of local goods and services (camp catering, transport, construction materials, maintenance)",
     "Positive", 2, 3, "Local content plan; supplier development and registration; payment terms for small suppliers", 3,
     "Local employment & content plan", "Local spend KPIs", ""),
    ("S-03", "Government revenue", "PS1", "O",
     "Royalty ~US$ {roy_m:.0f} M and income tax ~US$ {tax_m:.0f} M over the mine life",
     "Positive", 3, 3, "Transparent reporting of payments (EITI); community development agreement", 3, "Stakeholder engagement plan",
     "Annual payments report", "FIS-01"),
    ("S-04", "Land access, livelihoods & resettlement", "PS5", "C",
     "Loss of farming, grazing or artisanal mining land on ~{land:.0f} ha plus mine and corridors; physical resettlement to be confirmed",
     "Negative", 3, 3, "Layout avoids settlements; land access and compensation framework (PS5); livelihood restoration plan; grievance "
     "mechanism", 2, "Resettlement / livelihood restoration plan", "Livelihood surveys; grievances", "ENV-03, ENV-05"),
    ("S-05", "Community health, safety & security", "PS4", "C, O",
     "Road traffic (~{loads:,.0f} truck loads/a of concentrate and reagents), disease transmission, cyanide transport, security forces",
     "Negative", 3, 3, "Traffic plan (convoys, speed limits, bypasses); closed FIFO camp; malaria, HIV and TB programmes; Voluntary "
     "Principles on Security & Human Rights; joint emergency drills", 2, "Community health, safety & security plan", "Incidents; community "
     "health indicators", "ENV-02, HSE-03"),
    ("S-06", "Labour & working conditions", "PS2", "C, O",
     "Occupational hazards (cyanide, acid, heights, lifting); FIFO rosters and camp welfare; contractor labour standards",
     "Negative", 3, 3, "HSE management system (ISO 45001); contractor prequalification; worker accommodation standards; worker grievance "
     "mechanism; no child or forced labour in the supply chain", 2, "Labour management plan; HSE MS", "LTIFR, audits, camp inspections",
     "HSE-01, HSE-02"),
    ("S-07", "In-migration & social services", "PS4", "C, O",
     "Job seekers and artisanal miners drawn to the area; pressure on housing, water, clinics and schools; social tension",
     "Negative", 3, 2, "Recruit through the local labour office (no gate hiring); closed camp; influx plan with local government; "
     "community investment in services", 2, "Influx management plan", "Population and service indicators", "ENV-05"),
    ("S-08", "Cultural heritage", "PS8", "C",
     "Disturbance of archaeological sites, graves or sacred sites during clearing and earthworks",
     "Negative", 2, 3, "Heritage survey in the baseline; avoid known sites; chance-finds procedure; community consultation", 1,
     "Cultural heritage plan / chance finds", "Watching brief during earthworks", ""),
    ("S-09", "Indigenous peoples & vulnerable groups", "PS7", "C, O",
     "Presence of Indigenous Peoples to be screened in the baseline; free, prior and informed consent (FPIC) may be required",
     "Negative", 2, 3, "Screening in the ESIA; FPIC process and Indigenous Peoples plan if triggered; vulnerable-group support", 1,
     "Indigenous Peoples plan (if triggered)", "Engagement records", "ENV-03"),
    ("S-10", "Closure & post-closure", "PS1", "Cl",
     "Loss of jobs and local income at closure; long-term TSF stability and land use (US$ {clos_m:.0f} M provision)",
     "Negative", 3, 2, "Closure plan from the start; progressive rehabilitation; TSF cover and spillway; transition plans for workers and "
     "suppliers; post-closure monitoring", 2, "Closure & rehabilitation plan", "Rehabilitation success criteria", "CLO-01"),
]

# plan, scope / key commitments, standard, owner, timing
ESMP = [
    ("Environmental & social management system (ESMS)", "Policy, legal register, impact & risk register, roles, training, audits, "
     "management of change", "IFC PS1; ISO 14001", "E&S manager", "Set up at FID; certified within 2 years of first gold"),
    ("Stakeholder engagement plan & grievance mechanism", "Disclosure of the ESIA, community forums, grievance log with response times",
     "IFC PS1", "Community manager", "From ESIA scoping (2027)"),
    ("Water management plan", "Site water balance, clean / dirty water separation, bore field abstraction, zero process discharge",
     "IFC PS3; EHS Mining", "Process manager", "Design in DFS; before construction"),
    ("Cyanide management plan", "Purchase, transport, storage, use, detox, worker safety, emergency response", "International Cyanide "
     "Management Code", "Process manager", "Signatory before construction; operational audit after first cyanide receipt"),
    ("Tailings management (OMS manual)", "Engineer of Record, accountable executive, independent review, TARP, dam-break study, "
     "emergency preparedness", "GISTM (2020)", "Accountable executive", "DFS design; OMS before first tailings"),
    ("Air quality, dust & noise plan", "Dust controls, HCN and stack monitoring, noise limits at receptors", "IFC PS3; WHO / EHS "
     "General", "Environment manager", "Before construction"),
    ("Biodiversity action plan", "Avoid - minimise - restore - offset; TSF wildlife protection; invasive species", "IFC PS6",
     "Environment manager", "After the 2-season baseline"),
    ("Waste & hazardous materials plan", "Segregation, landfill, hazardous waste contractor, chemical register and storage", "IFC PS3; "
     "EHS General", "Environment manager", "Before construction"),
    ("Resettlement / livelihood restoration plan", "Census, asset inventory, compensation at replacement cost, livelihood programmes",
     "IFC PS5", "Community manager", "Before land access (if triggered)"),
    ("Community health, safety & security plan", "Traffic management, disease programmes, security & human rights, emergency drills",
     "IFC PS4; Voluntary Principles", "HSE manager", "Before construction"),
    ("Labour, accommodation & local content plan", "Recruitment, worker grievance, camp standards, local hiring and procurement targets",
     "IFC PS2", "HR manager", "Before construction"),
    ("Influx management plan", "No gate hiring, coordination with local government, service investment", "IFC PS4", "Community manager",
     "Before construction"),
    ("Cultural heritage plan & chance finds", "Survey, avoidance, chance-finds procedure, community custodians", "IFC PS8",
     "Community manager", "Before earthworks"),
    ("Emergency preparedness & response plan", "Cyanide release, TSF failure, fire, medical evacuation; community notification",
     "IFC PS4; GISTM", "HSE manager", "Before commissioning"),
    ("Closure & rehabilitation plan", "Conceptual at ESIA; updated every 3-5 years; progressive rehabilitation; financial assurance",
     "IFC PS1; national law", "General manager", "ESIA, then updated in operations"),
    ("Energy & GHG management plan", "Energy efficiency, renewable supply option, annual GHG inventory", "IFC PS3", "Plant manager",
     "PFS (renewables study); annual"),
]

# aspect, parameters, locations, frequency, criteria
MONITORING = [
    ("Groundwater", "Level, pH, EC, WAD CN, metals, sulphate", "8 bores 950-MB-001..008; bore field; community wells",
     "Levels monthly; quality quarterly (WAD CN monthly in year 1)", "Trigger levels from baseline; national standards"),
    ("Surface water", "Flow, pH, TSS, WAD CN, metals", "Up- and downstream of the site on the main drainage lines (sited in the baseline)",
     "Monthly and after storm events", "EHS Mining effluent: WAD CN 0.5 mg/L, total CN 1 mg/L, pH 6-9"),
    ("Cyanide in tailings", "WAD CN, free CN, pH", "Detox discharge; TSF decant pond", "Each shift (detox); daily (pond)",
     "WAD CN < 50 mg/L in open water (ICMC)"),
    ("TSF stability", "Pore pressure, deformation, freeboard, seepage", "Piezometers, survey prisms, decant pond, seepage sump",
     "Weekly to monthly; annual dam safety inspection; independent review", "Design trigger action response plan (GISTM)"),
    ("Dust & air quality", "Dust deposition, PM10; stack emissions", "Camp, plant boundary, nearest community; kiln and gold room stacks",
     "Monthly (dust); quarterly (PM10); annual stack tests", "WHO / IFC EHS guideline values"),
    ("Workplace HCN", "HCN gas", "Leach, CIP, detox, elution, cyanide make-up; personal monitors", "Continuous",
     "Alarm at 4.7 ppm (ACGIH ceiling)"),
    ("Noise", "LAeq day / night", "Camp, plant boundary, nearest community", "Quarterly and on complaint",
     "55 dB(A) day / 45 dB(A) night at residences (IFC EHS)"),
    ("Water use", "Abstraction, raw, process and return water flows", "Bore field, raw water tank, return water pond",
     "Continuous; monthly reconciliation", "Abstraction licence; site water balance"),
    ("Energy & GHG", "Electricity, diesel, LPG", "Utility meters, fuel issues", "Monthly; annual inventory",
     "IFC PS3 (> 25 kt CO2e/a reported)"),
    ("Wildlife", "Fauna at TSF and ponds; mortalities", "TSF, return water pond", "Daily inspection", "Zero cyanide-related mortalities"),
    ("Social", "Grievances, local hires and spend, livelihoods, community health", "Host communities", "Monthly / annual",
     "Stakeholder engagement and livelihood plan KPIs"),
    ("Rehabilitation", "Vegetation cover, erosion, landform stability", "Rehabilitated areas", "Annual", "Closure completion criteria"),
]

# permit / approval, authority (typical), needed before, lead time / timing, notes
PERMITS = [
    ("Mining licence / lease", "Ministry of mines", "FID", "Prerequisite", "Held by the owner; outside the plant scope"),
    ("ESIA approval / environmental permit", "Environmental agency", "FID", "ESIA Feb 2027 - Apr 2028; approval ~6 months",
     "Schedule activity A5; risk SCH-01"),
    ("Water abstraction permit (bore field)", "Water authority", "Construction water", "After pump tests", "Risk INF-02"),
    ("Effluent / stormwater discharge permit", "Environmental agency", "Commissioning", "With the ESIA", "Zero process discharge design"),
    ("TSF design approval & dam safety licence", "Dam safety regulator / mines inspectorate", "TSF construction", "DFS design review",
     "GISTM classification"),
    ("Hazardous substances licences (cyanide, acids, NaHS)", "Chemicals regulator", "First reagent delivery", "~6 months",
     "Import, storage and transport"),
    ("Grid connection agreement & 132 kV line wayleave", "Utility / energy regulator", "FID", "Long lead (12-24 months)", "Risk INF-01"),
    ("Aerodrome licence (Code 3C) & airspace approval", "Civil aviation authority", "FIFO flights", "~12 months", "Risk INF-04"),
    ("Building, fire & occupancy permits", "Local government", "Construction / occupancy", "~3 months", ""),
    ("Land access & compensation agreements", "Lands ministry / land users", "Land access", "Before construction", "IFC PS5"),
    ("Air emission permit (kiln, gold room, gensets)", "Environmental agency", "Commissioning", "If required", ""),
    ("Export permits (dore, concentrate, cathode)", "Ministry of mines / customs", "First shipment", "~3 months", ""),
]

STANDARDS = ("IFC Performance Standards 1-8 (2012); World Bank Group EHS Guidelines - General (2007) and Mining (2007); Equator "
             "Principles; International Cyanide Management Code; Global Industry Standard on Tailings Management (2020); Voluntary "
             "Principles on Security & Human Rights; host-country law.")

# monitoring and context points for the E&S map (plant grid, m)
MAP_POINTS = {
    "GW": [(-150, -100), (40, -100), (-150, -572), (150, -572), (-328, -250), (-328, -420), (298, -250), (298, -420)],
    "DG": [(316, 150), (160, 160), (-150, 140), (0, -585)],
    "NM": [(316, 185), (-150, 20)],
    "WS": [(230, 20)],
}


def rating(score):
    return "Major" if score >= SIG[2] else ("Moderate" if score >= SIG[1] else ("Minor" if score >= SIG[0] else "Negligible"))


def sig_label(nature, score):
    return ("Positive - " if nature == "Positive" else "") + rating(score)


# ---------------------------------------------------------------------------------------------------------------- python mirror
def compute(v, w):
    """v: dict of input values (links resolved). Returns the footprint results."""
    P = dict(v)
    # GHG
    P["s2"] = v["mwh"] * v["ef_grid"]
    P["s1_plant"] = v["dsl_plant"] * v["ef_dsl"] / 1000.0
    P["moved"] = v["ore"] * (1 + v["strip"])
    P["s1_mine"] = P["moved"] * v["dsl_mine"] * v["ef_dsl"] / 1000.0
    P["ghg"] = P["s2"] + P["s1_plant"] + P["s1_mine"]
    P["ghg_t"] = P["ghg"] / v["ore"] * 1000.0
    P["ghg_oz"] = P["ghg"] / v["aueq"]
    # water (from the Water Balance sheet)
    W = w["annual"]
    P["tails"] = v["ore"] - v["dmt"]
    P["slurry_w"] = W["slurry"]
    P["voids"] = W["voids"]
    P["evap_v"] = w["evap_tot"]
    P["rain_v"] = W["rain_tsf"]
    P["seep_v"] = W["seep"]
    P["conc_w"] = W["cake"]
    P["dust_v"] = W["dust"]
    P["pot_v"] = W["pot"] + W["oth"]
    P["ore_w"] = W["ore"]
    P["raw"] = W["raw"]
    P["raw_h"] = P["raw"] / 8760.0
    P["raw_t"] = P["raw"] / v["ore"]
    P["ret"] = W["ret"]
    P["recyc"] = P["ret"] / P["slurry_w"]
    # land
    land = []
    for name, e0, e1, n0, n1, lw, cat in FOOTPRINT:
        L, W = (e1 - e0, n1 - n0) if lw is None else lw
        land.append(L * W / 10000.0)
    P["land_rows"] = land
    P["land_sub"] = sum(land)
    P["land"] = P["land_sub"] * (1 + v["allow"])
    P["land_cat"] = {c: sum(a for a, f in zip(land, FOOTPRINT) if f[6] == c) for c in LAND_CATS}
    # tailings
    P["lom_tails"] = v["lom_ore"] - v["lom_dmt"]
    P["lom_mm3"] = P["lom_tails"] / v["rho_d"] / 1e6
    P["stage1_yr"] = v["tsf1"] * 1e6 * v["rho_d"] / P["tails"]
    # social
    P["local"] = v["head"] * (1 - v["fifo"])
    P["expat_sh"] = v["expat"] / v["head"]
    P["gov"] = v["roy"] + v["tax"]
    P["loads"] = (v["dmt"] / (1 - v["moist_conc"]) + v["reag"]) / v["payload"]
    return P


def fmt_vals(P, hz):
    return {"land": P["land"], "raw_mm3": P["raw"] / 1e6, "raw_h": P["raw_h"], "ghg_kt": P["ghg"] / 1000.0, "ghg_oz": P["ghg_oz"],
            "grid_pct": 100.0 * P["s2"] / P["ghg"], "nacn": hz["Sodium cyanide (NaCN)"], "acid": hz["Sulphuric acid (98 %)"],
            "lom_mm3": P["lom_mm3"], "con_peak": P["con_peak"], "head": P["head"], "payroll_m": P["payroll"] / 1e6,
            "local": 100.0 * (1 - P["fifo"]), "expat": P["expat"], "roy_m": P["roy"] / 1e6, "tax_m": P["tax"] / 1e6,
            "loads": P["loads"], "clos_m": P["clos"] / 1e6}


# ---------------------------------------------------------------------------------------------------------------- workbook
def add_esia(wb, h):
    from openpyxl.formatting.rule import FormulaRule
    from openpyxl.styles import PatternFill, Alignment
    import opex as O

    put, head, title = h["put"], h["head"], h["title"]
    fb, fn, fi, fl, ft, fs = h["f_bold"], h["f_norm"], h["f_input"], h["f_link"], h["f_total"], h["f_sub"]
    fill_key, fill_tot = h["fill_key"], h["fill_tot"]
    USD, NUM, NUM1, PCT = h["USD"], h["NUM"], h["NUM1"], h["PCT"]
    NUM2 = '0.00'
    fmts = {"num": NUM, "num1": NUM1, "num2": NUM2, "pct": PCT, "usd": USD}
    fin, fpy, opy = h["fin"], h["fin_py"], h["opex_py"]
    FC, FR, Y2, TOT = fin["C"], fin["rows"], fin["y2"], fin["tot"]
    wrap = Alignment(wrap_text=True, vertical="top")

    # ---- cells and python values of the linked OPEX / finance items
    oin, ov = {}, {}
    r = 5
    for it in O.OPEX_INPUTS:
        if it[0] == "sec":
            r += 1
            continue
        oin[it[0]] = "'OPEX Inputs'!$B$%d" % r
        ov[it[0]] = it[2]
        r += 1
    ore, fracB, fracC = opy["ore"], opy["fracB"], opy["fracC"]
    crow = {it[1]: 5 + i for i, it in enumerate(O.CONS)}
    cl = 4 + len(O.CONS)
    ll = 4 + len(O.LABOUR)

    def cons_qty(item):
        it = O.CONS[crow[item] - 5]
        q = {"all": ore, "modeC": ore * fracC, "modeBC": ore * (fracB + fracC)}[it[2]]
        return it[3] * q / (1000.0 if it[4] == "kg/t" else 1.0)

    mwh = 0.0
    for lab, b, val, unit, note in O.POWER:
        q = {"all": ore, "modeC": ore * fracC, "cathode": ov["cath"] * fracC}.get(b)
        mwh += val * 8760 / 1000.0 if b == "fixed" else val * q / 1000.0
    dsl_item = [it[1] for it in O.CONS if it[4] == "L/t"][0]
    link = {
        "mwh": ("='OPEX Summary'!$B$22", mwh),
        "dsl": ("='OPEX Consumables'!$H$%d" % crow[dsl_item], cons_qty(dsl_item)),
        "ore": ("=" + oin["ore"], ore),
        "strip": ("=" + FC["strip"], fpy["V"]["strip"]),
        "moist": ("=" + FC["moist"], fpy["V"]["moist"]),
        "dmt": ("='Financial Model'!$%s$%d" % (Y2, FR["dmt"]), fpy["y2"]["dmt"]),
        "head": ("='OPEX Summary'!$B$24", sum(x[2] for x in O.LABOUR)),
        "onsite": ("=" + oin["onsite"], ov["onsite"]),
        "lom_ore": ("='Financial Model'!$%s$%d" % (TOT, FR["ore"]), fpy["lom"]["ore"]),
        "lom_dmt": ("='Financial Model'!$%s$%d" % (TOT, FR["dmt"]), fpy["lom"]["dmt"]),
        "fifo": ("=" + oin["fifo_share"], ov["fifo_share"]),
        "expat": ("=SUMIFS('OPEX Labour'!$C$5:$C$%d,'OPEX Labour'!$F$5:$F$%d,\"Expatriate*\")" % (ll, ll),
                  sum(x[2] for x in O.LABOUR if x[4].startswith("Expatriate"))),
        "payroll": ("='OPEX Labour'!$E$%d" % (ll + 1), sum(x[2] * x[3] for x in O.LABOUR)),
        "roy": ("='Financial Model'!$%s$%d" % (TOT, FR["roy"]), fpy["lom"]["roy"]),
        "tax": ("='Financial Model'!$%s$%d" % (TOT, FR["taxP"]), fpy["lom"]["taxP"]),
        "clos": ("=" + FC["clos"], fpy["V"]["clos"]),
        "aueq": ("=IF(%s=0,0,('Financial Model'!$%s$%d+'Financial Model'!$%s$%d)/%s)" % (FC["pAu"], Y2, FR["auRev"], Y2, FR["cuRev"], FC["pAu"]),
                 (fpy["y2"]["auRev"] + fpy["y2"]["cuRev"]) / fpy["V"]["pAu"]),
        "rho_d": ("=" + h["water"]["_cells"]["rho_d"], h["water"]["inputs"]["rho_d"]),
        "reag": ("=SUMIFS('OPEX Consumables'!$H$5:$H$%d,'OPEX Consumables'!$E$5:$E$%d,\"kg/t\")" % (cl, cl),
                 sum(cons_qty(it[1]) for it in O.CONS if it[4] == "kg/t")),
    }

    ws = wb.create_sheet("E&S Summary")
    wi = wb.create_sheet("E&S Impacts")
    wm = wb.create_sheet("E&S Management")

    # ================================================================ E&S Summary: inputs
    title(ws, "Environmental & social impact summary - quantified footprint (concept / ESIA scoping level)",
          "Blue = input; green = linked to the OPEX, financial model or design basis; yellow = key assumption. Steady-state year unless noted. "
          "Impact assessment on sheet 'E&S Impacts'; plans, monitoring and permits on 'E&S Management'.")
    head(ws, 4, ["Parameter", "Value", "Unit", "Basis / source"], [66, 16, 16, 16])
    for col, w in (("E", 14), ("F", 14), ("G", 14), ("H", 14), ("I", 20)):
        ws.column_dimensions[col].width = w
    C, V = {}, {}
    r = 5
    for it in ES_INPUTS:
        if it[0] == "sec":
            put(ws, "A%d" % r, it[1], fb, border=False)
            r += 1
            continue
        key, lab, val, unit, basis, fmt, keyf = it
        put(ws, "A%d" % r, lab)
        if isinstance(val, str) and val.startswith("L:"):
            f, pv = link[val[2:]]
            put(ws, "B%d" % r, f, fl, fmts[fmt])
            V[key] = pv
        elif val == "PY:tsf1":
            V[key] = tsf_stage1_mm3()
            put(ws, "B%d" % r, V[key], fi, fmts[fmt])
        else:
            put(ws, "B%d" % r, val, fi, fmts[fmt], fill_key if keyf else None)
            V[key] = val
        put(ws, "C%d" % r, unit)
        put(ws, "D%d" % r, basis, border=False)
        C[key] = "$B$%d" % r
        r += 1
    r += 1
    put(ws, "A%d" % r, "Impact significance thresholds (score = magnitude 1-4 x sensitivity 1-3)", fb, border=False)
    r += 1
    TH = {}
    for k, (lab, val) in enumerate((("Minor", SIG[0]), ("Moderate", SIG[1]), ("Major", SIG[2]))):
        put(ws, "A%d" % r, "%s if score >=" % lab)
        put(ws, "B%d" % r, val, fi, NUM)
        TH[lab] = "'E&S Summary'!$B$%d" % r
        r += 1

    P = compute(V, h["water"])
    hz_py = {lab: sum(cons_qty(i) for i in items) for lab, items, note in HAZMAT}

    # ================================================================ E&S Summary: results
    r += 1
    head(ws, r, ["Result", "Value", "Unit", "Calculation"])
    r += 1
    R = {}

    def res(key, lab, formula, unit, fmt, note="", bold=False):
        nonlocal r
        put(ws, "A%d" % r, lab, fb if bold else fn)
        put(ws, "B%d" % r, formula, fb if bold else fn, fmt, fill_tot if bold else None)
        put(ws, "C%d" % r, unit)
        put(ws, "D%d" % r, note, fs, border=False)
        R[key] = "$B$%d" % r
        r += 1

    def sec(t):
        nonlocal r
        put(ws, "A%d" % r, t, fb, border=False)
        r += 1

    c = C
    sec("Energy and greenhouse gas (scope 1 + 2)")
    res("s2", "Scope 2 - grid electricity", "=%s*%s" % (c["mwh"], c["ef_grid"]), "t CO2e/a", NUM, "electricity x grid factor")
    res("s1_plant", "Scope 1 - plant diesel", "=%s*%s/1000" % (c["dsl_plant"], c["ef_dsl"]), "t CO2e/a", NUM, "diesel x emission factor")
    res("moved", "Material moved by the mining contractor (ore + waste)", "=%s*(1+%s)" % (c["ore"], c["strip"]), "t/a", NUM)
    res("s1_mine", "Scope 1 - contract mining fleet (outside plant scope)", "=%s*%s*%s/1000" % (R["moved"], c["dsl_mine"], c["ef_dsl"]),
        "t CO2e/a", NUM, "material moved x L/t x emission factor")
    res("ghg", "Total scope 1 + 2 emissions", "=%s+%s+%s" % (R["s2"], R["s1_plant"], R["s1_mine"]), "t CO2e/a", NUM, "", True)
    res("ghg_t", "Emission intensity per tonne milled", "=IF(%s=0,0,%s/%s*1000)" % (c["ore"], R["ghg"], c["ore"]), "kg CO2e/t", NUM1)
    res("ghg_oz", "Emission intensity per gold-equivalent ounce", "=IF(%s=0,0,%s/%s)" % (c["aueq"], R["ghg"], c["aueq"]), "t CO2e/oz AuEq",
        NUM2, "scope 3 (reagents, steel, freight, smelting) to be added at PFS")
    res("ps3", "IFC PS3 reporting threshold (25,000 t CO2e/a)", "=IF(%s>25000,\"Above - quantify and report annually\",\"Below\")" % R["ghg"],
        "", None)
    sec("Water balance (annual, from the Water Balance sheet)")
    WA = h["water"]["_cells"]["annual"]
    res("tails", "Tailings solids to the TSF", "=%s-%s" % (c["ore"], c["dmt"]), "t/a", NUM, "ore less concentrate")
    res("slurry_w", "Water in the tailings slurry", "=" + WA["slurry"], "m3/a", NUM)
    res("voids", "Loss - water locked in settled tailings", "=" + WA["voids"], "m3/a", NUM, "saturated voids at the settled dry density")
    res("evap_v", "Loss - evaporation from the TSF and return water pond", "=" + h["water"]["_cells"]["evap_tot"], "m3/a", NUM,
        "monthly rainfall / pan evaporation")
    res("rain_v", "Gain - rainfall and runoff to the decant pond", "=" + WA["rain_tsf"], "m3/a", NUM)
    res("seep_v", "Loss - seepage", "=" + WA["seep"], "m3/a", NUM)
    res("conc_w", "Loss - moisture in Cu concentrate", "=" + WA["cake"], "m3/a", NUM)
    res("dust_v", "Use - dust suppression", "=" + WA["dust"], "m3/a", NUM)
    res("pot_v", "Use - potable, workshop and laboratory", "=%s+%s" % (WA["pot"], WA["oth"]), "m3/a", NUM)
    res("ore_w", "Credit - moisture in ore", "=" + WA["ore"], "m3/a", NUM)
    res("raw", "Raw water make-up from the bore field", "=" + WA["raw"], "m3/a", NUM, "", True)
    res("raw_h", "Raw water make-up, average", "=%s/8760" % R["raw"], "m3/h", NUM1)
    res("raw_t", "Raw water intensity", "=IF(%s=0,0,%s/%s)" % (c["ore"], R["raw"], c["ore"]), "m3/t milled", NUM2)
    res("ret", "TSF return water (decant + underdrain)", "=" + WA["ret"], "m3/a", NUM)
    res("recyc", "Share of tailings water returned", "=IF(%s=0,0,%s/%s)" % (R["slurry_w"], R["ret"], R["slurry_w"]), "", PCT)
    sec("Tailings")
    res("lom_tails", "Life-of-mine tailings", "=%s-%s" % (c["lom_ore"], c["lom_dmt"]), "t", NUM)
    res("lom_mm3", "Life-of-mine storage volume", "=%s/%s/1000000" % (R["lom_tails"], c["rho_d"]), "Mm3", NUM1, "", True)
    res("stage1_yr", "Stage 1 life", "=IF(%s=0,0,%s*1000000*%s/%s)" % (R["tails"], c["tsf1"], c["rho_d"], R["tails"]), "years", NUM1,
        "raises in years 4 and 8 are in the financial model")
    sec("Hazardous materials (annual use)")
    hz_cells = {}
    for lab, items, note in HAZMAT:
        res("hz:" + lab, lab, "=" + "+".join("'OPEX Consumables'!$H$%d" % crow[i] for i in items), "t/a", NUM, note)
        hz_cells[lab] = R["hz:" + lab]
    sec("Social and economic")
    res("local", "Host-community employees (non-FIFO)", "=%s*(1-%s)" % (c["head"], c["fifo"]), "people", NUM)
    res("expat_sh", "Expatriate or senior-national share", "=IF(%s=0,0,%s/%s)" % (c["head"], c["expat"], c["head"]), "", PCT)
    res("gov", "Life-of-mine royalty + income tax", "=%s+%s" % (c["roy"], c["tax"]), "US$", USD, "", True)
    res("loads", "Road truck loads (concentrate + reagents)", "=(%s/(1-%s)+%s)/%s" % (c["dmt"], c["moist_conc"], c["reag"], c["payload"]),
        "loads/a", NUM, "~%.0f per day" % (P["loads"] / 365.0))

    # ---- land table
    r += 1
    put(ws, "A%d" % r, "Land disturbance (plant scope; plant grid in metres)", fb, border=False)
    r += 1
    head(ws, r, ["Facility", "E from", "E to", "N from", "N to", "Length (m)", "Width (m)", "Area (ha)", "Category"])
    r += 1
    l0 = r
    for (name, e0, e1, n0, n1, lw, cat), a in zip(FOOTPRINT, P["land_rows"]):
        put(ws, "A%d" % r, name)
        if lw is None:
            for col, v_ in zip("BCDE", (e0, e1, n0, n1)):
                put(ws, "%s%d" % (col, r), v_, fi, NUM)
            put(ws, "F%d" % r, "=C%d-B%d" % (r, r), fn, NUM)
            put(ws, "G%d" % r, "=E%d-D%d" % (r, r), fn, NUM)
        else:
            for col in "BCDE":
                put(ws, "%s%d" % (col, r), None)
            put(ws, "F%d" % r, lw[0], fi, NUM)
            put(ws, "G%d" % r, lw[1], fi, NUM)
        put(ws, "H%d" % r, "=F%d*G%d/10000" % (r, r), fn, NUM1)
        put(ws, "I%d" % r, cat)
        r += 1
    l1 = r - 1
    put(ws, "A%d" % r, "Subtotal - facilities", fb)
    put(ws, "H%d" % r, "=SUM(H%d:H%d)" % (l0, l1), fb, NUM1)
    R["land_sub"] = "$H$%d" % r
    r += 1
    put(ws, "A%d" % r, "Construction disturbance allowance")
    put(ws, "H%d" % r, "=%s*%s" % (R["land_sub"], c["allow"]), fn, NUM1)
    r += 1
    put(ws, "A%d" % r, "TOTAL LAND DISTURBANCE (plant scope)", ft, fill=fill_tot)
    put(ws, "H%d" % r, "=%s+H%d" % (R["land_sub"], r - 1), ft, NUM1, fill_tot)
    R["land"] = "$H$%d" % r
    r += 1
    put(ws, "A%d" % r, "Excludes the open pit, waste dumps, haul road, bore field, 132 kV and 11 kV line corridors and the off-site access "
                       "road (outside the plant scope; add at PFS).", fs, border=False)
    r += 2
    land_cat_cells = {}
    head(ws, r, ["Land by category", "Area (ha)"])
    r += 1
    for cat in LAND_CATS:
        put(ws, "A%d" % r, cat)
        put(ws, "B%d" % r, "=SUMIFS($H$%d:$H$%d,$I$%d:$I$%d,\"%s\")" % (l0, l1, l0, l1, cat), fn, NUM1)
        land_cat_cells[cat] = "$B$%d" % r
        r += 1

    # ================================================================ E&S Impacts
    fv = fmt_vals(P, hz_py)
    title(wi, "Environmental & social impact assessment - significance before and after mitigation",
          "Significance = magnitude (1 negligible .. 4 large) x receptor sensitivity (1 low .. 3 high): minor >= 3, moderate >= 6, major >= 8 "
          "(thresholds on 'E&S Summary'). Positive impacts are rated the same way. Phases: C construction, O operations, Cl closure.")
    hdr = ["ID", "Topic", "IFC PS", "Phase", "Potential impact", "Nature", "Magnitude", "Sensitivity", "Score", "Significance",
           "Key mitigation / enhancement", "Residual magnitude", "Residual score", "Residual significance", "Management plan", "Monitoring",
           "Linked risks"]
    head(wi, 5, hdr, [7, 26, 9, 9, 60, 10, 10, 10, 7, 18, 70, 10, 9, 18, 32, 36, 14])
    wi.row_dimensions[5].height = 30

    def sig_f(nature_cell, score_cell):
        rt = "IF(%s>=%s,\"Major\",IF(%s>=%s,\"Moderate\",IF(%s>=%s,\"Minor\",\"Negligible\")))" % (
            score_cell, TH["Major"], score_cell, TH["Moderate"], score_cell, TH["Minor"])
        return "=IF(%s=\"Positive\",\"Positive - \"&%s,%s)" % (nature_cell, rt, rt)

    rows_py = []
    for i, it in enumerate(IMPACTS):
        (iid, topic, ps, ph, imp, nat, mag, sens, mit, rmag, plan, mon, rsk) = it
        rr = 6 + i
        txt = imp.format(**fv)
        put(wi, "A%d" % rr, iid, fb)
        put(wi, "B%d" % rr, topic)
        put(wi, "C%d" % rr, ps)
        put(wi, "D%d" % rr, ph)
        put(wi, "E%d" % rr, txt)
        put(wi, "F%d" % rr, nat, fi)
        put(wi, "G%d" % rr, mag, fi, NUM)
        put(wi, "H%d" % rr, sens, fi, NUM)
        put(wi, "I%d" % rr, "=G%d*H%d" % (rr, rr), fn, NUM)
        put(wi, "J%d" % rr, sig_f("F%d" % rr, "I%d" % rr), fb)
        put(wi, "K%d" % rr, mit.format(**fv))
        put(wi, "L%d" % rr, rmag, fi, NUM)
        put(wi, "M%d" % rr, "=L%d*H%d" % (rr, rr), fn, NUM)
        put(wi, "N%d" % rr, sig_f("F%d" % rr, "M%d" % rr), fb)
        put(wi, "O%d" % rr, plan)
        put(wi, "P%d" % rr, mon)
        put(wi, "Q%d" % rr, rsk)
        for col in "BEKOP":
            wi["%s%d" % (col, rr)].alignment = wrap
        wi.row_dimensions[rr].height = 42
        rows_py.append({"id": iid, "topic": topic, "ps": ps, "phase": ph, "impact": txt, "nature": nat, "mag": mag, "sens": sens,
                        "s": mag * sens, "sig": sig_l(nat, mag * sens), "mit": mit.format(**fv), "rmag": rmag, "rs": rmag * sens,
                        "rsig": sig_l(nat, rmag * sens), "plan": plan, "mon": mon, "risks": rsk})
    last = 5 + len(IMPACTS)
    fills = [("Positive", "C6E0B4"), ("Major", "FF7C80"), ("Moderate", "F8CBAD"), ("Minor", "FFEB9C"), ("Negligible", "E2EFDA")]
    for col in "JN":
        rng = "%s6:%s%d" % (col, col, last)
        for lab, colr in fills:
            if lab == "Positive":
                fml = 'LEFT(%s6,8)="Positive"' % col
            else:
                fml = '%s6="%s"' % (col, lab)
            wi.conditional_formatting.add(rng, FormulaRule(formula=[fml], fill=PatternFill("solid", fgColor=colr), stopIfTrue=True))
    wi.freeze_panes = "C6"
    r2 = last + 2
    put(wi, "A%d" % r2, "Magnitude", fb, border=False)
    put(wi, "E%d" % r2, "Sensitivity", fb, border=False)
    for k in range(4):
        put(wi, "A%d" % (r2 + 1 + k), "%d %s" % MAGNITUDE[k][:2], border=False)
        put(wi, "B%d" % (r2 + 1 + k), MAGNITUDE[k][2], fs, border=False)
    for k in range(3):
        put(wi, "E%d" % (r2 + 1 + k), "%d %s - %s" % SENSITIVITY[k], fs, border=False)

    # ---- impact counts on the summary sheet
    r += 1
    head(ws, r, ["Negative impacts by significance", "Before mitigation", "After mitigation"])
    r += 1
    cnt_cells = {}
    for lab in ("Major", "Moderate", "Minor", "Negligible"):
        put(ws, "A%d" % r, lab)
        for col, sc in (("B", "J"), ("C", "N")):
            put(ws, "%s%d" % (col, r), "=COUNTIFS('E&S Impacts'!$F$6:$F$%d,\"Negative\",'E&S Impacts'!$%s$6:$%s$%d,\"%s\")" % (
                last, sc, sc, last, lab), fn, NUM)
        cnt_cells[lab] = ("$B$%d" % r, "$C$%d" % r)
        r += 1
    put(ws, "A%d" % r, "Positive impacts")
    put(ws, "B%d" % r, "=COUNTIF('E&S Impacts'!$F$6:$F$%d,\"Positive\")" % last, fn, NUM)
    put(ws, "C%d" % r, "=B%d" % r, fn, NUM)
    cnt_cells["Positive"] = ("$B$%d" % r, "$C$%d" % r)
    r += 1
    ws.freeze_panes = "A5"

    # ================================================================ E&S Management
    title(wm, "Environmental & social management - plans (ESMP), monitoring programme, permits and approvals",
          "Concept level: plans are developed in the ESIA (Feb 2027 - Apr 2028) and DFS; authorities are typical and are confirmed in the "
          "host-country legal review. Standards: " + STANDARDS)
    widths = [40, 70, 42, 34, 52]
    for k, w in enumerate(widths):
        wm.column_dimensions["ABCDE"[k]].width = w
    r3 = 4

    def table(t, hdrs, data):
        nonlocal r3
        put(wm, "A%d" % r3, t, fb, border=False)
        r3 += 1
        head(wm, r3, hdrs)
        r3 += 1
        for row in data:
            for k, v_ in enumerate(row):
                put(wm, "%s%d" % ("ABCDE"[k], r3), v_, fb if k == 0 else fn)
                wm["%s%d" % ("ABCDE"[k], r3)].alignment = wrap
            wm.row_dimensions[r3].height = 30
            r3 += 1
        r3 += 1

    table("1. Environmental & social management plans (ESMP)", ["Plan", "Scope / key commitments", "Standard", "Owner", "Timing"], ESMP)
    table("2. Monitoring programme", ["Aspect", "Parameters", "Locations", "Frequency", "Criteria / standard"], MONITORING)
    table("3. Permits and approvals (indicative)", ["Permit / approval", "Authority (typical)", "Needed before", "Lead time / timing", "Notes"],
          PERMITS)

    # ================================================================ python results
    counts = {"pre": {}, "post": {}}
    for lab in ("Major", "Moderate", "Minor", "Negligible"):
        counts["pre"][lab] = sum(1 for x in rows_py if x["nature"] == "Negative" and x["sig"] == lab)
        counts["post"][lab] = sum(1 for x in rows_py if x["nature"] == "Negative" and x["rsig"] == lab)
    counts["positive"] = sum(1 for x in rows_py if x["nature"] == "Positive")
    keep = ["s2", "s1_plant", "s1_mine", "ghg", "ghg_t", "ghg_oz", "tails", "slurry_w", "voids", "evap_v", "rain_v", "seep_v", "conc_w", "dust_v",
            "pot_v", "ore_w", "raw", "raw_h", "raw_t", "ret", "recyc", "lom_tails", "lom_mm3", "stage1_yr", "local", "expat_sh", "gov",
            "loads", "land_sub", "land", "moved"]
    out = {k: P[k] for k in keep}
    out["inputs"] = {k: V[k] for k in V}
    out["land_rows"] = P["land_rows"]
    out["land_cat"] = P["land_cat"]
    out["hazmat"] = hz_py
    out["impacts"] = rows_py
    out["counts"] = counts
    out["_cells"] = {"R": R, "C": C, "hz": hz_cells, "land_cat": land_cat_cells, "counts": cnt_cells, "impact_last": last}
    return out


def sig_l(nature, score):
    return sig_label(nature, score)
