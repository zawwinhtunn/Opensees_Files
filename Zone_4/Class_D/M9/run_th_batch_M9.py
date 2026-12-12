import os
import math
import numpy as np
import openseespy.opensees as ops
from bridge_db.geometry_builder import build_bridge_from_mct

ZONE = "Zone_4"
SOIL_CLASS = "Class_D"
MODEL_NAME = "M9"

mct_file = rf"D:\PhD\Opensees_Files\{ZONE}\{SOIL_CLASS}\{MODEL_NAME}\M9_3x100_EQX-Y.txt"
sgs_folder = rf"D:\PhD\Opensees_Files\02_scaled_sgs_all_zones\{ZONE}\{SOIL_CLASS}"
out_folder = rf"D:\PhD\Opensees_Files\{ZONE}\{SOIL_CLASS}\{MODEL_NAME}\Results_{MODEL_NAME}"
os.makedirs(out_folder, exist_ok=True)

def load_sgs_file(filepath):
    """Reads MIDAS .sgs file (supports time+accel 2 columns or single column accel)."""
    times, accels = [], []
    with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith(('*', ';', '#')):
                continue
            parts = s.replace(',', ' ').split()
            try:
                vals = [float(x) for x in parts]
                if len(vals) == 1:
                    accels.append(vals[0])
                elif len(vals) >= 2:
                    times.append(vals[0])
                    accels.append(vals[1])
            except ValueError:
                continue
    dt = (times[1] - times[0]) if len(times) >= 2 else 0.01
    return dt, accels

# Rayleigh Damping (5% at T1 & T2 from MIDAS)
T1_midas, T2_midas = 2.13503, 1.47276
w1, w2 = 2.0 * math.pi / T1_midas, 2.0 * math.pi / T2_midas
zeta = 0.05
alphaM = zeta * (2.0 * w1 * w2) / (w1 + w2)
betaK = zeta * 2.0 / (w1 + w2)

summary_rows = []

for eq_num in range(1, 12):
    fname = f"{eq_num}.sgs"
    th_label = f"THX_{eq_num:02d}"
    sgs_path = os.path.join(sgs_folder, fname)

    if not os.path.exists(sgs_path):
        print(f"[SKIP] File not found: {sgs_path}")
        continue

    dt, acc_list = load_sgs_file(sgs_path)
    if not acc_list:
        print(f"[SKIP] Empty data in {fname}")
        continue

    n_steps = int(round(40.0 / dt))
    print(f"\n>>> Running {th_label} | File: {fname} (dt={dt}s, pts={len(acc_list)}) ...")

    gravity_loads = build_bridge_from_mct(mct_file, model_name=MODEL_NAME, soil_class=SOIL_CLASS)

    # 1. Static Gravity Initial Load (SW + SDL)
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

    # 2. Rayleigh Damping
    ops.rayleigh(alphaM, 0.0, 0.0, betaK)

    # 3. Recorders (Node 1 Disp & Pier Base Elements 72, 81, 90, 99)
    disp_file = os.path.join(out_folder, f"Node1_Disp_{th_label}.out")
    force_file = os.path.join(out_folder, f"Piers_BaseForce_{th_label}.out")
    ops.recorder('Node', '-file', disp_file, '-time', '-node', 1, '-dof', 1, 2, 3, 'disp')
    ops.recorder('Element', '-file', force_file, '-time', '-ele', 72, 81, 90, 99, 'localForce')

    # 4. Time History Excitation (Direction X = 1, g = 9.806 m/s^2)
    ops.timeSeries('Path', 100 + eq_num, '-dt', dt, '-values', *acc_list, '-factor', 9.806)
    ops.pattern('UniformExcitation', 100 + eq_num, 1, '-accel', 100 + eq_num)

    ops.wipeAnalysis()
    ops.constraints('Transformation')
    ops.numberer('RCM')
    ops.system('BandGeneral')
    ops.test('NormDispIncr', 1e-5, 25)
    ops.algorithm('Newton')
    ops.integrator('Newmark', 0.5, 0.25)
    ops.analysis('Transient')

    ok = ops.analyze(n_steps, dt)
    ops.remove('recorders')

    # 5. Extract Peak Responses
    if os.path.exists(disp_file) and os.path.getsize(disp_file) > 0:
        d_data = np.loadtxt(disp_file)
        max_dx = np.max(np.abs(d_data[:, 1]))
        print(f"    [DONE] {th_label} ({fname}) | Status={ok} | Max Node 1 Disp X = {max_dx:.4f} m")
        summary_rows.append(f"{th_label},{fname},{max_dx:.6f}")

with open(os.path.join(out_folder, f"Summary_{MODEL_NAME}_{ZONE}_{SOIL_CLASS}.csv"), "w") as f:
    f.write("LoadCase,SGS_File,Max_Node1_DispX_m\n")
    f.write("\n".join(summary_rows))

print(f"\n=== ALL {len(summary_rows)} EARTHQUAKES COMPLETED! ===")
