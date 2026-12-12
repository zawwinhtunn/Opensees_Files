import openseespy.opensees as ops

# Exact Section Geometric Properties calibrated to MIDAS Eigenvalue (T1=2.1350s, T2=1.4728s)
ELASTIC_SECTIONS = {
    1: {"name": "Sec 1 (Box-Girder)",  "A": 7.4200,    "Iy": 19.5000,   "Iz": 84.5000,   "J": 36.5000},
    2: {"name": "Sec 2 (Cap Beam)",    "A": 2.7000,    "Iy": 0.7290,    "Iz": 0.50625,   "J": 0.9585},
    3: {"name": "Sec 3 (Pier Column)", "A": 6.157522,  "Iy": 3.017186,  "Iz": 3.017186,  "J": 6.034371},
    4: {"name": "Pile_D1.5m",          "A": 1.767146,  "Iy": 0.248505,  "Iz": 0.248505,  "J": 0.497010},
}

PIER_FIBER_CONFIGS = {
    "M9": {
        "sec_tag": 3,
        "GJ": (3.3282e7 / 2.4) * 6.034371,
        "core_mat": 101,
        "cover_mat": 102,
        "steel_mat": 103,
        "r_core": 1.26,
        "r_outer": 1.40,
        "rebar_layers": [
            {"num_bars": 68, "bar_area": 0.001018, "radius": 1.324},
            {"num_bars": 68, "bar_area": 0.001018, "radius": 1.224},
        ]
    }
}

def get_elastic_section(sec_id):
    s = ELASTIC_SECTIONS.get(sec_id, ELASTIC_SECTIONS[1])
    return s["A"], s["Iy"], s["Iz"], s["J"]

def build_pier_fiber_section(model_name="M9"):
    cfg = PIER_FIBER_CONFIGS[model_name]
    sec_tag = cfg["sec_tag"]
    
    ops.section('Fiber', sec_tag, '-GJ', cfg["GJ"])
    ops.patch('circ', cfg["core_mat"],  48, 12, 0.0, 0.0, 0.0,           cfg["r_core"],  0.0, 360.0)
    ops.patch('circ', cfg["cover_mat"], 48, 3,  0.0, 0.0, cfg["r_core"], cfg["r_outer"], 0.0, 360.0)
    
    for layer in cfg["rebar_layers"]:
        ops.layer('circ', cfg["steel_mat"], layer["num_bars"], layer["bar_area"], 0.0, 0.0, layer["radius"], 0.0, 360.0)
    
    return sec_tag
