import openseespy.opensees as ops
from bridge_db.materials_db import get_elastic_material, build_fiber_materials
from bridge_db.sections_db import get_elastic_section, build_pier_fiber_section
from bridge_db.soil_springs_db import build_soil_springs

ops.wipe()
ops.model('basic', '-ndm', 3, '-ndf', 6)

build_fiber_materials()
build_pier_fiber_section("M9")
build_soil_springs("Class_D")

print("Deck E, G, nu, gamma:", get_elastic_material(1))
print("Deck A, Iy, Iz, J:", get_elastic_section(1))
print("All Databases (Materials, Sections, Soil Springs) loaded successfully!")
