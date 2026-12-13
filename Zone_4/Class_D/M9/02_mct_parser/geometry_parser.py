from .mct_reader import MCTReader


def parse_geometry(reader: MCTReader):
    """Parses *NODE, *ELEMENT, *CONSTRAINT, *RIGIDLINK, and *NL-LINK commands."""
    nodes = {}
    for r in reader.get("*NODE"):
        p = [x.strip() for x in r.split(",")]
        if len(p) >= 4 and p[0].isdigit():
            nodes[int(p[0])] = (float(p[1]), float(p[2]), float(p[3]))

    elements = {}
    for r in reader.get("*ELEMENT"):
        p = [x.strip() for x in r.split(",")]
        if len(p) >= 6 and p[0].isdigit():
            elements[int(p[0])] = {
                "type": p[1].upper(),
                "mat": int(p[2]),
                "sec": int(p[3]),
                "n1": int(p[4]),
                "n2": int(p[5]),
                "beta": float(p[6]) if len(p) > 6 and p[6] else 0.0,
            }

    constraints = {}
    for r in reader.get("*CONSTRAINT"):
        p = [x.strip() for x in r.split(",")]
        if len(p) >= 2:
            dofs = [int(c) for c in p[1].strip()[:6]]
            for nid in reader.expand_list(p[0]):
                constraints[nid] = dofs

    rigid_links = []
    for r in reader.get("*RIGIDLINK"):
        p = [x.strip() for x in r.split(",")]
        if len(p) >= 3 and p[0].isdigit():
            rigid_links.append({
                "master": int(p[0]),
                "dof": p[1],
                "slaves": reader.expand_list(p[2]),
            })

    nl_links = []
    for r in reader.get("*NL-LINK"):
        p = [x.strip() for x in r.split(",")]
        if len(p) >= 4 and p[0].isdigit():
            nl_links.append({
                "id": int(p[0]),
                "n1": int(p[1]),
                "n2": int(p[2]),
                "prop": p[3],
            })

    return {
        "nodes": nodes,
        "elements": elements,
        "constraints": constraints,
        "rigid_links": rigid_links,
        "nl_links": nl_links,
    }
