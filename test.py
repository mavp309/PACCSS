import adsk.core
import adsk.fusion
import math
import os
import json
import traceback

# ==============================================================================
# 1. 2D MATHEMATICAL AIRFOIL GENERATION (NACA 4-DIGIT)
# ==============================================================================

def generate_naca4_points(m, p, t, chord, twist_deg=0.0, num_points=60):
    beta = [i * math.pi / (num_points - 1) for i in range(num_points)]
    x_coords = [(0.5 * (1.0 - math.cos(b))) for b in beta]

    upper_pts = []
    lower_pts = []

    twist_rad = math.radians(twist_deg)
    qc = 0.25 * chord

    for x in x_coords:
        yt = 5.0 * t * (
            0.2969 * math.sqrt(x)
            - 0.1260 * x
            - 0.3516 * (x ** 2)
            + 0.2843 * (x ** 3)
            - 0.1015 * (x ** 4)
        )

        if p == 0 or m == 0:
            yc = 0.0
            dy_dx = 0.0
        elif x < p:
            yc = (m / (p ** 2)) * (2.0 * p * x - (x ** 2))
            dy_dx = (2.0 * m / (p ** 2)) * (p - x)
        else:
            yc = (m / ((1.0 - p) ** 2)) * ((1.0 - 2.0 * p) + 2.0 * p * x - (x ** 2))
            dy_dx = (2.0 * m / ((1.0 - p) ** 2)) * (p - x)

        theta = math.atan(dy_dx)

        xu = (x - yt * math.sin(theta)) * chord
        yu = (yc + yt * math.cos(theta)) * chord
        xl = (x + yt * math.sin(theta)) * chord
        yl = (yc - yt * math.cos(theta)) * chord

        def rotate(px, py):
            dx = px - qc
            dy = py
            rx = qc + (dx * math.cos(twist_rad) - dy * math.sin(twist_rad))
            ry = dx * math.sin(twist_rad) + dy * math.cos(twist_rad)
            return rx, ry

        xu_rot, yu_rot = rotate(xu, yu)
        xl_rot, yl_rot = rotate(xl, yl)

        upper_pts.append((xu_rot, yu_rot))
        lower_pts.append((xl_rot, yl_rot))

    profile_2d = upper_pts[::-1] + lower_pts[1:]
    return profile_2d

def parse_naca_4digit(naca_string):
    if len(naca_string) != 4 or not naca_string.isdigit():
        raise ValueError("Input must be a 4-digit string")
    m = int(naca_string[0]) / 100.0
    p = int(naca_string[1]) / 10.0
    t = int(naca_string[2:4]) / 100.0
    return m, p, t

# ==============================================================================
# 2. FUSION 360 LOFT & EXPORT PIPELINE
# ==============================================================================

def run(context):
    ui = None
    log_file = "C:/Users/student/Desktop/ML_Pro/breadcrumb.txt"
    
    # Reset the log file at the very start
    with open(log_file, 'w') as f:
        f.write("--- STARTING NEW RUN ---\n")
        
    def log(msg):
        with open(log_file, 'a') as f:
            f.write(msg + "\n")

    try:
        app = adsk.core.Application.get()
        ui = app.userInterface
        log("1. App and UI loaded successfully.")
        
        design = adsk.fusion.Design.cast(app.activeProduct)
        if not design:
            app.documents.add(adsk.core.DocumentTypes.FusionDesignDocumentType)
            design = adsk.fusion.Design.cast(app.activeProduct)
        root_comp = design.rootComponent
        log("2. Design workspace and Root Component initialized.")

        base_dir = "C:/Users/student/Desktop/ML_Pro"
        pointer_path = os.path.join(base_dir, "active_run.txt")
        with open(pointer_path, 'r') as f:
            active_run_dir = f.read().strip()
        log(f"3. Active run directory read: {active_run_dir}")
        
        config_path = os.path.join(active_run_dir, "wing_config.json")
        with open(config_path, 'r') as f:
            wing_params = json.load(f)
        log("4. JSON parameters loaded.")
        
        run_id = wing_params.get('run_id', '000')
        output_step_path = os.path.join(active_run_dir, f"wing_{run_id}.step")
        
        planform_area_cm2 = wing_params.get('planform_area', 20000.0)
        aspect_ratio = wing_params['aspect_ratio']
        taper_ratio = wing_params['taper_ratio']
        twist_tip_deg = wing_params['twist_tip_deg']
        naca_string = wing_params['naca_string']
        angle_of_attack = wing_params.get('angle_of_attack', 0.0)
        
        m, p, t = parse_naca_4digit(naca_string)

        b_total = math.sqrt(aspect_ratio * planform_area_cm2)
        b_semi = b_total / 2.0
        c_root = (2.0 * planform_area_cm2) / (b_total * (1.0 + taper_ratio))
        c_tip = c_root * taper_ratio
        log("5. Mathematical parameters derived.")

        # Step A: Root Profile
        xy_plane = root_comp.xYConstructionPlane
        root_sketch = root_comp.sketches.add(xy_plane)
        root_pts = generate_naca4_points(m, p, t, chord=c_root, twist_deg=-angle_of_attack)
        root_collection = adsk.core.ObjectCollection.create()
        for x, y in root_pts:
            root_collection.add(adsk.core.Point3D.create(x, y, 0.0))
        root_spline = root_sketch.sketchCurves.sketchFittedSplines.add(root_collection)
        root_sketch.sketchCurves.sketchLines.addByTwoPoints(root_spline.startSketchPoint, root_spline.endSketchPoint)
        log("6. Root profile sketched.")

        # Step B: Tip Profile
        planes = root_comp.constructionPlanes
        plane_input = planes.createInput()
        offset_value = adsk.core.ValueInput.createByReal(b_semi)
        plane_input.setByOffset(xy_plane, offset_value)
        tip_plane = planes.add(plane_input)

        tip_sketch = root_comp.sketches.add(tip_plane)
        total_tip_twist = twist_tip_deg - angle_of_attack
        tip_pts = generate_naca4_points(m, p, t, chord=c_tip, twist_deg=total_tip_twist)
        tip_collection = adsk.core.ObjectCollection.create()
        for x, y in tip_pts:
            tip_collection.add(adsk.core.Point3D.create(x, y, 0.0))
        tip_spline = tip_sketch.sketchCurves.sketchFittedSplines.add(tip_collection)
        tip_sketch.sketchCurves.sketchLines.addByTwoPoints(tip_spline.startSketchPoint, tip_spline.endSketchPoint)
        log("7. Tip profile sketched.")

        # Step C: Loft
        rail_sketch = root_comp.sketches.add(xy_plane)
        rail_sketch.is3D = True
        le_index = 59 
        root_te_pt = adsk.core.Point3D.create(root_pts[0][0], root_pts[0][1], 0.0)
        tip_te_pt  = adsk.core.Point3D.create(tip_pts[0][0], tip_pts[0][1], b_semi)
        root_le_pt = adsk.core.Point3D.create(root_pts[le_index][0], root_pts[le_index][1], 0.0)
        tip_le_pt  = adsk.core.Point3D.create(tip_pts[le_index][0], tip_pts[le_index][1], b_semi)
        te_line = rail_sketch.sketchCurves.sketchLines.addByTwoPoints(root_te_pt, tip_te_pt)
        le_line = rail_sketch.sketchCurves.sketchLines.addByTwoPoints(root_le_pt, tip_le_pt)
        path_te = root_comp.features.createPath(te_line)
        path_le = root_comp.features.createPath(le_line)

        root_profile = root_sketch.profiles.item(0)
        tip_profile = tip_sketch.profiles.item(0)

        loft_feats = root_comp.features.loftFeatures
        loft_input = loft_feats.createInput(adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
        loft_input.loftSections.add(root_profile)
        loft_input.loftSections.add(tip_profile)
        loft_input.isSolid = True
        loft_input.centerLineOrRails.addRail(path_te)
        loft_input.centerLineOrRails.addRail(path_le)

        wing_feat = loft_feats.add(loft_input)
        wing_body = wing_feat.bodies.item(0)
        log("8. Wing body lofted successfully.")

        # Step D: Fluid Enclosure
        enclosure_sketch = root_comp.sketches.add(xy_plane)
        p1 = adsk.core.Point3D.create(-c_root * 2.0, -c_root * 3.0, 0.0)
        p2 = adsk.core.Point3D.create(c_root * 8.0, c_root * 3.0, 0.0)
        enclosure_sketch.sketchCurves.sketchLines.addTwoPointRectangle(p1, p2)
        
        enclosure_profiles = adsk.core.ObjectCollection.create()
        for prof in enclosure_sketch.profiles:
            enclosure_profiles.add(prof)
            
        extrude_feats = root_comp.features.extrudeFeatures
        extrude_input = extrude_feats.createInput(enclosure_profiles, adsk.fusion.FeatureOperations.NewBodyFeatureOperation)
        tip_padding = c_root * 1.0 
        span_extent = adsk.core.ValueInput.createByReal(b_semi + tip_padding)
        extrude_input.setDistanceExtent(False, span_extent)
        
        enclosure_feat = extrude_feats.add(extrude_input)
        fluid_body = enclosure_feat.bodies.item(0)
        log("9. Fluid domain enclosure extruded.")

        # Step E: Boolean Cut
        combine_feats = root_comp.features.combineFeatures
        tool_bodies = adsk.core.ObjectCollection.create()
        tool_bodies.add(wing_body)
        combine_input = combine_feats.createInput(fluid_body, tool_bodies)
        combine_input.operation = adsk.fusion.FeatureOperations.CutFeatureOperation
        combine_input.isKeepToolBodies = False 
        combine_feats.add(combine_input)
        log("10. Boolean cut completed.")

        # Step F: Export
        adsk.doEvents()
        clean_output_path = output_step_path.replace('\\', '/')
        log(f"11. Preparing to export to: {clean_output_path}")
        
        export_mgr = design.exportManager
        step_options = export_mgr.createSTEPExportOptions(clean_output_path, root_comp)
        
        if not step_options:
            log("FATAL C++ ERROR: createSTEPExportOptions returned None. The path or component is invalid.")
            raise Exception("Export options failed to generate.")
            
        log("12. Executing Export Manager...")
        export_success = export_mgr.execute(step_options)
        
        log(f"13. Export Status: {export_success}")
        if not export_success:
            raise Exception("Export Manager returned False.")

    except Exception as e:
        log(f"PYTHON EXCEPTION CAUGHT: {str(e)}")
        log(traceback.format_exc())
        if ui:
            ui.messageBox("Automation failed. Check breadcrumb.txt on your Desktop.")