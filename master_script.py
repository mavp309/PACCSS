import os
import pandas as pd
import json
import subprocess
import time

def run_ansys_batch(run_id, step_input_path, csv_output_path, wbpj_output_path, template_file):
    """Reads the template, injects iteration paths, and executes headless ANSYS 18.2."""
    with open(template_file, 'r') as file:
        script_content = file.read()
    
    # IronPython strictly requires forward slashes for all injected paths[cite: 2, 4]
    script_content = script_content.replace('<<INPUT_STEP_PATH>>', step_input_path.replace('\\', '/'))
    script_content = script_content.replace('<<OUTPUT_CSV_PATH>>', csv_output_path.replace('\\', '/'))
    script_content = script_content.replace('<<OUTPUT_WBPJ_PATH>>', wbpj_output_path.replace('\\', '/'))
    
    # Save the iteration-specific journal in the main directory
    run_script_path = os.path.expanduser(f"~/aerodynamics_dataset/run_pipeline_{run_id}.wbjn")
    with open(run_script_path, 'w') as file:
        file.write(script_content)
        
    cmd = [
        r"C:\Program Files\ANSYS Inc\v182\Framework\bin\Win64\runwb2.exe",
        "-B", "-R", run_script_path
    ]
    
    try:
        subprocess.run(cmd, check=True)
    except subprocess.CalledProcessError as e:
        print(f"Failure: Run ID {run_id} crashed during ANSYS execution. Error: {e}")
    finally:
        if os.path.exists(run_script_path):
            os.remove(run_script_path)

def export_json_for_fusion(row, run_id, run_directory):
    """Writes the specific variables for a single LHS iteration into the isolated run folder."""
    config_data = {
        "run_id": int(run_id),
        "planform_area": 20000.0,
        "aspect_ratio": float(row['aspect_ratio']),
        "taper_ratio": float(row['taper_ratio']),
        "twist_tip_deg": float(row['twist_tip_deg']),
        "naca_string": "2412",
        "angle_of_attack": float(row['angle_of_attack'])
    }
    
    config_path = os.path.join(run_directory, "wing_config.json")
    with open(config_path, 'w') as f:
        json.dump(config_data, f, indent=4)

if __name__ == "__main__":
    output_directory = os.path.expanduser("~/aerodynamics_dataset")
    master_log_path = os.path.join(output_directory, "lhs_master_log.csv")
    lhs_df = pd.read_csv(master_log_path)
    template_file = os.path.join(output_directory, "template.wbjn")
    
    for index, row in lhs_df.iterrows():
        run_id = int(row['run_id'])
        if pd.notna(row['C_L']):
            continue
            
        # 1. Create a dedicated folder for this specific iteration
        run_folder = os.path.join(output_directory, f"run_{run_id:03d}")
        os.makedirs(run_folder, exist_ok=True)
        
        # 2. Define isolated paths inside the new folder
        json_config_file = os.path.join(run_folder, "wing_config.json")
        current_step_file = os.path.join(run_folder, f"wing_{run_id}.step")
        current_cfd_results = os.path.join(run_folder, f"results_{run_id}.csv")
        current_wbpj_file = os.path.join(run_folder, f"simulation_{run_id}.wbpj")
        
        # 3. Generate JSON and Trigger CAD
        export_json_for_fusion(row, run_id, run_folder)
        
        # Note: You must update your Fusion 360 API script to read 'json_config_file' 
        # and export the STEP to 'current_step_file' before executing ANSYS[cite: 3].
        
        # 4. Run ANSYS Batch if CAD was successfully generated
        if os.path.exists(current_step_file):
            run_ansys_batch(run_id, current_step_file, current_cfd_results, current_wbpj_file, template_file)