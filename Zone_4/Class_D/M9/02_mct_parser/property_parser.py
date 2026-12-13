import math
from .mct_reader import MCTReader

def _safe_float(val):
    try:
        return float(val)
    except ValueError:
        return val

def _calc_dbuser_section(shape, dims):
    """Calculates exact A, Iy, Iz, J from MIDAS DBUSER dimensions (Units: m)."""
    shape = shape.upper()
    if shape == "B":  # Box-Girder: H, B, tw, tf1, C, tf2
        H, B, tw, tf1 = dims[0], dims[1], dims[2], dims[3]
        tf2 = dims[5] if len(dims) > 5 and dims[5] > 0 else tf1
        bi = B - 2.0 * tw
        hi = H - tf1 - tf2
        A = (B * H) - (bi * hi)
        Iy = (B * (H ** 3) - bi * (hi ** 3)) / 12.0
        Iz = (H * (B ** 3) - hi * (bi ** 3)) / 12.0
        bm = B - tw
        hm = H - 0.5 * (tf1 + tf2)
        Am = bm * hm
        J = (4.0 * (Am ** 2)) / (bm / tf1 + bm / tf2 + 2.0 * hm / tw)
        return A, Iy, Iz, J
    elif shape == "SB":  # Solid Rectangle: H, B
        H, B = dims[0], dims[1]
        A = B * H
        Iy = (B * (H ** 3)) / 12.0
        Iz = (H * (B ** 3)) / 12.0
        a, b = max(B, H), min(B, H)
        J = a * (b ** 3) * (1.0 / 3.0 - 0.21 * (b / a) * (1.0 - ((b / a) ** 4) / 12.0))
        return A, Iy, Iz, J
    elif shape == "SR":  # Solid Round: D
        D = dims[0]
        R = 0.5 * D
        A = math.pi * (R ** 2)
        Iy = (math.pi * (D ** 4)) / 64.0
        Iz = Iy
        J = (math.pi * (D ** 4)) / 32.0
        return A, Iy, Iz, J
    return None

def parse_properties(reader: MCTReader):
    """Parses *MATERIAL, *SECTION, *FIBER-MATL, *IHINGE-PROP, *IHINGE-ASSIGN, and *NL-PROP."""
    materials = {}
    for r in reader.get("*MATERIAL"):
        p = [x.strip() for x in r.split(",")]
        if len(p) >= 9 and p[0].isdigit():
            mid = int(p[0])
            mtype = p[1].upper()
            name = p[2]
            damp_ratio = float(p[8]) if p[8] else 0.0
            if p[5] == "2" and len(p) >= 10:
                materials[mid] = {
                    "name": name,
                    "type": mtype,
                    "damp_ratio": damp_ratio,
                    "E": float(p[6]),
                    "nu": float(p[7]),
                    "gamma": float(p[9]),
                }
            else:
                materials[mid] = {
                    "name": name,
                    "type": mtype,
                    "damp_ratio": damp_ratio,
                    "raw": p[5:],
                }

    sections = {}
    sec_rows = reader.get("*SECTION")
    i = 0
    while i < len(sec_rows):
        p = [x.strip() for x in sec_rows[i].split(",")]
        if p and p[0].isdigit():
            sid = int(p[0])
            stype = p[1].upper()
            sname = p[2]
            if stype == "VALUE" and i + 1 < len(sec_rows):
                p2 = [x.strip() for x in sec_rows[i + 1].split(",")]
                sections[sid] = {
                    "name": sname,
                    "type": stype,
                    "A": float(p2[0]),
                    "Asy": float(p2[1]),
                    "Asz": float(p2[2]),
                    "J": float(p2[3]),
                    "Iy": float(p2[4]),
                    "Iz": float(p2[5]),
                }
                i += 4
                continue
            elif stype == "DBUSER" and len(p) >= 15:
                shape = p[12].strip().upper()
                dims = [float(x) if x else 0.0 for x in p[14:]]
                calc = _calc_dbuser_section(shape, dims)
                if calc:
                    A, Iy, Iz, J = calc
                    sections[sid] = {
                        "name": sname,
                        "type": stype,
                        "shape": shape,
                        "A": A,
                        "Iy": Iy,
                        "Iz": Iz,
                        "J": J,
                    }
            else:
                sections[sid] = {"name": sname, "type": stype, "raw": p[3:]}
        i += 1

    fiber_matl = {}
    for r in reader.get("*FIBER-MATL"):
        p = [x.strip() for x in r.split(",")]
        if len(p) >= 3:
            fiber_matl[p[0]] = {
                "type": p[1].upper(),
                "params": [_safe_float(v) for v in p[2:] if v],
            }

    hinge_assign = []
    for r in reader.get("*IHINGE-ASSIGN"):
        p = [x.strip() for x in r.split(",")]
        if len(p) >= 2:
            hinge_assign.append({
                "elems": reader.expand_list(p[0]),
                "prop": p[1],
            })

    nl_props = {}
    curr_nl = None
    for r in reader.get("*NL-PROP"):
        if r.upper().startswith("NAME="):
            p = [x.strip() for x in r.split(",")]
            curr_nl = p[0].split("=")[1].strip()
            nl_props[curr_nl] = {"header": p, "lines": []}
        elif curr_nl is not None:
            nl_props[curr_nl]["lines"].append([x.strip() for x in r.split(",")])

    return {
        "materials": materials,
        "sections": sections,
        "fiber_matl": fiber_matl,
        "hinge_assign": hinge_assign,
        "nl_props": nl_props,
    }
