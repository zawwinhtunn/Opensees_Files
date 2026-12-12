import math
import openseespy.opensees as ops
from bridge_db.geometry_builder import build_bridge_from_mct

mct_file = r"D:\PhD\Opensees_Files\Zone_4\Class_D\M9\M9_3x100_EQX-Y.txt"
gravity_loads = build_bridge_from_mct(mct_file, model_name="M9", soil_class="Class_D")

# Static Gravity Analysis (SW + SDL)
ops.timeSeries('Linear', 1)
ops.pattern('Plain', 1, 1)
for nid, fz in gravity_loads.items():
    if abs(fz) > 0:
        ops.load(nid, 0.0, 0.0, fz, 0.0, 0.0, 0.0)

ops.constraints('Transformation')
ops.numberer('RCM')
ops.system('BandGeneral')
ops.test('NormDispIncr', 1e-6, 25)
ops.algorithm('Newton')
ops.integrator('LoadControl', 0.1)
ops.analysis('Static')
ops.analyze(10)
ops.loadConst('-time', 0.0)

# Eigenvalue Analysis
eigenvalues = ops.eigen(6)
print("\n--- EIGENVALUE PERIODS (OPENSEESPY vs MIDAS) ---")
for i, lam in enumerate(eigenvalues):
    T = 2.0 * math.pi / math.sqrt(lam)
    print(f"Mode {i+1}: T = {T:.4f} sec")
