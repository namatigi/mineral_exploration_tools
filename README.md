# Cu-Au CIP Concentrator — 3D Concept Design (FreeCAD)

**Client:** FAWAL ZAMBIA COMPANY LIMITED  ·  **Contractor:** OXOAFRICA ZAMBIA COMPANY LIMITED  ·  **Revision:** B (2026-12-13)

A complete, parametric concept design, prepared by OXOAFRICA ZAMBIA COMPANY LIMITED (contractor) for FAWAL ZAMBIA COMPANY LIMITED (client), of a **1.0 Mtpa carbon-in-pulp (CIP) gold plant that also recovers copper**. It treats sulphide copper-gold ore that is sometimes mixed with oxide copper. The plant is modelled in 3D in FreeCAD from one Python generator. A full drawing set is produced from the model:

- 10 process flow diagrams with indicative stream tables
- a 132/11 kV single line diagram
- 23 general arrangement drawings, each with a plan and an elevation or a section
- 14 dimensioned detail sheets: primary crushing, SABC grinding, Cu flotation, leach and CIP, elution and gold room, SART, and oxide Cu SX-EW

The design covers the whole process plant: primary crushing through gold doré and three copper products. It also includes:

- tailings storage
- water, reagent and power services
- administration buildings
- assay laboratory
- camp village
- airstrip

> **Client:** FAWAL ZAMBIA COMPANY LIMITED. **Contractor:** OXOAFRICA ZAMBIA COMPANY LIMITED. Both names appear in the title block of every drawing, on every workbook sheet (title, subtitle, print header) and in the workbook properties.
> **Status:** concept design, **Rev B (2026-12-13)**: all documents reissued with the client and contractor. Rev A was issued on 2026-12-08. **Rev C (2026-12-13)** applies only to the documents changed when the four elution open points were closed: the drawing register, CIP-400-GA-001, CIP-400-GA-002, CIP-400-DE-001, CIP-000-EC-001, CIP-000-CL-001 and the cost workbook (see the revision history). The SART detail sheets were first issued at Rev C. A further revision (2026-12-13) applies to the documents changed when the three SART open points were closed; each moves to its own next letter: the register and cost workbook to D; CIP-000-GA-001, CIP-000-GA-002, CIP-600-GA-002, CIP-600-DE-001, CIP-600-DE-002, CIP-000-EC-001 and CIP-000-CL-001 to D; CIP-300-GA-001, CIP-600-GA-001, CIP-000-PS-001, CIP-000-RR-001 and CIP-000-ES-001 to C. The oxide Cu SX-EW detail sheets were first issued at Rev D. A further revision applies to the 14 documents changed when the three oxide Cu open points were closed (see revision entry U); the register and cost workbook are now at Rev E. Issued for concept review — **not for construction**.
> **Scope:** no open pit is included. ROM ore is delivered by haul trucks to the ROM pad.

![Overall plant, view from the south-east](renders/01_overall_SE.png)

---

## Contents

1. [Quick start](#1-quick-start)
2. [What is in this folder](#2-what-is-in-this-folder)
3. [Design basis](#3-design-basis)
4. [Process description](#4-process-description)
5. [Copper operating modes and products](#5-copper-operating-modes-and-products)
6. [Site layout and area index](#6-site-layout-and-area-index)
7. [Drawing set](#7-drawing-set)
8. [3D model structure](#8-3d-model-structure)
9. [Renders](#9-renders)
10. [Design review and clash check](#10-design-review-and-clash-check)
11. [Capital cost estimate](#11-capital-cost-estimate)
12. [Operating cost estimate](#12-operating-cost-estimate)
13. [Financial model (NPV and IRR)](#13-financial-model-npv-and-irr)
14. [Project execution schedule](#14-project-execution-schedule)
15. [Risk register](#15-risk-register)
16. [Environmental and social impact summary](#16-environmental-and-social-impact-summary)
17. [Site water balance and water management plan](#17-site-water-balance-and-water-management-plan)
18. [Closure and rehabilitation plan](#18-closure-and-rehabilitation-plan)
19. [Regenerating everything](#19-regenerating-everything)
20. [Assumptions and limitations](#20-assumptions-and-limitations)
21. [Revision history](#21-revision-history)

---

## 1. Quick start

| I want to… | Do this |
|---|---|
| Look at the 3D model | Open `CIP_Au_Cu_Plant.FCStd` in FreeCAD 1.x (`open -a FreeCAD CIP_Au_Cu_Plant.FCStd` on macOS). The tree has one group per plant area. |
| Use the model in another CAD package | Import `CIP_Au_Cu_Plant.step` (colours preserved, units mm). |
| Read the drawings | Open `drawings/CIP_Au_Cu_Drawing_Set.pdf` (all sheets with cover and register). Individual sheets are in `drawings/pdf`, `drawings/png` and `drawings/svg`. |
| Use the drawings in CAD | `drawings/dxf/*.dxf`: GA hidden-line edges in mm on the plant grid. |
| See what it costs | `CIP_Au_Cu_Capital_Cost_Estimate.xlsx`: CAPEX (WBS breakdown, priced equipment list, model quantities), OPEX (power, reagents, labour, maintenance), the financial model (NPV, IRR, sensitivities), the schedule, the risk register, the environmental & social footprint, the water balance and the closure estimate. See sections [11](#11-capital-cost-estimate) to [18](#18-closure-and-rehabilitation-plan). |
| See the equipment | `CIP_Au_Cu_equipment_list.csv` (316 tagged items). The same list is in the model's `Equipment_List` spreadsheet. |
| Change the design | Edit `cip_au_cu_plant.py`, rebuild the model, then regenerate the drawings. See [section 19](#19-regenerating-everything). |

---

## 2. What is in this folder

```
mining plants/
├── README.md                         this file
├── cip_au_cu_plant.py                parametric generator for the whole 3D model (FreeCAD Python, metres)
├── CIP_Au_Cu_Plant.FCStd             FreeCAD model: 28 area groups + docs + labels, 1,100 objects, 128 3D labels, design-basis + equipment spreadsheets
├── CIP_Au_Cu_Plant.step              STEP AP214 export of the model (~85 MB)
├── CIP_Au_Cu_equipment_list.csv      equipment list: tag, description, area, size / rating, service
├── CIP_Au_Cu_Capital_Cost_Estimate.xlsx  CAPEX (AACE Class 5) + OPEX + financial model (NPV/IRR) + schedule + risk register + E&S footprint + water balance + closure estimate, live formulas
├── cost/                             mto_extract.py (model quantities -> mto.json), pricing.py, opex.py, finance.py, schedule.py, risks.py, esia.py, water.py, closure.py, make_cost_estimate.py
├── renders/                          33 rendered views (PNG, 1920 x 1200, 2x supersampled)
└── drawings/
    ├── CIP_Au_Cu_Drawing_Set.pdf     combined drawing set, 55 pages (cover + register + 54 sheets incl. crushing, grinding, flotation, leach-CIP, elution-gold room, SART and oxide Cu SX-EW details, schedule, economics, risk, E&S, water & closure)
    ├── pdf/  svg/  png/              every sheet in vector (PDF, SVG) and raster (PNG) form
    ├── dxf/                          GA hidden-line geometry for CAD (mm, plant grid; elevation placed below the plan)
    └── tools/
        ├── drawing_common.py         ISO-style sheet: border, zones, title block, revision block, notes, legend, north arrow, scale bar
        ├── pfd_lib.py                PFD symbol library (tanks, thickeners, cells, mills, cyclones, screens, pumps …) and stream routing
        ├── make_pfds.py              10 PFDs + single line diagram (pure matplotlib)
        ├── make_ga.py                16 GA sheets from the FCStd (TechDraw hidden-line projection + matplotlib)
        ├── make_schedule.py          project execution schedule CIP-000-PS-001 (Gantt + S-curve)
        ├── make_economics.py         project economics sheet CIP-000-EC-001 (from cost/capex_check.json)
        ├── make_risks.py             project risk register sheet CIP-000-RR-001 (heat maps, top risks, QRA)
        ├── make_esia.py              environmental & social impact summary CIP-000-ES-001 (aspects map, footprint, impacts)
        ├── make_water.py             site water balance & water management plan CIP-000-WM-001 (flows, monthly balance, map, TARP)
        ├── make_closure.py           closure & rehabilitation plan CIP-000-CL-001 (domains map, cost, TSF cover, schedule)
        ├── run_ga.sh                 builds each GA sheet in its own FreeCAD process
        ├── detail_lib.py             shared detail-drawing machinery: true-section cuts, hidden-line projection, clipping, dimensions
        ├── make_crusher.py           primary crushing dimensioned arrangement + component details (CIP-100-GA-002, -DE-001, -DE-002)
        ├── run_crusher.sh            builds the three crushing detail sheets, one FreeCAD process each
        ├── make_grinding.py          SABC grinding dimensioned arrangement + component details (CIP-160-GA-002, -DE-001, -DE-002)
        ├── run_grinding.sh           builds the three grinding detail sheets, one FreeCAD process each
        ├── make_flotation.py         Cu flotation + concentrate dimensioned arrangement + details (CIP-200-GA-002, -DE-001, -DE-002)
        ├── run_flotation.sh          builds the three flotation detail sheets, one FreeCAD process each
        ├── make_leach.py             leach + CIP + tails dimensioned arrangement + details (CIP-300-GA-002, -DE-001, -DE-002)
        ├── run_leach.sh              builds the three leach-CIP detail sheets, one FreeCAD process each
        ├── make_elution.py           elution + regeneration + gold room dimensioned arrangement + details (CIP-400-GA-002, -DE-001, -DE-002)
        ├── run_elution.sh            builds the three elution-gold room detail sheets, one FreeCAD process each
        ├── make_sart.py              SART dimensioned arrangement + details (CIP-600-GA-002, -DE-001, -DE-002)
        ├── run_sart.sh               builds the three SART detail sheets, one FreeCAD process each
        ├── make_oxide.py             oxide Cu leach, CCD and SX-EW dimensioned arrangement + details (CIP-250-GA-002, -DE-001, -DE-002)
        ├── run_oxide.sh              builds the three oxide Cu SX-EW detail sheets, one FreeCAD process each
        └── make_register.py          cover sheet / drawing register and the combined PDF
```

---

## 3. Design basis

All values are indicative, for a concept study.

| Item | Basis |
|---|---|
| Plant feed | 1.0 Mtpa Cu-Au ore; 125 t/h dry to milling (8,000 h/a); crushing 176 t/h average, 220 t/h design (65 % utilisation) |
| Ore | Sulphide Cu-Au, variably mixed with oxide copper (malachite / azurite) |
| Primary crushing | Direct tipping from a +9 m MSE wall into a ~100 t ROM bin. The bin has a 600 mm static grizzly and a rock breaker. Ore then passes a 1.5 × 6.2 m vibrating grizzly feeder to a 1,100 × 1,400 mm jaw crusher (160 kW, CSS 150 mm). |
| Coarse ore stockpile | Conical, ~4,000 t total / ~1,500 t live. Reclaimed by 3 apron feeders in an at-grade reclaim tunnel. |
| Grinding (SABC) | SAG mill 6.1 m × 3.2 m EGL (1.6 MW) and ball mill 4.3 m × 6.4 m EGL (1.8 MW), ~27 kWh/t. The pebble crusher (250 kW) takes ~20 % of new feed. |
| Classification | 6 × 500 mm cyclones (4 operating), circulating load ~250 %, overflow P80 106 µm |
| Gravity | ~30 % of cyclone underflow goes to a 2 mm scalping screen, then 2 × 48-inch centrifugal concentrators. The concentrate goes to an intensive leach reactor (ILR) and a dedicated EW cell. |
| Cu flotation | Conditioner; rougher and scavenger cells (8 × 25 m³); cleaners (3 × 8 m³); a D2.4 m column re-cleaner; oxide flotation (4 × 25 m³ with NaHS) |
| Cu concentrate | ~3.8 t/h (~3 % mass pull), 22–28 % Cu. Handled by a D8 m thickener and a pressure filter, then stored in a shed. |
| Leach | Thickener feed at 45 % solids, ~193 m³/h. 2 leach tanks D13 × H14 m give ~18 h. |
| CIP | 6 × D7 × H7.5 m tanks (~1.4 h per stage), 15 g/L carbon, ~5 t/d of loaded carbon to elution |
| Elution | Acid wash and AARL elution, with a cold-cyanide Cu pre-strip. Regeneration in a rotary kiln (250 kg/h). Gold room has EW, calcining and an induction furnace. |
| SART | Treats the tails thickener overflow (~50 m³/h). Cu₂S product at 60–70 % Cu; free NaCN is recycled to leach. |
| Detox | SO₂/air (SMBS, CuSO₄ catalyst, lime) to WAD CN < 50 mg/L |
| Oxide Cu (mode C) | 3 acid leach tanks D9 × H10 m, 3 × D16 m CCD thickeners, SX (2E + 1S) and a 28-cell EW tankhouse. Produces ~4,000 t/a cathode. |
| Tailings storage | Stage 1 HDPE-lined paddock, 600 × 450 m toe, 18 m embankment, ~2.3 Mm³. Decant barge, underdrain and return water pond. |
| Water | 750 m³ raw water tank (300 m³ fire reserve), 450 m³ process water tank, gland seal and potable water, buried DN200 fire ring with 19 hydrants |
| Power | 132 kV line to a switchyard with 2 × 20 MVA 132/11 kV transformers (N+1). 11 kV board feeds 6 area e-houses. 2 × 1.6 MVA emergency gensets and a 3 MVAr filter. Maximum demand ~12 MW. |
| Support | Admin (40 × 14 m, 2 storeys), workshop (36 × 24 m, 20 t crane), warehouse (30 × 20 m), laydown, gatehouse and car park |
| Assay laboratory | 32 × 18 m: sample preparation, fire assay, wet chemistry (AAS / ICP), dust collector and scrubber |
| Camp | 192 rooms in 12 two-storey blocks, mess, recreation, laundry, STP and potable water |
| Airstrip | Runway 09/27, 2,000 × 30 m sealed (Code 3C). Taxiway, 3-stand apron, terminal, Jet A-1, ARFF and AGL. |

The live design basis is also stored in the model, in the `Design_Basis` spreadsheet in group `GDOC`.

---

## 4. Process description

Drawings: `CIP-000-PF-001` (block flow) and the area PFDs.

**100 – Primary crushing.** Haul trucks tip ROM ore over a 600 mm static grizzly into a ~100 t ROM bin. A pedestal rock breaker clears oversize. A vibrating grizzly feeder scalps fines past a single-toggle jaw crusher (CSS 150 mm). The crusher discharge conveyor carries a self-cleaning tramp magnet. A pulse-jet dust collector serves the bin, feeder, crusher and transfers.

**150 – Coarse ore stockpile.** Conveyor 150-CV-001 (with metal detector) stacks a conical stockpile. Three VSD apron feeders in an at-grade reclaim tunnel feed the SAG mill feed conveyor 150-CV-002, which has a belt weightometer.

**160 – SABC grinding.** The SAG mill discharges through a trommel:
- Trommel oversize pebbles go to the cone pebble crusher and return to the SAG feed.
- Trommel undersize and ball mill discharge go to the cyclone feed pumpbox. The pumpbox sits 1 m below floor level in a concrete pit.
- Cyclone underflow returns to the ball mill.
- Cyclone overflow (P80 106 µm) goes to flotation.

The mill building is a 36 × 30.5 m clad portal frame with a 50/10 t EOT crane.

**170 – Gravity and ILR.** An actuated splitter bleeds ~30 % of cyclone underflow to a scalping screen and two centrifugal concentrators. Gravity concentrate is batch-leached in an intensive leach reactor inside a CCTV security cage. The pregnant solution is electrowon in the gold room's dedicated cell 420-EW-003.

**200 / 210 – Copper flotation.**
- Xanthate (PAX) and MIBC are added in the conditioner. Rougher and scavenger forced-air tank cells follow.
- Rougher, scavenger and oxide concentrates are cleaned in three cleaner cells and a column re-cleaner.
- Final concentrate is thickened, pressure-filtered and stored in the concentrate shed for road haulage.
- In modes B and C, scavenger tails pass a NaHS sulphidisation conditioner and four oxide cells.

**300 / 310 / 320 – Leach and CIP.**
- Flotation tails (or, in mode C, the washed and neutralised acid-leach residue) are thickened and trash-screened.
- They are then leached with NaCN, lime and air in two tanks.
- Six CIP tanks with vertical swept interstage screens adsorb the gold. Carbon moves counter-current to the slurry. Loaded carbon is pumped from CIP-1 to elution.
- CIP tails pass the carbon safety screen to the tails thickener.

**400 / 410 / 420 – Elution, regeneration and gold room.**
- Loaded carbon is acid washed (HCl), then given a cold-cyanide Cu pre-strip. The copper-rich solution goes to SART.
- AARL elution follows at 110–120 °C, with recovery and primary heat exchangers and a 1.2 MW heater.
- The eluate is electrowon; cathode sludge is calcined and smelted to doré.
- Eluted carbon is regenerated in a rotary kiln, quenched, sized and returned to CIP-6.

**600 – SART (all modes).**
- Tails thickener overflow carries Cu-cyanide complexes. It is acidified and sulphidised with NaHS, which precipitates Cu₂S.
- The Cu₂S is thickened (covered thickener) and filter-pressed, with seed recycle.
- The overflow is neutralised with lime, which produces gypsum. The regenerated NaCN solution returns to leach.
- All SART reactors vent to a caustic HCN scrubber.

**320 – Cyanide detox.** Tails thickener underflow and gypsum underflow are detoxified with SO₂/air (SMBS, CuSO₄ catalyst, lime). They are then pumped to the TSF. Elution spent acid and rinse are neutralised here.

**250 / 260 – Oxide copper (mode C).**
- Flotation tails are leached with sulphuric acid at pH 1.5–2.0 in three rubber-lined tanks.
- The slurry is washed in three CCD thickeners with raffinate. CCD1 overflow (PLS, ~2 g/L Cu) goes to solvent extraction (2 extraction + 1 strip mixer-settlers).
- Rich electrolyte is filtered and heated, then electrowon to LME Grade A cathode in a 28-cell tankhouse.
- The washed residue is neutralised to pH 10.5 and sent to the gold leach.

**950 / 810 – Tailings and water.**
- Detoxified tails go to a lined TSF by sub-aerial spigotting.
- Decant (pump barge) and underdrain water report to the return water pond, then to the process water tank.
- Bore field raw water supplies the raw/fire water tank, gland seal water and a potable UF/RO plant.
- Fire protection: electric, diesel and jockey pumps on a buried ring main.

**700 / 720 – Reagents.**
- 700: NaCN make-up and dosing.
- 720 (central reagent shed): flocculant, PAX, MIBC, CuSO₄ and antiscalant, dosed over services racks PR-05 and PR-06.
- Lime is slaked at 300-SI-001.
- H₂SO₄, NaHS, HCl, NaOH and SMBS are stored at their point of use.

**850 – Power.** See the single line diagram `CIP-850-EL-001`.
- A single-circuit 132 kV line feeds a switchyard with SF6 breakers and two 20 MVA ONAN OLTC transformers (Dyn11, NER-earthed).
- An 18 × 8 m switchroom houses a 16-panel 11 kV board with a bus coupler.
- Buried duct banks run to the area e-houses; 11 kV overhead lines run to the TSF and the bore field.
- The mills run on VSDs through a 12-pulse 11/3.3 kV transformer, with a 3 MVAr tuned filter.
- Two 1.6 MVA diesel gensets back up the essential loads.

---

## 5. Copper operating modes and products

| Mode | Ore | Circuits on line | Copper products |
|---|---|---|---|
| **A** | Sulphide | Grinding + gravity, Cu flotation, leach/CIP, SART | Cu concentrate + Cu₂S |
| **B** | Mixed sulphide / oxide | Mode A + NaHS sulphidisation oxide flotation | Cu concentrate (incl. oxide Cu) + Cu₂S |
| **C** | Oxide-rich | Mode B + acid leach / CCD / SX-EW on flotation tails; washed residue to gold leach | Cu concentrate + Cu₂S + **Cu cathode** |

The plant has four products:
- Gold doré (gold room).
- Cu concentrate, product 1 (flotation).
- Cu₂S, product 2 (SART).
- Cu cathode, product 3 (SX-EW, mode C).

---

## 6. Site layout and area index

Coordinates are in metres on the plant grid: E = model X (east), N = model Y (north), EL = height above finished ground. The plant origin is near the CIP tanks.

| Area | Facility | Approx. extent (E, N) |
|---|---|---|
| 100 | Primary crushing (ROM pad, bin, jaw crusher) | E −122…0, N 114…170 |
| 150 | Coarse ore stockpile and reclaim | E −111…−50, N 67…122 |
| 160 / 170 | Grinding (mill building) / gravity and ILR | E −74…−6, N 58…100 |
| 200 / 210 | Cu flotation / Cu concentrate | E −47…42, N 31…55 |
| 300 / 310 / 320 | Leach / CIP / tails and detox | E −40…36, N −45…25 |
| 400 / 410 / 420 | Elution / regeneration / gold room | E 43…78, N −14…13 |
| 600 | SART | E 24…57, N −44…−23 |
| 700 | Cyanide make-up | E 27…39, N 11…22 |
| 250 / 260 | Oxide Cu acid leach and CCD / SX-EW | E −87…−18, N −57…25 |
| 720 / 810 / 820 | Reagents / water services / services racks | E 48…82, N 29…57 |
| 800 | Pipe racks PR-01…PR-04 | across process areas |
| 850 | Main substation, switchroom, gensets | E 97…160, N −20…45 (132 kV line east along N 24) |
| 900 | MCC and control room | E −22…−10, N −12…−5 |
| 910–930 | Admin, car park, gatehouse, workshop, warehouse, laydown | E 98…215, N 57…138 |
| 940 | Assay laboratory | E 160…192, N 106…124 |
| 950 | TSF and water management | TSF E −314…286, N −560…−110 |
| 960 | Camp village (outside the mine gate) | E 216…306, N 101…190 |
| 970 | Airstrip 09/27 | runway along N 380, E −900…1100 |

---

## 7. Drawing set

All sheets use an ISO-style frame: zones, title block, revision block, status stamp and drawing number `CIP-<area>-<type>-<seq>`. Every sheet is in `drawings/pdf`, `drawings/svg` and `drawings/png`. The combined set is `drawings/CIP_Au_Cu_Drawing_Set.pdf`.

### Process and electrical (A2)

| Drawing | Title |
|---|---|
| [CIP-000-DR-001](drawings/png/CIP-000-DR-001_cover_register.png) | Cover sheet and drawing register (A1) |
| [CIP-000-PF-001](drawings/png/CIP-000-PF-001_bfd.png) | Overall block flow diagram (all circuits, modes, products, services) |
| [CIP-100-PF-001](drawings/png/CIP-100-PF-001_crushing.png) | Primary crushing and coarse ore stockpile |
| [CIP-160-PF-001](drawings/png/CIP-160-PF-001_grinding.png) | SABC grinding, classification and gravity / ILR |
| [CIP-200-PF-001](drawings/png/CIP-200-PF-001_flotation.png) | Cu flotation (incl. oxide flotation) and concentrate handling |
| [CIP-300-PF-001](drawings/png/CIP-300-PF-001_leach_cip.png) | Leach, CIP and carbon safety screen |
| [CIP-400-PF-001](drawings/png/CIP-400-PF-001_elution.png) | Acid wash, elution, regeneration and gold room |
| [CIP-250-PF-001](drawings/png/CIP-250-PF-001_oxide_cu.png) | Oxide Cu acid leach, CCD and SX-EW (mode C) |
| [CIP-600-PF-001](drawings/png/CIP-600-PF-001_sart.png) | Tails thickening, SART and cyanide detox |
| [CIP-950-PF-001](drawings/png/CIP-950-PF-001_water.png) | Tailings storage and water management (process, raw, fire, gland, potable) |
| [CIP-720-PF-001](drawings/png/CIP-720-PF-001_reagents.png) | Reagent make-up and distribution |
| [CIP-850-EL-001](drawings/png/CIP-850-EL-001_sld.png) | Electrical single line diagram 132/11 kV |

The PFDs show:
- equipment symbols with tags matching the 3D model and the equipment list
- numbered streams, colour-coded by service (ore, slurry, solution, water, carbon, reagent, air, concentrate, acid / PLS, organic)
- off-sheet connectors that reference the connecting drawing
- an indicative stream table or water balance at 125 t/h

### General arrangements (A1, plant layout A0)

| Drawing | Title | Views |
|---|---|---|
| [CIP-000-GA-001](drawings/png/CIP-000-GA-001_overall_site_plan.png) | Overall site plan | Plan 1:5000 + plant-area detail 1:2000, area index |
| [CIP-000-GA-002](drawings/png/CIP-000-GA-002_plant_layout.png) | Process plant and support facilities layout (A0) | Plan 1:500 |
| [CIP-100-GA-001](drawings/png/CIP-100-GA-001_primary_crushing.png) | Primary crushing and coarse ore stockpile | Plan + elevations A and B |
| [CIP-100-GA-002](drawings/png/CIP-100-GA-002_crushing_dimensioned.png) | Primary crushing - dimensioned arrangement | Plan 1:200, section A-A 1:200, section B-B 1:100, component schedule, 3D view |
| [CIP-160-GA-001](drawings/png/CIP-160-GA-001_grinding_gravity.png) | SABC grinding and gravity concentration | Plan + elevation |
| [CIP-160-GA-002](drawings/png/CIP-160-GA-002_grinding_dimensioned.png) | SABC grinding - dimensioned arrangement | Plan 1:200, sections A-A (SAG axis) and B-B (both mills) 1:200, component schedule, 3D view |
| [CIP-200-GA-001](drawings/png/CIP-200-GA-001_flotation.png) | Cu flotation and concentrate handling | Plan + elevation |
| [CIP-200-GA-002](drawings/png/CIP-200-GA-002_flotation_dimensioned.png) | Cu flotation and concentrate handling - dimensioned arrangement | Plan 1:200, sections A-A (rougher-scavenger bank) and B-B (three banks) 1:200, component schedule, 3D view |
| [CIP-300-GA-001](drawings/png/CIP-300-GA-001_leach_cip_tails.png) | Leach, CIP, tails thickening and cyanide | Plan + elevation |
| [CIP-300-GA-002](drawings/png/CIP-300-GA-002_leach_cip_dimensioned.png) | Leach, CIP and tails - dimensioned arrangement | Plan 1:250, sections A-A (leach tanks), B-B (CIP row 1) and C-C (CIP C1 / C6 and tails thickener) 1:250, component schedule, 3D view |
| [CIP-400-GA-001](drawings/png/CIP-400-GA-001_elution_goldroom.png) | Elution, regeneration and gold room | Plan + elevations A and B |
| [CIP-400-GA-002](drawings/png/CIP-400-GA-002_elution_goldroom_dimensioned.png) | Elution, regeneration and gold room - dimensioned arrangement | Plan 1:200, sections A-A (elution tower and gold room) 1:200, B-B (kiln) 1:100 and C-C (elution column and kiln) 1:200, component schedule, 3D view, Rev C closed open points |
| [CIP-600-GA-001](drawings/png/CIP-600-GA-001_sart.png) | SART Cu recovery and cyanide regeneration | Plan + elevations A and B |
| [CIP-600-GA-002](drawings/png/CIP-600-GA-002_sart_dimensioned.png) | SART - dimensioned arrangement (first issue Rev C, now Rev D) | Plan 1:100, sections A-A (reactor row 1 and Cu2S thickener), B-B (neutralisation, gypsum thickener, regenerated NaCN, scrubber) and C-C (reactors) 1:200, component schedule, 3D view, open points |
| [CIP-250-GA-001](drawings/png/CIP-250-GA-001_oxide_cu_sxew.png) | Oxide Cu acid leach, CCD and SX-EW | Plan + elevation |
| [CIP-250-GA-002](drawings/png/CIP-250-GA-002_oxide_sxew_dimensioned.png) | Oxide Cu acid leach, CCD and SX-EW - dimensioned arrangement (first issue Rev D, now Rev E) | Plan 1:250, sections A-A (acid leach), B-B (CCD 1 and 2) and C-C (SX E2 and EW tankhouse) 1:250, component schedule, two 3D views, open points |
| [CIP-720-GA-001](drawings/png/CIP-720-GA-001_reagents_water.png) | Reagents and water services | Plan + elevations A and B |
| [CIP-850-GA-001](drawings/png/CIP-850-GA-001_main_substation.png) | Main substation 132/11 kV | Plan + elevation |
| [CIP-910-GA-001](drawings/png/CIP-910-GA-001_admin_workshop_warehouse.png) | Administration, workshop and warehouse | Plan + elevation |
| [CIP-940-GA-001](drawings/png/CIP-940-GA-001_assay_laboratory.png) | Assay laboratory | Plan + elevations A and B |
| [CIP-950-GA-001](drawings/png/CIP-950-GA-001_tsf_water.png) | Tailings storage facility and water management | Plan + section A-A |
| [CIP-960-GA-001](drawings/png/CIP-960-GA-001_camp_village.png) | Camp accommodation village | Plan + elevation |
| [CIP-970-GA-001](drawings/png/CIP-970-GA-001_airstrip.png) | Airstrip 09/27 | Plan 1:5000 + apron / terminal / fuel detail 1:500 |

### Detail design - primary crushing, SABC grinding, Cu flotation, leach and CIP, elution and gold room, SART, oxide Cu SX-EW (A1)

| Drawing | Components and views |
|---|---|
| [CIP-100-DE-001](drawings/png/CIP-100-DE-001_crushing_details_1.png) | D1 ROM bin + static grizzly: plan and two sections, 1:50. D2 vibrating grizzly feeder + bypass chute: elevation and plan, 1:50. D3 jaw crusher + drive + discharge chute: front, side and plan, 1:50. D4 concrete dump pocket walls, crusher support walls and deck: section and plan, 1:100. |
| [CIP-100-DE-002](drawings/png/CIP-100-DE-002_crushing_details_2.png) | D5 discharge conveyor + tramp magnet + metal detector: elevation 1:100 and belt section 1:25. D6 crusher building + monorail hoist: front and side, 1:200. D7 dust collector + ducts: front and side, 1:100. D8 platforms and stair: plan 1:100. D9 rock breaker + operator cabin: plan and elevation, 1:100. D10 ROM pad, MSE wall and haul ramp: sections 1:500 and 1:200. |
| [CIP-160-DE-001](drawings/png/CIP-160-DE-001_grinding_details_1.png) | D1 SAG mill 160-ML-001 and D2 ball mill 160-ML-002. For each: elevation 1:50 with the trunnion / head / shell / trommel chain, a section through the shell 1:50 with the drive, and a plan 1:100 with the motor and gearbox. Bearings, pedestals and drive plinths are dimensioned. |
| [CIP-160-DE-002](drawings/png/CIP-160-DE-002_grinding_details_2.png) | D3 hydrocyclone cluster and platform EL +11.500: plans 1:100 / 1:50 and section 1:50 with levels. D4 cyclone feed pumpbox, pit and pumps: plan and section 1:100. D5 pebble conveyor and cone crusher: elevation 1:100. D6 mill building and EOT crane: front and side 1:250. D7 SAG feed chute: elevation 1:100. |
| [CIP-200-DE-001](drawings/png/CIP-200-DE-001_flotation_details_1.png) | D1 rougher-scavenger bank and conditioner: elevation 1:100 with cell centres and the 250 mm cascade. D2 typical 25 m³ tank cell: section and plan 1:50. D3 cleaners and column re-cleaner: elevation 1:100. D4 conditioner and air blowers: plan and elevation 1:100. |
| [CIP-200-DE-002](drawings/png/CIP-200-DE-002_flotation_details_2.png) | D5 oxide Cu flotation bank, sulphidisation and NaHS tanks: elevation 1:100. D6 Cu concentrate thickener Ø8 m: section and plan 1:100. D7 filter and concentrate storage shed: section 1:100 and plan 1:200, plus the pressure filter at 1:50. |
| [CIP-300-DE-001](drawings/png/CIP-300-DE-001_leach_details.png) | D1 leach tanks 300-TK-001 / 002: section 1:100 with the 14 000 shell, 900 plinth and deck EL +15.300, plus plan 1:250 with the 17 000 centres. D2 leach feed thickener Ø20 m: section 1:100 with the 3 500 wall, drive EL +9.000 and underflow, plus plan 1:250. D3 trash screen tower 1:250 (platforms EL +5.500 / +11.000 / +16.500) and the screen with its chutes at 1:50. D4 lime silo, lime slurry tank and leach air blower: elevation 1:200. |
| [CIP-300-DE-002](drawings/png/CIP-300-DE-002_cip_tails_details.png) | D5 typical CIP tank C1: section 1:100 (Ø7 000 × 7 500 on a 1 800 plinth) and the interstage screen at 1:50. D6 CIP cascade: rows C1-C3 and C6-C4 at 1:100 with the 10 000 centres and every tank-top level. D7 CIP deck plan EL +9.800 and the stair tower with its five landings, 1:250. D8 carbon safety screen 1:100, tails thickener Ø18 m 1:250 and cyanide detox tank 1:100. |
| [CIP-400-DE-001](drawings/png/CIP-400-DE-001_elution_details.png) | D1 elution tower: section 1:100 through the acid wash (Ø1 800) and elution (Ø1 400) columns with shell, cone and deck levels, plus plan at EL +4.500 with the 4 900 × 7 800 column grid and the stair. D1-C / D1-D (Rev C): switchback stair to EL +13.500, elevation and plan 1:250. D2 strip solution circuit: elevation 1:100 of the heater, heat exchangers, BST and PET, plus a key plan of area 400 at 1:200. D3 reagent tanks in their segregated bunds: section and plan 1:100. D4 loaded carbon screen: elevation and plan 1:50. |
| [CIP-400-DE-002](drawings/png/CIP-400-DE-002_regen_goldroom_details.png) | D5 regeneration kiln: section on the kiln axis 1:100 with furnace, feed screen, quench tank and sizing screen, plus plan 1:200. D6 gold room: plan and section 1:100 with the portal frame bays, EW cells, oven, furnace, safe and stack. D7 EW cell: two sections at 1:25 with the cathode pitch. D8 smelting furnace and fume stack 1:100, and the ILR EW cell 1:50. |
| [CIP-600-DE-001](drawings/png/CIP-600-DE-001_sart_details_1.png) | D1 SART reactor train (feed tank, acidification and precipitation reactors): section and plan 1:100 with the 5 000 centres and levels. D2 covered Cu2S thickener Ø7 m and filter press platform: section and plan 1:100. D3 neutralisation reactor, gypsum thickener and regenerated NaCN tank: section 1:100. D4 typical covered reactor: section 1:50. |
| [CIP-600-DE-002](drawings/png/CIP-600-DE-002_sart_details_2.png) | D5 Cu2S filter press and platform: section and plan 1:50, with the Rev D cake chute and bags under the press, and the stair elevation (D5-C, 1:100). D6 HCN vent gas scrubber and stack: section 1:100. D7 NaHS / sulphuric acid tanks and bund: section and plan 1:100. D8 regenerated NaCN tank 1:50, NaCN pump 1:25 and lime slurry tank 1:50. |
| [CIP-250-DE-001](drawings/png/CIP-250-DE-001_oxide_leach_ccd_details.png) | D1 acid leach tanks Ø9 000 × 10 000: section 1:200 with the 11 000 centres, 300 cascade and deck EL +11.500, plus plan 1:250 with the stair tower. D2 CCD thickener Ø16 000: section 1:200 and CCD circuit plan 1:500. D3 residue neutralisation tank: section 1:100. D4 sulphuric acid storage and bund: section 1:100 and plan 1:200. |
| [CIP-250-DE-002](drawings/png/CIP-250-DE-002_sxew_details.png) | D5 SX mixer-settlers: plan 1:200, E1 section and section across the settlers 1:100. D6 EW tankhouse: plan and cross-section 1:200 with the crane. D7 typical EW cell: across and along a bank, 1:50. D8 electrolyte circuit: elevation 1:100. D9 (Rev E) SX emergency pond: plan 1:500 and section 1:250. |

How the crushing sheets are built:
- **Views:** hidden-line projections of the 3D model. Sections are true cuts (the model is intersected with a half space), with cut faces filled: hatched for concrete, blue for steel, buff for equipment.
- **Dimensions:** every dimension, level and size in the component schedule is measured from the model's component geometry, or taken from the generator constants that built it. Dimensions are in mm; levels are in m above the crusher finished ground (±0.000).
- **Main figures:**
  - ROM bin: 44 m³ live (~89 t at 2.0 t/m³), with 47–54° wall slopes.
  - Building grid: 12 800 × 16 700, eaves EL +14.500.
  - Discharge conveyor: 20 304 mm between pulleys, 3 030 lift (8.5°).
  - Stair: 27 risers of 193 mm, going 259 mm (36.6°).
- **Grinding figures:**
  - SAG mill: Ø6 100 × 3 200 EGL, 11 800 overall, axis EL +5.000.
  - Ball mill: Ø4 300 × 6 400 EGL, 12 000 overall, axis EL +4.000. Mill centrelines are 10 000 apart.
  - Mill building: 36 000 × 30 500, grid 6 × 5 950, eaves EL +20.000, crane runway EL +17.500.
  - Cyclone platform EL +11.500, 7 500 × 8 000. Pumpbox 4 200 × 10 400 × 3 600, in a pit with its floor at EL -1.250.
- **Flotation figures:**
  - Rougher-scavenger bank: 8 × Ø3 200 × 3 200 tank cells (25.7 m³) at 4 500 centres, 31 500 between the end-cell centres. Bases step 250 mm, from EL +2.050 to +0.300. Deck at EL +6.000.
  - Cleaners: 3 × Ø2 200 × 2 400 at 3 400 centres. Column re-cleaner Ø2 400, shell EL +1.600 to +10.800, top deck at EL +11.300.
  - Bank centrelines are 8 000 / 10 000 apart (N 34 / 42 / 52).
  - Concentrate thickener Ø8 000 × 3 000. Filter and storage shed 20 000 × 14 000, filter floor EL +4.200.
- **Leach and CIP figures:**
  - Leach tanks: 2 × Ø13 000 × 14 000 at 17 000 centres. Bases EL +0.900 / +0.500, so leach 1 overflows to leach 2 by gravity. Leach deck EL +15.300.
  - Leach feed thickener Ø20 000 × 3 500 wall, 29 000 west of leach 1. Trash screen 4 000 × 1 600 on a 5 000 × 5 000 tower, deck EL +16.500.
  - CIP: 6 × Ø7 000 × 7 500 at 10 000 centres in two rows 11 000 apart. Bases step 300 mm from EL +1.800 (C1) to +0.300 (C6); tops EL +9.300 to +7.800. Ring walkways EL +9.800.
  - Stair tower 6 000 × 4 000 with landings at EL +3.270 / +6.530 / +9.800 / +12.550 / +15.300.
  - Tails thickener Ø18 000 at N -32.000. Detox tank Ø5 000 × 6 000, 16 000 west of it. Safety screen platform EL +5.500.
- **Elution and gold room figures:**
  - Elution tower 10 000 × 8 000, decks EL +4.500 / +9.000 / +13.500, column grid 4 900 × 7 800. Acid wash column Ø1 800 × 6 500 shell + 1 600 cone; elution column Ø1 400 × 9 000 shell + 1 200 cone, 5 000 apart.
  - BST and PET Ø3 500 × 6 500 (62.5 m³ each, about 6 bed volumes), 5 000 apart, in a bund 11 500 × 8 500 × 1 000 with sump pump 400-SP-001.
  - Reagent tanks Ø2 400 × 3 000 in two segregated bunds: cold-cyanide Cu strip + caustic 5 800 × 8 200 × 600, and hydrochloric acid 5 800 × 3 800 × 1 000, each with its own sump.
  - Switchback stair to EL +13.500: three flights of 24 risers (187.5 rise, 250 going, 36.9°) with landings at each deck; the caged ladder stays as a second escape route.
  - Kiln Ø1 100 × 12 000, axis falling 400 mm from EL +4.200 to +3.800; furnace box 7 000 long.
  - Gold room 14 000 × 12 000, three 4 567 bays, eaves EL +6.000, ridge EL +7.500, fume stack EL +9.500. EW cells 3 000 × 1 300 × 1 200 on 900 plinths, 9 cathodes at 270 pitch.
- **Elution open points closed in Rev C** (raised at Rev B on CIP-400-GA-002, fixed in the 3D model and reissued):
  - **Reagent bunds:** the hydrochloric acid tank shared a bund with the cold-cyanide Cu strip tank, so a combined spill could release HCN gas, and the 600 mm bund held only ~10.6 m³ net against 14.9 m³ needed. The acid now has its own 1 000 mm bund (net 15.6 m³); the cyanide and caustic tanks (both alkaline, compatible) share a 600 mm bund (net 19.2 m³). Each bund has its own sump and pump.
  - **Strip solution tanks:** the barren strip and pregnant eluate tanks stood on the open slab. They are now in a 1 000 mm bund holding 73.9 m³ net against 68.8 m³ needed (110 % of one 62.5 m³ tank), with sump pump 400-SP-001.
  - **Tower access:** a single 9 m caged ladder served EL +9.000 and +13.500. A switchback stair now reaches EL +13.500, and its flights are flatter (36.9° instead of 41°).
  - **Pregnant eluate tank:** it held ~3.7 bed volumes against the 5–6 an AARL strip produces. The PET (and the BST that feeds the strip) are now 6 500 high, 62.5 m³ or about 6 bed volumes.
  - **Knock-on fixes:** pipes crossing the new bund walls and walkways were raised (L-400-04, -08, -09, -10 and L-420-02). L-400-08 no longer runs through the barren strip tank, which removes a clash. Cost effect: CAPEX +US$ 0.6 M, after-tax NPV8 −US$ 0.6 M.
- **SART figures:**
  - Row 1 (N -28.000): feed tank and two covered reactors Ø3 500 at 5 000 centres on 300 plinths (tops EL +4.300 / +4.800), then the covered Cu2S thickener Ø7 000 (wall EL +2.000 to +5.000, drive EL +7.130) and the filter press on a 5 000 × 4 000 platform at EL +3.200.
  - Row 2 (N -38.000), 10 000 south: covered neutralisation reactor, open gypsum thickener Ø7 000 (bridge EL +5.800) and covered regenerated NaCN tank Ø4 000 × 4 500.
  - HCN scrubber: packed column Ø1 400 × 7 000, stack to EL +14.000. NaHS and sulphuric acid tanks Ø2 400 × 3 000, each in its own 5 200 × 4 400 / 4 500 × 1 000 bund with a sump.
  - Filter press platform: deck opening 3 400 × 1 400 under the plate pack, cake chute 600-CH-001 to three bulk bags under the press, stair of 17 risers (188 rise, 250 going, 37°) from the south.
- **SART open points closed in Rev D** (raised on CIP-600-GA-002 at its first issue, fixed in the 3D model and reissued):
  - **Reagent bund:** NaHS and sulphuric acid shared one bund, so a combined spill could release H2S gas, and the 800 mm bund held only ~11.6 m³ net against 14.9 m³ needed. They now have separate 1 000 mm bunds holding 16.4 m³ (NaHS) and 16.9 m³ (acid) net, each with its own sump and pump (600-SP-001 / -002). Lines L-600-11 and -12 now rise inside the bunds and cross the walls at 1.3 m.
  - **Filter cake discharge:** the press stood on a solid deck with the bags 2 100 away. The deck now has a 3 400 × 1 400 opening under the plate pack and a cake chute (600-CH-001) to three bulk bags under the press, collected by forklift from the north.
  - **Filter press access:** a stair of 17 risers now reaches the EL +3.200 platform from the south; the ladder stays as a second escape route.
- **Oxide Cu and SX-EW figures:**
  - Acid leach: 3 rubber-lined tanks Ø9 000 × 10 000 at 11 000 centres on N 19.000, bases stepping 300 (EL +1.100 to +0.500), deck EL +11.500, stair tower 4 000 × 6 900 (flights of 3 830, ~40°).
  - CCD: 3 thickeners Ø16 000 (wall EL +2.500 to +6.000); CCD 1 and 2 are 18 500 apart on N 4.000, CCD 3 is 18 000 south of CCD 2. Neutralisation tank Ø6 000 × 6 500.
  - SX: E1, E2 and S1 settlers 18 000 × 6 000 at 7 000 centres (floor EL +0.600) with two 2 400 mixers each; PLS and raffinate tanks Ø8 000 × 5 000 at 10 000 centres.
  - EW tankhouse 28 000 × 16 000 (eaves EL +8.500, ridge EL +10.000): 2 banks of 14 cells 1 150 × 5 000 × 1 500 at 1 300 pitch on 900 plinths, crane runway EL +7.000.
- **Oxide Cu open points closed in Rev E** (raised on CIP-250-GA-002 at its first issue, fixed in the 3D model and reissued):
  - **Acid storage bund:** the dedicated bund round the 98 m³ sulphuric acid tank held only ~46 m³. It is now 9 600 × 9 400 × 1 500, holding 113.9 m³ net against 108.0 m³ needed (110 %), with an acid-resistant sump 250-SP-001. It sits inside the 1 000 mm slab G perimeter bund.
  - **SX containment and fire protection:** correction to the first issue. The SX area already sat inside a 900 mm site bund (37 500 × 33 300, far more than 110 % of one 250 m³ tank); it is part of the site group and was left out of the first-issue drawings and of my review. What was missing was an emergency drain and fire protection. Added: sump pump 260-SP-001 in the SX bund, buried drain L-260-13 under the road to a ~400 m³ HDPE-lined emergency pond 260-PD-001 (28 × 18 m, south of the road), and an AR-AFFF foam deluge system 260-FF-001 (concentrate tank and proportioner skid at E -24.000, main and three headers over the settlers). The revised drawings show the site bunds.
  - **Tankhouse crane span:** the equipment list and price basis now read 10 t, 14.8 m span, 27 m runway.
- **Model note (EW cells):** the model shows 8 cathodes per cell for clarity. At 30 kA and ~300 A/m², each cell needs about 50 cathodes at ~100 mm pitch, which the 5 000 mm cell length holds.
- **Open point (flotation):** the model's filter plates are 1 900 mm square, but the equipment list says 1.5 m plates. Confirm the plate size with the filter vendor.
- **Open point (grinding):** the model's crane runway gives a 29 500 mm span, but the equipment list says 34 m. The crane should be specified at 29.5 m.
- **Open point (crushing):** the static grizzly is modelled with bars at 600 mm centres, which gives only 460 mm clear. The design basis calls for a 600 mm aperture, so the bar centres should go to 740 mm at detail design.

### Project execution, economics and risk (A1)

| Drawing | Title |
|---|---|
| [CIP-000-PS-001](drawings/png/CIP-000-PS-001_project_schedule.png) | Project execution schedule: Level 2 Gantt chart from studies to nameplate, critical path, float, milestones, and the capital S-curve on the same time axis. |
| [CIP-000-EC-001](drawings/png/CIP-000-EC-001_project_economics.png) | Project economics: CAPEX, OPEX and financial model. Shows KPI tiles (NPV, IRR, payback, initial capital, operating cost, AISC), the annual and cumulative after-tax cash flow, an NPV sensitivity chart and table, CAPEX by WBS area, OPEX by element and the key assumptions. Numbers are read from the reconciled cost workbook. |
| [CIP-000-RR-001](drawings/png/CIP-000-RR-001_risk_register.png) | Project risk register: inherent and residual 5 x 5 heat maps with risk IDs, the top 18 risks with mitigation, owner, residual rating and exposure, the Monte Carlo risk-cost and first-gold-delay curves against the contingency, risks by category and the NPV-linked risks. |

### Environment, water and closure (A1)

| Drawing | Title |
|---|---|
| [CIP-000-ES-001](drawings/png/CIP-000-ES-001_es_impact_summary.png) | Environmental & social impact summary: E&S aspects map at 1:6000 (site plan from the GA DXF with land-disturbance footprints, groundwater bores, dust, noise and weather monitoring, off-site corridors), footprint tiles, site water balance and GHG charts, the impact assessment before and after mitigation, management plans, key permits and notes. |
| [CIP-000-WM-001](drawings/png/CIP-000-WM-001_water_balance.png) | Site water balance & water management plan: annual-average water balance flow diagram (bore field, raw and process water tanks, plant recycle loops, TSF, return water pond, losses), key figures, monthly raw-water / TSF-return chart with rainfall and evaporation, water management map at 1:7500 (contact catchments, proposed diversion drains, event pond and sediment ponds, pipelines, monitoring), design and storage checks, water classes, TARP, objectives and infrastructure. |
| [CIP-000-CL-001](drawings/png/CIP-000-CL-001_closure_plan.png) | Closure & rehabilitation plan: closure-domain and post-closure land-use map at 1:6000 (treatment of each facility, TSF cover, closure spillway, passive treatment wetland, retained monitoring bores), cost tiles and build-up, TSF closure cover section (NTS), closure schedule to relinquishment with the financial-assurance build-up, objectives and completion criteria, the largest cost items and key measures. |

The GA views are hidden-line projections of the 3D model.
- Plans are cut below roof level, so the equipment inside buildings shows.
- Elevation A looks north; elevation B (where it fits on the sheet) looks west. Process buildings are shown without their cladding.
- Each sheet has plant-grid coordinates, a scale bar and a north arrow.
- Equipment tags come from the model's 3D labels.
- Each sheet also has a key plan and the equipment list for the areas shown.

---

## 8. 3D model structure

- **One group per area** (`G000` site … `G970` airstrip), plus `GDOC` (spreadsheets) and `GLAB` (3D labels). Group labels start with the area number, e.g. `310 CIP adsorption (6 stages)`.
- **Object naming:** equipment objects carry the tag and description, e.g. `310-TK-003 CIP adsorption tank C3`. Each area's access steel is combined into four objects: `- grating & decks`, `- structural steel`, `- handrails & ladders` and `- concrete foundations & plinths`. Pipes are named after their line number, e.g. `L-250-03 CCD1 U/F pump to CCD2 feedwell`.
- **Tags:** `AAA-TT-NNN`, where AAA is the area and TT the type: BN bin, CR crusher, CV conveyor, CY cyclone, EH e-house, EW electrowinning, FC flotation cell, FP filter press, KN kiln, ML mill, PP pump, RX reactor, SC screen, TH thickener, TK tank, TX transformer, …
- **Spreadsheets:** `Design_Basis` and `Equipment_List` (in `GDOC`). The equipment list is also exported to CSV.
- **Units:** the generator works in metres; FreeCAD stores millimetres.

Colour legend (3D model and renders):

| Colour | Meaning |
|---|---|
| Light grey vessels | Gold circuit (leach, CIP, gold-side thickeners) |
| Copper-brown vessels | Copper circuit (flotation, Cu concentrate, SART) |
| Pale blue vessels | Reagent tanks |
| Blue-grey steel, grey grating, yellow handrails | Structures and access |
| Red-brown | Pumps |
| Dark blue | Motors and drives |
| Pipe colours | Slurry brown, solution blue, carbon black, cyanide violet, pregnant solution gold, air light blue, acid red, NaHS lime-green, regenerated CN teal, PLS / raffinate / electrolyte in their own colours |

---

## 9. Renders

All 33 views are in `renders/`. They are rendered at 3840 × 2400 and downsampled to 1920 × 1200 for anti-aliasing, over a sky-gradient background. Labels follow the view width:
- close-ups (≤ 150 m) show equipment tags and area titles
- area views (≤ 400 m) show area titles
- site views show only site-scale names (process plant, support facilities, substation, TSF, camp, airstrip)

| | | |
|---|---|---|
| ![](renders/01_overall_SE.png) 01 Overall (SE) | ![](renders/07_overall_NW.png) 07 Overall (NW) | ![](renders/08_plan_view.png) 08 Plan |
| ![](renders/02_gold_leach_CIP.png) 02 Leach & CIP | ![](renders/03_copper_flotation.png) 03 Cu flotation | ![](renders/04_SART_tails.png) 04 SART & tails |
| ![](renders/05_elution_regen_goldroom.png) 05 Elution & gold room | ![](renders/06_CIP_tank_closeup.png) 06 CIP tank close-up | ![](renders/09_oxide_acid_leach_CCD.png) 09 Acid leach & CCD |
| ![](renders/10_SX_EW_tankhouse.png) 10 SX-EW | ![](renders/11_grinding_SABC.png) 11 SABC grinding | ![](renders/13_mill_building_interior.png) 13 Mill building |
| ![](renders/14_primary_crusher.png) 14 Primary crusher | ![](renders/16_site_with_TSF.png) 16 Site with TSF | ![](renders/19_gravity_concentration_ILR.png) 19 Gravity & ILR |
| ![](renders/20_reagents_water_services.png) 20 Reagents & water | ![](renders/23_main_substation.png) 23 Main substation | ![](renders/26_admin_workshop_warehouse.png) 26 Admin / workshop / warehouse |
| ![](renders/28_assay_laboratory.png) 28 Assay lab | ![](renders/29_camp_village.png) 29 Camp village | ![](renders/31_site_and_airstrip_overview.png) 31 Site & airstrip |

Full list:
- 01 overall SE
- 02 gold leach / CIP
- 03 copper flotation
- 04 SART / tails
- 05 elution / regeneration / gold room
- 06 CIP tank close-up
- 07 overall NW
- 08 plan
- 09 oxide acid leach / CCD
- 10 SX-EW tankhouse
- 11 grinding SABC
- 12 grinding from NE
- 13 mill building interior
- 14 primary crusher
- 15 ROM tipping from N
- 16 site with TSF
- 17 TSF decant / return water
- 18 TSF spigots SW
- 19 gravity / ILR
- 20 reagents and water services
- 21 reagent distribution PR-05
- 22 buried services plan
- 23 main substation
- 24 switchroom / gensets / OHL
- 25 substation and 132 kV line
- 26 admin / workshop / warehouse
- 27 workshop / warehouse interior
- 28 assay laboratory
- 29 camp village
- 30 camp blocks close-up
- 31 site and airstrip overview
- 32 airstrip apron / terminal
- 33 runway 09 threshold

---

## 10. Design review and clash check

The model was checked for hard clashes using a bounding-box pre-filter and solid intersection volume:
- 6,300 candidate pairs across areas
- every pair of tagged equipment within each area

These issues were found and fixed in the generator:

| Finding | Fix |
|---|---|
| Cyclone feed pumpbox (160-PB-001, base EL −1.0) intersected the mill building slab (13 m³) | Concrete pit cut into the slab, with walls and base slab |
| Services rack PR-02 reagent tier was modelled as a second full rack, with duplicate columns and footings (32 footings) | Tier now added as column extensions on the existing rack, with no new footings |
| Acid leach tanks had only 0.3 m clearance to the slab G bund wall; their foundations touched the wall | Tanks, platform, launders, stair tower and connected pipes moved 1 m south; stair tower footings clear of the bund wall |
| 12 thickener feed, wash and flocculant pipe drops passed through the rake drive heads of 300-TH-001 and CCD 1–3 | Final drops rerouted to enter the feedwell beside the drive |
| Reclaim tunnel was a solid block, and the conveyor and stockpile passed through it | Hollow box-culvert tunnel (floor, walls, roof, escape shaft); stockpile modelled around it; apron feeders added in the tunnel roof slot |
| Duplicate tag `850-CB-001` (132 kV breakers and capacitor bank) | Capacitor bank re-tagged `850-CAP-001` |

The remaining reported intersections are intentional connections:
- pipes entering vessels and feedwells
- equipment footings cast into slabs
- conveyor head pulleys inside chutes
- the decant barge floating in its pond
- cable ladders entering transformers and the switchroom

---

## 11. Capital cost estimate

Workbook: `CIP_Au_Cu_Capital_Cost_Estimate.xlsx`.
- **Class:** AACE Class 5 (concept screening).
- **Basis:** US$, Q4-2026 base date.
- **Accuracy:** −30 % / +50 %.
- **Excludes:** escalation and taxes.

Every total is a live formula. Change any blue input (rates, factors, equipment prices, quantities) and the estimate updates.

| Summary | US$ M |
|---|---:|
| Total direct cost | **268.9** |
| Indirect costs: construction indirects 7 %, EPCM 12 %, vendor reps 1.5 %, spares, first fills | 61.2 |
| Owner's costs (5 % of direct) | 13.4 |
| Contingency (25 %) | 85.9 |
| **Total capital cost** | **429.5** |
| Accuracy range (−30 % / +50 %) | 300.6 – 644.2 |
| Capital intensity | US$ 430 per annual tonne of plant feed |

Direct cost by WBS area:

| WBS | Area | US$ M | % of direct |
|---|---|---:|---:|
| 1000 | Site development, bulk earthworks & roads | 3.6 | 1.4 % |
| 1100 | Primary crushing & coarse ore stockpile | 11.5 | 4.3 % |
| 1200 | SABC grinding & gravity concentration | 38.4 | 14.3 % |
| 1300 | Cu flotation & concentrate handling | 17.2 | 6.4 % |
| 1400 | Leach, CIP, tails thickening, cyanide & MCC | 18.9 | 7.0 % |
| 1500 | Elution, regeneration & gold room | 11.9 | 4.4 % |
| 1600 | SART Cu recovery & cyanide regeneration | 5.1 | 1.9 % |
| 1700 | Oxide Cu acid leach, CCD & SX-EW | 36.2 | 13.5 % |
| 1800 | Reagents, water services & pipe racks | 8.9 | 3.3 % |
| 1900 | Power supply & distribution (132/11 kV) | 17.7 | 6.6 % |
| 2000 | Tailings storage facility & water management | 22.5 | 8.3 % |
| 2100 | Administration, workshop & warehouse | 8.9 | 3.3 % |
| 2200 | Assay laboratory | 6.0 | 2.2 % |
| 2300 | Camp accommodation village | 22.5 | 8.4 % |
| 2400 | Airstrip | 18.1 | 6.7 % |
| 2500 | Off-site infrastructure & owner-supplied items | 21.4 | 8.0 % |
| | **Total direct cost** | **268.9** | 100 % |

The process plant itself (WBS 1100–1800) accounts for US$ 148.2 M of the direct cost.
- Equipment supply is about 36 % of direct cost.
- Buildings, civil works and infrastructure are another 37 %: TSF, camp, airstrip, the 132 kV line and site works.
- The rest is factored installation and model-measured bulks.

**How the estimate is built:**
1. **Equipment.** All 316 tagged items in the equipment list are priced individually (sheet `Equipment`):
   - Major and special items have explicit budget prices.
   - Tanks are priced parametrically from plate mass for D × H, with material and lining multipliers and agitator power.
   - Thickeners are priced from diameter, conveyors from length × belt width, pumps from service, transformers from MVA.
   - Buildings and civil works are priced separately to avoid double counting.
2. **Model quantities.** `cost/mto_extract.py` measures the 3D model (sheet `MTO`): concrete m³, structural steel t, grating m², handrail m, and pipe length by size. These are priced at installed rates, with allowances for unmodelled concrete (+30 %) and minor steel (+25 %).
3. **Factored bulks.** Mechanical installation, platework, in-area piping, electrical bulks and instrumentation are fractions of WBS equipment cost (sheet `WBS Factors`). The fractions differ by circuit: comminution has less piping, hydrometallurgy more.
4. **Buildings and infrastructure.** Each item is priced from model or equipment-list quantities × unit rates (sheet `Infrastructure`). This covers process and support buildings, slabs, TSF embankment and liner, camp rooms, airstrip pavements, fences, roads and off-site items.
5. **Indirects, owner's costs and contingency.** These are percentages set on sheet `Inputs`.

**Key assumptions** (yellow cells in the workbook):
- 132 kV grid connection of 25 km at US$ 0.48 M/km (route not studied).
- TSF embankment at US$ 8.5/m³ (1.58 Mm³, from the model); HDPE liner at US$ 16/m².
- Camp at US$ 85k per installed room.
- Runway pavement at US$ 110/m².
- EPCM 12 %; contingency 25 %.

All unit rates are concept-level benchmarks for remote-site mineral processing projects, not vendor quotations.

**Exclusions:**
- mining (no open pit in scope), land and resettlement
- sustaining capital (TSF raises), closure
- working capital and financing
- escalation, FX, duties and taxes
- utility connection charges
- study costs

**Workbook sheets:**
- `CAPEX Summary`: totals, WBS and discipline breakdown, chart
- `OPEX Summary` and the `OPEX …` sheets: see section 12
- `Financial Model`, `Sensitivity`, `Financial Inputs`, `Sensitivity Calc`: see section 13
- `Schedule`, `Schedule Cashflow`: see section 14
- `Risk Summary`, `Risk Register`: see section 15
- `E&S Summary`, `E&S Impacts`, `E&S Management`: see section 16
- `Water Balance`, `Water Management`: see section 17
- `Closure Estimate`, `Closure Plan`: see section 18
- `Inputs`: rates, factors, key assumptions
- `WBS Factors`
- `Directs`: cost build-up per WBS
- `Equipment`: 316 priced items with pricing basis
- `Infrastructure`
- `MTO`: model quantities
- `Basis`: methodology and exclusions

---

## 12. Operating cost estimate

The operating cost (OPEX) estimate is in the same workbook (`CIP_Au_Cu_Capital_Cost_Estimate.xlsx`, sheets starting `OPEX`).
- **Class:** concept level (±30 %), steady-state year.
- **Basis:** US$ Q4-2026 real terms, at the plant gate.
- **Throughput:** 1.0 Mtpa milled, which makes US$ M/a and US$/t numerically equal.

| Cost element | US$ M/a | US$/t milled | Share |
|---|---:|---:|---:|
| Power | 6.21 | 6.21 | 16 % |
| Grinding media & wear parts | 2.22 | 2.22 | 6 % |
| Reagents | 3.85 | 3.85 | 10 % |
| Fuels & other consumables | 1.32 | 1.32 | 3 % |
| Labour (205 employees) | 9.05 | 9.05 | 24 % |
| Maintenance materials & contracts | 6.10 | 6.10 | 16 % |
| Camp services & catering | 2.26 | 2.26 | 6 % |
| FIFO travel | 2.08 | 2.08 | 5 % |
| Tailings storage & environmental management | 0.25 | 0.25 | 1 % |
| General & administration | 3.00 | 3.00 | 8 % |
| Insurance | 2.13 | 2.13 | 6 % |
| **Total operating cost** | **38.5** | **38.48** | 100 % |

- **Accuracy range:** US$ 26.9–50.0 /t (±30 %).
- **Fixed vs variable:** about 64 % of the cost is fixed or semi-fixed (labour, maintenance, camp, FIFO, G&A, insurance). The variable cost is about US$ 13.9/t.
- **Power:** 62,056 MWh/a, an average demand of 7.1 MW against the ~12 MW maximum demand of the electrical design. Grinding alone uses 30.5 kWh/t.

**How it is built:**
- **Power** (`OPEX Power`): specific energy by area in kWh/t, plus fixed loads for buildings, lab, camp and airstrip, × grid tariff US$ 0.10/kWh. SX-EW energy is charged per tonne of cathode.
- **Grinding media, reagents and consumables** (`OPEX Consumables`): consumption per tonne × delivered price for 26 items, from SAG balls and NaCN to sulphuric acid and SX extractant.
- **Labour** (`OPEX Labour`): an owner-operated workforce of 205 people on a 4-panel 24/7 roster, at fully loaded annual costs.
- **Maintenance:** 5 % of equipment value + 0.75 % of other direct capital per year, linked live to the CAPEX sheets. Mill liners and grinding media are costed separately.
- **Camp and FIFO:** from headcount × occupancy × US$ 55/person-day, and 26 charter return trips per FIFO employee per year.
- **G&A:** a fixed US$ 3.0 M/a. Insurance is 0.5 % of total capital cost.

**Key assumptions** (yellow on `OPEX Inputs`):
- **Ore mix:** 50 % of the feed in mode B (oxide flotation on) and 20 % in mode C (acid leach + SX-EW). This drives the NaHS and sulphuric acid consumption and the cathode output. Update it from the mine plan.
- **Prices:** grid power at US$ 0.10/kWh.

**Not included:**
- mining and ore haulage to the ROM pad
- transport of concentrate, cathode and doré
- smelter treatment and refining charges
- royalties
- corporate overheads
- sustaining capital (TSF raises)
- closure provisions

A cost per ounce or per pound of copper needs the head grades and recoveries from the mine plan, which are not yet defined.

---

## 13. Financial model (NPV and IRR)

The financial model is in the same workbook, on sheets `Financial Model`, `Sensitivity`, `Financial Inputs` and `Sensitivity Calc`.
- **Basis:** unlevered (100 % equity), real US$ Q4-2026, annual.
- **Timeline:** 2 construction years, 12 production years, closure in year 13.
- **Links:** live to the CAPEX estimate (initial capital), the OPEX estimate (plant operating cost, split into fixed and variable), the project schedule and the closure estimate. The schedule's S-curve sets how the initial capital is phased across the two construction years.

| Base case | Result |
|---|---:|
| **After-tax NPV (8 % real)** | **US$ 145 M** |
| **After-tax IRR** | **13.7 %** |
| Payback from first production | 5.1 years |
| Pre-tax NPV (8 %) / IRR | US$ 269 M / 17.6 % |
| After-tax NPV at 5 % / 10 % | US$ 261 M / US$ 84 M |
| Initial capital incl. mine pre-strip | US$ 444 M |
| LOM payable gold / copper | 516 koz / 80,464 t |
| Average annual production (steady state) | 43.5 koz Au + 6,790 t Cu |
| LOM net smelter return / EBITDA | US$ 2125 M / US$ 1387 M |
| All-in sustaining cost, net of Cu credits | US$ 294 /oz Au |

Sensitivity of after-tax NPV in US$ M, with IRR in brackets. Each variable is flexed alone; the full after-tax cash flow is recalculated for every case.

| Variable | −20 % | −10 % | Base | +10 % | +20 % |
|---|---:|---:|---:|---:|---:|
| Gold price | 42 (9.8 %) | 93 (11.8 %) | 145 (13.7 %) | 196 (15.5 %) | 248 (17.2 %) |
| Copper price | 90 (11.7 %) | 117 (12.7 %) | 145 (13.7 %) | 172 (14.7 %) | 199 (15.6 %) |
| Head grade (Au & Cu) | −7 (7.7 %) | 69 (10.9 %) | 145 (13.7 %) | 220 (16.3 %) | 296 (18.8 %) |
| Capital cost | 216 (17.9 %) | 180 (15.6 %) | 145 (13.7 %) | 109 (12.0 %) | 73 (10.5 %) |
| Operating cost | 192 (15.4 %) | 168 (14.5 %) | 145 (13.7 %) | 121 (12.8 %) | 97 (11.9 %) |

Head grade and gold price matter most. Approximate break-even prices (NPV = 0, linear extrapolation) are about **US$ 2,010/oz gold** and **US$ 4,450/t copper**, each with the other price at base.

**How it works:**
- **Production:** each year's ore is blended across operating modes A, B and C. The mode shares are linked to `OPEX Inputs`; each mode has its own Au, sulphide-Cu and oxide-Cu grade.
- **Recoveries:**
  - gold: 65 % to doré, 25 % to the Cu concentrate
  - sulphide Cu: 88 % to concentrate
  - oxide Cu: 45 % to concentrate in modes B and C, then 75 % of the oxide Cu left in flotation tails to cathode in mode C
  - SART: 2 % of head Cu as Cu₂S
- **Revenue:** payables, refining, TC/RC (US$ 80/dmt, 8 ¢/lb) and transport are deducted to give the net smelter return (NSR). A 5 % royalty is charged on NSR.
- **Costs and capital:**
  - Contract mining: US$ 3.20/t moved at a 3.5 strip ratio.
  - Plant OPEX: fixed part plus variable part × tonnes.
  - Capital: initial capital phased **74 / 26 %** across construction years C1 / C2, taken from the schedule S-curve (section 14). A US$ 15 M mine pre-strip is added.
  - Sustaining: 1.5 % of initial capital per year, plus US$ 10 M TSF raises in years 4 and 8.
  - Closure: US$ 31.8 M in year 13, linked to the bottom-up closure estimate (section 18).
  - Working capital: 8 % of NSR.
- **Tax:** 30 % income tax. Initial capital is depreciated straight-line over 8 years with tax losses carried forward. Discounting is end-of-year to the start of construction.

**Key assumptions to replace** (yellow cells in `Financial Inputs`):
- **Grades:** Au 1.6 / 1.6 / 1.3 g/t and Cu 0.80 / 0.80 / 1.10 % total for modes A / B / C. No resource model exists yet.
- **Metal prices:** gold US$ 2,800/oz, copper US$ 9,500/t.
- **Ore mix:** 30 / 50 / 20 % across modes A / B / C.
- **Mining:** contract mining cost and strip ratio. The open pit is outside the design scope.
- **Fiscal terms:** royalty and tax rate.
- **Discount rate:** 8 % real.

Treat the result as a concept-stage indication. It is only as good as these inputs, and the CAPEX and OPEX themselves are ±30–50 %.

---

## 14. Project execution schedule

The schedule is a Level 2 critical-path network of 37 activities. It appears in two places:
- **Workbook:** sheets `Schedule` and `Schedule Cashflow` of `CIP_Au_Cu_Capital_Cost_Estimate.xlsx`.
- **Drawing:** [`CIP-000-PS-001`](drawings/png/CIP-000-PS-001_project_schedule.png), which has the Gantt chart, critical path, milestones and an S-curve on the same time axis.

Month 0 is January 2027, right after this concept package. Durations are typical for a 1 Mtpa remote-site Cu-Au plant.

| Milestone | Date | Month |
|---|---|---:|
| Concept study, 3D model & drawing set | Jan 2027 | 0 |
| DFS complete / permits granted | Sep 2028 / Oct 2028 | 20 / 21 |
| **Final investment decision (FID)** | **Dec 2028** | 23 |
| SAG & ball mills delivered | Feb 2030 | 37 |
| Mechanical completion (E&I) | Aug 2030 | 43 |
| **First gold pour (production year 1)** | **Jan 2031** | 48 |
| Nameplate 1.0 Mtpa | Oct 2031 | 57 |

- **Execution:** 25 months from FID to first gold. Concept to first gold is about 4 years.
- **Critical path:**
  1. Testwork, PFS and DFS, then financing and FID.
  2. Mobilisation, then bulk earthworks.
  3. Concrete, then structural/mechanical/platework (SMP).
  4. Electrical & instrumentation installation.
  5. Dry, wet and ore commissioning, then first gold and ramp-up.
- **Near-critical (1–2 months float):** long-lead mills and transformers (ordered at FID, 12–14 months), detailed engineering, piping, the substation and mill installation.
- **Built early:** the camp and airstrip, to support construction and FIFO.
- **Live in Excel:** durations are blue inputs. The forward and backward pass, float, critical flags and dates are formulas, so changing a duration re-dates the whole schedule.

**Capital S-curve:**
- **How it's built:** each activity carries a share of total capital. Work activities are spread evenly over their duration. Procurement is paid 20 % at order, 70 % over fabrication and delivery, and 10 % as retention before first gold. Construction management runs as level of effort from FID to first gold.
- **Result:** 74 % of capital is spent in construction year C1 and 26 % in C2, the 12 months before first gold.
- **Effect on the financial model:** this split replaced the original 40/60 placeholder and is linked live. Earlier spending moved the after-tax NPV from US$ 161 M to US$ 151 M and the IRR from 14.8 % to 13.9 %. The closure estimate (section 18) later brought them to US$ 147 M and 13.8 %.

Studies, permits and financing before FID are owner's pre-development costs. They are not part of the capital estimate.

---

## 15. Risk register

The register lists 38 risks in 12 categories, from geology and metallurgy to closure. It appears in two places:
- **Workbook:** `Risk Register` holds the full register. Each risk has cause, event and impact, phase, inherent likelihood x consequence, mitigation, owner, residual score, cost and delay ranges, expected exposure, NPV link and next action. `Risk Summary` holds the scales, heat maps, counts, exposure and Monte Carlo results.
- **Drawing:** [`CIP-000-RR-001`](drawings/png/CIP-000-RR-001_risk_register.png) shows the heat maps, top 18 risks, the QRA curves against contingency, risks by category and the NPV-linked risks.

**Scoring (5 x 5):**

| Level | Likelihood | Consequence (cost / delay / HSE) |
|---|---|---|
| 1 | Rare, < 5 % | < US$ 1 M / < 2 weeks / first aid |
| 2 | Unlikely, 5–20 % | US$ 1–5 M / 2–4 weeks / medical treatment |
| 3 | Possible, 20–50 % | US$ 5–20 M / 1–3 months / lost-time injury |
| 4 | Likely, 50–80 % | US$ 20–50 M / 3–6 months / permanent disability |
| 5 | Almost certain, > 80 % | > US$ 50 M / > 6 months / fatality, licence to operate |

Score = L x C. Ratings: low 1–4, medium 5–9, high 10–15, extreme 16–25. The thresholds are blue inputs on `Risk Summary`. Scores, ratings, counts and both heat maps are formulas.

| Rating | Inherent (before mitigation) | Residual (after mitigation) |
|---|---:|---:|
| Extreme | 4 | 0 |
| High | 21 | 4 |
| Medium | 13 | 25 |
| Low | 0 | 9 |

- **Extreme before mitigation:**
  - GEO-01: head grade below assumption
  - CAP-01: Class 5 estimate uncertainty
  - CAP-04: construction labour
  - SCH-05: slow ramp-up
- **Still high after mitigation:**
  - GEO-01: grade, until a resource model exists
  - CAP-01: estimate accuracy, until PFS/DFS
  - MKT-01: gold price
  - HSE-01: construction fatality (consequence stays 5)

**How risks are quantified:**
- **Capital and schedule risks (12).** These have triangular cost ranges (US$ M) and/or delay ranges (months to first gold). Expected exposure = residual probability x mean impact. Delay is valued at US$ 2.5 M per month (EPCM, indirects, owner's team, standby).
- **Value risks (6): GEO-01, MET-01, MKT-01, MKT-02, CAP-01, MIN-01.** These act on revenue or cost over the life of mine, so they are linked to the `Sensitivity` sheet instead of being priced as an event.

| NPV-linked risk | Sensitivity case | NPV8 impact (US$ M) |
|---|---|---:|
| MKT-01 gold price | gold price -20 % | -103 |
| GEO-01 head grade | grade -10 % | -76 |
| MKT-02 copper price | copper price -20 % | -54 |
| MET-01 gold recovery | gold revenue -10 % (gold price -10 % case) | -51 |
| CAP-01 estimate accuracy | capex +10 % | -36 |
| MIN-01 mining cost | opex +10 % | -24 |

**Quantitative risk analysis (Monte Carlo):**
- **Method:** 20,000 iterations with a fixed seed. Each quantified risk occurs with its residual probability, with a triangular cost and delay impact. Delays add, which is conservative.
- **Expected exposure:** US$ 20.5 M of risk events plus 4.3 months x US$ 2.5 M = **US$ 31.2 M**.

| Percentile | Risk cost incl. delay (US$ M) | Delay to first gold (months) |
|---|---:|---:|
| P10 | 7 | 0.0 |
| P50 | 29 | 3.6 |
| P80 | **48** | 7.3 |
| P90 | 58 | 9.4 |

- **Against contingency:** P80 risk cost is 56 % of the US$ 86 M contingency (25 % of directs, indirects and owner's costs). The rest of the contingency covers Class 5 estimate uncertainty, so it is adequate at concept level.
- **Against the schedule:** the base schedule carries no schedule contingency. The P80 delay moves first gold from January 2031 to about August 2031; use that date for financing and offtake planning.

Owners review their risks monthly. Re-baseline the register at PFS and DFS with the owner's team.

---

## 16. Environmental and social impact summary

A concept / ESIA-scoping summary of the project's environmental and social impacts, structured on the IFC Performance Standards (PS1–PS8). It appears in two places:
- **Workbook:**
  - `E&S Summary`: the quantified footprint. Its figures are live formulas linked to the OPEX sheets, the financial model and the model's TSF capacity, so they move when the design or the ore mix changes. It also holds the land-disturbance table and the impact counts.
  - `E&S Impacts`: 23 impacts, each with IFC PS, phase, magnitude, receptor sensitivity, significance before and after mitigation, the key mitigation, management plan, monitoring and linked risk-register entries.
  - `E&S Management`: 16 management plans (ESMP), a 12-item monitoring programme and 12 permits and approvals.
- **Drawing:** [`CIP-000-ES-001`](drawings/png/CIP-000-ES-001_es_impact_summary.png) shows the E&S aspects map, footprint, charts, impact table, plans and permits.

**Footprint (steady-state year):**

| Indicator | Value | Basis |
|---|---|---|
| Land disturbed (plant scope) | **83 ha** | 69.6 ha of facilities (airstrip 33.4, TSF and return water pond 27.2, process plant 4.2, roads 2.5, infrastructure 1.4, camp 0.8) plus a 20 % construction allowance |
| Raw water make-up | **0.46 Mm³/a** (52 m³/h, 0.46 m³/t) | From the site water balance (section 17): water locked in settled tailings 374k, TSF evaporation 90k, dust suppression 49k, potable / services 23k, seepage and concentrate moisture, less rainfall on the TSF and ore moisture. 56 % of the tailings water returns from the TSF. |
| GHG, scope 1 + 2 | **34 kt CO2e/a** (34 kg/t, 0.51 t/oz AuEq) | Grid electricity 27.9 kt (82 %), contract mining fleet 4.8 kt, plant diesel 1.2 kt. Above the IFC PS3 25 kt/a threshold, so annual quantification and reporting apply. |
| Tailings | **8.6 Mm³** over the mine life | HDPE-lined TSF; Stage 1 (2.3 Mm³) lasts ~3.2 years, then raises in years 4 and 8 |
| Hazardous materials | NaCN 450 t/a, sulphuric acid 5,250 t/a, lime 1,600 t/a, SMBS 650 t/a, NaHS 235 t/a | OPEX consumables |
| Jobs | 1,100 at construction peak; 205 in operations | 82 host-community hires (40 %), 9 expatriate or senior-national roles; payroll US$ 9.0 M/a |
| Government revenue | **US$ 360 M** over the mine life | Royalty US$ 106 M + income tax US$ 253 M |
| Road freight | ~1,214 truck loads/a (~3 per day) | Concentrate and reagents at 30 t per load |
| Closure provision | US$ 31.8 M | Closure estimate (section 18), year after last production |

**Impact assessment:** significance = magnitude (1 negligible – 4 large) × receptor sensitivity (1 low – 3 high). Minor ≥ 3, moderate ≥ 6, major ≥ 8.

| Negative impacts | Major | Moderate | Minor | Negligible |
|---|---:|---:|---:|---:|
| Before mitigation | 8 | 8 | 4 | 0 |
| After mitigation | 0 | 6 | 10 | 4 |

- **Positive impacts (3):** employment and skills, local procurement, and government revenue.
- **Still moderate after mitigation:** E-05 groundwater - abstraction, E-10 hazardous materials & cyanide, E-12 tailings storage facility, S-04 land access, livelihoods & resettlement, S-05 community health, safety & security, S-06 labour & working conditions.
- **Key controls:**
  - International Cyanide Management Code certification.
  - SART cyanide recycle and SO₂/air detox to WAD CN < 50 mg/L.
  - A GISTM-conformant, HDPE-lined, underdrained TSF with eight monitoring bores.
  - Zero process discharge.
  - Pump-tested bore field with a make-good commitment to community water users.
  - Land access and livelihood restoration to IFC PS5.
  - A closed FIFO camp with local-hire targets.

**Key assumptions (yellow in the workbook):** grid emission factor 0.45 t CO2e/MWh, the climate on the `Water Balance` sheet (650 mm rain, 2350 mm pan evaporation a year) and construction peak 1,100 people. The mining-fleet diesel of 0.4 L/t moved is also assumed.

**Next steps for the ESIA (February 2027 to April 2028 in the schedule):**
- Two-season environmental baseline: climate, hydrology, hydrogeology with bore field pump tests, ecology and heritage.
- Social baseline and census.
- GISTM consequence classification of the TSF.
- Scope 3 GHG and a renewable-power option study.
- Host-country legal and permitting review.

---

## 17. Site water balance and water management plan

The water balance covers two things: a steady-state process water balance built from the design-basis slurry densities, and a monthly site balance driven by rainfall and evaporation through the TSF. It appears in two places:
- **Workbook:**
  - `Water Balance`: inputs, climate, the process stream table, the monthly balance and design checks. Everything is live formulas, linked to OPEX, the financial model and the 3D model. A check row closes to zero every month.
  - `Water Management`: objectives, infrastructure, water classes and routing, design criteria (linked), the TARP, monitoring and roles.
  - The E&S summary (section 16) now takes its water figures from here.
- **Drawing:** [`CIP-000-WM-001`](drawings/png/CIP-000-WM-001_water_balance.png).

**Process water (per operating hour):**

| Stream | m³/h |
|---|---:|
| Process water to grinding, classification and flotation (feed at 33 % solids) | 249 |
| Recycled internally: flotation-area thickener overflows and filtrate | 104 |
| Recycled internally: tails thickener overflow via SART | 53 |
| Returned from the TSF (decant + underdrain, annual average) | 69 |
| Raw water top-up to the process water tank | 22 |
| Raw water added directly (gland seal 18, reagents 6, elution 2) | 26 |
| Tailings slurry to the TSF (50 % solids) | 122 |

**Process water recycled: 82 %** (internal recycle plus TSF return, as a share of all water the plant uses). The SART overflow of 53 m³/h matches the ~50 m³/h in the design basis.

**Site balance (annual average, m³/h):**
- **Tailings water:** 111 m³/h goes to the TSF.
  - 43 is locked in the settled tailings.
  - 10 evaporates.
  - 1 seeps out.
  - 5 is gained from rainfall.
  - 63 comes back (56 %).
- **Raw water make-up:** **0.46 Mm³/a** (52 m³/h average, 0.46 m³/t milled).
  - It peaks in Sep at 61 m³/h.
  - The bore field is designed for 76 m³/h (× 1.25 margin; risk INF-02).

**Monthly balance** (assumed semi-arid climate with summer rainfall; replace with site data):

| | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug | Sep | Oct | Nov | Dec |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Rainfall (mm) | 135 | 120 | 95 | 40 | 10 | 3 | 2 | 3 | 10 | 35 | 80 | 117 |
| Pan evaporation (mm) | 210 | 180 | 185 | 170 | 165 | 145 | 155 | 190 | 230 | 260 | 240 | 220 |
| Raw water make-up (m³/h) | 42 | 42 | 45 | 54 | 57 | 57 | 57 | 59 | 61 | 59 | 50 | 45 |
| TSF return (m³/h) | 70 | 70 | 67 | 63 | 60 | 60 | 60 | 58 | 56 | 58 | 63 | 68 |

No month has a surplus: the site is in water deficit all year. The TSF only has to store storm water, not wet-season accumulation.

**Design checks:**
- **TSF minimum operating freeboard: 0.73 m.** This is the 1-in-100-year 72-hour storm (230 mm, 35,696 m³ on the basin) plus a 0.5 m wave allowance.
- **Plant stormwater event pond: 5,419 m³** (1-in-100-year 24-hour runoff from the 4.2 ha plant terrace). It is proposed at ~6,000 m³ and is not yet in the 3D model or CAPEX.
- **Residence times:**
  - Raw water tank: 7.4 h at peak demand.
  - Process water tank: 109 min.
  - Return water pond: 43 h.
  - Decant barge: 23 % utilised at peak return.
- **TSF rate of rise: 4.7 m/a on the Stage 1 footprint.** This is high; 2–3 m/a is more usual. Enlarge the TSF footprint at the PFS, which also reduces the cover-area uncertainty in the closure plan.

**Water management plan:**
- **Objectives:**
  - Secure supply within the abstraction licence.
  - At least 80 % recycling.
  - Zero process discharge.
  - Separate clean and dirty water.
  - Store storm events safely.
  - Protect groundwater.
  - Safe drinking water and sewage treatment.
- **Water classes:** raw, potable, process (contains cyanide), contact runoff, clean runoff and treated sewage, each with its own routing.
  - Process water and contact water are never released.
  - Clean runoff is diverted around the plant and TSF through sediment ponds.
- **Proposed additions** (not yet in the model or CAPEX): plant stormwater event pond, clean-water diversion drains, sediment ponds.
- **Trigger action response plan (green / amber / red)** covering:
  - TSF pond volume and freeboard
  - raw water supply
  - extreme rainfall forecasts
  - seepage and groundwater quality
  - cyanide in TSF water (WAD CN < 50 mg/L, ICMC)
- **Monitoring:**
  - flow meters on every major stream, with a monthly balance reconciliation
  - storage levels and TSF pond survey
  - a weather station for rainfall and evaporation
  - water quality (see the E&S monitoring programme)
  - an annual update of the balance with measured data

---

## 18. Closure and rehabilitation plan

This is a conceptual closure plan. It follows ICMM Integrated Mine Closure good practice, IFC PS1 and the EHS Mining Guidelines, and GISTM for the tailings facility. It appears in two places:
- **Workbook:**
  - `Closure Estimate`: the bottom-up closure cost. Quantities are live links to the model MTO, the CAPEX equipment cost, the E&S land table and the OPEX labour sheet. Its total feeds the closure line of `Financial Inputs`.
  - `Closure Plan`: vision, objectives and completion criteria, the closure schedule, financial assurance, reviews and relinquishment.
- **Drawing:** [`CIP-000-CL-001`](drawings/png/CIP-000-CL-001_closure_plan.png).

**Closure vision:** a safe, stable, non-polluting site that supports native vegetation and grazing and needs no long-term active care. The land use is agreed with the community and the regulator. Useful infrastructure goes to a new owner where one accepts it.

**Closure cost** (undiscounted, US$ Q4-2026, −30 % / +50 %):

| Domain | US$ M | Main items |
|---|---:|---|
| A Decommissioning & demolition | 6.7 | Remove equipment (2.4); decontaminate 13,433 m³ of cyanide and acid tanks; demolish tanks, steel, buildings and concrete; electrical; contaminated soil |
| B Tailings storage facility & water | 5.4 | Cover 15.5 ha (0.3 m capillary break + 0.7 m growth medium); 10.2 ha of slopes; PMF closure spillway; passive seepage-treatment wetland for 5 years |
| C Land rehabilitation | 1.2 | Rip, topsoil and seed the plant, camp, roads and airstrip; cap the landfill; 3 years of maintenance on 70 ha |
| D Post-closure monitoring & maintenance | 4.6 | 5 active + 5 passive years of monitoring; care and maintenance |
| E Social transition | 3.9 | Severance (3 months, 2.3); retraining; 2-year community programme |
| Direct cost | 21.8 | |
| Owner's team, engineering, EPCM (12 %) | 2.6 | |
| Contingency (30 %) | 7.3 | |
| **Total closure cost** | **31.8** | Range US$ 22–48 M |

- **Not credited:** salvage (~US$ 4.9 M).
- **Paid from the operating budget:** progressive rehabilitation of 14 ha of construction-disturbed land in production years 1–3 (US$ 0.25 M).
- **Effect on the financial model:** the estimate replaces the US$ 20 M placeholder.
  - After-tax NPV8 moved from US$ 150.9 M to US$ 147.2 M, and the IRR from 13.9 % to 13.8 %. After the Rev C elution changes it was US$ 146.6 M, after the Rev D SART changes US$ 146.4 M, and after the Rev E oxide Cu changes it is **US$ 144.7 M** and **13.7 %**.
  - The whole cost is spent in year 13 (2043), which is conservative for the monitoring years.
  - The Python IRR now brackets from 0 % because the final cash flow is negative. Excel's IRR is unchanged.

**Closure schedule:**

| Phase | Years | Activities |
|---|---|---|
| Conceptual closure plan (in the ESIA) | 2027–2028 | Closure vision, objectives, conceptual cost; stakeholder input |
| Progressive rehabilitation - construction areas | 2031–2033 | Laydown, borrow pits and construction camp rehabilitated |
| Progressive revegetation - TSF outer slopes | 2034–2042 | After each raise (years 4 and 8) |
| Closure plan updates (every 3 years) | 2031–2037 | Cost and criteria refined; trials of cover and revegetation |
| Detailed closure plan & engineering | 2038–2041 | Final landform, cover design, demolition plan; regulator approval |
| Workforce & community transition | 2041–2043 | Retrenchment plan, retraining, supplier and community programmes |
| Decommissioning & demolition | 2043 | Decontaminate, remove equipment, demolish, remediate soils |
| TSF closure & site rehabilitation | 2043–2044 | Dewater, cover, spillway; rip, topsoil and revegetate |
| Active post-closure monitoring & care | 2044–2048 | Monitoring, maintenance, seepage treatment |
| Passive post-closure monitoring | 2049–2053 | Reduced monitoring until criteria are met |
| Relinquishment | 2053 | Regulator sign-off; lease surrendered |

**Financial assurance:** a bond or bank guarantee for the undiscounted closure cost.
- Required share: 25 % at first gold (2031), rising to 100 % (US$ 31.8 M) by production year 6.
- It is held until relinquishment. Signed-off progressive rehabilitation can be deducted.

**Completion criteria (summary):**
- Structures removed to 0.5 m below grade, with soils within the agreed criteria.
- TSF static factor of safety ≥ 1.5, a spillway that passes the PMF, cover in place and no ponded water. A GISTM closure review is required.
- Seepage and groundwater within the agreed criteria at the compliance points for 3 consecutive years.
- Vegetation within agreed ranges of local analogue sites, with erosion stable after two wet seasons.
- Infrastructure either transferred by a signed agreement or removed.
- Severance and the social programmes delivered.
- Regulator sign-off before relinquishment, targeted for 2053.

**Opportunities:**
- Transfer the airstrip, camp and access road to government or the community.
- Use waste rock from the mine as the capillary break.
- Start cover and revegetation trials on the TSF slopes from year 4 (risk CLO-01).

**Next steps for the PFS:**
- Final TSF design for the 8.6 Mm³ life-of-mine storage, which may change the cover area.
- Agree land use with stakeholders.
- Confirm the host-country rules for financial assurance and severance.

---

## 19. Regenerating everything

Toolchain: FreeCAD 1.1 (macOS build), its bundled Python with matplotlib, numpy and Pillow, and `pdfunite` (poppler) to merge the set. Run all commands from this folder.

```bash
# 1. 3D model + renders + STEP + equipment list (GUI batch run, ~15 min; FreeCAD closes itself)
CIP_OUT="$PWD" CIP_BATCH=1 /Applications/FreeCAD.app/Contents/MacOS/FreeCAD cip_au_cu_plant.py
```

```bash
# 1a. model only, headless (no colours / renders), for quick checks
CIP_OUT=/tmp/cip_test /Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd cip_au_cu_plant.py
```

```bash
# 2. process flow diagrams + single line diagram (~1 min)
/Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_pfds.py
```

```bash
# 3. general arrangement drawings from the model (~5 min; one FreeCAD process per sheet)
drawings/tools/run_ga.sh
```

```bash
# 3a. dimensioned arrangements + component details: crushing, grinding, flotation, leach-CIP, elution-gold room, SART, oxide Cu SX-EW (~1 min per sheet)
drawings/tools/run_crusher.sh
```

```bash
drawings/tools/run_grinding.sh
```

```bash
drawings/tools/run_flotation.sh
```

```bash
drawings/tools/run_leach.sh
```

```bash
drawings/tools/run_elution.sh
```

```bash
drawings/tools/run_sart.sh
```

```bash
drawings/tools/run_oxide.sh
```

```bash
# 4. cover sheet / drawing register + combined drawing-set PDF
/Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_register.py
```

```bash
# 5. capital cost estimate: model quantities, then the workbook (python3 with openpyxl)
/Applications/FreeCAD.app/Contents/Resources/bin/freecadcmd cost/mto_extract.py
```

```bash
python3 cost/make_cost_estimate.py
```

Open the workbook in Excel once after step 5; it recalculates on open.

```bash
# 6. schedule, project economics, risk register, E&S, water and closure sheets, then rebuild the cover/register and the combined drawing-set PDF
/Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_schedule.py
```

```bash
/Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_economics.py
```

```bash
/Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_risks.py
```

```bash
/Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_esia.py
```

```bash
/Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_water.py
```

```bash
/Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_closure.py
```

```bash
/Applications/FreeCAD.app/Contents/Resources/bin/python drawings/tools/make_register.py
```

Notes:

- In the GUI, *Macro → Execute macro… → cip_au_cu_plant.py* builds the model interactively with colours and labels.
- Coordinates and dimensions in the generator are in metres. Helpers such as `cyl`, `box`, `agitated_tank`, `thickener`, `tumbling_mill`, `conveyor` and `rack` build the equipment.
- `make_ga.py` trims site-wide compounds (e-house steel, footings, hydrants) to each view before hidden-line removal. This keeps TechDraw's HLR fast and stable. `run_ga.sh` retries a sheet that crashes HLR first with a 0.03° view tilt, then with per-group projection.
- To rebuild single sheets: `make_pfds.py CIP-200-PF-001` or `run_ga.sh CIP-300-GA-001`.

---

## 20. Assumptions and limitations

- **Concept level.** Sizes, flows and the stream tables are indicative, from typical design ratios. They are not a metallurgical test-work balance. Reagent consumptions and copper / gold recoveries must be confirmed by test work.
- **No open pit in scope.** ROM ore arrives by haul truck at the ROM pad.
- **Compressed site.** The TSF is drawn ~110 m south of the plant, where it would normally sit 1–5 km away. The bore field and grid connection are shown only as line routes.
- **Not modelled:** detailed piping (only main process, reagent and service lines), instrumentation, cable trays inside areas, drainage, and civil earthworks other than the TSF and ROM pad. Structural members are representative, not designed.
- **Drawings.** Process and electrical drawings are diagrams (NTS). GA views are generated directly from the 3D model, so they are exactly as accurate as the model. Protection, metering and LV distribution are not shown on the SLD.
- **E&S summary.** This is a desktop scoping assessment. There is no site baseline yet, and the climate, hydrology, ecology and communities are unknown, so receptor sensitivities are provisional. Because the site is compressed, the land footprint excludes the open pit, waste dumps, haul road, bore field and line corridors.
- **Water.** The climate and design storms are assumed (semi-arid, summer rainfall); the water balance must be rebuilt with site climate, hydrology and pump-test data. Potable and service water is treated as consumed, and STP effluent is not credited.
- **Closure.** The closure estimate is conceptual (−30 % / +50 %). The final TSF is assumed to sit on the Stage 1 footprint, the post-closure land use is not yet agreed, and salvage is not credited.
- **Standards.** Drawings follow ISO 5457 / 7200 sheet conventions and simplified ISO 10628 PFD symbols. Electrical symbols are simplified IEC 60617.

---

## 21. Revision history

| Rev | Date | Description |
|---|---|---|
| U | 2026-12-13 | **Oxide Cu open points closed** (fixed in the 3D model at the user's request): acid storage bund enlarged to 9 600 × 9 400 × 1 500 with sump 250-SP-001; SX sump 260-SP-001, buried drain L-260-13 and lined emergency pond 260-PD-001; AR-AFFF foam deluge 260-FF-001 over the settlers; crane entry corrected to a 14.8 m span. Correction: the SX area already had a 900 mm site bund, which the first-issue drawings omitted; the revised drawings show the site bunds. Model rebuilt (1,100 objects), no new clashes, renders refreshed. CAPEX US$ 429.5 M (+1.8), NPV8 US$ 144.7 M (−1.7), IRR 13.7 %. Revised: register, workbook, CIP-000-GA-001, CIP-000-GA-002, CIP-250-GA-002, CIP-250-DE-001, CIP-250-DE-002, CIP-000-EC-001, CIP-000-CL-001 to Rev E; CIP-300-GA-001 (shows the foam skid and main), CIP-000-PS-001, CIP-000-RR-001, CIP-000-ES-001 to Rev D; CIP-250-GA-001 and CIP-950-GA-001 (shows the pond) to Rev C. |
| T | 2026-12-13 | Oxide Cu acid leach, CCD and SX-EW detail design added (first issue at Rev D): CIP-250-GA-002 dimensioned arrangement, plus CIP-250-DE-001 (acid leach, CCD, neutralisation, acid storage) and CIP-250-DE-002 (mixer-settlers, EW tankhouse, EW cell, electrolyte circuit). Three open points raised: acid storage bund capacity, SX containment and fire protection, tankhouse crane span. The set is now 55 pages. |
| S | 2026-12-13 | **SART open points closed** (fixed in the 3D model at the user's request): NaHS and sulphuric acid in separate 1 000 mm bunds with sumps 600-SP-001 / -002, deck opening and cake chute 600-CH-001 to bulk bags under the filter press, stair to the press platform; L-600-11 / -12 re-routed over the bund walls. Model rebuilt (1,093 objects), no new clashes, renders refreshed. CAPEX US$ 427.6 M (+0.3), NPV8 US$ 146.4 M (−0.3), IRR 13.8 %. Revised: register and workbook to Rev D; CIP-000-GA-001, CIP-000-GA-002, CIP-600-GA-002, CIP-600-DE-001, CIP-600-DE-002, CIP-000-EC-001, CIP-000-CL-001 to Rev D; CIP-300-GA-001 (its plan shows the SART reagent bunds), CIP-600-GA-001, CIP-000-PS-001, CIP-000-RR-001 and CIP-000-ES-001 to Rev C. |
| R | 2026-12-13 | SART detail design added (first issue at Rev C): CIP-600-GA-002 dimensioned arrangement, plus CIP-600-DE-001 (reactor train, Cu2S thickener and filter press, neutralisation row, typical reactor) and CIP-600-DE-002 (filter press, HCN scrubber, reagent bund, regenerated NaCN tank, pump, lime). Three open points raised: NaHS / acid bund segregation and capacity, filter cake discharge, filter press access. Section fills now leave the inside of hollow covered vessels empty. The set is now 52 pages. |
| Q | 2026-12-13 | **Rev C: elution open points closed** (fixed in the 3D model at the user's request). Segregated reagent bunds (HCl on its own, 1 000 mm; cold-cyanide Cu strip + caustic, 600 mm), BST/PET bund 11 500 × 8 500 × 1 000, three bund sumps 400-SP-001 to -003, switchback stair to EL +13.500 (36.9°), BST and PET raised to 6 500 (62.5 m³, ~6 bed volumes), five pipes re-routed (one clash removed). Model rebuilt (1,090 objects) and all renders refreshed. CAPEX US$ 427.3 M (+0.6), NPV8 US$ 146.6 M (−0.6), IRR 13.8 %. Reissued at Rev C: CIP-000-DR-001, CIP-000-GA-001, CIP-000-GA-002, CIP-400-GA-001, CIP-400-GA-002 (open points closed), CIP-400-DE-001 (new stair detail D1-C/D1-D, segregated bunds), CIP-000-EC-001, CIP-000-CL-001 and the cost workbook. All other documents are unchanged at Rev B. |
| P | 2026-12-13 | Elution and gold room detail design added (first issue at Rev B): CIP-400-GA-002 dimensioned arrangement, plus CIP-400-DE-001 (elution tower, strip solution circuit, reagent bund, carbon screen) and CIP-400-DE-002 (kiln, gold room, EW cell, smelting furnace, ILR EW cell). Four open points raised: reagent bund segregation and capacity, unbunded strip tanks, tower access, PET size. The set is now 49 pages. |
| O | 2026-12-13 | Leach and CIP detail design added (first issue at Rev B): CIP-300-GA-002 dimensioned arrangement, plus CIP-300-DE-001 (leach tanks, leach feed thickener, trash screen, lime and leach air) and CIP-300-DE-002 (CIP tank, interstage screen, cascade, stair tower, safety screen, tails thickener, detox). The set is now 46 pages. |
| N | 2026-12-13 | Cu flotation detail design added (first issue at Rev B): CIP-200-GA-002 dimensioned arrangement, plus CIP-200-DE-001 (sulphide circuit) and CIP-200-DE-002 (oxide circuit, thickener, filter and shed). The set is now 43 pages. |
| M | 2026-12-13 | **All documents revised to Rev B.** Client FAWAL ZAMBIA COMPANY LIMITED and contractor OXOAFRICA ZAMBIA COMPANY LIMITED appear on every drawing title block (with a Rev A / Rev B revision block), on every workbook sheet and in this README. SABC grinding detail design added: CIP-160-GA-002, CIP-160-DE-001 and CIP-160-DE-002, so the set is now 40 pages. Detail sections now cut multi-solid components solid by solid, which fixed missing mill shells and possible partial crusher cuts. |
| L | 2026-12-13 | Company name OXOAFRICA ZAMBIA COMPANY LIMITED added: a company band on every drawing title block (all 37 pages regenerated), the title row, print header and document properties of every workbook sheet, and this README. |
| K | 2026-12-13 | Primary crushing detail design added: dimensioned arrangement CIP-100-GA-002 (plan, true sections A-A / B-B, component schedule with model-measured sizes and levels, 3D view) and component details CIP-100-DE-001 / DE-002 (ROM bin, grizzly, VGF, jaw crusher, concrete, conveyor, building, dust collector, access, rock breaker, ROM pad). Set now 37 pages. |
| J | 2026-12-09 | Site water balance & water management plan added: process stream balance (82 % recycled), monthly climate-driven site balance (raw water 0.46 Mm³/a, bore field 76 m³/h), TSF freeboard 0.73 m, proposed event pond ~6,000 m³, TARP. The E&S water figures now link to it. Workbook sheets `Water Balance`, `Water Management`; drawing CIP-000-WM-001 (set now 34 pages). |
| I | 2026-12-09 | Closure & rehabilitation plan added: bottom-up closure estimate US$ 31.7 M (direct 21.8 M) from model quantities, objectives and completion criteria, schedule to relinquishment in 2053, financial assurance. Linked to the financial model in place of the US$ 20 M placeholder: NPV8 US$ 147.2 M, IRR 13.8 %. Workbook sheets `Closure Estimate`, `Closure Plan`; drawing CIP-000-CL-001 (set now 33 pages). |
| H | 2026-12-09 | Environmental & social impact summary added: quantified footprint (83 ha, 0.59 Mm³/a raw water, 34 kt CO2e/a), 23 impacts on IFC PS1-8 (8 major before, 0 after mitigation), ESMP, monitoring and permits. Workbook sheets `E&S Summary`, `E&S Impacts`, `E&S Management`; drawing CIP-000-ES-001 (set now 32 pages). |
| G | 2026-12-08 | Risk register added: 38 risks in 12 categories, 5 x 5 inherent and residual scoring, owners and actions, NPV links, Monte Carlo QRA (P80 US$ 48 M = 56 % of contingency; first-gold delay P80 7.3 months). Workbook sheets `Risk Summary` and `Risk Register`, drawing CIP-000-RR-001 (set now 31 pages). |
| F | 2026-12-08 | Project execution schedule added: workbook CPM + S-curve, drawing CIP-000-PS-001 (set now 30 pages). FID Dec 2028, first gold Jan 2031, nameplate Oct 2031. Capital phasing now schedule-linked (74/26 %): NPV8 US$ 151 M, IRR 13.9 %. |
| E | 2026-12-08 | Project economics sheet CIP-000-EC-001 added to the drawing set (29 pages). |
| D | 2026-12-08 | Financial model added: after-tax NPV8 US$ 161 M, IRR 14.8 %, payback 5.1 years (base-case assumptions). |
| C | 2026-12-08 | Operating cost estimate added: US$ 38.5 M/a, US$ 38.48/t milled, 205 employees. |
| B | 2026-12-08 | Capital cost estimate added: AACE Class 5, US$ 426.7 M (range 298.7–640.0). |
| A | 2026-12-08 | First issue for concept review. 3D model of all areas; design review / clash fixes; render upgrade; 10 PFDs + SLD; 16 GA drawings; README. |
