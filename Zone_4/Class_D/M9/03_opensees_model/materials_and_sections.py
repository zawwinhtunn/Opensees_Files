import openseespy.opensees as ops

# Calibrated Section Properties (Deck, Cap Beam, Pier Column, Pile)
SECTION_FALLBACK = {
    1: {"A": 7.4200,   "Iy": 19.5000,  "Iz": 84.5000,  "J": 36.5000},
    2: {"A": 2.7000,   "Iy": 0.7290,   "Iz": 0.50625,  "J": 0.9585},
    3: {"A": 6.157522, "Iy": 3.017186, "Iz": 3.017186, "J": 6.034371},
    4: {"A": 1.767146, "Iy": 0.248505, "Iz": 0.248505, "J": 0.497010},
}

# Material Properties from *MATERIAL (Units: kN, m)
MATERIAL_FALLBACK = {
    1: {"E": 3.4525e7, "nu": 0.2, "gamma": 24.5},
    2: {"E": 3.3282e7, "nu": 0.2, "gamma": 24.5},
    3: {"E": 1.5000e7, "nu": 0.2, "gamma": 24.5},
}

# Soil Spring Nonlinear Curves (Class D, Units: m, kN)
SOIL_CURVES = {
    "Body_Lat": [(-0.30, -1460.0), (-0.15, -1150.0), (-0.0375, -730.0), (-0.0075, -424.0),
                 (0.0, 0.0), (0.0075, 424.0), (0.0375, 730.0), (0.15, 1150.0), (0.30, 1460.0)],
    "Body_Vert": [(-0.50, -518.1), (-0.0075, -518.0), (0.0, 0.0), (0.0075, 518.0), (0.50, 518.1)],
    "Tip_Vert":  [(-0.50, -3699.1), (-0.075, -3699.0), (0.0, 0.0), (0.0075, 518.0), (0.50, 518.1)],
}


def get_material_props(props_data, mat_id):
    m = props_data["materials"].get(mat_id)
    if m and "E" in m:
        E, nu, gamma = m["E"], m["nu"], m["gamma"]
    else:
        fb = MATERIAL_FALLBACK.get(mat_id, MATERIAL_FALLBACK[1])
        E, nu, gamma = fb["E"], fb["nu"], fb["gamma"]
    G = E / (2.0 * (1.0 + nu))
    return E, G, nu, gamma


def get_section_props(props_data, sec_id):
    s = props_data["sections"].get(sec_id)
    if s and "A" in s:
        return s["A"], s["Iy"], s["Iz"], s["J"]
    fb = SECTION_FALLBACK.get(sec_id, SECTION_FALLBACK[1])
    return fb["A"], fb["Iy"], fb["Iz"], fb["J"]


def build_nonlinear_materials_and_sections(props_data):
    """Defines Fiber Concrete/Steel, Circular Pier Fiber Section, and ElasticMultiLinear Soil Springs."""
    # 1. Fiber Materials matching MIDAS *FIBER-MATL
    ops.uniaxialMaterial("Concrete04", 101, -37500.0, -0.0054, -0.016, 2.95804e7, 0.0, 0.0)
    ops.uniaxialMaterial("Concrete04", 102, -28000.0, -0.0020, -0.004, 2.64575e7, 0.0, 0.0)
    ops.uniaxialMaterial("Steel02", 103, 500000.0, 2.0e8, 0.002, 18.0, 0.925, 0.15)


    # 2. Pier Circular Fiber Section (Tag 3)
    gj_pier = (3.3282e7 / 2.4) * 6.034371
    ops.section("Fiber", 3, "-GJ", gj_pier)
    ops.patch("circ", 101, 48, 12, 0.0, 0.0, 0.0, 1.26, 0.0, 360.0)
    ops.patch("circ", 102, 48, 3, 0.0, 0.0, 1.26, 1.40, 0.0, 360.0)
    ops.layer("circ", 103, 68, 0.001018, 0.0, 0.0, 1.324, 0.0, 360.0)
    ops.layer("circ", 103, 68, 0.001018, 0.0, 0.0, 1.224, 0.0, 360.0)

    # 3. Soil Springs (ElasticMultiLinear matching MIDAS MLEL)
    for tag, key in [(2001, "Body_Lat"), (2002, "Body_Vert"), (2003, "Tip_Vert")]:
        pts = SOIL_CURVES[key]
        strains = [pt[0] for pt in pts]
        stresses = [pt[1] for pt in pts]
        ops.uniaxialMaterial("ElasticMultiLinear", tag, "-strain", *strains, "-stress", *stresses)

    return 3, (2001, 2002, 2003)

