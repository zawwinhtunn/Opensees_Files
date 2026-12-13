import os
import sys
import importlib

ROOT_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

mct_reader_mod = importlib.import_module("02_mct_parser.mct_reader")
geom_parser_mod = importlib.import_module("02_mct_parser.geometry_parser")
prop_parser_mod = importlib.import_module("02_mct_parser.property_parser")
lth_parser_mod = importlib.import_module("02_mct_parser.load_and_th_parser")


def main():
    mct_path = os.path.join(ROOT_DIR, "01_mct_input", "M9_3x100_EQX-Y.txt")
    reader = mct_reader_mod.MCTReader(mct_path)
    geom = geom_parser_mod.parse_geometry(reader)
    props = prop_parser_mod.parse_properties(reader)
    lth = lth_parser_mod.parse_loads_and_time_history(reader)

    print("=================================================================")
    print("  STEP 8: MIDAS MCT PARSER VERIFICATION")
    print("=================================================================")
    print(f"  1. Nodes         : {len(geom['nodes'])}")
    print(f"  2. Elements      : {len(geom['elements'])}")
    print(f"  3. Constraints   : {len(geom['constraints'])}")
    print(f"  4. Rigid Links   : {len(geom['rigid_links'])}")
    print(f"  5. NL-Links      : {len(geom['nl_links'])}")
    print(f"  6. Materials     : {list(props['materials'].keys())}")
    print(f"  7. Sections      : {list(props['sections'].keys())}")
    print(f"  8. Hinge Elems   : {[h['elems'] for h in props['hinge_assign']]}")
    print(f"  9. Gravity (g)   : {lth['grav']} m/s^2")
    print(f" 10. Mass Cases    : {lth['mass_cases']}")
    print(f" 11. TFUNCTIONS    : {list(lth['tfunctions'].keys())}")
    for fn, d in lth["tfunctions"].items():
        print(f"      -> Func '{fn}': pts={len(d['values'])}, mult={d['mult']:.4f}, header={d['header']}")
    print(f" 12. GROUND_ACC    : {len(lth['ground_acc'])} load cases")
    for ga in lth["ground_acc"][:3]:
        print(f"      -> {ga}")
    print("=================================================================")


if __name__ == "__main__":
    main()


