import numpy as np
import pandas as pd
import json
import os
from scipy.stats import qmc

# lhs design space configuration

# engineering boundaries for 7 active geometric/operational variables
BOUNDS = {
    "aspect_ratio": [5.0, 10.0],
    "taper_ratio": [0.4, 1.0],
    "twist_tip_deg": [-5.0, 0.0],   
    "angle_of_attack": [0.0, 15.0],
    "naca_m": [0.0, 6.0],       # Digit 1: Max camber (0% to 6%)
    "naca_p": [2.0, 7.0],       # Digit 2: Position of max camber (20% to 70%)
    "naca_t": [9.0, 24.0]       # Digits 3 & 4: Max thickness (9% to 24%)
}

# Fixed parameter for every wing
PLANFORM_AREA_CM2 = 20000.0 


# latin hypercube sampling

def generate_lhs_matrix(num_samples):
    dimensions = len(BOUNDS)
    sampler = qmc.LatinHypercube(d=dimensions)
    sample_matrix = sampler.random(n=num_samples)
    
    lower_bounds = [BOUNDS[key][0] for key in BOUNDS]
    upper_bounds = [BOUNDS[key][1] for key in BOUNDS]
    scaled_samples = qmc.scale(sample_matrix, lower_bounds, upper_bounds)
    
    df = pd.DataFrame(scaled_samples, columns=BOUNDS.keys())
    df.index.name = "run_id"
    
    # overwrite the continuous NACA samples with rounded integers
    df['naca_m'] = df['naca_m'].round().astype(int)
    df['naca_p'] = df['naca_p'].round().astype(int)
    df['naca_t'] = df['naca_t'].round().astype(int)
    
    df['C_L'] = None
    df['C_D'] = None
    
    return df


# save config: make json
def export_json_for_fusion(row, run_id, output_dir):
    # Construct the 4-digit string (m=2, p=4, t=12 --> "2412")
    naca_string = f"{int(row['naca_m'])}{int(row['naca_p'])}{int(row['naca_t']):02d}"
    
    config_data = {
        "run_id": int(run_id),
        "planform_area": PLANFORM_AREA_CM2,
        "aspect_ratio": float(row['aspect_ratio']),
        "taper_ratio": float(row['taper_ratio']),
        "twist_tip_deg": float(row['twist_tip_deg']),
        "naca_string": naca_string,
        "angle_of_attack": float(row['angle_of_attack'])
    }
    # creates separate for each wing config and creates a .json file containing wing parameters 
    run_folder = os.path.join(output_dir, f"run_{int(run_id):03d}")
    os.makedirs(run_folder, exist_ok=True)
    
    config_path = os.path.join(run_folder, "wing_config.json")
    with open(config_path, 'w') as f:
        json.dump(config_data, f, indent=4)


# execute
if __name__ == "__main__":
    output_directory = os.path.expanduser("~/ML_Aero/aerodynamics_dataset")
    os.makedirs(output_directory, exist_ok=True)
    
    total_iterations = 500  
    
    lhs_df = generate_lhs_matrix(total_iterations)
    
    csv_path = os.path.join(output_directory, "lhs_master_log.csv")
    lhs_df.to_csv(csv_path)
    print(f"Saved expanded master LHS matrix ({total_iterations} points) to: {csv_path}")
