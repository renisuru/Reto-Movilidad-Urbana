# reference: https://mesa.readthedocs.io/stable/tutorials/4_adding_space.html

import numpy as np
import matplotlib.pyplot as plt # Use Matplotlib in place of Seaborn from the tutorial.
from traffic_base.model import CityModel
from traffic_base.agent import Car
import os # Read CITY_MAP from the environment.

# Read the selected map.
MAP = os.environ.get("CITY_MAP", "2025_base.txt")
STEPS = 1000

# Create the model with the selected map.
model = CityModel(map_path=MAP)

# Create a grid-sized NumPy array filled with zeros.
# Keep one counter per cell.
heat = np.zeros((model.width, model.height))

# Run the simulation and count cars in each cell at every step.
for _ in range(STEPS):
    if not model.running: # Check whether the simulation has ended.
        break # Stop the loop if it has ended.
    model.step() # Otherwise, advance one step.

    for cell in model.grid.all_cells: # contamos
        heat[cell.coordinate] +=  sum(isinstance(obj, Car) for obj in cell.agents) # Count the Car agents in the cell.

print(heat.sum(), heat.max())

# Graficamos usando pyplot
plt.figure(figsize=(8, 8)) # Set the heatmap figure size to 8 by 8 inches.
plt.title(f"Traffic Heatmap ({MAP})")# Use the map name as the figure title.
plt.imshow(heat.T, cmap="hot") # The default origin places Y = 0 at the top.
plt.colorbar(label="Car steps per cell")
plt.xlabel("x")
plt.ylabel("y")
name = MAP.replace(".txt", "")
plt.savefig(f"heatmap_{name}.png", dpi=150, bbox_inches="tight") # Fit the output bounds to its contents.
plt.show()

# Run from the terminal:
# python heatmap.py
# CITY_MAP=2023_base.txt python heatmap.py

# Black -> 0. Buildings or roads that no car visited.
# Dark red -> 50–150. Normal road traffic.
# Red -> 200. Cars begin to accumulate.
# Orange or yellow -> 300–400. Frequent traffic.
# White -> 580. The busiest cell on this map.