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
    """Defines ElasticMultiLinear uniaxialMaterials matching MIDAS MLEL."""
    curves = SOIL_CURVES[soil_class]
    
    def get_xy(pts):
        strains = [pt[0] for pt in pts]
        stresses = [pt[1] for pt in pts]
        return strains, stresses
    
    s_lat, f_lat = get_xy(curves["Body_Lat"])
    s_bv, f_bv = get_xy(curves["Body_Vert"])
    s_tv, f_tv = get_xy(curves["Tip_Vert"])
    
    ops.uniaxialMaterial('ElasticMultiLinear', 2001, '-strain', *s_lat, '-stress', *f_lat)
    ops.uniaxialMaterial('ElasticMultiLinear', 2002, '-strain', *s_bv, '-stress', *f_bv)
    ops.uniaxialMaterial('ElasticMultiLinear', 2003, '-strain', *s_tv, '-stress', *f_tv)
    return 2001, 2002, 2003
