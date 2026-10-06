import os
import pandas as pd
import subprocess
import json
import time

# ==============================================================================
# 1. COMPONENT FUNCTIONS
# ==============================================================================

def export_json_for_fusion(row, run_id, json_output_path):
    """Writes the specific variables for a single LHS iteration into the JSON config."""
    naca_string = f"{int(row['naca_m'])}{int(row['naca_p'])}{int(row['naca_t']):02d}"
    
    config_data = {
        "run_id": int(run_id),
        "planform_area": 20000.0,
        "aspect_ratio": float(row['aspect_ratio']),
        "taper_ratio": float(row['taper_ratio']),
        "twist_tip_deg": float(row['twist_tip_deg']),
        "naca_string": naca_string,
        "angle_of_attack": float(row['angle_of_attack'])
    }
    
    with open(json_output_path, 'w') as f:
        json.dump(config_data, f, indent=4)

def trigger_fusion360(run_id, step_output_path):
    """Launches Fusion 360 asynchronously, polls for the STEP file, and force-closes it."""
    print(f"Run {run_id}: Launching Fusion 360 for CAD generation...")
    fusion_exe = os.path.expanduser("~/AppData/Local/Autodesk/webdeploy/production/6a0c9611291d45bb9226980209917c3d/FusionLauncher.exe")
    
    # Launch Fusion 360 asynchronously (does not block the script)
    process = subprocess.Popen([fusion_exe])
    
    # Poll the directory for up to 120 seconds to see if the STEP file was generated
    timeout = 120
    elapsed_time = 0
    poll_interval = 2
    cad_success = False
    
    while elapsed_time < timeout:
        if os.path.exists(step_output_path):
            cad_success = True
            break
        time.sleep(poll_interval)
        elapsed_time += poll_interval

    # Force close Fusion 360 using the Windows taskkill command
    subprocess.run(["taskkill", "/IM", "Fusion360.exe", "/F"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    
    # Wait a moment for the file system and processes to settle
    time.sleep(3)
    
    if not cad_success:
        print(f"Run {run_id}: Fusion 360 timed out before producing the STEP file.")
    
    return cad_success

def run_ansys_batch(run_id, step_input_path, csv_output_path, wbpj_output_path, template_file,run_folder):
    """Injects iteration paths into the Workbench journal and executes ANSYS headlessly."""
    with open(template_file, 'r') as file:
        script_content = file.read()
    
    script_content = script_content.replace('<<INPUT_STEP_PATH>>', step_input_path.replace('\\', '/'))
    script_content = script_content.replace('<<OUTPUT_CSV_PATH>>', csv_output_path.replace('\\', '/'))
    script_content = script_content.replace('<<OUTPUT_WBPJ_PATH>>', wbpj_output_path.replace('\\', '/'))
    
    run_script_path = os.path.expanduser(f"~/aerodynamics_dataset/run_{run_id}.wbjn")
    with open(run_script_path, 'w') as file:
        file.write(script_content)
        
    cmd = [
        r"C:\Program Files\ANSYS Inc\v182\Framework\bin\Win64\runwb2.exe",
        "-B", "-R", run_script_path
    ]
    
    print(f"Run {run_id}: Executing ANSYS CFD Solver...")
    try:
        subprocess.run(cmd, cwd=run_folder, check=True)
    except subprocess.CalledProcessError as e:
        print(f"Failure: Run {run_id} crashed in ANSYS. Error: {e}")
    finally:
        if os.path.exists(run_script_path):
            os.remove(run_script_path)
'''
def extract_aerodynamic_data(txt_output_path):
    """Parses the raw Fluent text transcript for Lift and Drag coefficients."""
    cl, cd = None, None
    try:
        with open(txt_output_path, 'r') as f:
            lines = f.readlines()
            
        for i, line in enumerate(lines):
            # Locate the drag section and pull the value two lines down
            if "drag" in line.lower() and "()" in line:
                cd_line = lines[i+2]
                cd = float(cd_line.split()[-1])
                
            # Locate the lift section and pull the value two lines down
            elif "lift" in line.lower() and "()" in line:
                cl_line = lines[i+2]
                cl = float(cl_line.split()[-1])
                
        return cl, cd
    except Exception as e:
        print(f"Error parsing CFD text results: {e}")
        return None, None
'''
def extract_aerodynamic_data(path):
    """Reads the last iteration's Cd and Cl from a Fluent report file."""
    try:
        with open(path, 'r') as f:
            lines = [l.strip() for l in f if l.strip()]

        # Header line looks like: "Iteration" "cd-wing" "cl-wing"
        header = next(l for l in lines if l.startswith('"Iteration"'))
        names = [n.strip('"') for n in header.split()]

        # Data lines start with a number
        data = [l for l in lines if l.split()[0].isdigit()]
        last = data[-1].split()

        cd = float(last[names.index("cd-wing")])
        cl = float(last[names.index("cl-wing")])
        return cl, cd
    except Exception as e:
        print(f"Error parsing report file: {e}")
        return None, None
# ==============================================================================
# 2. THE PILOT EXECUTION LOOP
# ==============================================================================

if __name__ == "__main__":
    output_directory = os.path.expanduser("~/aerodynamics_dataset")
    master_log_path = os.path.join(output_directory, "lhs_master_log.csv")
    template_file = os.path.join(output_directory, "template.wbjn")
    
    lhs_df = pd.read_csv(master_log_path)
    pilot_batch_df = lhs_df.head(1)
    
    for index, row in pilot_batch_df.iterrows():
        run_id = int(row['run_id'])
        if pd.notna(row['C_L']):
            print(f"Run {run_id} already contains data. Skipping.")
            continue
            
        print(f"\n--- Starting Automated Evaluation for Run ID: {run_id} ---")
        
        run_folder = os.path.join(output_directory, f"run_{run_id:03d}")
        os.makedirs(run_folder, exist_ok=True)
        
        json_config_file = os.path.join(run_folder, "wing_config.json")
        current_step_file = os.path.join(run_folder, f"wing_{run_id}.step")
        current_cfd_results = os.path.join(run_folder, f"results_{run_id}.txt")
        current_wbpj_file = os.path.join(run_folder, f"simulation_{run_id}.wbpj")
        
        # 1. Export JSON to the specific run directory
        export_json_for_fusion(row, run_id, json_config_file)
        
        # 2. Update the pointer file so Fusion 360 knows which folder to read from
        pointer_file = "C:/Users/student/Desktop/ML_Pro/active_run.txt"
        with open(pointer_file, 'w') as f:
            f.write(run_folder.replace('\\', '/'))
            
        # 3. Trigger CAD Generation 
        cad_success = trigger_fusion360(run_id, current_step_file)
        
        if not cad_success:
            print(f"Run {run_id} failed at CAD generation. Make sure Fusion 360 exported the STEP file.")
            continue
            
        # 4. Trigger ANSYS Meshing & CFD
        run_ansys_batch(run_id, current_step_file, current_cfd_results, current_wbpj_file, template_file, run_folder)
        
        # 5. Extract Data and Update Ledger
        if os.path.exists(current_cfd_results):
            cl, cd = extract_aerodynamic_data(current_cfd_results)
            if cl is not None and cd is not None:
                lhs_df.at[index, 'C_L'] = cl
                lhs_df.at[index, 'C_D'] = cd
                lhs_df.to_csv(master_log_path, index=False)
                print(f"Run {run_id} Success: Cl={cl}, Cd={cd}")
            else:
                print(f"Run {run_id}: Failed to parse data.")
        else:
            print(f"Run {run_id}: ANSYS failed to produce results.")
