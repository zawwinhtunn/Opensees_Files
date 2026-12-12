import openseespy.opensees as ops

# Exact Elastic Material Properties from MIDAS *MATERIAL (Units: kN, m)
ELASTIC_MATERIALS = {
    1: {"name": "Mat 1 (Deck C40/50)", "E": 3.4525e7, "nu": 0.2, "gamma": 24.5},
    2: {"name": "Mat 2 (Pier C35/45)", "E": 3.3282e7, "nu": 0.2, "gamma": 24.5},
    3: {"name": "Pile_B25_Cracked",   "E": 1.5000e7, "nu": 0.2, "gamma": 24.5},
}

def get_elastic_material(mat_id):
    m = ELASTIC_MATERIALS.get(mat_id, ELASTIC_MATERIALS[1])
    E = m["E"]
    nu = m["nu"]
    G = E / (2.0 * (1.0 + nu))
    return E, G, nu, m["gamma"]

def build_fiber_materials():
    """Creates uniaxial nonlinear materials using exact MIDAS *FIBER-MATL values."""
    # Tag 101: Conc confined (Exact MIDAS Mander values: f'cc = 37500 kPa, eps_cc = 0.0054, eps_cu = 0.016)
    ops.uniaxialMaterial('Concrete01', 101, -37500.0, -0.0054, -28000.0, -0.016)
    
    # Tag 102: Conc_Unconfined (Exact MIDAS values: f'c = 28000 kPa, eps_c0 = 0.0020, eps_cu = 0.004)
    ops.uniaxialMaterial('Concrete01', 102, -28000.0, -0.0020, -5600.0, -0.004)
    
    # Tag 103: Steel_A500C (Exact MIDAS values: fy = 500000 kPa, Es = 2.0e8 kPa, b = 0.015)
    ops.uniaxialMaterial('Steel02', 103, 500000.0, 2.0e8, 0.015, 18.0, 0.925, 0.15)
