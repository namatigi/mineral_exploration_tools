# -*- coding: utf-8 -*-
"""
Equipment pricing rules for the CIP Au-Cu concept capital cost estimate (AACE Class 5).

Every item of CIP_Au_Cu_equipment_list.csv gets a supply price (US$, Q4-2026, ex-works, excl. freight) from:
  1. an explicit budget price for major / special items (TAG_PRICES), or
  2. a parametric rule by equipment type, using the size in the equipment list (tank D x H, thickener D, MVA, belt
     length x width, ...), or
  3. "INFRA" - buildings, pavements, earthworks and fences, which are priced on the Infrastructure sheet from model
     quantities instead (avoids double counting).
Prices are estimator's concept-level budget values for remote-site mineral processing plants, not vendor quotes.
"""
import math
import re

# area code -> WBS
AREA_WBS = {
    "000": "1000", "100": "1100", "150": "1100", "160": "1200", "170": "1200", "200": "1300", "210": "1300",
    "300": "1400", "310": "1400", "320": "1400", "700": "1400", "900": "1400", "400": "1500", "410": "1500", "420": "1500",
    "600": "1600", "250": "1700", "260": "1700", "720": "1800", "800": "1800", "810": "1800", "820": "1800", "850": "1900",
    "950": "2000", "910": "2100", "920": "2100", "930": "2100", "940": "2200", "960": "2300", "970": "2400",
}
GROUP_WBS = {"G" + k: v for k, v in AREA_WBS.items()}

WBS = [
    ("1000", "Site development, bulk earthworks & roads"),
    ("1100", "Primary crushing & coarse ore stockpile"),
    ("1200", "SABC grinding & gravity concentration"),
    ("1300", "Cu flotation & concentrate handling"),
    ("1400", "Leach, CIP, tails thickening, cyanide & MCC"),
    ("1500", "Elution, regeneration & gold room"),
    ("1600", "SART Cu recovery & cyanide regeneration"),
    ("1700", "Oxide Cu acid leach, CCD & SX-EW"),
    ("1800", "Reagents, water services & pipe racks"),
    ("1900", "Power supply & distribution (132/11 kV)"),
    ("2000", "Tailings storage facility & water management"),
    ("2100", "Administration, workshop & warehouse"),
    ("2200", "Assay laboratory"),
    ("2300", "Camp accommodation village"),
    ("2400", "Airstrip"),
    ("2500", "Off-site infrastructure & owner-supplied items"),
]

# factored bulks per WBS, as a fraction of equipment supply cost:
# mechanical installation, platework (chutes, launders, hoppers), piping (in-area), electrical bulks, instrumentation & control
WBS_FACTORS = {
    "1000": (0.00, 0.00, 0.00, 0.00, 0.00),
    "1100": (0.12, 0.08, 0.04, 0.14, 0.05),
    "1200": (0.12, 0.06, 0.10, 0.12, 0.06),
    "1300": (0.12, 0.05, 0.22, 0.14, 0.08),
    "1400": (0.10, 0.05, 0.22, 0.14, 0.08),
    "1500": (0.10, 0.03, 0.30, 0.14, 0.12),
    "1600": (0.10, 0.04, 0.30, 0.14, 0.12),
    "1700": (0.10, 0.04, 0.30, 0.14, 0.10),
    "1800": (0.10, 0.03, 0.35, 0.12, 0.08),
    "1900": (0.08, 0.00, 0.01, 0.20, 0.05),
    "2000": (0.08, 0.00, 0.05, 0.10, 0.05),
    "2100": (0.10, 0.00, 0.05, 0.10, 0.03),
    "2200": (0.10, 0.00, 0.10, 0.12, 0.05),
    "2300": (0.10, 0.00, 0.05, 0.10, 0.02),
    "2400": (0.10, 0.00, 0.02, 0.10, 0.03),
    "2500": (0.00, 0.00, 0.00, 0.00, 0.00),
}

INFRA = "INFRA"   # priced on the Infrastructure sheet

# explicit budget prices (US$ per unit) for major / special items: tag -> (qty, unit price, basis)
TAG_PRICES = {
    # crushing & stockpile
    "100-BN-001": (1, 280000, "ROM bin ~100 t live, wear-lined platework"),
    "100-CR-001": (1, 1150000, "jaw crusher 1,100 x 1,400 mm, 160 kW, incl. motor & drive"),
    "100-DC-001": (1, 380000, "pulse-jet dust collector 25,000 m3/h incl. fan & stack"),
    "100-FE-001": (1, 350000, "vibrating grizzly feeder 1.5 x 6.2 m"),
    "100-GZ-001": (1, 80000, "static grizzly 600 mm"),
    "100-HO-001": (1, 90000, "25 t monorail hoist"),
    "100-MD-001": (1, 45000, "metal detector"),
    "100-MG-001": (1, 120000, "self-cleaning tramp magnet"),
    "100-RK-001": (1, 450000, "pedestal rock breaker, 8 m reach"),
    "150-ST-001": (1, 0, "stockpile (ore) - pad and tunnel priced in concrete / slab MTO"),
    "150-TN-001": (1, 60000, "tunnel escape shaft ladders, ventilation & lighting (concrete in MTO)"),
    "150-WT-001": (1, 35000, "belt weightometer"),
    # grinding & gravity
    "160-ML-001": (1, 5400000, "SAG mill 6.1 m x 3.2 m EGL, 1.6 MW, incl. liners, motor, lube; VSD in e-house"),
    "160-ML-002": (1, 4100000, "ball mill 4.3 m x 6.4 m EGL, 1.8 MW, incl. liners, motor, lube; VSD in e-house"),
    "160-CR-001": (1, 1300000, "cone pebble crusher 250 kW"),
    "160-CY-001": (1, 320000, "cyclone cluster 6 x 500 mm incl. distributor & launders"),
    "160-CN-001": (1, 950000, "EOT crane 50/10 t, 34 m span"),
    "160-EH-001": (1, 4800000, "grinding e-house: 2 x 11 kV MV VSDs (1.6 + 1.8 MW), MCC, HVAC, building"),
    "160-PB-001": (1, 140000, "cyclone feed pumpbox, lined platework"),
    "170-CN-001": (1, 650000, "48-inch semi-continuous centrifugal concentrator"),
    "170-CN-002": (1, 650000, "48-inch semi-continuous centrifugal concentrator"),
    "170-FN-001": (1, 120000, "ILR security cage, CCTV & access control"),
    "170-HP-001": (1, 40000, "ILR feed hopper"),
    "170-IL-001": (1, 950000, "intensive leach reactor package ~1 t/batch"),
    "170-SP-001": (1, 60000, "actuated cyclone underflow splitter"),
    "170-ST-001": (1, 0, "gravity tower steel - in structural steel MTO"),
    # flotation
    "200-FC-021": (1, 650000, "column flotation cell D2.4 x 10 m incl. spargers"),
    "210-FP-001": (1, 1600000, "Cu concentrate pressure filter 1.5 m plates, 28 chambers, incl. cake handling"),
    # leach / CIP / tails
    "300-SI-001": (1, 650000, "quicklime silo 150 t with slaker package"),
    "310-ST-001": (1, 0, "stair tower - in structural steel MTO"),
    # elution / regeneration / gold room
    "400-CO-001": (1, 280000, "acid wash column FRP 5 t"),
    "400-CO-002": (1, 480000, "AARL elution column 5 t, SS, insulated"),
    "400-HT-001": (1, 650000, "elution heater 1.2 MW (diesel / LPG) package"),
    "410-KN-001": (1, 1300000, "horizontal rotary regeneration kiln 250 kg/h"),
    "410-TK-001": (1, 30000, "carbon quench tank"),
    "420-EW-001": (1, 140000, "EW cell 3 m3, 9 cathodes"),
    "420-EW-002": (1, 140000, "EW cell 3 m3, 9 cathodes"),
    "420-EW-003": (1, 90000, "ILR EW cell 1.5 m3"),
    "420-FN-001": (1, 380000, "induction smelting furnace 100 kW, 60 L"),
    "420-OV-001": (1, 110000, "calcining oven"),
    "420-RC-001": (1, 85000, "EW rectifier 1,500 A"),
    "420-RC-002": (1, 85000, "EW rectifier 1,500 A"),
    "420-SF-001": (1, 45000, "bullion safe"),
    "400-SP-001": (1, 45000, "bund sump pit with submersible pump"),
    "400-SP-002": (1, 35000, "bund sump pit with submersible pump"),
    "400-SP-003": (1, 40000, "bund sump pit with acid-resistant pump"),
    "600-SP-001": (1, 35000, "bund sump pit with submersible pump"),
    "600-SP-002": (1, 40000, "bund sump pit with acid-resistant pump"),
    "600-CH-001": (1, 25000, "SS cake discharge chute with 3 bulk-bag spouts"),
    "250-SP-001": (1, 40000, "bund sump pit with acid-resistant pump"),
    "260-SP-001": (1, 60000, "SX bund sump with organic-compatible pump"),
    "260-FF-001": (1, 450000, "SX foam deluge system: AR-AFFF tank, proportioner, deluge valves, settler headers"),
    "260-PD-001": (1, 90000, "SX emergency pond 28 x 18 m: earthworks + HDPE liner"),
    # SART
    "600-FP-001": (1, 450000, "Cu2S filter press 1.0 m plates, 24 chambers"),
    "600-SB-001": (1, 350000, "HCN vent gas scrubber, packed column + caustic recirculation"),
    # oxide Cu SX-EW
    "260-EW-001": (1, 2600000, "28 polymer-concrete EW cells incl. SS cathodes, Pb anodes, busbars"),
    "260-FL-001": (1, 350000, "electrolyte filters (2) dual-media"),
    "260-HX-001": (1, 250000, "electrolyte plate heat exchanger (Ti)"),
    "260-MS-001": (1, 1400000, "mixer-settler 18 x 6 m FRP/SS incl. primary & secondary mixers"),
    "260-MS-002": (1, 1400000, "mixer-settler 18 x 6 m FRP/SS incl. primary & secondary mixers"),
    "260-MS-003": (1, 1400000, "mixer-settler 18 x 6 m FRP/SS incl. primary & secondary mixers"),
    "260-SM-001": (1, 1800000, "semi-automatic cathode stripping machine"),
    "260-TR-001": (1, 2200000, "EW rectiformer 30 kA, 70 V DC"),
    "260-CR-001": (1, 280000, "tankhouse overhead crane 10 t, 14.8 m span, 27 m runway, with cathode bale"),
    "250-ST-001": (1, 0, "stair tower - in structural steel MTO"),
    # reagents & water
    "720-HP-001": (1, 350000, "flocculant powder make-up system (bulk bag, screw feeder, wetting head)"),
    "720-BB-011": (1, 60000, "bulk bag breaker"),
    "720-IB-041": (2, 5000, "1 m3 IBC"),
    "810-FM-001": (19, 6500, "fire hydrants (ring main pipe priced from model MTO)"),
    "810-SS": (8, 9000, "safety shower & eyewash station, tempered"),
    "810-WT-001": (1, 450000, "containerised UF/RO potable water plant"),
    # power
    "850-BB-001": (1, 250000, "132 kV tubular busbar 28 m incl. post insulators"),
    "850-CB-001": (3, 180000, "132 kV SF6 circuit breaker bays (line + 2 transformers)"),
    "850-CAP-001": (1, 650000, "11 kV capacitor bank / 5th harmonic tuned filter 3 MVAr"),
    "850-CR-001": (1, 450000, "substation control & relay room incl. protection panels, DC system"),
    "850-CVT-001": (3, 30000, "132 kV CVT"),
    "850-DB-001": (620, 1100, "11 kV concrete-encased duct banks incl. cable pits (per m)"),
    "850-DS-001": (3, 60000, "132 kV motorised disconnector"),
    "850-FN-001": (164, 180, "substation security fence (per m)"),
    "850-FT-001": (1, 120000, "27 m3 bunded diesel tank"),
    "850-GE-001": (1, 750000, "1.6 MVA 11 kV containerised diesel genset"),
    "850-GE-002": (1, 750000, "1.6 MVA 11 kV containerised diesel genset"),
    "850-GY-001": (1, 180000, "132 kV line termination gantry"),
    "850-LM-001": (4, 40000, "22 m lightning mast"),
    "850-NER-001": (1, 70000, "neutral earthing resistor 300 A"),
    "850-NER-002": (1, 70000, "neutral earthing resistor 300 A"),
    "850-OHL-001": (1, 140000, "11 kV OHL to TSF, 7 poles (~0.35 km)"),
    "850-OHL-002": (1, 160000, "11 kV OHL to bore field, 8 poles (~0.4 km within site)"),
    "850-SA-001": (9, 7000, "132 kV surge arrester"),
    "850-SR-001": (1, 3400000, "main 11 kV switchroom e-house 18 x 8 m, 16-panel board, HVAC"),
    "850-TL-001": (1, 0, "132 kV line - priced as off-site allowance (WBS 2500)"),
    "850-TX-001": (1, 1650000, "20 MVA 132/11 kV ONAN OLTC power transformer"),
    "850-TX-002": (1, 1650000, "20 MVA 132/11 kV ONAN OLTC power transformer"),
    "900-BD-001": (1, 1250000, "MCC & control room 10 x 7 m incl. LV MCC, PLC/SCADA room, HVAC"),
    # support
    "910-GH-001": (1, 150000, "boom gate, access control & weighbridge provision (building in INFRA)"),
    "920-CN-001": (1, 350000, "workshop EOT crane 20 t, 23 m span"),
    "930-FL-001": (1, 60000, "3 t forklift"),
    # laboratory equipment
    "940-AAS-001": (2, 130000, "atomic absorption spectrometer"),
    "940-BL-001": (1, 120000, "balance room fit-out incl. micro & analytical balances"),
    "940-CF-001": (2, 85000, "electric cupellation furnace"),
    "940-CR-001": (2, 60000, "laboratory jaw crusher"),
    "940-DC-001": (1, 150000, "sample prep dust collector 8,000 m3/h"),
    "940-FC-001": (3, 35000, "fume cupboard with exhaust fan"),
    "940-FF-001": (2, 110000, "electric fire assay fusion furnace 84-pot"),
    "940-FM-001": (1, 25000, "flux mixer"),
    "940-GC-001": (1, 30000, "gas cylinder store"),
    "940-ICP-001": (1, 220000, "ICP-OES"),
    "940-OV-001": (4, 25000, "sample drying oven 1,000 L"),
    "940-PU-001": (4, 45000, "LM2 ring mill pulveriser"),
    "940-SB-001": (1, 220000, "fire assay fume scrubber & 12 m stack"),
    "940-SP-001": (1, 45000, "rotary sample divider"),
    # TSF
    "950-BG-001": (1, 450000, "decant pump barge 2 x 75 kW submersible, incl. walkway & floating line"),
    "950-MB-001": (8, 25000, "groundwater monitoring bore, drilled & cased"),
    "950-PL-001": (1, 0, "tailings line & spigots - priced from model pipe MTO (Infrastructure)"),
    "950-SP-001": (1, 80000, "underdrain / seepage sump with submersible pump"),
    # camp & airstrip
    "960-STP-001": (1, 650000, "packaged MBR sewage treatment plant 75 m3/d"),
    "970-AGL-001": (1, 2200000, "airfield ground lighting: edge, threshold, taxiway, PAPI, beacon, CCR, pilot activation"),
    "970-AR-001": (1, 850000, "ARFF fire tender (shed priced in INFRA)"),
    "970-FF-001": (1, 1250000, "Jet A-1 facility 2 x 55 kL, filtration, loading, bunding"),
    "970-WS-001": (2, 25000, "illuminated windsock"),
}

INFRA_TAGS = {
    "100-BD-001", "100-WL-001", "160-BD-001", "210-BD-001", "260-BD-001", "420-BD-001", "720-BD-001", "810-BD-001",
    "910-BD-001", "910-CP-001", "920-BD-001", "920-WB-001", "930-BD-001", "930-LY-001", "940-BD-001", "950-PD-001",
    "950-TSF-001", "960-AB-001", "960-BB-001", "960-CP-001", "960-FN-001", "960-GY-001", "960-LD-001", "960-MH-001",
    "960-PL-001", "960-RC-001", "960-SC-001", "970-AP-001", "970-FN-001", "970-RW-001", "970-TB-001", "970-TW-001",
}


def num(pattern, s, default=None):
    m = re.search(pattern, s)
    return float(m.group(1).replace(",", "")) if m else default


def tank_price(D, H, desc, agitated):
    """field-erected / shop-built carbon steel tank by plate mass, with lining / material multiplier and agitator"""
    t_mm = min(20.0, max(6.0, 5.0 + 0.55 * D))
    area = math.pi * D * H + 2.0 * math.pi * D * D / 4.0
    mass_t = area * t_mm / 1000.0 * 7.85 * 1.2
    cost = max(25000.0, mass_t * 6500.0)
    d = desc.lower()
    mult, mat = 1.0, "carbon steel"
    if "rubber" in d or "acid" in d or "sart" in d or "precipitation" in d or "neutralisation reactor" in d or "acidification" in d:
        mult, mat = 1.35, "rubber-lined CS"
    if any(k in d for k in ("pls", "raffinate", "electrolyte", "organic", "hydrochloric", "sulphuric")):
        mult, mat = 1.6, "FRP / SS"
    if any(k in d for k in ("elution", "eluate", "strip solution", "pregnant", "ilr")):
        mult, mat = 1.8, "stainless steel"
    cost *= mult
    basis = "tank D%.1f x H%.1f m, %s, %.0f t plate @ US$6,500/t x%.2f" % (D, H, mat, mass_t, mult)
    if agitated:
        V = math.pi * D * D / 4.0 * H
        kw = 0.06 * V + 5.0
        ag = 30000.0 + 2600.0 * kw ** 0.85
        cost += ag
        basis += " + agitator ~%.0f kW (US$%s)" % (kw, format(int(round(ag, -3)), ","))
    return round(cost, -3), basis


def pump_price(desc):
    d = desc.lower()
    rules = [
        ("cyclone feed", 320000, "large slurry pump ~900 m3/h, 250 kW"),
        ("diesel fire", 260000, "diesel fire pump set"),
        ("electric fire", 180000, "electric fire pump set"),
        ("jockey", 25000, "jockey pump"),
        ("dosing", 25000, "reagent dosing pump"),
        ("pax", 25000, "reagent dosing pump"),
        ("mibc", 25000, "reagent dosing pump"),
        ("cuso4", 25000, "reagent dosing pump"),
        ("antiscalant", 25000, "reagent dosing pump"),
        ("lime slurry", 45000, "lime slurry pump"),
        ("carbon transfer", 60000, "recessed-impeller carbon transfer pump"),
        ("loaded carbon", 60000, "recessed-impeller carbon transfer pump"),
        ("regenerated carbon", 50000, "recessed-impeller carbon pump"),
        ("gravity concentrate", 45000, "vertical spindle pump"),
        ("gland", 30000, "gland seal water pump"),
        ("return water", 85000, "return water pump"),
        ("process water", 85000, "process water pump"),
        ("pls", 110000, "SS solution pump"),
        ("raffinate", 110000, "SS solution pump"),
        ("regenerated cyanide", 60000, "solution pump"),
        ("pregnant", 30000, "small solution pump"),
        ("cu2s", 45000, "small slurry pump"),
        ("concentrate", 75000, "concentrate slurry pump"),
        ("tail", 120000, "tails slurry pump"),
        ("underflow", 120000, "thickener underflow slurry pump"),
        ("residue", 120000, "slurry pump"),
    ]
    for key, p, b in rules:
        if key in d:
            return p, b
    return 65000, "centrifugal slurry pump (default)"


def transformer_price(size):
    mva = num(r"([\d.]+)\s*MVA", size)
    if mva is None:
        kva = num(r"([\d.]+)\s*kVA", size, 500.0)
        mva = kva / 1000.0
    p = 60000.0 + 55000.0 * mva ** 0.85
    basis = "%.1f MVA distribution transformer" % mva
    if "12-pulse" in size or "3.3 kV" in size:
        p *= 1.6
        basis += ", 12-pulse 11/3.3 kV (x1.6)"
    return round(p, -3), basis


def price(tag, desc, area, size):
    """returns (category, qty, unit price, basis)"""
    tt = tag.split("-")[1] if "-" in tag else ""
    d = desc.lower()
    if tag in INFRA_TAGS:
        return "Infrastructure (see Infrastructure sheet)", 1, 0, "priced from model quantities on the Infrastructure sheet"
    if tag in TAG_PRICES:
        q, p, b = TAG_PRICES[tag]
        cat = "Electrical" if area in ("850", "900") or tt in ("EH", "TX", "KS", "TR", "RC", "SR", "GE") else "Mechanical"
        if area == "940":
            cat = "Laboratory equipment"
        if p == 0:
            cat = "Included elsewhere"
        return cat, q, p, b
    if tt == "PR":
        return "Included elsewhere", 1, 0, "pipe rack steel priced from model structural steel MTO"
    if tt in ("TK", "RX", "CO") or (tt == "PB"):
        D = num(r"D\s*([\d.]+)", size)
        H = num(r"H\s*([\d.]+)", size)
        if D is None:
            cube = num(r"([\d.]+)\s*m cube", size, 1.6)
            D, H = cube, cube
        if H is None:
            H = D
        agit = any(k in d for k in ("leach tank", "cip", "conditioning", "conditioner", "mixing", "neutralisation", "detox", "reactor",
                                    "slurry tank", "acid leach", "sart feed")) and "storage" not in d
        p, b = tank_price(D, H, desc, agit)
        return "Mechanical - tank", 1, p, b
    if tt == "TH":
        D = num(r"D\s*([\d.]+)", size, 10.0)
        p = 150000.0 + 45000.0 * D
        b = "high-rate thickener D%.0f m incl. tank, mechanism & feedwell (US$150k + 45k/m)" % D
        if "covered" in d:
            p *= 1.15
            b += ", covered x1.15"
        return "Mechanical", 1, round(p, -3), b
    if tt == "PP":
        p, b = pump_price(desc)
        return "Mechanical - pump", 1, p, b
    if tt == "FC":
        if "8 m3" in size:
            return "Mechanical", 1, 150000, "8 m3 cleaner flotation tank cell incl. mechanism"
        return "Mechanical", 1, 290000, "25 m3 forced-air flotation tank cell incl. mechanism"
    if tt == "BL":
        if "rotary lobe" in size:
            return "Mechanical", 1, 120000, "rotary lobe blower 1,200 Nm3/h"
        return "Mechanical", 1, 280000, "multistage centrifugal blower 35 kPa"
    if tt == "SC":
        for key, p, b in (("interstage", 95000, "vertical swept interstage screen"), ("trash", 220000, "linear trash screen 1.6 x 4 m"),
                          ("safety", 230000, "carbon safety screen 1.8 x 3.6 m"), ("loaded carbon", 120000, "loaded carbon screen"),
                          ("scalping", 160000, "gravity scalping screen"), ("dewatering", 80000, "kiln feed dewatering screen"),
                          ("sizing", 80000, "carbon sizing screen")):
            if key in d:
                return "Mechanical", 1, p, b
        return "Mechanical", 1, 100000, "screen (default)"
    if tt == "CV":
        L = num(r"([\d.]+)\s*m,", size, 30.0)
        w = num(r"(\d+)\s*mm belt", size, 1000.0)
        p = 120000.0 + L * (3000.0 + 2.0 * w)
        return "Mechanical", 1, round(p, -3), "belt conveyor %.0f m x %.0f mm incl. drive, idlers, belt, stringers (US$120k + L x (3,000 + 2 x width))" % (L, w)
    if tt == "FE":
        return "Mechanical", 1, 320000, "apron feeder 1.2 x 4 m, VSD"
    if tt == "HX":
        return "Mechanical", 1, 120000, "gasketed plate heat exchanger"
    if tt in ("TX",):
        p, b = transformer_price(size)
        return "Electrical", 1, p, b
    if tt == "KS":
        p, b = transformer_price(size)
        return "Electrical", 1, round(p * 1.15, -3), b + " - kiosk substation incl. RMU (x1.15)"
    if tt == "EH":
        dims = re.findall(r"([\d.]+)\s*x\s*([\d.]+)", size)
        a = float(dims[0][0]) * float(dims[0][1]) if dims else 32.0
        p = 250000.0 + 14000.0 * a
        return "Electrical", 1, round(p, -3), "e-house %.0f m2 incl. LV MCC, HVAC (US$250k + 14k/m2)" % a
    return "Mechanical", 1, 50000, "allowance (unclassified item)"
