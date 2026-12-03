# Pipeline for Automated CAD file Generation and CFD Simulation of a small family of wings
This project has been developed as dataset-generation part of a machine learning project, an attempt to make an ML model to predict coefficient of lift (C<sub>L</sub>) and coefficient of drag (C<sub>D</sub>) on a small regime of wings. This project does the following:
1. Uses Latin Hypercube Sampling to generate features of data points (X), each data point describes a wing with following features:
   - NACA profile which encodes:
       1. Max camber of the wing (m)
       2. Position of max camber (p)
       3. Max thickness of the wing (t)
   - Aspect Ratio of the wing
   - Taper Ratio of the wing
   - Twist Angle of the angle
   - Angle of attack
2. Gathering all points in a CSV file, the pipeline proceeds to generate CAD models of each wing using features by each data point (.step format) using Autodesk Fusion.
3. CFD is then performed on each wing using ANSYS FLUENT 18.2.
4. Lift and Drag reports (.out files) are generated during the simulations, and the pipleine extracts the final values of C<sub>L</sub> and C<sub>D</sub> from their respective report files into a CSV file along with its X values.

## Project Structure
```bash
├── └── │
ML_Aero/
├──aerodynamic_dataset/
```
