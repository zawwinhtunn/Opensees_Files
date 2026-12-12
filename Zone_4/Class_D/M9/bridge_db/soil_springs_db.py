import openseespy.opensees as ops

# Soil Spring Nonlinear Curves Database (Units: m, kN)
SOIL_CURVES = {
    "Class_D": {
        "Body_Lat": [(-0.30, -1460.0), (-0.15, -1150.0), (-0.0375, -730.0), (-0.0075, -424.0),
                     (0.0, 0.0), (0.0075, 424.0), (0.0375, 730.0), (0.15, 1150.0), (0.30, 1460.0)],
        "Body_Vert": [(-0.50, -518.1), (-0.0075, -518.0), (0.0, 0.0), (0.0075, 518.0), (0.50, 518.1)],
        "Tip_Vert":  [(-0.50, -3699.1), (-0.075, -3699.0), (0.0, 0.0), (0.0075, 518.0), (0.50, 518.1)],
    }
}

def build_soil_springs(soil_class="Class_D"):
    """Defines MultiLinear uniaxialMaterials for Pile-Soil Interaction."""
    curves = SOIL_CURVES[soil_class]
    
    def flatten(pts):
        return [val for pt in pts for val in pt]
    
    ops.uniaxialMaterial('MultiLinear', 2001, *flatten(curves["Body_Lat"]))
    ops.uniaxialMaterial('MultiLinear', 2002, *flatten(curves["Body_Vert"]))
    ops.uniaxialMaterial('MultiLinear', 2003, *flatten(curves["Tip_Vert"]))
    return 2001, 2002, 2003
