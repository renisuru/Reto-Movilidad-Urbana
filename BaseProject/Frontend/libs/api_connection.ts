/*
 * Functions to connect to an external API to get the coordinates of agents
 *
 * Gilberto Echeverria
 * 2026-09-04
 */


'use strict';

import { randomColor } from '../libs/color.ts';
import { Object3DProgram } from './object3d_multi_shader';
import { Scene } from '../libs/scene_multi_shader.js';

// Define the agent server URI
const agent_server_uri = "http://localhost:8585/";
export const metricsCsvUrl = agent_server_uri + "getMetricsCsv";  // Reuse the backend URL for the CSV download link.

// Traffic data returned by the backend with each simulation step.
export type TrafficMetrics = {
    step: number;  // Simulation step.
    arrived_cars: number;  // Total arrivals.
    average_trip_steps: number | null;  // Average duration of completed trips, when available.
    stopped_cars: number;  // Cars that stayed in the same cell during this step.
    recalculations: number; // Total route recalculations.
};

// Initialize arrays to store agents and obstacles
export const agents: Object3DProgram[] = [];
export const obstacles: Object3DProgram[] = [];

// Define the data object to send to the server
const initData = {
    NAgents: 3,
    width: 28,
    height: 28
};


/* FUNCTIONS FOR THE INTERACTION WITH THE MESA SERVER */

export type MapSize = { width: number; height: number };  


export async function initAgentsModel(): Promise<MapSize> {  
    try {
        // Send a POST request to the agent server to initialize the model
        let response = await fetch(agent_server_uri + "init", {
            method: 'POST',
            headers: { 'Content-Type':'application/json' },
            body: JSON.stringify(initData)
        });

        // Check if the response was successful
        if (response.ok) {
            // Parse the response as JSON and log the message
            let result = await response.json();
            console.log(result.message);
            const { width, height } = result;  
            if (Number.isSafeInteger(width) && width > 0 && Number.isSafeInteger(height) && height > 0) {  // Accept valid map dimensions only.
                return { width, height };  
            }  
        }

    } catch (error) {
        // Log any errors that occur during the request
        console.log(error);
    }
    return { width: initData.width, height: initData.height }; 
}

// typescript table with the angle for each direction
const angles = {"Up": 0, "Right": Math.PI /2, "Down": Math.PI, "Left": -Math.PI/2}

/*
 * Retrieves the current positions of all agents from the agent server.
 */
export async function getAgents(
    scene: Scene,
    name: string,
) {
    try {
        // Send a GET request to the agent server to retrieve the agent positions
        let response = await fetch(agent_server_uri + "getAgents");

        // Check if the response was successful
        if (response.ok) {
            // Parse the response as JSON
            let result = await response.json();

            // Log the agent positions
            //console.log("getAgents positions: ", result.positions)

            // Check if the agents array is empty
            if (agents.length == 0) {
                // Create new agents and add them to the agents array
                for (const agent of result.positions) {
                    const newAgent = scene.duplicateObject(name + agent.id, name, randomColor());
                    newAgent.id = agent.id;
                    newAgent.setPosition(agent.x, agent.y, agent.z);
                    newAgent.transforms.rr.y = angles[agent.dir]; // Look up the heading and store it as the object's Y rotation.
                    // Store the initial position
                    newAgent['oldPosArray'] = newAgent.posArray;
                    agents.push(newAgent);
                }
                // Log the agents array
                //console.log("Agents:", agents);

            } else {
                // Update the positions of existing agents
                for (const agent of result.positions) {
                    const current_agent = agents.find((object3d) => object3d.id == agent.id);

                    // Check if the agent exists in the agents array
                    if(current_agent != undefined){
                        // Update the agent's position
                        current_agent.oldPosArray = current_agent.posArray;
                        current_agent.setPosition(agent.x, agent.y, agent.z);
                        current_agent.transforms.rr.y = angles[agent.dir]; 
                    } else {
                        // if the agent is undefined, means that it was born during the simulation, so we create its 3d object
                        const newAgent = scene.duplicateObject(name + agent.id, name, randomColor());
                        newAgent.id = agent.id;
                        newAgent.setPosition(agent.x, agent.y, agent.z);
                        newAgent.transforms.rr.y = angles[agent.dir]; 
                        // Store the initial position
                        newAgent['oldPosArray'] = newAgent.posArray;
                        agents.push(newAgent);
                    }
                }

                    //console.log("OLD: ", current_agent.oldPosArray,
                    //            " NEW: ", current_agent.posArray);

                // Remove the agents that the server stops sending, that reached their destination
                const activeIds = new Set(result.positions.map((agent) => agent.id));
                for (let i = agents.length - 1; i >= 0; i--) {
                    if (!activeIds.has(agents[i].id)) {
                        agents.splice(i, 1);
                    }
                }
            }
            return true;  
        }

    } catch (error) {
        // Log any errors that occur during the request
        console.log(error);
    }
}

/*
 * Retrieves the current positions of all obstacles from the agent server.
 */
export async function getObstacles(
    scene: Scene,
    names: string[], // recieves a list of names
) {
    try {
        // Send a GET request to the agent server to retrieve the obstacle positions
        let response = await fetch(agent_server_uri + "getObstacles");

        // Check if the response was successful
        if (response.ok) {
            // Parse the response as JSON
            let result = await response.json();

            // Create new obstacles and add them to the obstacles array
            for (const obstacle of result.positions) {
                const randomNumber = Math.random(); // Random number between 0 and 1.
                const randomIndex = Math.floor(randomNumber * names.length); 
                const name = names[randomIndex];
                const newObstacle = scene.duplicateObject(name + obstacle.id, name, randomColor());
                newObstacle.id = obstacle.id;
                newObstacle.geometryName = name; // Store the selected model for this obstacle.
                newObstacle.setPosition(obstacle.x, 0.5, obstacle.z);
                obstacles.push(newObstacle);
            }
            // Log the obstacles array
            //console.log("Obstacles:", obstacles);
        }

    } catch (error) {
        // Log any errors that occur during the request
        console.log(error);
    }
}

export type TrafficLightPosition = { x: number; y: number; z: number; state: boolean };  // Traffic signal light positions and colors.

// Read the current colors from Flask.
export async function getTrafficLights(): Promise<TrafficLightPosition[] | undefined> {
    try {
        const response = await fetch(agent_server_uri + "getTrafficLights");
        if (response.status === 404) return [];
        if (!response.ok) throw new Error(`getTrafficLights: HTTP ${response.status}`);
        const result: { positions: TrafficLightPosition[] } = await response.json();
        return result.positions;  // Positions and colors.
    } catch (error) {
        console.error("No se pudieron consultar los semáforos:", error);
        return undefined;
    }
}

// Fetch coordinates for roads and destinations.
async function getMapPositions(endpoint: "getRoads" | "getDestinations"): Promise<{ x: number; z: number }[]> {
    try {
        const response = await fetch(agent_server_uri + endpoint);
        if (response.status === 404) {
            return [];  // Return an empty list if the request fails.
        }
        if (!response.ok) {
            throw new Error(`${endpoint}: HTTP ${response.status}`);
        }
        const result = await response.json();
        return result.positions;  // Return the coordinates.
    } catch (error) {
        console.error(`No se pudo consultar ${endpoint}:`, error);
        return []; // Return an empty list if the request fails.
    }
}

// Fetch the road cells that make up the city floor.
export function getRoads(): Promise<{ x: number; z: number }[]> {  // Keep the query used to render the floor.
    return getMapPositions("getRoads");  // Select the roads endpoint.
}

// Fetch the destinations.
export function getDestinations(): Promise<{ x: number; z: number }[]> {  // Return the coordinates of every D cell.
    return getMapPositions("getDestinations");  // Select the destinations endpoint.
}
/*
 * Updates the agent positions by sending a request to the agent server.
 */
export async function update(
    scene: Scene,
    name: string,
    onMetrics?: (metrics: TrafficMetrics) => void,  // Update the panel when the server sends metrics.
    spawnInterval?: number,
) {
    try {
        // Send a request to the agent server to update the agent positions
        const url = new URL("update", agent_server_uri);
        if (spawnInterval !== undefined) url.searchParams.set("spawnInterval", String(spawnInterval));
        const response = await fetch(url.toString());

        // Check if the response was successful
        if (response.ok) {
            if (onMetrics) {  // Read the payload only for a scene with a metrics panel.
                const result: { metrics?: TrafficMetrics } = await response.json();  // Read the metrics from the same /update response.
                if (result.metrics) onMetrics(result.metrics);  // The basic demo may omit this field.
            }  // Finish updating the panel.
            // Retrieve the updated agent positions
            return await getAgents(scene, name);  
            // Log a message indicating that the agents have been updated
            //console.log("Updated agents");
        }

    } catch (error) {
        // Log any errors that occur during the request
        console.log(error);
    }
}
