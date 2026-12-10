#!/usr/bin/env python3
"""
H2 Physics (9749 / 9478) PDF Extraction & Analytics Pipeline.
Reads all downloaded JC prelim and GCE A-Level PDFs from papers/manifest.json,
extracts text per paper (P1, P2, P3), segments questions, classifies them across
the 20 official H2 Physics syllabus topics, computes difficulty & closeness metrics
separately for Paper 1, Paper 2, and Paper 3, and outputs web/src/data/analytics.json.
"""
import concurrent.futures
import json
import math
import re
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import fitz  # PyMuPDF

BASE_DIR = Path("/Users/abc/Desktop/Study & School/H2_Physics")
PAPERS_DIR = BASE_DIR / "papers"
MANIFEST_PATH = PAPERS_DIR / "manifest.json"
OUT_JSON = BASE_DIR / "web" / "src" / "data" / "analytics.json"

SCHOOL_NAMES = {
    "A-Level": "GCE A-Level (SEAB / Cambridge)",
    "ACJC": "Anglo-Chinese Junior College",
    "ASRJC": "Anderson Serangoon Junior College",
    "CJC": "Catholic Junior College",
    "DHS": "Dunman High School",
    "EJC": "Eunoia Junior College",
    "HCI": "Hwa Chong Institution",
    "JPJC": "Jurong Pioneer Junior College",
    "MI": "Millennia Institute",
    "NJC": "National Junior College",
    "NYJC": "Nanyang Junior College",
    "RI": "Raffles Institution",
    "RVHS": "River Valley High School",
    "SAJC": "St. Andrew's Junior College",
    "TJC": "Temasek Junior College",
    "TMJC": "Tampines Meridian Junior College",
    "VJC": "Victoria Junior College",
    "YIJC": "Yishun Innova Junior College",
}

SCHOOL_ORDER = [
    "A-Level",
    "RI", "HCI", "NYJC", "VJC", "EJC", "NJC", "DHS", "RVHS",
    "TJC", "ACJC", "SAJC", "ASRJC", "CJC", "TMJC", "JPJC", "YIJC", "MI",
]

THEMES = [
    {"id": "mechanics", "name": "Measurement & Mechanics", "color": "#BE5A33"},
    {"id": "thermal", "name": "Thermal Physics", "color": "#B08A2E"},
    {"id": "waves", "name": "Oscillations & Waves", "color": "#5C8534"},
    {"id": "electricity", "name": "Electricity & Circuits", "color": "#1F7A9E"},
    {"id": "electromagnetism", "name": "Electromagnetism & AC", "color": "#44568C"},
    {"id": "modern", "name": "Modern Physics", "color": "#8A5BA6"},
]

# 20 Official H2 Physics Chapters (matching RI Chap 1 - Chap 20 in notes/)
TOPICS = [
    {"id": 1, "code": "T01", "name": "Measurement", "theme": "mechanics", "color": "#D97B54"},
    {"id": 2, "code": "T02", "name": "Kinematics", "theme": "mechanics", "color": "#C96640"},
    {"id": 3, "code": "T03", "name": "Dynamics", "theme": "mechanics", "color": "#BE5A33"},
    {"id": 4, "code": "T04", "name": "Forces", "theme": "mechanics", "color": "#A64B28"},
    {"id": 5, "code": "T05", "name": "Work, Energy & Power", "theme": "mechanics", "color": "#913F20"},
    {"id": 6, "code": "T06", "name": "Motion in a Circle", "theme": "mechanics", "color": "#7D351A"},
    {"id": 7, "code": "T07", "name": "Gravitational Field", "theme": "mechanics", "color": "#692B15"},
    {"id": 8, "code": "T08", "name": "Temperature & Ideal Gases", "theme": "thermal", "color": "#C99F38"},
    {"id": 9, "code": "T09", "name": "First Law of Thermodynamics", "theme": "thermal", "color": "#9C7922"},
    {"id": 10, "code": "T10", "name": "Oscillations", "theme": "waves", "color": "#74A146"},
    {"id": 11, "code": "T11", "name": "Wave Motion", "theme": "waves", "color": "#5C8534"},
    {"id": 12, "code": "T12", "name": "Superposition", "theme": "waves", "color": "#446624"},
    {"id": 13, "code": "T13", "name": "Electric Fields", "theme": "electricity", "color": "#3494BA"},
    {"id": 14, "code": "T14", "name": "Current of Electricity", "theme": "electricity", "color": "#1F7A9E"},
    {"id": 15, "code": "T15", "name": "D.C. Circuits", "theme": "electricity", "color": "#145D7A"},
    {"id": 16, "code": "T16", "name": "Electromagnetism", "theme": "electromagnetism", "color": "#5E71AB"},
    {"id": 17, "code": "T17", "name": "Electromagnetic Induction", "theme": "electromagnetism", "color": "#44568C"},
    {"id": 18, "code": "T18", "name": "Alternating Current", "theme": "electromagnetism", "color": "#303E6B"},
    {"id": 19, "code": "T19", "name": "Quantum Physics", "theme": "modern", "color": "#A372C2"},
    {"id": 20, "code": "T20", "name": "Nuclear Physics", "theme": "modern", "color": "#734691"},
]

TOPIC_BY_ID = {t["id"]: t for t in TOPICS}

# Weighted keyword/regex lexicon grounded in BOTH official SEAB H2 Physics syllabuses:
#   - Previous syllabus 9749 (syllabus/9749_y26_sy.pdf, 20 topics)
#   - Current syllabus  9478 (syllabus/9478_y26_sy.pdf, 20 topics, 2026+)
TOPIC_PATTERNS = {
    1: [
        (r"\b(?:systematic|random)\s+error", 6),
        (r"\b(?:percentage|fractional|absolute)\s+uncertainty", 6),
        (r"\buncertainty\b|\buncertainties\b", 4),
        (r"\bbase\s+units?\b|\bsi\s+base\b|\bhomogeneous\b|\bhomogeneity\b|\bderived\s+units?\b", 6),
        (r"\bprecision\b|\baccuracy\b|\baccurate\b|\bprecise\b", 4),
        (r"\bvernier\b|\bmicrometer\b|\bzero\s+error\b|\bparallax\b", 5),
        (r"\bscalar\b|\bvector\s+triangle\b|\bcoplanar\s+vectors?\b|\bresolve\s+into\b|\border\s+of\s+magnitude\b", 4),
        (r"\bestimate\s+the\s+(?:mass|volume|density|kinetic\s+energy|power|pressure|diameter|thickness)\b", 4),
        (r"\bunit\s+of\b.*\bkg\s*m\b|[Δ∆][a-zA-Z]\s*/\s*[a-zA-Z]\s*=|\b\d+(?:\.\d+)?\s*±\s*\d", 4),
    ],
    2: [
        (r"\bprojectile\b|\btrajectory\b|\bparabolic\b", 6),
        (r"\bfree\s+fall\b|\bterminal\s+velocity\b|\bair\s+resistance\b", 5),
        (r"\bdisplacement[- ]time\b|\bvelocity[- ]time\b|\bacceleration[- ]time\b|\bspeed[- ]time\b|\bv[- ]t\s+graph\b|\ba[- ]t\s+graph\b", 6),
        (r"\buniform(?:ly)?\s+accelerat(?:ed|ion)\b|\bdecelerat(?:ion|es|ing)\b|\brectilinear\b", 5),
        (r"\bhorizontal\s+(?:component|velocity)\b|\bvertical\s+(?:component|velocity)\b|\bthrown\s+(?:vertically|horizontally|upwards?|downwards?|at\s+an\s+angle)", 5),
        (r"\bkinematics?\b|\bstopping\s+distance\b|\bbraking\s+distance\b|\bthinking\s+distance\b", 5),
        (r"\binitial\s+velocity\b|\bfinal\s+velocity\b|\baverage\s+velocity\b|\baverage\s+speed\b|\bdistance\s+travelled\b", 3),
        (r"\bv\s*=\s*u\s*\+\s*at\b|\bs\s*=\s*ut\b|\bv\s*2\s*=\s*u\s*2\b", 4),
    ],
    3: [
        (r"\bconservation\s+of\s+(?:linear\s+)?momentum\b|\blinear\s+momentum\b", 6),
        (r"\b(?:perfectly\s+)?(?:elastic|inelastic)\s+collision\b|\bhead[- ]on\s+collision\b", 6),
        (r"\bimpulse\b|\brate\s+of\s+change\s+of\s+momentum\b|\bforce[- ]time\s+graph\b", 6),
        (r"\bnewton'?s\s+(?:first|second|third|1st|2nd|3rd)\s+law\b", 6),
        (r"\brelative\s+speed\s+of\s+approach\b|\brelative\s+speed\s+of\s+separation\b", 6),
        (r"\bcollid(?:e|es|ed|ing)\b|\bcollision\b|\bcoalesce\b|\brecoil\b", 4),
        (r"\bchange\s+in\s+momentum\b|\bF\s*(?:[−–\-]\s*f\s*)?=\s*ma\b", 4),
    ],
    4: [
        (r"\bhooke'?s\s+law\b|\bspring\s+constant\b|\belastic\s+limit\b|\byoung\s+modulus\b", 6),
        (r"\bupthrust\b|\barchimedes\b|\bbuoyancy\b|\bhydrostatic\s+pressure\b|\batmospheric\s+pressure\b|\bpressure\s+of\s+(?:mercury|water|liquid|fluid)\b", 6),
        (r"\bmoment\s+of\s+a\s+force\b|\bprinciple\s+of\s+moments\b|\btorque\b|\bcouple\b|\bpivot\b|\bfulcrum\b|\bhinge\b", 6),
        (r"\bcentre\s+of\s+gravity\b|\bcenter\s+of\s+gravity\b|\btranslational\s+equilibrium\b|\brotational\s+equilibrium\b|\bstatic\s+equilibrium\b", 6),
        (r"\bnormal\s+contact\s+force\b|\bfrictional\s+force\b|\bviscous\s+drag\b|\bdrag\s+force\b|\bclosed\s+vector\s+triangle\b", 5),
        (r"\binclined\s+plane\b|\binclined\s+at\b|\bpulley\b|\btension\s+in\b|\buniform\s+(?:rod|beam|plank|ladder)\b", 4),
        (r"\bclockwise\s+moment\b|\banticlockwise\s+moment\b|\bturning\s+effect\b|\bmg\s*(?:sin|cos|tan)\b|\b[ρ]\s*g\s*h\b", 5),
    ],
    5: [
        (r"\bwork\s+done\b|\bconservation\s+of\s+energy\b|\benergy\s+stores?\b", 5),
        (r"\b(?:gravitational|elastic)\s+potential\s+energy\b", 5),
        (r"\befficiency\b|\buseful\s+power\b|\binput\s+power\b|\boutput\s+power\b|\bmechanical\s+power\b", 5),
        (r"\bpower\s+(?:supplied|developed|required)\s+by\b|\bdriving\s+force\b|\bresistive\s+force\b", 4),
        (r"\bstrain\s+energy\b|\bwork[- ]energy\b|\bkinetic\s+energy\s+and\s+potential\s+energy\b", 5),
        (r"\bmechanical\s+energy\b|\bloss\s+in\s+(?:gravitational\s+)?potential\s+energy\b|\bgain\s+in\s+kinetic\s+energy\b|\bKE\s*=\s*\d|\bGPE\s*=\s*|\bP\s*=\s*Fv\b", 4),
    ],
    6: [
        (r"\bcentripetal\s+(?:force|acceleration)\b", 6),
        (r"\bangular\s+(?:velocity|speed|displacement)\b|\bradians?\s+per\s+second\b|\brad\s*s\s*[\-−–]?1\b", 6),
        (r"\buniform\s+circular\s+motion\b|\bvertical\s+circle\b|\bhorizontal\s+circle\b|\bconical\s+pendulum\b", 6),
        (r"\bbanked\s+(?:track|road|curve)\b|\bloop[- ](?:the|a)[- ]loop\b|\bcircular\s+(?:path|track|motion)\b", 5),
        (r"\bperiod\s+of\s+rotation\b|\brevolution\b|\brpm\b|\blatitude\b|\broller\s+coaster\b|\bm\s*v\s*2\s*/\s*r\b|\bm\s*r\s*ω\s*2\b", 4),
    ],
    7: [
        (r"\bgravitational\s+(?:field|potential|force|constant)\b|\bacceleration\s+of\s+free\s+fall\s+at\s+(?:the\s+)?surface\b", 6),
        (r"\bgeostationary\b|\bkepler\b|\bescape\s+(?:speed|velocity)\b", 6),
        (r"\bcircular\s+orbit\b|\borbit(?:al|ing|s)?\b|\bsatellite\b|\bplanet\b|\bmoon\b|\basteroid\b|\bbinary\s+star", 5),
        (r"\bnewton'?s\s+law\s+of\s+gravitation\b|\bapparent\s+weight\b|\bweightlessness\b", 6),
        (r"\bequipotential\s+surface\b|\buniversal\s+gravitational\b|\bG\s*M\s*[12]?\s*m\b|\bGM\s*/\s*[rR]\b|\bN\s*kg\s*[\-−–]1\b", 5),
        (r"\b(?:neptune|jupiter|mars|venus|saturn)\b.*\b(?:mass|radius|surface|orbit)\b", 6),
    ],
    8: [
        (r"\bideal\s+gas(?:es)?\b|\bkinetic\s+theory\b|\broot[- ]mean[- ]square\s+speed\b|\b(?:r\.?m\.?s\.?|rms)\s+speed\b", 6),
        (r"\bboltzmann\b|\bavogadro\b|\bmolar\s+gas\s+constant\b|\bnumber\s+of\s+moles\b|\bequation\s+of\s+state\b", 6),
        (r"\bthermodynamic\s+(?:scale|temperature)\b|\babsolute\s+zero\b|\bkelvin\b|\btriple\s+point\b", 5),
        (r"\bthermal\s+equilibrium\b|\bnet\s+heat\s+flow\b|\bboyle'?s\s+law\b|\bcharles'?s\s+law\b|\bmean[- ]square\s+speed\b|\btranslational\s+kinetic\s+energy\b", 5),
        (r"\bpressure\b.*\bvolume\b.*\btemperature\b|\bmonatomic\s+gas\b|\bgas\s+molecules?\b|\bp\s*V\s*=\s*(?:n\s*R\s*T|N\s*k\s*T)\b|\bpressure\s+gauge\b", 4),
    ],
    9: [
        (r"\bfirst\s+law\s+of\s+thermodynamics\b|\b1st\s+law\s+of\s+thermodynamics\b|\binternal\s+energy\b", 6),
        (r"\bspecific\s+heat\s+capacity\b|\bspecific\s+latent\s+heat\b|\blatent\s+heat\s+of\s+(?:fusion|vaporisation|vaporization)\b|\bheat\s+capacity\b", 6),
        (r"\bisothermal\b|\badiabatic\b|\bisobaric\b|\bisochoric\b|\bisovolumetric\b", 6),
        (r"\bp[- ]v\s+diagram\b|\bpressure[- ]volume\b|\bcyclic\s+process\b|\bheat\s+engine\b|\bthermodynamic\s+system", 6),
        (r"\bwork\s+done\s+(?:on|by)\s+(?:the\s+)?gas\b|\bcompressed\s+gas\b|\bexpanding\s+gas\b", 6),
        (r"\bthermal\s+energy\s+(?:supplied|transferred)\b|\bheating\s+of\s+the\s+gas\b|[Δ∆]U\s*=\s*Q\s*\+\s*W", 5),
    ],
    10: [
        (r"\bsimple\s+harmonic\s+motion\b|\bshm\b|\bs\.h\.m\.", 6),
        (r"\bdamp(?:ed|ing)\b|\bresonance\b|\bresonant\s+frequency\b|\bforced\s+oscillation", 6),
        (r"\boscillat(?:ion|ions|ing|es|or)\b|\bnatural\s+frequency\b|\brestoring\s+force\b|\bconstant\s+amplitude\b", 5),
        (r"\bsimple\s+pendulum\b|\bspring[- ]mass\b|\bmass[- ]spring\b|\bequilibrium\s+position\b", 5),
        (r"\bmaximum\s+(?:acceleration|speed|displacement)\b.*\bamplitude\b|\bangular\s+frequency\b", 4),
    ],
    11: [
        (r"\bprogressive\s+wave\b|\btransverse\s+wave\b|\blongitudinal\s+wave\b", 6),
        (r"\bpolaris(?:ation|ed|er|ing)\b|\bpolariz(?:ation|ed|er|ing)\b|\bmalus'?s\s+law\b|\bpolaroid\b", 6),
        (r"\bphase\s+difference\b|\bwavefront\b|\bintensity\s+(?:is\s+proportional|of\s+the\s+wave|received)\b|\bdoppler\s+effect\b", 5),
        (r"\belectromagnetic\s+(?:spectrum|wave)\b|\bmicrowaves?\b|\bultrasound\b|\bultrasonic\b|\bcompressions?\s+and\s+rarefactions?\b|\brarefaction\b|\btransverse\b|\blongitudinal\b", 4),
        (r"\bwavelength\b|\bwave\s+speed\b|\bcrest\b|\btrough\b|\bsound\s+waves?\b|\bv\s*=\s*f\s*[λ]\b", 3),
    ],
    12: [
        (r"\bstationary\s+wave\b|\bstanding\s+wave\b|\bantinode\b|\bnodes?\b", 6),
        (r"\bdiffraction\s+grating\b|\bsingle[- ]slit\b|\bdouble[- ]slit\b|\byoung'?s\s+double\b|\btwo[- ]source\s+interference\b", 6),
        (r"\brayleigh'?s?\s+criterion\b|\bresolv(?:e|ed|ing)\s+(?:two|just)\b|\bangular\s+separation\b", 6),
        (r"\bsuperposition\b|\binterfer(?:ence|e|ing)\b|\bfringe\s+separation\b|\bpath\s+difference\b|\bcoherent\b", 6),
        (r"\bovertone\b|\bfundamental\s+(?:frequency|mode)\b|\bopen\s+pipe\b|\bclosed\s+pipe\b|\bair\s+column\b", 6),
        (r"\bconstructive\b|\bdestructive\b|\bcentral\s+maximum\b|\b(?:first|second|third)[- ]order\b|\bbright\s+fringe", 5),
    ],
    13: [
        (r"\belectric\s+(?:field|potential|force)\b|\bcoulomb'?s\s+law\b", 6),
        (r"\bparallel\s+(?:metal\s+)?plates?\b|\buniform\s+electric\s+field\b|\bpoint\s+charge\b", 6),
        (r"\belectric\s+potential\s+energy\b|\bpotential\s+gradient\b|\bpermittivity\b", 6),
        (r"\bcharged\s+(?:particle|sphere|oil\s+drop|droplet)\b|\bmillikan\b|\belectrostatic\b", 5),
        (r"\bdeflect(?:ed|ion)\s+in\s+(?:an|the)\s+electric\b|\bv\s*m\s*[\-−–]1\b", 5),
        # 9478 Topic 14: Capacitance
        (r"\bcapacitance\b|\bcapacitor\b|\bparallel[- ]plate\s+capacitor\b|\bdielectric\b|\bfarad\b|\b[µμ]f\b", 6),
    ],
    14: [
        (r"\bdrift\s+velocity\b|\bcharge\s+carrier\b|\bnumber\s+density\b", 6),
        (r"\bresistivity\b|\bohm'?s\s+law\b|\bi[- ]v\s+characteristic\b|\bfilament\s+lamp\b|\bthermistor\b|\bsemiconductor\s+diode\b", 6),
        (r"\belectromotive\s+force\b|\bterminal\s+potential\s+difference\b|\binternal\s+resistance\b", 5),
        (r"\bpotential\s+difference\b|\belectric\s+current\b|\bkilowatt[- ]hour\b|\bohm\b|\bdischarge\s+current\b|\bV\s*=\s*I\s*R\b|\bresistance\b.*\b[ΩΩ]\b", 4),
    ],
    15: [
        (r"\bpotentiometer\b|\bpotential\s+divider\b|\bbalance\s+length\b|\bgalvanometer\b|\bnull\s+deflection\b", 6),
        (r"\bkirchhoff'?s\b|\bresistors?\s+in\s+(?:series|parallel)\b|\beffective\s+resistance\b|\btotal\s+resistance\b", 6),
        (r"\blight[- ]dependent\s+resistor\b|\bldr\b|\brheostat\b|\bvariable\s+resistor\b|\bammeter\b|\bvoltmeter\b", 5),
        (r"\bcircuit\s+diagram\b|\bclosed\s+switch\b|\bswitch\s+s\b|\bbridge\s+circuit\b|\bwheatstone\b", 5),
        # 9478 Topic 16: RC circuits with d.c. source
        (r"\brc\s+circuit\b|\btime\s+constant\b|\b(?:charging|discharging)\s+(?:a\s+|the\s+)?capacitor\b", 6),
    ],
    16: [
        (r"\bmagnetic\s+flux\s+density\b|\bflux\s+density\b|\btesla\b|\bmillitesla\b|\bcurrent\s+balance\b|\bfleming'?s\s+left\b", 6),
        (r"\bvelocity\s+selector\b|\bcrossed\s+(?:electric\s+and\s+)?magnetic\s+fields?\b|\bhall\s+(?:probe|voltage|effect)\b|\bcyclotron\b|\bmass\s+spectrometer\b", 6),
        (r"\bmagnetic\s+(?:field|force)\b|\bsolenoid\b|\bcurrent[- ]carrying\s+(?:wire|conductor|rod)\b", 5),
        (r"\blorentz\b|\bparallel\s+(?:wires|conductors)\b|\bforce\s+per\s+unit\s+length\b|\blong\s+straight\s+wire\b|\bflat\s+circular\s+coil\b", 5),
        (r"\b(?:into|out\s+of)\s+the\s+(?:page|plane)\b|\bdeflect(?:ed|ion)\s+in\s+(?:a|the)\s+magnetic\b|\bmagnetic\s+pole", 4),
    ],
    17: [
        (r"\bfaraday'?s\s+law\b|\blenz'?s\s+law\b|\belectromagnetic\s+induction\b", 6),
        (r"\bmagnetic\s+flux\s+linkage\b|\bflux\s+linkage\b|\bmagnetic\s+flux\b|\bweber\b|\binduced\s+(?:e\.?m\.?f\.?|current|voltage)\b", 6),
        (r"\beddy\s+current\b|\bsearch\s+coil\b|\brotating\s+coil\b|\b(?:a\.?c\.?\s+)?generator\b|\bdynamo\b|\bmagnetic\s+braking\b|\bslip\s+rings?\b", 6),
        (r"\bcutting\s+(?:of\s+)?magnetic\s+flux\b|\bfleming'?s\s+right\b|\brate\s+of\s+change\s+of\s+(?:magnetic\s+)?flux\b", 6),
        (r"\b(?:metal|conducting|copper)\s+(?:rod|bar|ring|disc|tube)\b.*\b(?:magnetic|magnet|rails?)\b|\bbar\s+magnet\b.*\bcoil\b", 5),
    ],
    18: [
        (r"\balternating\s+(?:current|voltage|supply|e\.?m\.?f\.?|power)\b|\ba\.?c\.?\s+(?:supply|voltage|current|power|mains)\b", 6),
        (r"\b(?:ideal\s+|power\s+)?transformer\b|\bprimary\s+coil\b|\bsecondary\s+coil\b|\bturns\s+ratio\b|\bstep[- ](?:up|down)\b|\blaminated\s+(?:iron\s+)?core\b", 6),
        (r"\brectifi(?:cation|er|ed)\b|\bhalf[- ]wave\b|\bfull[- ]wave\b|\bdiode\s+bridge\b|\bsmoothing\b|\bsingle\s+diode\b", 6),
        (r"\broot[- ]mean[- ]square\s+(?:current|voltage)\b|\b(?:r\.?m\.?s\.?|rms)\s+(?:current|voltage|value|e\.?m\.?f\.?)\b|\bpeak\s+(?:current|voltage|power)\b|\bmean\s+power\b", 6),
        (r"\bsinusoidal\s+(?:current|voltage|a\.?c\.?|supply)\b|\bcathode[- ]ray\s+oscilloscope\b|\bc\.?r\.?o\.?\b|\btime[- ]base\b|\btransmission\s+(?:cables?|lines?)\b", 5),
    ],
    19: [
        (r"\bphotoelectric\b|\bwork\s+function\b|\bstopping\s+potential\b|\bthreshold\s+(?:frequency|wavelength)\b|\bphotoelectron\b|\bphotocurrent\b", 6),
        (r"\bde\s+broglie\b|\bwave[- ]particle\s+duality\b|\belectron\s+diffraction\b|\bheisenberg\b|\buncertainty\s+principle\b", 6),
        (r"\bx[- ]ray\s+(?:spectrum|tube|photon)\b|\bbremsstrahlung\b|\bcharacteristic\s+(?:x[- ]ray|line|peak)\b|\bminimum\s+wavelength\b", 6),
        (r"\benergy\s+level\b|\bemission\s+(?:line\s+)?spectrum\b|\babsorption\s+(?:line\s+)?spectrum\b|\bground\s+state\b|\bexcited\s+state\b|\bionisation\s+energy\b", 6),
        (r"\bphoton\b|\bplanck'?s\s+constant\b|\bquantum\b|\bquanta\b|\beV\s*=\s*hf\b|\bhf\s*[−–\-]\s*[Φφ]\b|\bhc\s*/\s*[λ]\b", 5),
        # 9478 Topic 19: Wavefunctions & 1D potential well
        (r"\bwave\s*function\b|\bprobability\s+density\b|\b(?:infinite\s+)?potential\s+well\b|\bparticle\s+in\s+a\s+box\b|\bquantisation\s+of\s+energy\b", 6),
        (r"\belectron[- ]volt\b", 2),
    ],
    20: [
        (r"\bbinding\s+energy\b|\bmass\s+defect\b|\bmass[- ]energy\b|\brest[- ]mass\s+energy\b|\bnucleon\s+number\b|\bproton\s+number\b", 6),
        (r"\bradioactive\s+decay\b|\bhalf[- ]life\b|\bdecay\s+constant\b|\bactivity\b|\bbecquerel\b|\bcount\s+rate\b|\bbackground\s+radiation\b", 6),
        (r"\bnuclear\s+(?:fission|fusion|reaction|decay)\b|\balpha\s+(?:particle|decay|scattering)\b|\bbeta\s+(?:particle|decay)\b|\bgamma\s+(?:ray|radiation|photon)\b", 6),
        (r"\brutherford\b|\bgeiger[- ]m[uü]ller\b|\bisotope\b|\bnuclide\b|\bdaughter\s+nucleus\b|\bparent\s+nucleus\b|\bneutrino\b|\bpositron\b", 6),
        (r"\bnucleus\b|\bnuclei\b|\bnucleons?\b|\bu\s*=\s*1\.66", 4),
    ],
}

COMPILED_TOPIC_PATTERNS = {
    tid: [(re.compile(pat, re.IGNORECASE), w) for pat, w in pats]
    for tid, pats in TOPIC_PATTERNS.items()
}

# Higher-order cognitive & quantitative difficulty patterns
HIGHER_ORDER_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\bshow\s+that\b",
        r"\bdeduce\b",
        r"\bderive\b",
        r"\bexplain\s+why\b",
        r"\bstate\s+and\s+explain\b",
        r"\bsuggest\s+(?:why|how|one|two|a\s+reason)\b",
        r"\bhence\b",
        r"\bsketch\b",
        r"\bjustify\b",
        r"\bestimate\b",
        r"\bdetermine\s+whether\b",
        r"\bcompare\b",
        r"\bdiscuss\b",
        r"\bcomment\s+on\b",
        r"\bwhich\s+(?:statements?|combinations?)\s+(?:is|are)\s+correct\b",
    ]
]

SYMBOLIC_PATTERNS = [
    re.compile(p, re.IGNORECASE) for p in [
        r"\bratio\s+of\b",
        r"\bpercentage\s+(?:change|increase|decrease|error|uncertainty)\b",
        r"\bproportional\s+to\b",
        r"\bgradient\b|\barea\s+under\b",
        r"\b(?:sin|cos|tan|ln|log|exp)\b",
        r"[×x]\s*10\s*[\-−–]?\d+",
        r"[αβγδεθλμπρστωφΩΔ]",
        r"\b(?:minimum|maximum|limiting|critical)\s+(?:value|speed|angle|force|frequency|wavelength)\b",
    ]
]

PAPER_HEADER_RE = [
    ("P1", re.compile(r"(?:^|\n)\s*(?:H2\s+Physics[^\n]{0,40})?(?:paper\s*1\b|9749\s*/\s*0?1\b|9478\s*/\s*0?1\b)[^\n]{0,60}", re.IGNORECASE)),
    ("P2", re.compile(r"(?:^|\n)\s*(?:H2\s+Physics[^\n]{0,40})?(?:paper\s*2\b|9749\s*/\s*0?2\b|9478\s*/\s*0?2\b)[^\n]{0,60}", re.IGNORECASE)),
    ("P3", re.compile(r"(?:^|\n)\s*(?:H2\s+Physics[^\n]{0,40})?(?:paper\s*3\b|9749\s*/\s*0?3\b|9478\s*/\s*0?3\b)[^\n]{0,60}", re.IGNORECASE)),
]


def is_boilerplate_page(page_text: str, page_idx: int) -> bool:
    """Detect Cover, Data, and Formulae pages in H2 Physics exam papers so they
    are excluded before question segmentation and topic/difficulty scoring."""
    low = page_text.lower()
    # Data sheet (page 2 of standard SEAB / JC papers)
    if "speed of light in free space" in low and (
        "permittivity of free space" in low
        or "molar gas constant" in low
        or "avogadro constant" in low
        or "elementary charge" in low
    ):
        return True
    # Formulae sheet (page 3 of standard SEAB / JC papers — both 9749 and 9478 syllabuses)
    if (
        "uniformly accelerated motion" in low
        or "work done on/by a gas" in low
        or "hydrostatic pressure" in low
        or "capacitors in series" in low
        or "resistors in series" in low
    ) and (
        "mean translational kinetic energy" in low
        or "displacement of particle in" in low
        or "resistors in parallel" in low
        or "capacitors in parallel" in low
        or "alternating current/voltage" in low
        or "electric potential" in low
        or "radioactive decay" in low
    ):
        return True
    # Cover page (usually page 0/1)
    if page_idx <= 1 and (
        "read these instructions first" in low
        or "candidates answer on the question paper" in low
        or "candidates answer on the multiple choice answer sheet" in low
        or ("this document consists of" in low and "printed pages" in low and "(a)" not in low)
    ):
        return True
    # Blank page
    if "blank page" in low and len(page_text.strip()) < 250:
        return True
    return False


def strip_page_noise(page_text: str) -> str:
    """Remove recurring margin stamps, page headers/footers, and standalone page numbers."""
    lines = page_text.splitlines()
    out = []
    for ln in lines:
        s = ln.strip()
        if not s:
            continue
        low = s.lower()
        if any(skip in low for skip in [
            "do not write in this",
            "margin",
            "turn over",
            "blank page",
            "for examiner's use",
            "candidates answer on",
            "read these instructions first",
            "prepared by cjc",
            "copyright",
            "this document consists of",
        ]):
            continue
        out.append(s)
    # Drop standalone page number at the very top or very bottom of a page
    # (only if it's purely 1-2 digits and NOT immediately followed by "(a)" or "Essential")
    if len(out) >= 2 and re.fullmatch(r"\d{1,2}", out[0]):
        nxt = out[1].lower()
        if not (nxt.startswith("(a)") or nxt.startswith("essential") or nxt.startswith("section")):
            out = out[1:]
    if len(out) >= 2 and re.fullmatch(r"\d{1,2}", out[-1]):
        out = out[:-1]
    return "\n".join(out)


def extract_pdf_pages(pdf_path: Path):
    """Extract list of page texts from a PDF using PyMuPDF."""
    pages = []
    try:
        doc = fitz.open(str(pdf_path))
        for page in doc:
            txt = page.get_text("text") or ""
            pages.append(txt)
        doc.close()
    except Exception:
        return []
    return pages


def split_combined_pages(pages, declared_paper: str):
    """Split a combined PDF (P1-3, Combined, P1+P2, P2+P3) into per-paper text chunks."""
    if declared_paper in ("P1", "P2", "P3"):
        cleaned_pages = [
            strip_page_noise(p) for idx, p in enumerate(pages)
            if not is_boilerplate_page(p, idx)
        ]
        return {declared_paper: "\n".join(cleaned_pages)}

    # Clean boilerplate pages first (keep page boundaries)
    cleaned_pages = [
        strip_page_noise(p) for idx, p in enumerate(pages)
        if not is_boilerplate_page(p, idx)
    ]
    full_text = "\n".join(cleaned_pages)
    if not full_text.strip():
        return {}

    # Search full text for monotonic Paper 1 -> Paper 2 -> Paper 3 section headers
    # (handles mid-page transitions like CJC 2024/2025 A-Level solutions)
    anchors = {}
    search_from = 0
    for pcode, rx in PAPER_HEADER_RE:
        for m in rx.finditer(full_text, search_from):
            line = m.group(0).strip()
            # Reject passing narrative references like "from Paper 2 Q3"
            if len(line) > 85:
                continue
            if re.search(r"\b(?:from|in|see|refer\s+to|of)\s+paper\s*[123]\b", line, re.IGNORECASE):
                continue
            anchors[pcode] = m.start()
            search_from = m.end()
            break

    if len(anchors) >= 2:
        ordered = sorted(anchors.items(), key=lambda kv: kv[1])
        result = {}
        for i, (pcode, start) in enumerate(ordered):
            end = ordered[i + 1][1] if i + 1 < len(ordered) else len(full_text)
            chunk = full_text[start:end].strip()
            if len(chunk) >= 250:
                result[pcode] = chunk
        if result:
            return result

    # If a file labeled "Combined" actually declares ONLY ONE paper header (e.g. ASRJC 2023
    # Combined = Paper 1 only; HCI 2023 / MI 2024 / NJC 2025 Combined = Paper 3 only),
    # NEVER proportionally slice it across P1/P2/P3!
    if len(anchors) == 1:
        only_pcode = next(iter(anchors))
        return {only_pcode: full_text}

    # Fallback: only split proportionally if declared P1-3 with zero detectable paper headers
    n = len(cleaned_pages)
    if declared_paper == "P1-3" and n >= 6:
        i1 = max(1, int(n * 0.25))
        i2 = max(i1 + 1, int(n * 0.62))
        return {
            "P1": "\n".join(cleaned_pages[:i1]),
            "P2": "\n".join(cleaned_pages[i1:i2]),
            "P3": "\n".join(cleaned_pages[i2:]),
        }
    return {"P1": full_text}


def segment_questions(text: str, paper: str):
    """Segment extracted paper text into individual questions."""
    cleaned = text.strip()
    if len(cleaned) < 250:
        return []

    # Strip editorial study-guide commentary blocks present in CJC A-Level solution booklets
    # (Examiners' Report & Essential Questions prompts are not part of the exam paper itself)
    cleaned = re.sub(
        r"Examiners['’]\s*Report\s*:.*?(?=\n\s*(?:Question\s+|Q\s*)?\d{1,2}\s*(?:[\.\)]\s+|\s+[A-Z(])|\n\s*\([a-f]\)|\Z)",
        "\n",
        cleaned,
        flags=re.IGNORECASE | re.DOTALL,
    )
    cleaned = re.sub(
        r"Essential\s+Question\(s\)\s*:.*?(?=\bSolution\s*:|\n\s*\d{1,2}\s|\Z)",
        "",
        cleaned,
        flags=re.IGNORECASE | re.DOTALL,
    )

    max_q = 30 if paper == "P1" else 11
    paper_digit = paper[-1]
    # Match numbered question starts across all JC / A-Level QP & Mark Scheme conventions
    # (including 1.\nText, 1\nA\n..., 1\nD Units..., 1\na\n..., and ASRJC PYYQQ codes like 32401),
    # while rejecting math equations like "3 (3)(9.81)", "2 GM r", or "4 C1]".
    if paper == "P1":
        q_re = re.compile(
            r"(?:^|\n)[ \t]*(?:"
            r"(?:Question[ \t]+|Q[ \t]*)(\d{1,2})(?=[ \t]*[\.\)\(a\n]|[ \t]+[A-Za-z])"
            r"|(\d{1,2})(?:"
            r"[ \t]*[\.\)]\s+"
            r"|[ \t]+\([A-D]\)"
            r"|[ \t]+(?=[A-Z][a-z]+|A[ \t]+[a-z]|[A-D]\b[ \t]+[A-Z])"
            r"|(?=\n+[ \t]*(?:[A-Z][a-z]+|A[ \t]+[a-z]|\([A-D]\)|[A-D](?:[ \t]+(?=[A-Za-z])|[ \t]*\n)))"
            r")"
            r")"
        )
    else:
        q_re = re.compile(
            rf"(?:^|\n)[ \t]*(?:"
            rf"(?:Question[ \t]+|Q[ \t]*)(\d{{1,2}})(?=[ \t]*[\.\)\(a\n]|[ \t]+[A-Za-z])"
            rf"|{paper_digit}\d{{2}}(0[1-9]|1[01])(?=\s*\n[ \t]*a\b)"
            rf"|(\d{{1,2}})(?:"
            rf"[ \t]*[\.\)]\s+(?=[A-Z][a-z]+|A[ \t]+[a-z]|\(a\))"
            rf"|[ \t]*\(a\)|a(?:\b|[i\(])"
            rf"|[ \t]+(?=[A-Z][a-z]+|A[ \t]+[a-z])"
            rf"|(?=\n+[ \t]*(?:\(a\)|a(?:\s|$)|[A-Z][a-z]+|A[ \t]+[a-z]))"
            rf")"
            rf")"
        )
    matches = []
    for m in q_re.finditer(cleaned):
        qnum = int(next(g for g in m.groups() if g is not None))
        if 1 <= qnum <= max_q:
            matches.append((qnum, m.start()))

    # Build candidate monotonic sequences starting from each plausible Q1..Q2 anchor,
    # so an answer-key summary table at the top of a file doesn't hijack the sequence.
    best_seq = []
    best_score = -1.0

    start_indices = [
        idx for idx, (qnum, _) in enumerate(matches)
        if qnum <= 2
    ]
    if not start_indices and matches:
        start_indices = [0]

    min_avg_len = 80 if paper == "P1" else 220
    max_gap = 3500 if paper == "P1" else 12000

    for s_idx in start_indices[:20]:
        seq = []
        expected = matches[s_idx][0]
        for qnum, pos in matches[s_idx:]:
            if seq and (pos - seq[-1][1]) > max_gap:
                break
            if expected <= qnum <= min(expected + 3, max_q):
                # Avoid tiny table rows (< 35 chars between consecutive numbers)
                if seq and (pos - seq[-1][1]) < (35 if paper == "P1" else 120):
                    continue
                seq.append((qnum, pos))
                expected = qnum + 1
        if not seq:
            continue
        span_len = (seq[-1][1] - seq[0][1]) + min(1500, len(cleaned) - seq[-1][1])
        avg_len = span_len / len(seq)
        # Prefer sequences with more questions AND rich full-question text over terse Ans tables
        len_factor = min(1.35, avg_len / min_avg_len) if avg_len >= min_avg_len else 0.4
        quality = len(seq) * len_factor
        if quality > best_score:
            best_score = quality
            best_seq = seq

    questions = []
    if len(best_seq) >= (10 if paper == "P1" else 4):
        # Prevent the last question in a QP_Ans / Combined file from swallowing the appended
        # Answer Key / Mark Scheme section (which starts with End of Paper, Mark Scheme, or Q1).
        last_start = best_seq[-1][1]
        min_tail = 120 if paper == "P1" else 350
        tail_end = len(cleaned)
        end_marker_re = re.compile(
            r"(?:^|\n)[ \t]*(?:End\s+of\s+Paper|Mark\s+Scheme|Suggested\s+Solutions?|Answer\s+Key|Worked\s+Solutions?|Solutions?\s+to\s+Paper)\b",
            re.IGNORECASE,
        )
        m_end = end_marker_re.search(cleaned, last_start + min_tail)
        if m_end:
            tail_end = min(tail_end, m_end.start())
        for qnum, pos in matches:
            if pos >= last_start + min_tail and qnum <= 2:
                tail_end = min(tail_end, pos)
                break

        for i, (num, start) in enumerate(best_seq):
            end = best_seq[i + 1][1] if i + 1 < len(best_seq) else tail_end
            chunk = cleaned[start:end].strip()
            if len(chunk) >= (45 if paper == "P1" else 100):
                questions.append({"num": num, "text": chunk})
    else:
        # Fallback chunking by character length so every text-bearing paper contributes fairly
        target_n = 30 if paper == "P1" else (7 if paper == "P2" else 8)
        chunk_len = max(250, len(cleaned) // target_n)
        for i in range(0, len(cleaned), chunk_len):
            chunk = cleaned[i:i + chunk_len].strip()
            if len(chunk) >= 80:
                questions.append({"num": len(questions) + 1, "text": chunk})

    return questions


def classify_question(q_text: str, paper: str = "P2"):
    """Classify a single question into primary and secondary H2 Physics topics."""
    scores = {}
    for tid, pats in COMPILED_TOPIC_PATTERNS.items():
        s = 0
        for rx, weight in pats:
            hits = len(rx.findall(q_text))
            if hits:
                s += weight * min(hits, 3)
        if s > 0:
            scores[tid] = s

    if not scores:
        return None, []

    ranked = sorted(scores.items(), key=lambda kv: (-kv[1], kv[0]))
    primary_id, primary_score = ranked[0]
    min_score = 3 if paper == "P1" else 4
    if primary_score < min_score:
        return None, []

    secondaries = [
        tid for tid, sc in ranked[1:4]
        if sc >= 4 and sc >= primary_score * 0.45
    ]
    return primary_id, secondaries


def extract_question_difficulty_features(q_text: str, paper: str, is_cross_topic: bool):
    """Extract raw textual & structural difficulty features from a question."""
    words = len(re.findall(r"[A-Za-z0-9]+", q_text))
    higher_hits = sum(1 for rx in HIGHER_ORDER_PATTERNS if rx.search(q_text))
    sym_hits = sum(1 for rx in SYMBOLIC_PATTERNS if rx.search(q_text))
    subparts = len(re.findall(r"\([a-f]\)|\((?:i|ii|iii|iv)\)", q_text))
    marks = sum(int(m) for m in re.findall(r"\[(\d{1,2})\]", q_text))
    return {
        "words": min(words, 600),
        "higher_hits": min(higher_hits, 8),
        "sym_hits": min(sym_hits, 8),
        "subparts": min(subparts, 15),
        "marks": min(marks, 25),
        "cross_topic": 1.0 if is_cross_topic else 0.0,
    }


def process_manifest_item(item):
    """Worker function: extract and split text from one PDF."""
    pdf_path = PAPERS_DIR / item["rel_path"]
    if not pdf_path.exists():
        return None
    pages = extract_pdf_pages(pdf_path)
    total_chars = sum(len(p.strip()) for p in pages)
    if total_chars < 250:
        return {
            "item": item,
            "readable": False,
            "chars": total_chars,
            "splits": {},
        }
    splits = split_combined_pages(pages, item["paper"])
    return {
        "item": item,
        "readable": True,
        "chars": total_chars,
        "splits": splits,
    }


def cosine_sim(v1, v2):
    num = sum(a * b for a, b in zip(v1, v2))
    d1 = math.sqrt(sum(a * a for a in v1))
    d2 = math.sqrt(sum(b * b for b in v2))
    if d1 == 0 or d2 == 0:
        return 0.0
    return num / (d1 * d2)


def jensen_shannon_sim(p, q):
    """Jensen-Shannon similarity in [0, 1] (1 = identical distributions)."""
    sp = sum(p)
    sq = sum(q)
    if sp == 0 or sq == 0:
        return 0.0
    pn = [x / sp for x in p]
    qn = [x / sq for x in q]
    m = [0.5 * (a + b) for a, b in zip(pn, qn)]
    js = 0.0
    for a, b, c in zip(pn, qn, m):
        if a > 0 and c > 0:
            js += 0.5 * a * math.log2(a / c)
        if b > 0 and c > 0:
            js += 0.5 * b * math.log2(b / c)
    return max(0.0, min(1.0, 1.0 - math.sqrt(max(0.0, js))))


def classical_mds_2d(sim_matrix):
    """Compute 2D coordinates from an N x N similarity matrix (values in [0,1])
    using classical MDS with power iteration (zero external linear-algebra deps)."""
    n = len(sim_matrix)
    if n == 0:
        return []
    # Squared distance matrix D^2 where d = 1 - sim
    d2 = [[(1.0 - sim_matrix[i][j]) ** 2 for j in range(n)] for i in range(n)]
    row_means = [sum(row) / n for row in d2]
    total_mean = sum(row_means) / n
    # Double-centered Gram matrix B = -0.5 * J * D^2 * J
    B = [
        [-0.5 * (d2[i][j] - row_means[i] - row_means[j] + total_mean) for j in range(n)]
        for i in range(n)
    ]

    def mat_vec(M, v):
        return [sum(M[i][j] * v[j] for j in range(n)) for i in range(n)]

    def power_iter(M, seed_offset=1):
        v = [math.sin((i + 1) * 1.7 + seed_offset) + 0.1 for i in range(n)]
        for _ in range(80):
            w = mat_vec(M, v)
            norm = math.sqrt(sum(x * x for x in w))
            if norm < 1e-12:
                return 0.0, [0.0] * n
            v = [x / norm for x in w]
        w = mat_vec(M, v)
        eig = sum(v[i] * w[i] for i in range(n))
        return max(0.0, eig), v

    eig1, v1 = power_iter(B, seed_offset=1)
    # Deflate B
    B2 = [
        [B[i][j] - eig1 * v1[i] * v1[j] for j in range(n)]
        for i in range(n)
    ]
    eig2, v2 = power_iter(B2, seed_offset=3)

    coords = []
    s1 = math.sqrt(eig1)
    s2 = math.sqrt(eig2)
    for i in range(n):
        coords.append((v1[i] * s1, v2[i] * s2))

    # Normalize coordinates cleanly to [-1, 1] for plotting
    max_x = max((abs(c[0]) for c in coords), default=1.0) or 1.0
    max_y = max((abs(c[1]) for c in coords), default=1.0) or 1.0
    return [(round(c[0] / max_x, 4), round(c[1] / max_y, 4)) for c in coords]


def main():
    with open(MANIFEST_PATH) as f:
        manifest = json.load(f)

    ok_items = [m for m in manifest if m.get("status") == "ok"]
    print(f"Processing {len(ok_items)} downloaded PDFs...")

    extracted = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as ex:
        for res in ex.map(process_manifest_item, ok_items):
            if res is not None:
                extracted.append(res)

    readable_count = sum(1 for r in extracted if r["readable"])
    print(f"Readable text PDFs: {readable_count}/{len(extracted)}")

    # Organize into canonical (school, year, paper) slots, preferring QP over Ans
    # while keeping Ans text available if QP is missing or scanned.
    KIND_PRIORITY = {
        "QP": 5,
        "QP_Ans": 4,
        "Ans": 3,
        "Ans_RI": 2,
        "Ans_CJC": 2,
        "Ans_ASRJC": 1,
    }

    slots = defaultdict(list)
    for r in extracted:
        if not r["readable"]:
            continue
        it = r["item"]
        for pcode, txt in r["splits"].items():
            if pcode not in ("P1", "P2", "P3"):
                continue
            if len(txt.strip()) < 250:
                continue
            slots[(it["school"], it["year"], pcode)].append({
                "priority": KIND_PRIORITY.get(it["kind"], 1),
                "chars": len(txt),
                "kind": it["kind"],
                "rel_path": it["rel_path"],
                "title": it["title"],
                "text": txt,
            })

    # Choose best canonical document per (school, year, paper), AND also compute
    # empirical paired (Ans - QP) feature offsets from matched JC papers that have both!
    def analyze_text_chunk(txt: str, paper: str):
        questions = segment_questions(txt, paper)
        topic_counts = Counter()
        multi_topic_counts = Counter()
        feat_rows = []
        samples = []
        for q in questions:
            primary, secondaries = classify_question(q["text"], paper)
            if primary is None:
                continue
            topic_counts[primary] += 1
            multi_topic_counts[primary] += 1
            for s in secondaries:
                multi_topic_counts[s] += 1
            feats = extract_question_difficulty_features(
                q["text"], paper, is_cross_topic=len(secondaries) > 0
            )
            feat_rows.append(feats)
            if len(samples) < 3:
                snippet = re.sub(r"\s+", " ", q["text"])[:180].strip()
                samples.append({
                    "num": q["num"],
                    "topic_id": primary,
                    "topic_name": TOPIC_BY_ID[primary]["name"],
                    "cross_topics": [TOPIC_BY_ID[s]["name"] for s in secondaries],
                    "snippet": snippet,
                })
        if not feat_rows:
            return None
        n_q = len(feat_rows)
        return {
            "question_count": n_q,
            "topic_counts": dict(topic_counts),
            "multi_topic_counts": dict(multi_topic_counts),
            "raw_features": {
                "words": sum(r["words"] for r in feat_rows) / n_q,
                "higher_hits": sum(r["higher_hits"] for r in feat_rows) / n_q,
                "sym_hits": sum(r["sym_hits"] for r in feat_rows) / n_q,
                "subparts": sum(r["subparts"] for r in feat_rows) / n_q,
                "cross_topic": sum(r["cross_topic"] for r in feat_rows) / n_q,
            },
            "samples": samples,
        }

    def looks_like_ans_key(txt: str) -> bool:
        """Detect whether a text chunk is a worked solution / mark scheme rather than a QP."""
        head = txt[:4000]
        ms_hits = len(re.findall(r"\b(?:[MBAC][12]|ECF|OWTTE|Mark\s+scheme|Examiners['’]\s+Report|Suggested\s+Solutions?)\b", head))
        return ms_hits >= 4

    # First pass: estimate paired (Ans - QP) feature bias per paper from matched JC slots
    paired_deltas = {p: defaultdict(list) for p in ("P1", "P2", "P3")}
    paper_records = []
    total_questions = 0

    for (school, year, paper), candidates in sorted(slots.items()):
        analyzed = []
        for cand in candidates:
            c_res = analyze_text_chunk(cand["text"], paper)
            if c_res is not None:
                analyzed.append((cand, c_res))
        if not analyzed:
            continue

        min_healthy_q = 18 if paper == "P1" else 5

        def cand_rank(pair):
            cand, c_res = pair
            q_cnt = c_res["question_count"]
            is_qp = cand["kind"] == "QP" and not looks_like_ans_key(cand["text"])
            is_qp_ans = cand["kind"] == "QP_Ans"
            healthy = 1 if q_cnt >= min_healthy_q else 0
            # Prefer healthy QPs first, then healthy QP_Ans, then highest question coverage
            tier = 3 if (is_qp and healthy) else (2 if (is_qp_ans and healthy) else (1 if healthy else 0))
            return (tier, min(q_cnt, 30 if paper == "P1" else 10), cand["priority"], cand["chars"])

        analyzed.sort(key=cand_rank, reverse=True)
        best, res = analyzed[0]

        # If this slot has both a true QP and an Ans candidate, record the paired feature offset
        qp_pairs = [(c, r) for c, r in analyzed if c["kind"] == "QP" and not looks_like_ans_key(c["text"])]
        ans_pairs = [(c, r) for c, r in analyzed if c["kind"].startswith("Ans")]
        if qp_pairs and ans_pairs:
            qp_res = qp_pairs[0][1]
            ans_res = ans_pairs[0][1]
            for fk in qp_res["raw_features"]:
                paired_deltas[paper][fk].append(
                    ans_res["raw_features"][fk] - qp_res["raw_features"][fk]
                )

        total_questions += res["question_count"]
        is_ans = best["kind"].startswith("Ans") or (
            best["kind"] == "QP" and looks_like_ans_key(best["text"])
        )
        paper_records.append({
            "school": school,
            "year": year,
            "paper": paper,
            "rel_path": best["rel_path"],
            "kind": best["kind"],
            "is_ans_only": is_ans,
            "question_count": res["question_count"],
            "topic_counts": res["topic_counts"],
            "multi_topic_counts": res["multi_topic_counts"],
            "raw_features": res["raw_features"],
            "samples": res["samples"],
        })

    # Apply empirical paired (Ans - QP) de-biasing to Ans-only records so A-Level Ans
    # and JC QP papers are calibrated on the exact same feature scale.
    for paper in ("P1", "P2", "P3"):
        offsets = {
            fk: statistics.mean(vals) if vals else 0.0
            for fk, vals in paired_deltas[paper].items()
        }
        print(f"Paired (Ans - QP) bias correction for {paper} (n={len(paired_deltas[paper].get('words', []))}): "
              + ", ".join(f"{k}={v:+.2f}" for k, v in offsets.items()))
        for r in paper_records:
            if r["paper"] == paper and r["is_ans_only"]:
                for fk, bias in offsets.items():
                    r["raw_features"][fk] = max(0.0, r["raw_features"][fk] - bias)

    print(f"Canonical (school, year, paper) records: {len(paper_records)}, classified questions: {total_questions}")

    # Calibrate Difficulty Index (0-100) separately per paper (P1, P2, P3)
    # with A-Level mean anchored at 50.0
    for paper in ("P1", "P2", "P3"):
        recs = [r for r in paper_records if r["paper"] == paper]
        if not recs:
            continue
        feat_weights = (
            {"higher_hits": 0.30, "cross_topic": 0.25, "sym_hits": 0.25, "words": 0.20}
            if paper == "P1"
            else {"higher_hits": 0.30, "cross_topic": 0.25, "sym_hits": 0.20, "subparts": 0.15, "words": 0.10}
        )
        stats = {}
        for k in feat_weights:
            vals = [r["raw_features"][k] for r in recs]
            mean = statistics.mean(vals)
            stdev = statistics.pstdev(vals) or 1.0
            stats[k] = (mean, stdev)

        raw_z = []
        for r in recs:
            z = sum(
                w * ((r["raw_features"][k] - stats[k][0]) / stats[k][1])
                for k, w in feat_weights.items()
            )
            r["_z"] = z
            raw_z.append(z)

        alevel_zs = [r["_z"] for r in recs if r["school"] == "A-Level"]
        anchor_z = statistics.mean(alevel_zs) if alevel_zs else statistics.mean(raw_z)
        spread_z = statistics.pstdev(raw_z) or 1.0

        for r in recs:
            score = 50.0 + ((r["_z"] - anchor_z) / spread_z) * 12.0
            r["difficulty"] = round(max(18.0, min(92.0, score)), 1)

    # Aggregate per-school, per-paper distributions and metrics
    schools_data = {}
    for sc in SCHOOL_ORDER:
        sc_recs = [r for r in paper_records if r["school"] == sc]
        sc_pdfs = [m for m in ok_items if m["school"] == sc]
        years_present = sorted({r["year"] for r in sc_recs})

        papers_obj = {}
        for pcode in ("P1", "P2", "P3"):
            precs = [r for r in sc_recs if r["paper"] == pcode]
            overall_counts = Counter()
            overall_multi = Counter()
            by_year = {}
            diff_vals = []
            diff_by_year = {}
            feat_agg = defaultdict(list)
            sample_list = []

            for r in sorted(precs, key=lambda x: x["year"]):
                yr = str(r["year"])
                for tid_k, cnt in r["topic_counts"].items():
                    overall_counts[int(tid_k)] += cnt
                for tid_k, cnt in r["multi_topic_counts"].items():
                    overall_multi[int(tid_k)] += cnt
                diff_vals.append(r["difficulty"])
                diff_by_year[yr] = r["difficulty"]
                for fk, fv in r["raw_features"].items():
                    feat_agg[fk].append(fv)

                yr_total = sum(r["topic_counts"].values()) or 1
                yr_theme_counts = Counter()
                for tid_k, cnt in r["topic_counts"].items():
                    yr_theme_counts[TOPIC_BY_ID[int(tid_k)]["theme"]] += cnt

                by_year[yr] = {
                    "year": r["year"],
                    "question_count": r["question_count"],
                    "difficulty": r["difficulty"],
                    "rel_path": r["rel_path"],
                    "topics": {str(t["id"]): r["topic_counts"].get(t["id"], 0) for t in TOPICS},
                    "themes": {th["id"]: yr_theme_counts.get(th["id"], 0) for th in THEMES},
                    "total": yr_total,
                }
                if len(sample_list) < 4:
                    for s in r["samples"][:2]:
                        sample_list.append({**s, "year": r["year"]})

            total_q = sum(overall_counts.values())
            theme_counts = Counter()
            for tid, cnt in overall_counts.items():
                theme_counts[TOPIC_BY_ID[tid]["theme"]] += cnt

            topic_vec = [overall_counts.get(t["id"], 0) for t in TOPICS]
            topic_pcts = [
                round((c / total_q) * 100.0, 2) if total_q else 0.0
                for c in topic_vec
            ]

            papers_obj[pcode] = {
                "paper": pcode,
                "years_covered": sorted({r["year"] for r in precs}),
                "paper_count": len(precs),
                "question_count": total_q,
                "topic_counts": {str(t["id"]): overall_counts.get(t["id"], 0) for t in TOPICS},
                "topic_pcts": {str(t["id"]): topic_pcts[i] for i, t in enumerate(TOPICS)},
                "multi_topic_counts": {str(t["id"]): overall_multi.get(t["id"], 0) for t in TOPICS},
                "theme_counts": {th["id"]: theme_counts.get(th["id"], 0) for th in THEMES},
                "theme_pcts": {
                    th["id"]: round((theme_counts.get(th["id"], 0) / total_q) * 100.0, 2) if total_q else 0.0
                    for th in THEMES
                },
                "by_year": by_year,
                "difficulty": {
                    "mean": round(statistics.mean(diff_vals), 1) if diff_vals else None,
                    "min": round(min(diff_vals), 1) if diff_vals else None,
                    "max": round(max(diff_vals), 1) if diff_vals else None,
                    "by_year": diff_by_year,
                    "features": {
                        fk: round(statistics.mean(fv), 2) for fk, fv in feat_agg.items()
                    },
                },
                "samples": sample_list[:4],
                "_vec": topic_vec,
            }

        schools_data[sc] = {
            "code": sc,
            "name": SCHOOL_NAMES[sc],
            "is_alevel": sc == "A-Level",
            "pdf_count": len(sc_pdfs),
            "years_covered": years_present,
            "total_questions": sum(papers_obj[p]["question_count"] for p in ("P1", "P2", "P3")),
            "papers": papers_obj,
        }

    # Compute Closeness Metrics SEPARATELY for Paper 1, Paper 2, and Paper 3
    closeness_by_paper = {}
    for pcode in ("P1", "P2", "P3"):
        active_schools = [
            sc for sc in SCHOOL_ORDER
            if schools_data[sc]["papers"][pcode]["question_count"] > 0
        ]
        alevel_vec = schools_data["A-Level"]["papers"][pcode]["_vec"]
        alevel_diff = schools_data["A-Level"]["papers"][pcode]["difficulty"]["mean"] or 50.0

        rankings = []
        for sc in active_schools:
            pobj = schools_data[sc]["papers"][pcode]
            vec = pobj["_vec"]
            diff = pobj["difficulty"]["mean"] or 50.0
            cos_sim = cosine_sim(vec, alevel_vec) * 100.0
            js_sim = jensen_shannon_sim(vec, alevel_vec) * 100.0
            topic_sim = round(0.5 * cos_sim + 0.5 * js_sim, 1)
            diff_delta = round(diff - alevel_diff, 1)
            diff_closeness = round(100.0 * math.exp(-abs(diff_delta) / 18.0), 1)
            combined = round(0.5 * topic_sim + 0.5 * diff_closeness, 1)

            entry = {
                "school": sc,
                "name": SCHOOL_NAMES[sc],
                "is_alevel": sc == "A-Level",
                "question_count": pobj["question_count"],
                "years_count": len(pobj["years_covered"]),
                "difficulty": diff,
                "difficulty_delta": diff_delta,
                "difficulty_closeness": diff_closeness,
                "topic_similarity": topic_sim,
                "cosine_similarity": round(cos_sim, 1),
                "js_similarity": round(js_sim, 1),
                "combined_closeness": combined,
            }
            pobj["closeness_to_alevel"] = entry
            rankings.append(entry)

        # Pairwise school-to-school similarity matrix for this paper
        n = len(active_schools)
        sim_mat = [[1.0] * n for _ in range(n)]
        for i in range(n):
            si = active_schools[i]
            vi = schools_data[si]["papers"][pcode]["_vec"]
            di = schools_data[si]["papers"][pcode]["difficulty"]["mean"] or 50.0
            for j in range(i + 1, n):
                sj = active_schools[j]
                vj = schools_data[sj]["papers"][pcode]["_vec"]
                dj = schools_data[sj]["papers"][pcode]["difficulty"]["mean"] or 50.0
                t_sim = 0.5 * cosine_sim(vi, vj) + 0.5 * jensen_shannon_sim(vi, vj)
                d_sim = math.exp(-abs(di - dj) / 18.0)
                pair_sim = round(0.6 * t_sim + 0.4 * d_sim, 4)
                sim_mat[i][j] = pair_sim
                sim_mat[j][i] = pair_sim

        mds_coords = classical_mds_2d(sim_mat)
        mds_points = []
        for idx, sc in enumerate(active_schools):
            r_entry = next(r for r in rankings if r["school"] == sc)
            # Top 3 closest peer schools (excluding self)
            peers = sorted(
                [
                    {"school": active_schools[j], "similarity": round(sim_mat[idx][j] * 100.0, 1)}
                    for j in range(n) if j != idx
                ],
                key=lambda x: -x["similarity"],
            )[:3]
            mds_points.append({
                "school": sc,
                "name": SCHOOL_NAMES[sc],
                "is_alevel": sc == "A-Level",
                "x": mds_coords[idx][0],
                "y": mds_coords[idx][1],
                "difficulty": r_entry["difficulty"],
                "difficulty_delta": r_entry["difficulty_delta"],
                "topic_similarity": r_entry["topic_similarity"],
                "combined_closeness": r_entry["combined_closeness"],
                "nearest_peers": peers,
            })

        closeness_by_paper[pcode] = {
            "paper": pcode,
            "alevel_difficulty": alevel_diff,
            "schools": active_schools,
            "rankings": sorted(rankings, key=lambda x: (-x["combined_closeness"], x["school"])),
            "matrix": [[round(v * 100.0, 1) for v in row] for row in sim_mat],
            "mds_points": mds_points,
        }

    # Remove internal _vec before serializing
    for sc in schools_data.values():
        for pcode in ("P1", "P2", "P3"):
            sc["papers"][pcode].pop("_vec", None)

    output = {
        "meta": {
            "title": "The H2 Physics Archive",
            "syllabus": "9749 / 9478",
            "total_pdfs": len(ok_items),
            "readable_pdfs": readable_count,
            "canonical_papers": len(paper_records),
            "total_questions": total_questions,
            "jc_count": len(SCHOOL_ORDER) - 1,
            "years_jc": [2022, 2023, 2024, 2025, 2026],
            "years_alevel": [2021, 2022, 2023, 2024, 2025],
            "alevel_2026_note": (
                "Official 2026 GCE A-Level H2 Physics papers are copyright-restricted by SEAB/Cambridge "
                "and not yet publicly released in full; 2021–2025 A-Level solutions and 2022–2026 JC prelims "
                "(17 Singapore JCs) are indexed."
            ),
            "methodology": {
                "difficulty": (
                    "Composite difficulty index (0–100) calibrated separately per paper (P1, P2, P3) with "
                    "A-Level anchored at 50.0. Derived from higher-order cognitive verbs (show that, deduce, derive, "
                    "explain why, suggest, sketch, hence), cross-topic synthesis rate, symbolic/quantitative density, "
                    "and structural sub-part depth."
                ),
                "closeness": (
                    "Computed separately for Paper 1, Paper 2, and Paper 3. Topic Closeness averages Cosine "
                    "and Jensen-Shannon similarity across the 20 syllabus topics. Difficulty Closeness uses "
                    "exp(-|Δdifficulty|/18). Overall Closeness combines both 50/50. School-to-school proximity "
                    "uses 60% topic similarity + 40% difficulty proximity projected via Classical MDS."
                ),
            },
        },
        "themes": THEMES,
        "topics": TOPICS,
        "school_order": SCHOOL_ORDER,
        "schools": schools_data,
        "closeness_by_paper": closeness_by_paper,
    }

    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT_JSON, "w") as f:
        json.dump(output, f, indent=2)

    print(f"\nWrote {OUT_JSON} ({OUT_JSON.stat().st_size / 1024:.1f} KB)")
    for pcode in ("P1", "P2", "P3"):
        top3 = [r for r in closeness_by_paper[pcode]["rankings"] if not r["is_alevel"]][:3]
        hardest = sorted(
            [r for r in closeness_by_paper[pcode]["rankings"] if not r["is_alevel"]],
            key=lambda x: -x["difficulty"],
        )[:3]
        print(f"\n=== {pcode} SUMMARY ===")
        print("  Closest to A-Level:", [(r["school"], r["combined_closeness"], f"diff={r['difficulty']}") for r in top3])
        print("  Hardest JCs:       ", [(r["school"], r["difficulty"], f"Δ={r['difficulty_delta']:+.1f}") for r in hardest])


if __name__ == "__main__":
    main()
