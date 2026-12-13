import os
import glob
import math
import openseespy.opensees as ops
from bridge_db.materials_db import get_elastic_material, build_fiber_materials
from bridge_db.sections_db import get_elastic_section, build_pier_fiber_section
from bridge_db.soil_springs_db import build_soil_springs

def expand_midas_list(list_str):
    items = []
    tokens = list_str.replace(',', ' ').split()
    for tok in tokens:
        if 'to' in tok.lower():
            parts = tok.lower().split('to')
            start = int(parts[0])
            rest = parts[1]
            if 'by' in rest:
                end_str, step_str = rest.split('by')
                end, step = int(end_str), int(step_str)
            else:
                end, step = int(rest), 1
            items.extend(range(start, end + 1, step))
        elif tok.isdigit():
            items.append(int(tok))
    return items

def parse_mct_sections(mct_path):
    lines = []
    if os.path.exists(mct_path):
        file_list = [mct_path]
    else:
        base, ext = os.path.splitext(mct_path)
        file_list = sorted(glob.glob(f"{base}-*{ext}"))
        if not file_list:
            raise FileNotFoundError(f"Cannot find {mct_path} or split parts {base}-*{ext}")

    for fp in file_list:
        with open(fp, 'r', encoding='utf-8', errors='ignore') as f:
            lines.extend(f.readlines())

    sections = {}
    current_sec = None
    for line in lines:
        s = line.strip()
        if not s or s.startswith(';'):
            continue
        if s.startswith('*'):
            head = s.split(';')[0].strip().upper()
            if head.startswith('*USE-STLD'):
                sub_sec = head.split(',')[1].strip()
                current_sec = f"*USE-STLD:{sub_sec}"
            else:
                current_sec = head
            if current_sec not in sections:
                sections[current_sec] = []
        elif current_sec:
            sections[current_sec].append(s)
    return sections

def build_bridge_from_mct(mct_path, model_name="M9", soil_class="Class_D"):
    """Builds complete OpenSeesPy structural model using bridge_db and MIDAS .txt file(s)."""
    ops.wipe()
    ops.model('basic', '-ndm', 3, '-ndf', 6)

    # 1. Load Databases
    build_fiber_materials()
    pier_sec_tag = build_pier_fiber_section(model_name)
    lat_mat, body_v_mat, tip_v_mat = build_soil_springs(soil_class)

    sections = parse_mct_sections(mct_path)

    # 2. Nodes
    node_coords = {}
    for row in sections.get('*NODE', []):
        parts = [p.strip() for p in row.split(',')]
        if len(parts) >= 4 and parts[0].isdigit():
            nid = int(parts[0])
            x, y, z = float(parts[1]), float(parts[2]), float(parts[3])
            node_coords[nid] = (x, y, z)
            ops.node(nid, x, y, z)

    # 3. Supports (*CONSTRAINT)
    for row in sections.get('*CONSTRAINT', []):
        parts = [p.strip() for p in row.split(',')]
        if len(parts) >= 2:
            nlist = expand_midas_list(parts[0])
            dofs = [int(c) for c in parts[1].strip()[:6]]
            for nid in nlist:
                ops.fix(nid, dofs[0], dofs[1], dofs[2], dofs[3], dofs[4], dofs[5])

    # 4. Rigid Links (*RIGIDLINK)
    for row in sections.get('*RIGIDLINK', []):
        parts = [p.strip() for p in row.split(',')]
        if len(parts) >= 3 and parts[0].isdigit():
            m_node = int(parts[0])
            for sn in expand_midas_list(parts[2]):
                ops.rigidLink('beam', m_node, sn)

    # 5. Geometric Transformations (Midas Civil NTHA Default: Linear)
    ops.geomTransf('Linear', 1, 0.0, 0.0, 1.0)  # Horizontal Deck & Cap-beam
    ops.geomTransf('Linear', 2, 1.0, 0.0, 0.0)  # Vertical Pier & Piles

    # 6. SDL Load on Deck (*USE-STLD:SDL)
    sdl_ele_load = {}
    for row in sections.get('*USE-STLD:SDL', []):
        parts = [p.strip() for p in row.split(',')]
        if len(parts) >= 12 and parts[0].isdigit():
            sdl_ele_load[int(parts[0])] = abs(float(parts[11]))

    # 7. Elements & Mass/Gravity Accumulation
    nodal_mass = {nid: 0.0 for nid in node_coords}
    gravity_loads = {nid: 0.0 for nid in node_coords}
    g = 9.806

    for row in sections.get('*ELEMENT', []):
        parts = [p.strip() for p in row.split(',')]
        if len(parts) >= 6 and parts[0].isdigit():
            eid = int(parts[0])
            etype = parts[1].upper()
            mat_id, sec_id = int(parts[2]), int(parts[3])
            n1, n2 = int(parts[4]), int(parts[5])

            if etype == 'BEAM' and n1 in node_coords and n2 in node_coords:
                x1, y1, z1 = node_coords[n1]
                x2, y2, z2 = node_coords[n2]
                L = math.sqrt((x2 - x1)**2 + (y2 - y1)**2 + (z2 - z1)**2)

                is_vert = (abs(z2 - z1) > abs(x2 - x1) and abs(z2 - z1) > abs(y2 - y1))
                transf = 2 if is_vert else 1

                E, G, nu, gamma = get_elastic_material(mat_id)
                A, Iy, Iz, J = get_elastic_section(sec_id)

                w_total = (A * gamma) + sdl_ele_load.get(eid, 0.0)
                mass_per_len = w_total / g

                nodal_mass[n1] += 0.5 * mass_per_len * L
                nodal_mass[n2] += 0.5 * mass_per_len * L
                gravity_loads[n1] -= 0.5 * w_total * L
                gravity_loads[n2] -= 0.5 * w_total * L

                # Midas *IHINGE-ASSIGN (Hinge_M9: DIST, AUTO) အတိုင်း တိုင်ထိပ်နှင့် တိုင်ခြေ Plastic Hinge Length (Lp) ပေးရန်
                Lp = 0.70  # Plastic hinge length (~0.25 * D = 0.70 m)
                if eid in (50, 51, 62, 63):
                    ops.beamIntegration('HingeRadau', eid, pier_sec_tag, Lp, pier_sec_tag, 0.001, pier_sec_tag)
                    ops.element('forceBeamColumn', eid, n1, n2, transf, eid)
                elif eid in (72, 81, 90, 99):
                    ops.beamIntegration('HingeRadau', eid, pier_sec_tag, 0.001, pier_sec_tag, Lp, pier_sec_tag)
                    ops.element('forceBeamColumn', eid, n1, n2, transf, eid)
                else:
                    ops.element('elasticBeamColumn', eid, n1, n2, A, E, G, J, Iy, Iz, transf)

    # 8. Nonlinear Soil Springs (*NL-LINK -> zeroLength without warnings)
    for row in sections.get('*NL-LINK', []):
        parts = [p.strip() for p in row.split(',')]
        if len(parts) >= 4 and parts[0].isdigit():
            lid = int(parts[0]) + 100000
            n1, n2 = int(parts[1]), int(parts[2])
            v_mat = tip_v_mat if 'Tip' in parts[3] else body_v_mat
            ops.element('zeroLength', lid, n1, n2, '-mat', lat_mat, lat_mat, v_mat,
                        '-dir', 1, 2, 3, '-orient', 1.0, 0.0, 0.0, 0.0, 0.0, 1.0)

    # 9. Apply Nodal Masses
    for nid, m in nodal_mass.items():
        if m > 0:
            ops.mass(nid, m, m, m, 1e-6, 1e-6, 1e-6)

    return gravity_loads
