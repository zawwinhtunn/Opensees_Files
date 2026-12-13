import math
import openseespy.opensees as ops
from .materials_and_sections import (
    get_material_props,
    get_section_props,
    build_nonlinear_materials_and_sections,
)

def build_opensees_model(geom_data, props_data, load_th_data):
    """Builds the 3D OpenSeesPy bridge model directly from parsed MIDAS .mct dictionaries."""
    ops.wipe()
    ops.model("basic", "-ndm", 3, "-ndf", 6)

    pier_sec_tag, (lat_mat, body_v_mat, tip_v_mat) = build_nonlinear_materials_and_sections(props_data)

    # Co-locate fixed soil support nodes (n2) onto n1 so ZeroLength has exact L=0.0
    nodes = dict(geom_data["nodes"])
    for nl in geom_data["nl_links"]:
        n1, n2 = nl["n1"], nl["n2"]
        if n1 in nodes and n2 in nodes:
            nodes[n2] = nodes[n1]

    # 1. Nodes (*NODE)
    for nid, (x, y, z) in nodes.items():
        ops.node(nid, x, y, z)

    # 2. Boundary Constraints (*CONSTRAINT)
    for nid, dofs in geom_data["constraints"].items():
        ops.fix(nid, dofs[0], dofs[1], dofs[2], dofs[3], dofs[4], dofs[5])

    # 3. Rigid Links (*RIGIDLINK)
    for rl in geom_data["rigid_links"]:
        m_node = rl["master"]
        for s_node in rl["slaves"]:
            ops.rigidLink("beam", m_node, s_node)

    # 4. Geometric Transformations (Linear per MIDAS *THLDCASE bP-DELTA=NO)
    ops.geomTransf("Linear", 1, 0.0, 0.0, 1.0)
    ops.geomTransf("Linear", 2, 1.0, 0.0, 0.0)

    # 5. Collect Plastic Hinge Elements from *IHINGE-ASSIGN
    hinge_elems = set()
    for ha in props_data["hinge_assign"]:
        hinge_elems.update(ha["elems"])

    # 6. Elements, Mass & Gravity Load Accumulation
    g = load_th_data["grav"]
    sdl_loads = load_th_data["sdl_loads"]
    nodal_mass = {nid: 0.0 for nid in nodes}
    gravity_loads = {nid: 0.0 for nid in nodes}

    for eid, el in geom_data["elements"].items():
        if el["type"] != "BEAM":
            continue
        n1, n2 = el["n1"], el["n2"]
        if n1 not in nodes or n2 not in nodes:
            continue

        x1, y1, z1 = nodes[n1]
        x2, y2, z2 = nodes[n2]
        L = math.sqrt((x2 - x1) ** 2 + (y2 - y1) ** 2 + (z2 - z1) ** 2)

        is_vert = (abs(z2 - z1) > abs(x2 - x1) and abs(z2 - z1) > abs(y2 - y1))
        transf = 2 if is_vert else 1

        E, G, nu, gamma = get_material_props(props_data, el["mat"])
        A, Iy, Iz, J = get_section_props(props_data, el["sec"])

        w_total = (A * gamma) + sdl_loads.get(eid, 0.0)
        mass_per_len = w_total / g

        nodal_mass[n1] += 0.5 * mass_per_len * L
        nodal_mass[n2] += 0.5 * mass_per_len * L
        gravity_loads[n1] -= 0.5 * w_total * L
        gravity_loads[n2] -= 0.5 * w_total * L

        if el["sec"] == 3:
            Iy *= 0.875
            Iz *= 0.875

        if eid in hinge_elems:
            mid_node = 900000 + eid
            el_extra = 900000 + eid
            if eid in (50, 51, 62, 63):
                r = 1.15 / L
                mx, my, mz = x1 + r * (x2 - x1), y1 + r * (y2 - y1), z1 + r * (z2 - z1)
                ops.node(mid_node, mx, my, mz)
                ops.element("elasticBeamColumn", el_extra, n1, mid_node, A, E, G, J, Iy, Iz, transf)
                ops.beamIntegration("Legendre", eid, pier_sec_tag, 2)
                ops.element("dispBeamColumn", eid, mid_node, n2, transf, eid)
            else:
                r = 0.85 / L
                mx, my, mz = x1 + r * (x2 - x1), y1 + r * (y2 - y1), z1 + r * (z2 - z1)
                ops.node(mid_node, mx, my, mz)
                ops.beamIntegration("Legendre", eid, pier_sec_tag, 2)
                ops.element("dispBeamColumn", eid, n1, mid_node, transf, eid)
                ops.element("elasticBeamColumn", el_extra, mid_node, n2, A, E, G, J, Iy, Iz, transf)
        else:
            ops.element("elasticBeamColumn", eid, n1, n2, A, E, G, J, Iy, Iz, transf)

    # 7. Soil Springs (*NL-LINK -> zeroLength with exact L=0.0)
    for nl in geom_data["nl_links"]:
        lid = nl["id"] + 100000
        v_mat = tip_v_mat if "Tip" in nl["prop"] else body_v_mat
        ops.element(
            "zeroLength", lid, nl["n1"], nl["n2"],
            "-mat", lat_mat, lat_mat, v_mat,
            "-dir", 1, 2, 3,
            "-orient", 1.0, 0.0, 0.0, 0.0, 0.0, 1.0,
        )

    # 8. Nodal Masses (*LOADTOMASS)
    for nid, m in nodal_mass.items():
        if m > 0.0:
            ops.mass(nid, m, m, m, 1e-6, 1e-6, 1e-6)

    return gravity_loads
