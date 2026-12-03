# reference: https://mesa.readthedocs.io/stable/tutorials/4_adding_space.html

import numpy as np
import matplotlib.pyplot as plt # en lugar de seaborn como en el tutorial
from traffic_base.model import CityModel
from traffic_base.agent import Car
import os # para leer la variable CITY_MAP de la terminal

# leemos el mapa a usar
MAP = os.environ.get("CITY_MAP", "2025_base.txt")
STEPS = 1000

# creamos modelo con el mapa
model = CityModel(map_path=MAP)

# arreglo con numpy del tamaño del grid lleno de ceros
# hoja de conteo, una casilla por celda
heat = np.zeros((model.width, model.height))

# corremos la simulacion y en cada step contamos los autos de cada celda
for _ in range(STEPS):
    if not model.running: # ya termino la simulacion?
        break # si si, salimos del loop
    model.step() # si no, avanza un step

    for cell in model.grid.all_cells: # contamos
        heat[cell.coordinate] +=  sum(isinstance(obj, Car) for obj in cell.agents) # para cada obj en la celda es car? se suman los que si

print(heat.sum(), heat.max())

# Graficamos usando pyplot
plt.figure(figsize=(8, 8)) # tamaño del mapa de calor 8x8
plt.title(f"Traffic Heatmap ({MAP})")# titulo con el nombre del mapa
plt.imshow(heat.T, cmap="hot") # sin origin lower, pone la y=0 arriba para que sea igual que webgl
plt.colorbar(label="Car steps per cell")
plt.xlabel("x")
plt.ylabel("y")
name = MAP.replace(".txt", "")
plt.savefig(f"heatmap_{name}.png", dpi=150, bbox_inches="tight") # bbox_inches ajusta el mapa al contenido
plt.show()

# para correr:
# python heatmap.py
# CITY_MAP=2023_base.txt python heatmap.py

# negro -> 0, nunca hubo un auto ahí, son los edificios o calles sin uso
# rojo oscuro -> 50-150, calle normal: los autos pasan y siguen
# rojo -> 200, empiezan a acumularse los autos
# naranja / amarillo -> 300-400 tráfico frecuente
# blanco -> 580, la celda mas ocupada de todo el mapa