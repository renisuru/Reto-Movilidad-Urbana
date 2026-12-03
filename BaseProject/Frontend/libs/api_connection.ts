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
export const metricsCsvUrl = agent_server_uri + "getMetricsCsv";  // Reutiliza la dirección del backend para el enlace de descarga.

// Datos que el backend de tráfico incluye junto con cada paso.
export type TrafficMetrics = {
    step: number;  // Paso de la simulación.
    arrived_cars: number;  // Llegadas acumuladas.
    average_trip_steps: number | null;  // Promedio de los viajes completados, si los hay.
    stopped_cars: number;  // Autos que se quedaron en su celda durante este paso.
    recalculations: number; // Recalculos de ruta acumulados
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
            if (Number.isSafeInteger(width) && width > 0 && Number.isSafeInteger(height) && height > 0) {  // Acepta únicamente dimensiones válidas.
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
                    newAgent.transforms.rr.y = angles[agent.dir]; // busca en la tabla de arriba el ángulo de su direccion y lo guarda como la rotacion en Y del objeto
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
                const randomNumber = Math.random(); // numero random entre 0 y 1
                const randomIndex = Math.floor(randomNumber * names.length); 
                const name = names[randomIndex];
                const newObstacle = scene.duplicateObject(name + obstacle.id, name, randomColor());
                newObstacle.id = obstacle.id;
                newObstacle.geometryName = name; // guardamos el modelo que le toco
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

export type TrafficLightPosition = { x: number; y: number; z: number; state: boolean };  // Luz: dónde y de qué color

//Lee los colores actuales desde Flask
export async function getTrafficLights(): Promise<TrafficLightPosition[] | undefined> {
    try {
        const response = await fetch(agent_server_uri + "getTrafficLights");
        if (response.status === 404) return [];
        if (!response.ok) throw new Error(`getTrafficLights: HTTP ${response.status}`);
        const result: { positions: TrafficLightPosition[] } = await response.json();
        return result.positions;  // Posiciones y colores
    } catch (error) {
        console.error("No se pudieron consultar los semáforos:", error);
        return undefined;
    }
}

// Obtener las coordenadas de las calles y los destinos
async function getMapPositions(endpoint: "getRoads" | "getDestinations"): Promise<{ x: number; z: number }[]> {
    try {
        const response = await fetch(agent_server_uri + endpoint);
        if (response.status === 404) {
            return [];  //Piso vacío si la consulta falla
        }
        if (!response.ok) {
            throw new Error(`${endpoint}: HTTP ${response.status}`);
        }
        const result = await response.json();
        return result.positions;  // Entrega las coordenadas
    } catch (error) {
        console.error(`No se pudo consultar ${endpoint}:`, error);
        return []; //Piso vacío si la consulta falla
    }
}

// Obtener las calles que forman el piso de la ciudad.
export function getRoads(): Promise<{ x: number; z: number }[]> {  // Conserva la consulta que usa el piso.
    return getMapPositions("getRoads");  // Selecciona la ruta de calles.
}

// Obtener los destinos
export function getDestinations(): Promise<{ x: number; z: number }[]> {  // Devuelve las coordenadas de cada celda D.
    return getMapPositions("getDestinations");  // Selecciona la ruta de destinos.
}
/*
 * Updates the agent positions by sending a request to the agent server.
 */
export async function update(
    scene: Scene,
    name: string,
    onMetrics?: (metrics: TrafficMetrics) => void,  // Permite actualizar el panel cuando el servidor envía métricas.
    spawnInterval?: number,
) {
    try {
        // Send a request to the agent server to update the agent positions
        const url = new URL("update", agent_server_uri);
        if (spawnInterval !== undefined) url.searchParams.set("spawnInterval", String(spawnInterval));
        const response = await fetch(url.toString());

        // Check if the response was successful
        if (response.ok) {
            if (onMetrics) {  // Lee los datos solo cuando la escena tiene un panel que actualizar.
                const result: { metrics?: TrafficMetrics } = await response.json();  // Obtiene las métricas en la misma respuesta de /update.
                if (result.metrics) onMetrics(result.metrics);  // La demo básica puede omitir este campo.
            }  // Termina la actualización del panel.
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
