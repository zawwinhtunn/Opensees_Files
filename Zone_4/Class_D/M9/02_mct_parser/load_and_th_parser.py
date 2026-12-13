from .mct_reader import MCTReader

def parse_loads_and_time_history(reader: MCTReader):
    """Parses *LOADTOMASS, *USE-STLD, *TFUNCTION, *THLDCASE, and *GROUND-ACC."""
    grav = 9.806
    mass_cases = {}
    ltm = reader.get("*LOADTOMASS")
    if len(ltm) >= 2:
        p0 = [x.strip() for x in ltm[0].split(",")]
        if len(p0) >= 6:
            grav = float(p0[5])
        p1 = [x.strip() for x in ltm[1].split(",")]
        for i in range(0, len(p1) - 1, 2):
            if p1[i]:
                mass_cases[p1[i]] = float(p1[i + 1])

    sdl_loads = {}
    for r in reader.get("*USE-STLD:SDL"):
        p = [x.strip() for x in r.split(",")]
        if len(p) >= 12 and p[0].isdigit():
            sdl_loads[int(p[0])] = abs(float(p[11]))

    tfunctions = {}
    curr_fn = None
    for r in reader.get("*TFUNCTION"):
        if r.upper().startswith("FUNC="):
            p = [x.strip() for x in r.split(",")]
            curr_fn = p[0].split("=")[1].strip()
            itype = int(p[2]) if len(p) > 2 and p[2].isdigit() else 1
            scale = float(p[4]) if len(p) > 4 and p[4] else 1.0
            tf_grav = float(p[5]) if len(p) > 5 and p[5] else grav
            mult = scale * (tf_grav if itype == 1 else 1.0)
            tfunctions[curr_fn] = {
                "header": p,
                "itype": itype,
                "mult": mult,
                "times": [],
                "values": [],
            }
        elif curr_fn is not None:
            nums = [float(x) for x in r.replace(",", " ").split() if x]
            for i in range(0, len(nums) - 1, 2):
                tfunctions[curr_fn]["times"].append(nums[i])
                tfunctions[curr_fn]["values"].append(nums[i + 1])

    th_cases = {}
    curr_lc = None
    for r in reader.get("*THLDCASE"):
        if r.upper().startswith("NAME="):
            curr_lc = r.split(",")[0].split("=")[1].strip()
            th_cases[curr_lc] = []
        elif curr_lc is not None:
            th_cases[curr_lc].append([x.strip() for x in r.split(",")])

    ground_acc = []
    for r in reader.get("*GROUND-ACC"):
        p = [x.strip() for x in r.split(",")]
        if len(p) >= 3:
            lc = p[0]
            func_x = p[1]
            scale_x = float(p[2]) if p[2] else 1.0
            l2 = th_cases.get(lc, [[], []])[0]
            l3 = th_cases.get(lc, [[], []])[1]
            etime = float(l2[4]) if len(l2) > 4 and l2[4] else 40.0
            dt_inc = float(l2[5]) if len(l2) > 5 and l2[5] else 0.01
            t1 = float(l3[4]) if len(l3) > 4 and l3[4] else 2.13503
            z1 = float(l3[5]) if len(l3) > 5 and l3[5] else 0.05
            t2 = float(l3[7]) if len(l3) > 7 and l3[7] else 1.47276
            z2 = float(l3[8]) if len(l3) > 8 and l3[8] else 0.05
            ground_acc.append({
                "lc": lc,
                "func_x": func_x,
                "scale_x": scale_x,
                "etime": etime,
                "dt_inc": dt_inc,
                "t1": t1,
                "z1": z1,
                "t2": t2,
                "z2": z2,
            })

    return {
        "grav": grav,
        "mass_cases": mass_cases,
        "sdl_loads": sdl_loads,
        "tfunctions": tfunctions,
        "th_cases": th_cases,
        "ground_acc": ground_acc,
    }
