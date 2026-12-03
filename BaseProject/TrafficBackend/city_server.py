# TC2008B. Multi-Agent Systems and Computer Graphics
# Python flask server to interact with webGL.
# Octavio Navarro. 2024

import csv  # Write simulation metrics as CSV.
import io  # Build the CSV in memory for download.
import os
from flask import Flask, Response, request, jsonify  # Use Response to send the CSV file.
from flask_cors import CORS, cross_origin
from traffic_base.agent import Car, Destination, Obstacle, Road, Traffic_Light
from traffic_base.model import CityModel

number_agents = 10
cityModel = None
currentStep = 0

# This application will be used to interact with WebGL
app = Flask("Traffic example")
# Read CITY_MAP at startup, defaulting to 2025_base.txt.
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
            # Read NAgents from the JSON payload and convert it to an integer.
            requested_agents = int((request.get_json(silent=True) or {}).get("NAgents"))
            # Reject negative car counts.
            if requested_agents < 0:
                raise ValueError("NAgents must be nonnegative")
        # Return an error if the provided count cannot be read.
        except (AttributeError, OverflowError, TypeError, ValueError):
            return jsonify({"message": "NAgents must be a nonnegative integer"}), 400

    # Load the map before replacing the active simulation.
    try:
        # Create a model with the requested cars and map.
        model = CityModel(requested_agents, map_path=app.config["CITY_MAP"])
    except (OSError, ValueError) as error: # Handle file and map validation errors.
        app.logger.error("Cannot initialize city map: %s", error) # Log the cause of the failure.
        return jsonify({"message": "Cannot load CITY_MAP. Check the server log."}), 500

    cityModel = model # Publish the newly loaded model as the active simulation.
    number_agents = requested_agents
    currentStep = 0  # Reset the step counter for the new simulation.
    return jsonify(
       
        {  # Build the dictionary that Flask returns as JSON.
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


# Collect the positions of the requested agent type and return them as JSON.
def _get_map_positions(agent_type):  # Accept the agent class to look for.
    model = cityModel
    if model is None:
        return jsonify({"message": "Initialize the model with /init first."}), 409

    positions = []  # Collect the matching positions.
    for cell in model.grid:
        x, z = cell.coordinate  # Use the second Mesa coordinate as Z in WebGL.
        for agent in cell.agents:  # Inspect the agents in the cell.
            if isinstance(agent, agent_type):  # Select agents of the requested class.
                position = {"id": str(agent.unique_id), "x": x, "y": 1, "z": z}  # Store the ID as text and set the Y coordinate to 1.
                if isinstance(agent, Traffic_Light):  # Add the state for traffic signals.
                    position["state"] = agent.state  # True means green and False means red.

                if isinstance(agent, Road): # Add the direction for road agents.
                    position["dir"] = agent.direction # Send the road heading for drawing lane markings.
                positions.append(position)

    return jsonify({"positions": positions})  # Return the complete list after scanning the map.



# Road positions.
@app.route("/getRoads", methods=["GET"])
@cross_origin()
def getRoads():
    return _get_map_positions(Road) # Return the positions of all Road agents.


# Destination positions.
@app.route("/getDestinations", methods=["GET"])
@cross_origin()
def getDestinations():
    return _get_map_positions(Destination)


# Traffic signal positions and current colors.
@app.route("/getTrafficLights", methods=["GET"])
@cross_origin()
def getTrafficLights():
    return _get_map_positions(Traffic_Light)


# CSV metrics.
@app.route("/getMetricsCsv", methods=["GET"])  
@cross_origin() 
def getMetricsCsv():  
    model = cityModel 
    if model is None: 
        return jsonify({"message": "Initialize the model with /init first."}), 409 
    output = io.StringIO(newline="")  # Open an in-memory text stream.
    fields = ("step", "arrived_cars", "average_trip_steps", "stopped_cars", "recalculations", "spawned_cars", "active_cars")  
    writer = csv.DictWriter(output, fieldnames=fields)  # Each dictionary represents a CSV row.
    writer.writeheader()  
    writer.writerows(model.metrics)  
    return Response(  
        output.getvalue(),  
        mimetype="text/csv", 
        headers={"Content-Disposition": "attachment; filename=traffic_metrics.csv"},  # Suggest a filename for the download.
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
                    "metrics": cityModel.metrics[-1],  # Send the panel the same row that is stored for the CSV.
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
