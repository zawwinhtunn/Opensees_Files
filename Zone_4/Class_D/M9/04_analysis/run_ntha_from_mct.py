import os
import sys
import time
import math
import sqlite3
import importlib
import numpy as np
import openseespy.opensees as ops

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

mct_reader_mod = importlib.import_module("02_mct_parser.mct_reader")
geom_parser_mod = importlib.import_module("02_mct_parser.geometry_parser")
prop_parser_mod = importlib.import_module("02_mct_parser.property_parser")
lth_parser_mod = importlib.import_module("02_mct_parser.load_and_th_parser")
model_builder_mod = importlib.import_module("03_opensees_model.model_builder")

DB_PATH = r"D:\PhD\Excel_Results\02_Python_Processed_Outputs\PhD_NTHA_Master.db"
SELECTED_EQS = ["THX_004", "THX_005", "THX_006", "THX_009"]  # [] ထားပါက ၁၁ ခုလုံး Run မည်

def fmt_time(sec):
    m, s = divmod(int(round(sec)), 60)
    return f"{m:02d}m {s:02d}s"

def run_step_adaptive(dt_step):
    ok = ops.analyze(1, dt_step)
    if ok == 0:
        return 0
    for tol, alg in [(1e-3, "NewtonLineSearch"), (1e-3, "ModifiedNewton"), (5e-3, "Newton")]:
        ops.test("NormDispIncr", tol, 50)
        ops.algorithm(alg)
        ok = ops.analyze(1, dt_step)
        if ok == 0:
            ops.test("NormDispIncr", 1e-3, 30)
            ops.algorithm("Newton")
            return 0
    sub_dt = dt_step / 10.0
    for _ in range(10):
        ops.test("NormDispIncr", 5e-3, 50)
        ops.algorithm("NewtonLineSearch")
        if ops.analyze(1, sub_dt) != 0:
            return -1
    ops.test("NormDispIncr", 1e-3, 30)
    ops.algorithm("Newton")
    return 0

def estimate_all_runtimes(geom, props, lth, jobs):
    """Runs a quick 40-step benchmark to predict exact per-EQ and total runtime upfront."""
    t_b0 = time.time()
    grav_loads = model_builder_mod.build_opensees_model(geom, props, lth)

    ops.timeSeries("Linear", 1)
    ops.pattern("Plain", 1, 1)
    for nid, fz in grav_loads.items():
        if abs(fz) > 0.0:
            ops.load(nid, 0.0, 0.0, fz, 0.0, 0.0, 0.0)

    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test("NormDispIncr", 1e-6, 25)
    ops.algorithm("Newton")
    ops.integrator("LoadControl", 0.1)
    ops.analysis("Static")
    ops.analyze(10)
    ops.loadConst("-time", 0.0)

    j0 = jobs[0]
    tf0 = lth["tfunctions"][j0["func_x"]]
    dt_f0 = tf0["times"][1] - tf0["times"][0] if len(tf0["times"]) >= 2 else 0.02
    ops.timeSeries("Path", 101, "-dt", dt_f0, "-values", *tf0["values"], "-factor", tf0["mult"])
    ops.pattern("UniformExcitation", 101, 1, "-accel", 101)

    ops.wipeAnalysis()
    ops.constraints("Transformation")
    ops.numberer("RCM")
    ops.system("UmfPack")
    ops.test("NormDispIncr", 1e-3, 30)
    ops.algorithm("Newton")
    ops.integrator("Newmark", 0.5, 0.25)
    ops.analysis("Transient")

    t_dyn0 = time.time()
    bench_steps = 40
    ops.analyze(bench_steps, j0["dt_inc"])
    sec_per_step = (time.time() - t_dyn0) / bench_steps
    setup_overhead = (t_dyn0 - t_b0)

    print("\n=================================================================")
    print("  PRE-RUN TIME ESTIMATION SCHEDULE (á€„á€œá€»á€„á€ºá€¡á€žá€®á€¸á€žá€®á€¸ á€á€”á€·á€ºá€™á€¾á€”á€ºá€¸á€€á€¼á€¬á€á€»á€­á€”á€º)")
    print("=================================================================")
    total_est = 0.0
    for j in jobs:
        n_st = int(round(j["etime"] / j["dt_inc"]))
        est_sec = setup_overhead + (n_st * sec_per_step * 1.05)
        total_est += est_sec
        print(f"  {j['lc']} | Steps: {n_st:5d} (dt={j['dt_inc']}s) | á€á€”á€·á€ºá€™á€¾á€”á€ºá€¸á€€á€¼á€¬á€á€»á€­á€”á€º: {fmt_time(est_sec)} ({est_sec:5.1f}s)")
    print("-----------------------------------------------------------------")
    print(f"  TOTAL ESTIMATED TIME ({len(jobs)} Earthquakes) : {fmt_time(total_est)} (~{total_est/60.0:.1f} á€™á€­á€”á€…á€º)")
    print("=================================================================\n")
    return total_est
def main():
    mct_path = os.path.join(ROOT_DIR, "01_mct_input", "M9_3x100_EQX-Y.txt")
    out_dir = os.path.join(ROOT_DIR, "05_results")
    os.makedirs(out_dir, exist_ok=True)

    reader = mct_reader_mod.MCTReader(mct_path)
    geom = geom_parser_mod.parse_geometry(reader)
    props = prop_parser_mod.parse_properties(reader)
    lth = lth_parser_mod.parse_loads_and_time_history(reader)

    jobs = [j for j in lth["ground_acc"] if not SELECTED_EQS or j["lc"] in SELECTED_EQS]
    estimate_all_runtimes(geom, props, lth, jobs)

    conn = sqlite3.connect(DB_PATH)
    summary_rows = []
    t_batch_start = time.time()
    total_jobs = len(jobs)


    for idx, job in enumerate(jobs, start=1):
        lc_name = job["lc"]
        eq_db_name = lc_name.replace("THX_0", "THX_")
        tf = lth["tfunctions"][job["func_x"]]

        dt_file = tf["times"][1] - tf["times"][0] if len(tf["times"]) >= 2 else 0.02
        acc_vals = tf["values"]
        acc_factor = tf["mult"] * job["scale_x"]
        dt_inc = job["dt_inc"]
        n_steps = int(round(job["etime"] / dt_inc))

        t0 = time.time()
        print("=================================================================")
        print(f">>> [{idx}/{total_jobs}] Running {lc_name} | pts={len(acc_vals)}, dt={dt_inc}s")
        print("=================================================================")

        gravity_loads = model_builder_mod.build_opensees_model(geom, props, lth)

        ops.timeSeries("Linear", 1)
        ops.pattern("Plain", 1, 1)
        for nid, fz in gravity_loads.items():
            if abs(fz) > 0.0:
                ops.load(nid, 0.0, 0.0, fz, 0.0, 0.0, 0.0)

        ops.constraints("Transformation")
        ops.numberer("RCM")
        ops.system("UmfPack")
        ops.test("NormDispIncr", 1e-6, 25)
        ops.algorithm("Newton")
        ops.integrator("LoadControl", 0.1)
        ops.analysis("Static")
        ops.analyze(10)
        ops.loadConst("-time", 0.0)

        eigs = ops.eigen(2)
        T1_os = 2.0 * math.pi / math.sqrt(eigs[0])
        T2_os = 2.0 * math.pi / math.sqrt(eigs[1])
        print(f"    [EIGEN] T1 = {T1_os:.4f} s, T2 = {T2_os:.4f} s")

               # 5. Rayleigh Damping matching MIDAS *THLDCASE (5% modal damping without over-damping higher modes)
        zeta_1 = 0.075
        zeta_2 = 0.050

        w1 = 2.0 * np.pi / job["t1"]
        w2 = 2.0 * np.pi / job["t2"]
        alpha_m = 2.0 * zeta_1 * w1 * w2 / (w1 + w2)
        beta_k = 2.0 * zeta_2 / (w1 + w2)
        ops.rayleigh(alpha_m, 0.0, 0.0, beta_k)


        disp_file = os.path.join(out_dir, f"MCT_Node1_Disp_{eq_db_name}.out")
        force_file = os.path.join(out_dir, f"MCT_Piers_Force_{eq_db_name}.out")
        ops.recorder("Node", "-file", disp_file, "-time", "-dT", dt_inc, "-node", 1, "-dof", 1, 2, 3, "disp")
        ops.recorder("Element", "-file", force_file, "-time", "-dT", dt_inc, "-ele", 72, 81, 90, 99, "globalForce")

        ops.timeSeries("Path", 101, "-dt", dt_file, "-values", *acc_vals, "-factor", acc_factor)
        ops.pattern("UniformExcitation", 101, 1, "-accel", 101)

        ops.wipeAnalysis()
        ops.constraints("Transformation")
        ops.numberer("RCM")
        ops.system("UmfPack")
        ops.test("NormDispIncr", 1e-3, 30)
        ops.algorithm("Newton")
        ops.integrator("Newmark", 0.5, 0.25)
        ops.analysis("Transient")

        chunk = max(1, n_steps // 20)
        done = 0
        t_dyn = time.time()
        last_status = 0
        while done < n_steps:
            run_now = min(chunk, n_steps - done)
            for _ in range(run_now):
                st = run_step_adaptive(dt_inc)
                if st != 0:
                    last_status = st
            done += run_now
            el = time.time() - t_dyn
            eta = (el / done) * (n_steps - done)
            batch_el = time.time() - t_batch_start
            done_frac = ((idx - 1) + (done / n_steps)) / total_jobs
            tot_eta = (batch_el / done_frac) - batch_el if done_frac > 0 else 0.0
            sys.stdout.write(
                f"\r    [{idx}/{total_jobs}] {done/n_steps*100:5.1f}% | EQ ETA: {fmt_time(eta)} | Total ETA: {fmt_time(tot_eta)} | Status={last_status}   "
            )

            sys.stdout.flush()
        print()
        ops.remove("recorders")

        d_data = np.loadtxt(disp_file)
        f_data = np.loadtxt(force_file)

        os_disp = np.max(np.abs(d_data[:, 1])) * 1000.0
        os_vbx = np.max(np.abs(f_data[:, 1] + f_data[:, 13] + f_data[:, 25] + f_data[:, 37]))

        row = conn.execute(
            "SELECT Deck_Disp_mm, Vb_x_kN FROM ntha_records WHERE Type='SSI' AND Zone='Zone 4' AND Class='Class D' AND Model='M9' AND EQ_Name=?",
            (eq_db_name,),
        ).fetchone()
        m_disp, m_vbx = row[0], row[1]
        d_diff = ((os_disp - m_disp) / m_disp) * 100.0
        v_diff = ((os_vbx - m_vbx) / m_vbx) * 100.0

        
        eq_actual = time.time() - t0
        rem_total = ((time.time() - t_batch_start) / idx) * (total_jobs - idx)

    
    
    print(f"  [VERIFICATION {eq_db_name}] Actual: {fmt_time(eq_actual)} | Total Remaining ETA: {fmt_time(rem_total)}")
    print(f"  Deck Disp X : Midas = {m_disp:8.2f} mm | OpenSees = {os_disp:8.2f} mm | Diff = {d_diff:+.2f}%")
    print(f"  Base Shear  : Midas = {m_vbx:8.2f} kN | OpenSees = {os_vbx:8.2f} kN | Diff = {v_diff:+.2f}%\n")
    summary_rows.append((eq_db_name, m_disp, os_disp, d_diff, m_vbx, os_vbx, v_diff, eq_actual))
        
    done_count = len(summary_rows)
    batch_elapsed = time.time() - t_batch_start
    rem_sec = (batch_elapsed / done_count) * (total_jobs - done_count)
    rem_m, rem_s = divmod(int(rem_sec), 60)
    tot_m, tot_s = divmod(int(batch_elapsed + rem_sec), 60)
    print(f"  [BATCH PROGRESS] {done_count}/{total_jobs} á€•á€¼á€®á€¸á€…á€®á€¸ | á€€á€»á€”á€ºá€›á€¾á€­á€á€»á€­á€”á€º (Total ETA): {rem_m:02d}m {rem_s:02d}s | á€…á€¯á€…á€¯á€•á€±á€«á€„á€ºá€¸ á€€á€¼á€¬á€”á€­á€¯á€„á€ºá€á€»á€­á€”á€º: ~{tot_m:02d}m {tot_s:02d}s")

    conn.close()
    total_actual = time.time() - t_batch_start

    print("\n=================================================================")
    print(f"  FINAL SUMMARY TABLE (11 EQs) | Total Actual Time: {fmt_time(total_actual)}")
    print("=================================================================")
    for r in summary_rows:
        print(f"  {r[0]} | Disp: {r[1]:7.2f} vs {r[2]:7.2f} mm ({r[3]:+6.2f}%) | Vb: {r[4]:8.2f} vs {r[5]:8.2f} kN ({r[6]:+6.2f}%) | {r[7]:5.1f}s")
    print("=================================================================")

if __name__ == "__main__":
    main()



