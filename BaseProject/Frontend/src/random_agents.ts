/*
 * Drawing multiple objects to represent the agents from the Python server
 * Using the custom Object3D class.
 *
 * The scene shows colored cubes.
 *
 * Requires running the server from the TC2008B repo:
 * TC2008B/BaseProject/Backend/agents_server.py
 *
 * Gilberto Echeverria
 * 2026-09-04
 */


'use strict';

import * as twgl from 'twgl-base.js';
import GUI from 'lil-gui';
import { M4, V3, type Mat4, type Vec3 } from '../libs/3d-lib';
import { Scene } from '../libs/scene_multi_shader.js';
import { randomColor, type Color } from '../libs/color.ts';
import { Object3DProgram } from '../libs/object3d_multi_shader.ts';
import { Camera3D } from '../libs/camera3d.ts';
import { cubeFaceColors } from '../libs/shapes.ts';
import { ObjLoader } from '../libs/obj_loader.ts'; 
import { Light3D } from '../libs/light3d.ts';

// Car model assets.
import carObj from '../assets/models/traffic-car.obj?raw';  // Read the geometry as text.
import carMtl from '../assets/models/traffic-car.mtl?raw';  // Read the car materials as text.
import signalObj from '../assets/models/traffic-signal.obj?raw';
import signalMtl from '../assets/models/traffic-signal.mtl?raw';

// casa
import buildingObj3 from '../assets/models/buildings/3.obj?raw';
import buildingMtl3 from '../assets/models/buildings/3.mtl?raw';

// edificio
import buildingObj11 from '../assets/models/buildings/11.obj?raw';
import buildingMtl11 from '../assets/models/buildings/11.mtl?raw';

// oficina
import buildingObj12 from '../assets/models/buildings/12.obj?raw';
import buildingMtl12 from '../assets/models/buildings/12.mtl?raw';

// Functions and arrays for the communication with the API
import { agents, obstacles, initAgentsModel,
         update, getAgents, getObstacles, getRoads, getDestinations,
         getTrafficLights, metricsCsvUrl, type MapSize,
         type TrafficLightPosition, type TrafficMetrics } from '../libs/api_connection.js';  

// Define the shader code, using GLSL 3.00
import vsColorGLSL from '../assets/shaders/vs_color.glsl?raw';
import fsColorGLSL from '../assets/shaders/fs_color.glsl?raw';

const carGeometryName = 'traffic-car';  // Shared name for the car geometry.

const building1GeometryName = 'building1';

const metricNumber = new Intl.NumberFormat('es-MX', { maximumFractionDigits: 1 });  // Format average trip duration to one decimal place.

// Live metrics panel.
function showTrafficMetrics(metrics: TrafficMetrics): void { 
    const values = {  
        'metric-step': metricNumber.format(metrics.step),  // Current step.
        'metric-arrivals': metricNumber.format(metrics.arrived_cars),  // Total arrivals.
        'metric-average': metrics.average_trip_steps === null ? '—' : metricNumber.format(metrics.average_trip_steps),  
        'metric-stopped': metricNumber.format(metrics.stopped_cars),  // Cars stopped during this step.
        'metric-recalculations': metricNumber.format(metrics.recalculations), // Total route recalculations.
    };  
    for (const [id, value] of Object.entries(values)) {  // Iterate through the panel's metrics.
        const element = document.getElementById(id);  // Find the matching metric element.
        if (element) element.textContent = value;  // Change the value in place.
    }  
} 

class APIConnectionScene extends Scene {

    // Variable for the scene settings
    settings = {
        // Speed in degrees
        rotationSpeed: {
            x: 10,
            y: 10,
            z: 10,
        },
        updateDelay: 1000,
        spawnInterval: 10,
    };

    // Duration of the animation in milliseconds
    camera: Camera3D;
    mapSize: MapSize;  
    object: Object3DProgram;
    trafficLights?: TrafficLightPosition[];
    trafficLightSources: Light3D[] = []; // Store point lights created for the traffic signals.
    roads: Object3DProgram[] = [];  // Store road tiles drawn each frame.
    destinations: Object3DProgram[] = [];  // Store destination markers drawn each frame.
    roadMarks: Object3DProgram[] = []; // Store lane markings drawn each frame.
    elapsed: number = 0;
    updatePending = false;  // Prevent overlapping step requests.
    interpolateAgents = false;  // Enable interpolation when new positions arrive.

    constructor(gl: WebGL2RenderingContext, mapSize: MapSize) {  
        super(gl, {
            color: {vs: vsColorGLSL, fs: fsColorGLSL},
        });

        this.mapSize = mapSize;  
        this.camera = new Camera3D(0, undefined, 4, 0.8);  // Set the diagonal view and camera distance.
        this.frameCamera();  // Mapa centrado
        // Make the camera respond to keyboard events
        this.camera.setupControls();

        // Create a base cube object to be replicated in the scene
        this.object = this.addObject('cube', 'color', cubeFaceColors(0.5), randomColor());
        this.loadCarModel();  // Prepare the shared car model.
        this.loadModel('building3', buildingObj3, buildingMtl3, 1 / 9);
        this.loadModel('building11', buildingObj11, buildingMtl11, 1 / 9);
        this.loadModel('building12', buildingObj12, buildingMtl12, 1 / 4);
        this.loadTrafficLightModels();
    }

    // Load the car geometry and materials.
    loadCarModel(): void {  
        const loader = new ObjLoader();  
        loader.loadMtl(carMtl);  
        // Apply the random vehicle color to Kenney's bodywork material.
        const geometry = loader.loadObj(carObj, { body_paint: 1 });
        this.addObject(carGeometryName, 'color', geometry, [1, 1, 1, 1]);  
    }

    // Load scene models such as buildings.
    loadModel(name: string, objText: string, mtlText: string, scale: number): void {
        const loader = new ObjLoader();
        loader.loadMtl(mtlText);
        const geometry = loader.loadObj(objText);
        const template = this.addObject(name, 'color', geometry, [1,1,1,1]);
        template.transforms.s = {x: scale, y: scale, z: scale};
    }

    // Frame the board using the current canvas dimensions.
    private frameCamera(): void {  // Run at startup and when the window resizes.
        const { width, height } = this.gl.canvas;  // Read the canvas dimensions used by WebGL.
        const aspect = Math.max(width, 1) / Math.max(height, 1);  // Divide width by height and guard against division by zero.
        this.camera.frameMap(this.mapSize.width, this.mapSize.height, aspect);  // Adjust the target and distance.
    }  // Finish updating the framing.

    // Prepare two versions of the same signal, with red on top and green below.
    private loadTrafficLightModels(): void {
        this.loadModel('signal-red', signalObj, signalMtl, 1);
        const greenSignal = signalObj
            .replaceAll('usemtl red_indicator', 'usemtl green_on')
            .replaceAll('usemtl red_on', 'usemtl red_off')
            .replaceAll('usemtl green_off', 'usemtl green_on');
        this.loadModel('signal-green', greenSignal, signalMtl, 1);
    }

    // Update traffic signal colors.
    async refreshTrafficLights(): Promise<void> {
        const positions = await getTrafficLights();  // Read the current signal states.
        if (positions !== undefined) this.trafficLights = positions;

        // Traffic signal colors.
        const red: Color = [1.0, 0.1, 0.1, 1.0];
        const green: Color = [0.1, 1.0, 0.2, 1.0];
        
        // Create point lights when the scene has none and the server has supplied traffic signals.
        if (this.trafficLightSources.length === 0 && this.trafficLights) {
            for (let i = 0; i < this.trafficLights.length; i++) { 
                const x = this.trafficLights[i].x; // Read the four fields for signal i.
                const y = this.trafficLights[i].y;
                const z = this.trafficLights[i].z;
                const state = this.trafficLights[i].state;
                const color = state ? green : red; // si state es true -> green, si state es false -> red
                const light = new Light3D(
                    i, // Use the loop index as the light ID.
                    [x + 0.32, y + 0.77, z + 0.32], // position
                    [0,0,0,1], // ambient
                    color, // diffuse
                    color, // specular
                );
                this.trafficLightSources.push(light); // Add the light to the scene's list.
            }
        }

        // Refresh point light colors on each update.
        // Set each light's color from its signal's current state.
        // Index i identifies traffic signal i.
        for (let i = 0; i < this.trafficLightSources.length; i++){
            const state = this.trafficLights![i].state; // Read the new state of signal i.
            this.trafficLightSources[i].setColor(state ? green : red);
        }
    }

    // Convert road coordinates into floor tiles.
    async loadRoads(): Promise<void> {  // Load the floor before the animation starts.
        const positions = await getRoads();
        
        // Map each X/Z coordinate to a heading.
        // Look up whether a neighboring cell is a road and which way it runs.
        const roadDirections: Record<string, string> = {}; // Create an empty lookup with string keys and values.
        for (const {x, z, dir} of positions ) { // Read the coordinates and heading of each road from the server.
            roadDirections[`${x},${z}`] = dir; // Store each direction under its coordinate key, such as roadDirections["5,3"] = "Up".
        }

        // Use a flattened cube as the lane marking template.
        const markGeometry = cubeFaceColors(0.5);
        const markColors = markGeometry.a_color as {data: number[] };
        const lineColor: [number, number, number, number] = [0.62, 0.65, 0.74, 1]; // gris claro
        markColors.data = markColors.data.map((_, index) => lineColor[index % 4]);
        this.addObject('road-mark', 'color', markGeometry, lineColor);

        // Place a marking between adjacent lanes that run in the same direction.
        // Check only one side along each axis to avoid duplicate markings.
        for (const {x, z, dir } of positions) {
            if (dir == 'Up' || dir == 'Down') {
                // On a vertical road, check whether the cell to the right has the same heading.
                if (roadDirections[`${x + 1},${z}`] === dir) {
                    const mark = this.duplicateObject(`lane-${x}-${z}`, 'road-mark');
                    mark.setPosition(x + 0.5, 0.51, z); // Boundary between x and x + 1.
                    mark.transforms.s = { x: 0.06, y: 0.02, z: 0.45 }; // Keep the marking narrow along X and long along Z.
                    this.roadMarks.push(mark);
                }

            } else {
                // On a horizontal road, check whether the next cell along Z has the same heading.
                if (roadDirections[`${x},${z + 1}`] === dir) {
                    const mark = this.duplicateObject(`lane-${x}-${z}`, 'road-mark');
                    mark.setPosition(x, 0.51, z + 0.5); // Boundary between z and z + 1.
                    mark.transforms.s = { x: 0.45, y: 0.02, z: 0.06 }; // Keep the marking long along X and narrow along Z.
                    this.roadMarks.push(mark);
                }
            }
        }

        const geometry = cubeFaceColors(0.5);
        const colors = geometry.a_color as { data: number[] };  // Per-vertex colors read by the shader.
        const asphalt: [number, number, number, number] = [0.24, 0.26, 0.29, 1];  // Gray as red, green, blue, and alpha components.
        colors.data = colors.data.map((_, index) => asphalt[index % 4]);  // Apply the same gray to every vertex.
        const template = this.addObject('road', 'color', geometry, asphalt);  // Base road model.
        template.transforms.s.y = 0.1;  // Set the cube's thickness to 0.1.
        for (const { x, z } of positions) {  // Use X and Z to locate each road tile on the board.
            const road = this.duplicateObject(`road-${x}-${z}`, 'road');  // Create a uniquely named tile using shared geometry.
            road.setPosition(x, 0.45, z);  // Top surface at Y = 0.5.
            this.roads.push(road);  // Store the road tile.
        }
    }

    // Yellow markers on destination cells (D).
    async loadDestinations(): Promise<void> {
        const positions = await getDestinations();
        const geometry = cubeFaceColors(0.5);
        const colors = geometry.a_color as { data: number[] };  // Shader
        const yellow: [number, number, number, number] = [1, 0.78, 0.15, 1];// Yellow as red, green, blue, and alpha components.
        colors.data = colors.data.map((_, index) => yellow[index % 4]);
        const template = this.addObject('destination', 'color', geometry, yellow);
        template.transforms.s = { x: 0.6, y: 0.16, z: 0.6 };
        for (const { x, z } of positions) {
            const marker = this.duplicateObject(`destination-${x}-${z}`, 'destination');  // Create a uniquely named copy for each destination cell.
            marker.setPosition(x, 0.58, z);  // Place the base at the level of the road surface.
            this.destinations.push(marker);
        }
    }

    
    prepareObject(object: Object3DProgram, viewProjectionMatrix: Mat4, geometryName = 'cube', position = object.posArray): void { 
        // Get the WebGL context and program info

        // Prepare the vector for translation and scale
        const v3_tra: Vec3 = position;  
        const v3_sca: Vec3 = object.scaArray;

        // Create the individual transform matrices
        const scaMat: Mat4 = M4.scale(v3_sca);
        const rotXMat: Mat4 = M4.rotationX(object.transforms.rr.x);
        const rotYMat: Mat4 = M4.rotationY(object.transforms.rr.y);
        const rotZMat: Mat4 = M4.rotationZ(object.transforms.rr.z);
        const traMat: Mat4 = M4.translation(v3_tra);

        // Create the composite matrix with all transformations
        let transforms: Mat4 = M4.identity();
        transforms = M4.multiply(scaMat, transforms);
        transforms = M4.multiply(rotXMat, transforms);
        transforms = M4.multiply(rotYMat, transforms);
        transforms = M4.multiply(rotZMat, transforms);
        transforms = M4.multiply(traMat, transforms);

        // Apply the projection to the final matrix for the
        // World-View-Projection
        const wvpMat: Mat4 = M4.multiply(viewProjectionMatrix, transforms);

        // The matrix to be used for normal transformations
        const normalMat = M4.transpose(M4.inverse(transforms));

        // Reused from Phong: model matrices and shininess exponent. Cars receive specular highlights.
        let uniforms = {
            u_world: transforms,
            u_worldViewProjection: wvpMat,
            u_worldInverseTransform: normalMat,
            u_vehiclePaint: object.color,  // Sends this vehicle instance's paint color to the shader.
            u_specularStrength: geometryName === carGeometryName ? 0.4 : 0,
            u_shininess: 24,
        }

        this.drawObject(geometryName, uniforms); 
    }

    // Function to do the actual display of the scene
    async render(deltaTime: number): Promise<number> {
        const { gl } = this;
        if (twgl.resizeCanvasToDisplaySize(gl.canvas as HTMLCanvasElement)) {  
            gl.viewport(0, 0, gl.canvas.width, gl.canvas.height);  
            this.frameCamera(); 
        } 

        // Clear the canvas
        gl.clearColor(0, 0, 0, 0);  // Water and decorations behind the scene.
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

        // Tell webgl to cull faces
        gl.enable(gl.CULL_FACE);
        gl.enable(gl.DEPTH_TEST);

        this.camera.checkKeys();  // Apply camera motion before sending the position to the shader.

        // Traffic signal lights.
        // ref 05_multiple_lights.ts repo
        const NUM_TRAFFIC_LIGHTS = 100; 
        let trafficLightPositions: number[] = [];
        let trafficLightColors: number[] = [];
        for (const light of this.trafficLightSources) {
            trafficLightPositions = trafficLightPositions.concat(...light.posArray);
            trafficLightColors = trafficLightColors.concat(...light.diffuse.slice(0, 3)); // Pass three RGB components per light and omit specular highlights for traffic signals.
        }

        // Pad the array to 100 lights with black entries that contribute no light.
        while (trafficLightPositions.length < NUM_TRAFFIC_LIGHTS * 3) {
            trafficLightPositions.push(0, 0, 0);
            trafficLightColors.push(0, 0, 0);
        }
      
        const mapSpan = Math.max(this.mapSize.width, this.mapSize.height);
        const globalUniforms = {
            u_viewWorldPosition: this.camera.posArray,
            u_lightWorldPosition: V3.create(
                (this.mapSize.width - 1) / 2 - 0.28 * mapSpan,
                1.9 * mapSpan,
                (this.mapSize.height - 1) / 2 - 0.36 * mapSpan,
            ),
            u_ambientLight: [0.52, 0.52, 0.52],
            u_diffuseLight: [0.48, 0.48, 0.48],
            u_specularLight: [1.0, 0.94, 0.78],

            // Match the traffic signal uniforms expected by the fragment shader.
            u_trafficLightPosition: trafficLightPositions,
            u_trafficLightColor: trafficLightColors,
            // Attenuation values chosen by visual testing.
            u_constant: 1.0, // kc controls the baseline attenuation near the signal.
            u_linear: 0.22, // kl controls how quickly the light falls off with distance.
            u_quadratic: 0.20, // kq increases falloff at long distances so the light stays near the intersection.
        }
      
        for (const [_name, program] of this.programs) {
            gl.useProgram(program.program);
            twgl.setUniforms(program, globalUniforms);
        }

        const viewProjectionMatrix = this.camera.setupViewProjection(gl);

        this.renderRoads(viewProjectionMatrix);
        this.renderDestinations(viewProjectionMatrix);
        this.renderObstacles(viewProjectionMatrix, deltaTime);
        this.elapsed += deltaTime;  // Add the elapsed milliseconds before drawing this frame.
        this.renderAgents(viewProjectionMatrix);  // Draw the cars at their interpolated positions.
        this.renderTrafficLights(viewProjectionMatrix);  

        // Update the scene after the elapsed duration
        if (!this.updatePending && this.elapsed >= this.settings.updateDelay) {  // Request the next step when the interval ends.
            this.updatePending = true;  // Prevent duplicate requests.
            try {  
                //this.interpolateAgents = (await update(this, 'cube', showTrafficMetrics)) === true;  // Update the panel and wait for new positions before interpolating.
                this.interpolateAgents = (await update(this, carGeometryName, showTrafficMetrics, this.settings.spawnInterval)) === true;
                this.elapsed = 0;  // Reset the clock so movement starts at the previous position.
                if (this.trafficLights?.length !== 0) await this.refreshTrafficLights();  // Refresh traffic signals first.
            } finally {  
                this.updatePending = false;  
            } 
        }  

        return 0;
    }

    // Red or green traffic signal.
    private renderTrafficLights(viewProjectionMatrix: Mat4): void {
        for (const light of this.trafficLights ?? []) {
            const name = light.state ? 'signal-green' : 'signal-red';  // Choose the active color.
            const signal = this.getObject(name);  // Reuse the model for the current state.
            signal.setPosition(light.x, light.y - 0.5, light.z);  // Place the pole on the road surface.
            this.prepareObject(signal, viewProjectionMatrix, name);
        }
    }

    // Draw the loaded roads without another API request.
    private renderRoads(viewProjectionMatrix: Mat4): void {
        for (const road of this.roads) {
            this.prepareObject(road, viewProjectionMatrix, 'road');  // Apply the tile's position and draw its geometry.
        }

        // Lane markings.
        for (const mark of this.roadMarks) {
            this.prepareObject(mark, viewProjectionMatrix, 'road-mark');
        }
    }

    // Draw the D cells (destinations).
    private renderDestinations(viewProjectionMatrix: Mat4): void {
        for (const marker of this.destinations) {
            this.prepareObject(marker, viewProjectionMatrix, 'destination');
        }
    }

    renderObstacles(
        viewProjectionMatrix: Mat4,
        deltaTime: number
    ): void {
        for (const object of obstacles) {
                this.prepareObject(object, viewProjectionMatrix, object.geometryName);
        }

    }

    // Interpolation.
    renderAgents(viewProjectionMatrix: Mat4): void {  
        const duration = this.settings.updateDelay;  
        const progress = this.interpolateAgents && duration > 0 ? Math.min(this.elapsed / duration, 1) : 1;  // Compute progress from 0 to 1 and switch immediately when the duration is zero.
        for (const object of agents) {  // Cars.
            const [x, y, z] = object.posArray;  
            const [oldX, oldY, oldZ] = object.oldPosArray;  
            const position = V3.create( 
                // Interpolate the X, Y, and Z coordinates.
                oldX + (x - oldX) * progress,
                oldY + (y - oldY) * progress, 
                oldZ + (z - oldZ) * progress, 
            ); 
            //this.prepareObject(object, viewProjectionMatrix, 'cube', position); 
            this.prepareObject(object, viewProjectionMatrix, carGeometryName, position);  // Use the shared car geometry.
        }  
    } 

    // Setup UI controls to transform the object
    setupUI() {
        const gui = new GUI();

        const animFolder = gui.addFolder('Animation:')

        animFolder.add( this.settings, 'updateDelay', 0, 2000)
        gui.addFolder('Tráfico').add(this.settings, 'spawnInterval', 1, 60, 1).name('Generar cada (pasos)');
    }
}

/*
 * Main function to initialize the WebGL context, create the scene, and set up the UI.
 */
async function main(): Promise<number> {
    const canvas = document.querySelector('canvas');
    if (!canvas) {
        throw new Error('No canvas element found in the document');
    }

    const gl = canvas.getContext('webgl2', { alpha: true });  // Keep the canvas background transparent so the water and decorations show through.
    if (!gl) {
        throw new Error('WebGL2 is not supported by this browser');
    }

    const mapSize = await initAgentsModel();
    const download = document.querySelector<HTMLAnchorElement>('#metrics-csv');  // Find the panel's download link.
    if (download) download.href = metricsCsvUrl;  // Link to the active simulation's CSV.
    const scene = new APIConnectionScene(gl, mapSize);  // Size the camera framing to the map.
    await scene.loadRoads();
    await scene.loadDestinations();

    // Get the agents and obstacles
    //await getAgents(scene, 'cube');
    await getAgents(scene, carGeometryName);  // Fetch the initial agents using the shared car geometry.
    await getObstacles(scene, ['building3', 'building11', 'building12']);
    await scene.refreshTrafficLights();  

    scene.setupUI();
    scene.draw(0);

    return 0;
}

main()
