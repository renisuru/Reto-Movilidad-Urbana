# TC2008B. Sistemas Multiagentes y Gráficas Computacionales
# Python flask server to interact with webGL.
# Octavio Navarro. 2024

import csv  # Para escribir las métricas en formato CSV.
import io  # Permite crear el CSV en memoria al descargarlo.
import os
from flask import Flask, Response, request, jsonify  # Response permite devolver un archivo CSV.
from flask_cors import CORS, cross_origin
from traffic_base.agent import Car, Destination, Obstacle, Road, Traffic_Light
from traffic_base.model import CityModel

number_agents = 10
cityModel = None
currentStep = 0

# This application will be used to interact with WebGL
app = Flask("Traffic example")
# Lee la variable de entorno CITY_MAP al arrancar y usa 2025_base.txt si no está definida.
app.config["CITY_MAP"] = os.environ.get("CITY_MAP", "2025_base.txt")
cors = CORS(app, origins=["http://localhost"])


# This route will be used to send the parameters of the simulation to the server.
# The servers expects a POST request with the parameters in a.json.
@app.route("/init", methods=["GET", "POST"])
@cross_origin()
def initModel():
    global currentStep, cityModel, number_agents

    requested_agents = number_agents

    if request.method == "POST":
        try:
            # Lee NAgents del JSON e intenta convertirlo a entero
            requested_agents = int((request.get_json(silent=True) or {}).get("NAgents"))
            # Detecta si la cantidad de autos es negativa y manda msj de error
            if requested_agents < 0:
                raise ValueError("NAgents must be nonnegative")
        # Otro msj de error si hay problemas al leer algo
        except (AttributeError, OverflowError, TypeError, ValueError):
            return jsonify({"message": "NAgents must be a nonnegative integer"}), 400

    # Un try para intentar cargar el mapa antes de reemplazar la simulación que ya está activa
    try:
        # Crea un modelo con los autos y el mapa 
        model = CityModel(requested_agents, map_path=app.config["CITY_MAP"])
    except (OSError, ValueError) as error: # Captura errores de lectura del archivo o del mapa.
        app.logger.error("Cannot initialize city map: %s", error) # Causa del problema
        return jsonify({"message": "Cannot load CITY_MAP. Check the server log."}), 500

    cityModel = model #Si todo carga bn, publica nuevo modelo activo
    number_agents = requested_agents
    currentStep = 0  # Nueva simulación = Reinicia el contador de pasos
    return jsonify(
       
        {  # Abre el diccionario que Flask convertirá a una respuesta JSON.
            "message": f"Model initialized. Size: {model.width}x{model.height}",
            "map": model.map_path.name,
            "width": model.width,
            "height": model.height,
        }
    )


# This route will be used to get the positions of the agents
@app.route("/getAgents", methods=["GET"])
@cross_origin()
def getAgents():
    global cityModel

    if request.method == "GET":
        # Get the positions of the agents and return them to WebGL in JSON.json.t.
        # Note that the positions are sent as a list of dictionaries, where each dictionary has the id and position of an agent.
        # The y coordinate is set to 1, since the agents are in a 3D world. The z coordinate corresponds to the row (y coordinate) of the grid in mesa.
        try:
            agentCells = cityModel.grid.all_cells.select(
                lambda cell: any(isinstance(obj, Car) for obj in cell.agents)
            ).cells
            # print(f"CELLS: {agentCells}")

            agents = [
                (cell.coordinate, agent)
                for cell in agentCells
                for agent in cell.agents
                if isinstance(agent, Car)
            ]
            # print(f"AGENTS: {agents}")

            agentPositions = [
                {"id": str(a.unique_id), "x": coordinate[0], "y": 1, "z": coordinate[1], "dir": a.direction}
                for (coordinate, a) in agents
            ]
            # print(f"AGENT POSITIONS: {agentPositions}")

            return jsonify({"positions": agentPositions})
        except Exception as e:
            print(e)
            return jsonify({"message": "Error with the agent positions"}), 500


# This route will be used to get the positions of the obstacles
@app.route("/getObstacles", methods=["GET"])
@cross_origin()
def getObstacles():
    global cityModel

    if request.method == "GET":
        try:
            # Get the positions of the obstacles and return them to WebGL in JSON.json.t.
            # Same as before, the positions are sent as a list of dictionaries, where each dictionary has the id and position of an obstacle.

            obstacleCells = cityModel.grid.all_cells.select(
                lambda cell: any(isinstance(obj, Obstacle) for obj in cell.agents)
            )
            # print(f"CELLS: {agentCells}")

            agents = [
                (cell.coordinate, agent)
                for cell in obstacleCells
                for agent in cell.agents
                if isinstance(agent, Obstacle)
            ]
            # print(f"AGENTS: {agents}")

            obstaclePositions = [
                {"id": str(a.unique_id), "x": coordinate[0], "y": 1, "z": coordinate[1]}
                for (coordinate, a) in agents
            ]
            # print(f"OBSTACLE POSITIONS: {obstaclePositions}")

            return jsonify({"positions": obstaclePositions})
        except Exception as e:
            print(e)
            return jsonify({"message": "Error with obstacle positions"}), 500


# Propósito: reunir las posiciones del tipo de agente solicitado y devolverlas en JSON.
def _get_map_positions(agent_type):  # Recibe la clase de agente que debe buscar.
    model = cityModel
    if model is None:
        return jsonify({"message": "Initialize the model with /init first."}), 409

    positions = []  #Lista donde se guardarán los resultados.
    for cell in model.grid:
        x, z = cell.coordinate  # Usa la segunda coordenada de Mesa como Z en WebGL.
        for agent in cell.agents:  # Agentes presentes en la celda.
            if isinstance(agent, agent_type):  # Selecciona solo los agentes de la clase solicitada.
                position = {"id": str(agent.unique_id), "x": x, "y": 1, "z": z}  # Guarda el ID como texto y fija la altura Y en 1.
                if isinstance(agent, Traffic_Light):  # Si el agente es semáforo
                    position["state"] = agent.state  # True es verde y False es rojo.

                if isinstance(agent, Road): # si el agente es calle
                    position["dir"] = agent.direction # sentido de la calle, up/down/left/right, para las rayas del carril
                positions.append(position)

    return jsonify({"positions": positions})  # Envía la lista completa después de recorrer el mapa.



# Posiciones de las calles
@app.route("/getRoads", methods=["GET"])
@cross_origin()
def getRoads():
    return _get_map_positions(Road) # le pide a la funcion get_map_positions todas las roads


# Posiciones de los destinos
@app.route("/getDestinations", methods=["GET"])
@cross_origin()
def getDestinations():
    return _get_map_positions(Destination)


# Posiciones y los colores actuales de los semáforos.
@app.route("/getTrafficLights", methods=["GET"])
@cross_origin()
def getTrafficLights():
    return _get_map_positions(Traffic_Light)


# Métricas en csv
@app.route("/getMetricsCsv", methods=["GET"])  
@cross_origin() 
def getMetricsCsv():  
    model = cityModel 
    if model is None: 
        return jsonify({"message": "Initialize the model with /init first."}), 409 
    output = io.StringIO(newline="")  # Abre un archivo de texto en memoria.
    fields = ("step", "arrived_cars", "average_trip_steps", "stopped_cars", "recalculations", "spawned_cars", "active_cars")  
    writer = csv.DictWriter(output, fieldnames=fields)  # Diccionario = fila del csv
    writer.writeheader()  
    writer.writerows(model.metrics)  
    return Response(  
        output.getvalue(),  
        mimetype="text/csv", 
        headers={"Content-Disposition": "attachment; filename=traffic_metrics.csv"},  # Sugiere un nombre para guardar el archivo.
    )  


# This route will be used to update the model
@app.route("/update", methods=["GET"])
@cross_origin()
def updateModel():
    global currentStep, cityModel
    if request.method == "GET":
        if "spawnInterval" in request.args:
            interval = request.args.get("spawnInterval", type=int)
            if interval is None or not 1 <= interval <= 60:
                return jsonify({"message": "spawnInterval must be an integer between 1 and 60"}), 400
            if cityModel is None:
                return jsonify({"message": "Initialize the model with /init first."}), 409
            cityModel.spawn_interval = interval
        try:
            # Update the model and return a message to WebGL saying that the model was updated successfully
            cityModel.step()
            currentStep += 1
            return jsonify(
                {
                    "message": f"Model updated to step {currentStep}.",
                    "currentStep": currentStep,
                    "metrics": cityModel.metrics[-1],  # Envía al panel la misma fila que se guarda para el CSV.
                }
            )
        except Exception as e:
            print(e)
            return jsonify({"message": "Error during step."}), 500


if __name__ == "__main__":
    # Run the flask server in port 8585
    host = os.environ.get("FLASK_HOST", "localhost")
    port = int(os.environ.get("FLASK_PORT", "8585"))
    debug = os.environ.get("FLASK_DEBUG", "true").lower() in ("1", "true", "yes")
    app.run(host=host, port=port, debug=debug)
