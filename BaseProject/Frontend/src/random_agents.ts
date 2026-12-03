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

//LÍNEAS PRUEBA
import carObj from '../assets/models/traffic-car.obj?raw';  // Geometría como texto.
import carMtl from '../assets/models/traffic-car.mtl?raw';  // Clores del carro como texto.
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

const carGeometryName = 'traffic-car';  //LÍNEA PRUEBA

const building1GeometryName = 'building1';

const metricNumber = new Intl.NumberFormat('es-MX', { maximumFractionDigits: 1 });  // Duración promedio,1 decimal

// Panel de métricas
function showTrafficMetrics(metrics: TrafficMetrics): void { 
    const values = {  
        'metric-step': metricNumber.format(metrics.step),  // Paso actual
        'metric-arrivals': metricNumber.format(metrics.arrived_cars),  // Llegadas acumuladas.
        'metric-average': metrics.average_trip_steps === null ? '—' : metricNumber.format(metrics.average_trip_steps),  
        'metric-stopped': metricNumber.format(metrics.stopped_cars),  // Detenciones de este paso.
        'metric-recalculations': metricNumber.format(metrics.recalculations), // recalculos acumulados
    };  
    for (const [id, value] of Object.entries(values)) {  // Recorre los indicadores del panel.
        const element = document.getElementById(id);  // Busca el indicador correspondiente.
        if (element) element.textContent = value;  // Cambia su valor sin reconstruir el panel.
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
    trafficLightSources: Light3D[] = []; // Lista vacía donde se van guardando las fuentes de luz que se crean
    roads: Object3DProgram[] = [];  // Guarda las piezas del piso que se dibujan en cada fotograma.
    destinations: Object3DProgram[] = [];  // Guarda los destinos que se dibujan en cada fotograma.
    roadMarks: Object3DProgram[] = []; // rayitas de carril que se dibujan en cada frame
    elapsed: number = 0;
    updatePending = false;  // Evita pedir otro paso mientras hay una consulta en curso.
    interpolateAgents = false;  // Se activa solo cuando se reciben posiciones nuevas.

    constructor(gl: WebGL2RenderingContext, mapSize: MapSize) {  
        super(gl, {
            color: {vs: vsColorGLSL, fs: fsColorGLSL},
        });

        this.mapSize = mapSize;  
        this.camera = new Camera3D(0, undefined, 4, 0.8);  // Vista diagonal y distancia
        this.frameCamera();  // Mapa centrado
        // Make the camera respond to keyboard events
        this.camera.setupControls();

        // Create a base cube object to be replicated in the scene
        this.object = this.addObject('cube', 'color', cubeFaceColors(0.5), randomColor());
        this.loadCarModel();  // LÍNEA PRUEBA,Prepara el modelo 
        this.loadModel('building3', buildingObj3, buildingMtl3, 1 / 9);
        this.loadModel('building11', buildingObj11, buildingMtl11, 1 / 9);
        this.loadModel('building12', buildingObj12, buildingMtl12, 1 / 4);
        this.loadTrafficLightModels();
    }

    // FUNCIÓN PRUEBA QUE CARGA EL AUTO PRUEBA
    loadCarModel(): void {  
        const loader = new ObjLoader();  
        loader.loadMtl(carMtl);  
        // Only these materials use the paint color assigned when the vehicle spawns.
        const geometry = loader.loadObj(carObj, { body_top: 1, body_side: 0.86, body_shade: 0.68 });  // Keeps the top faces brighter than the sides.
        this.addObject(carGeometryName, 'color', geometry, [1, 1, 1, 1]);  
    }

    // CARGA DE EDIFICIOS CASAS ETC
    loadModel(name: string, objText: string, mtlText: string, scale: number): void {
        const loader = new ObjLoader();
        loader.loadMtl(mtlText);
        const geometry = loader.loadObj(objText);
        const template = this.addObject(name, 'color', geometry, [1,1,1,1]);
        template.transforms.s = {x: scale, y: scale, z: scale};
    }

    // Propósito: encuadrar el tablero con las dimensiones actuales del lienzo.
    private frameCamera(): void {  // Se usa al iniciar y cuando cambia el tamaño de la ventana.
        const { width, height } = this.gl.canvas;  // Lee el área real que dibuja WebGL.
        const aspect = Math.max(width, 1) / Math.max(height, 1);  // Calcula ancho entre alto y evita dividir entre cero.
        this.camera.frameMap(this.mapSize.width, this.mapSize.height, aspect);  // Ajusta el centro y la distancia.
    }  // Termina de actualizar el encuadre.

    // Prepara el mismo poste con dos combinaciones de focos, rojo arriba y verde abajo.
    private loadTrafficLightModels(): void {
        this.loadModel('signal-red', signalObj, signalMtl, 1);
        const greenSignal = signalObj
            .replaceAll('usemtl red_indicator', 'usemtl green_on')
            .replaceAll('usemtl red_on', 'usemtl red_off')
            .replaceAll('usemtl green_off', 'usemtl green_on');
        this.loadModel('signal-green', greenSignal, signalMtl, 1);
    }

    // Actualiza los colores
    async refreshTrafficLights(): Promise<void> {
        const positions = await getTrafficLights();  // Lee paso actual.
        if (positions !== undefined) this.trafficLights = positions;

        // colores de las luces
        const red: Color = [1.0, 0.1, 0.1, 1.0];
        const green: Color = [0.1, 1.0, 0.2, 1.0];
        
        // si todavía no hay luces creadas, es decir la lista esta vacia y el servidor ya tiene semaforos
        if (this.trafficLightSources.length === 0 && this.trafficLights) {
            for (let i = 0; i < this.trafficLights.length; i++) { 
                const x = this.trafficLights[i].x; // los 4 datos del semaforo i 
                const y = this.trafficLights[i].y;
                const z = this.trafficLights[i].z;
                const state = this.trafficLights[i].state;
                const color = state ? green : red; // si state es true -> green, si state es false -> red
                const light = new Light3D(
                    i, // id, indice de la vuelta del for
                    [x + 0.32, y + 0.77, z + 0.32], // position
                    [0,0,0,1], // ambient
                    color, // diffuse
                    color, // specular
                );
                this.trafficLightSources.push(light); // la guarda en la lista de la escena
            }
        }

        // en cada update cambiar el color de la luz segun su semaforo
        // recorre las luces ya creadas y le pone a cada una el color del estado nuevo de su semaforo
        // i -> semaforo i
        for (let i = 0; i < this.trafficLightSources.length; i++){
            const state = this.trafficLights![i].state; // se cambia al estado nuevo del semaforo en i
            this.trafficLightSources[i].setColor(state ? green : red);
        }
    }

    // Función para convertir las coordenadas de las calles en piezas del piso.
    async loadRoads(): Promise<void> {  // Carga el piso antes de que empiece la animación.
        const positions = await getRoads();
        
        // diccionario x,z -> direccion
        // ayuda a preguntar si la celda de al lado es calle y hacia donde va
        const roadDirections: Record<string, string> = {}; // crea diccionario vacio, indicandole a ts que las llaves son texto y los valores tambien
        for (const {x, z, dir} of positions ) { // recorre todas las calles que mando el servidor sacando x, z y la dir nueva
            roadDirections[`${x},${z}`] = dir; // guarda la direccion en la llave y se arma el texto, ej. roadDirections["5, 3"] = "Up"
        }

        // template para la raya, va a ser un cubo aplastado
        const markGeometry = cubeFaceColors(0.5);
        const markColors = markGeometry.a_color as {data: number[] };
        const lineColor: [number, number, number, number] = [0.62, 0.65, 0.74, 1]; // gris claro
        markColors.data = markColors.data.map((_, index) => lineColor[index % 4]);
        this.addObject('road-mark', 'color', markGeometry, lineColor);

        // ponemos una raya entre dos carriles vecinos que van en la misma dir
        // solo se revisa 1 lado, derecha o arriba para no repetir rayas
        for (const {x, z, dir } of positions) {
            if (dir == 'Up' || dir == 'Down') {
                // en calle vertical -> si la celda de la derecha va en el mismo sentido??
                if (roadDirections[`${x + 1},${z}`] === dir) {
                    const mark = this.duplicateObject(`lane-${x}-${z}`, 'road-mark');
                    mark.setPosition(x + 0.5, 0.51, z); // borde entre x y x+1
                    mark.transforms.s = { x: 0.06, y: 0.02, z: 0.45 }; // delgada en x, larga en z, no entiendo como q delgada en x larga en z???
                    this.roadMarks.push(mark);
                }

            } else {
                // en calle horizontal -> si la celda de arriba va igual??
                if (roadDirections[`${x},${z + 1}`] === dir) {
                    const mark = this.duplicateObject(`lane-${x}-${z}`, 'road-mark');
                    mark.setPosition(x, 0.51, z + 0.5); // borde entre z y z+1
                    mark.transforms.s = { x: 0.45, y: 0.02, z: 0.06 }; // larga en x, delgada en z
                    this.roadMarks.push(mark);
                }
            }
        }

        const geometry = cubeFaceColors(0.5);
        const colors = geometry.a_color as { data: number[] };  //Colores que el shader lee por vértice.
        const asphalt: [number, number, number, number] = [0.24, 0.26, 0.29, 1];  // Gris: rojo, verde, azul y opacidad.
        colors.data = colors.data.map((_, index) => asphalt[index % 4]);  // Aplica el mismo gris a todos los vértices.
        const template = this.addObject('road', 'color', geometry, asphalt);  // Modelo base
        template.transforms.s.y = 0.1;  // Grosor del cubo de 0.1
        for (const { x, z } of positions) {  // Usa X y Z para localizar cada calle en el tablero.
            const road = this.duplicateObject(`road-${x}-${z}`, 'road');  // Crea una pieza con nombre propio y geometría compartida.
            road.setPosition(x, 0.45, z);  // Cara superior en Y = 0.5
            this.roads.push(road);  // Guarda la pieza
        }
    }

    // Marcadores amarillos en celdas D (destinos)
    async loadDestinations(): Promise<void> {
        const positions = await getDestinations();
        const geometry = cubeFaceColors(0.5);
        const colors = geometry.a_color as { data: number[] };  // Shader
        const yellow: [number, number, number, number] = [1, 0.78, 0.15, 1];// Amarillo: rojo, verde, azul y opacidad.
        colors.data = colors.data.map((_, index) => yellow[index % 4]);
        const template = this.addObject('destination', 'color', geometry, yellow);
        template.transforms.s = { x: 0.6, y: 0.16, z: 0.6 };
        for (const { x, z } of positions) {
            const marker = this.duplicateObject(`destination-${x}-${z}`, 'destination');  // Crea una copia con un nombre único por celda.
            marker.setPosition(x, 0.58, z);  //Base a la misma altura que la superficie del piso.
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

        // Reutilizado de Phong: matrices del modelo y exponente del reflejo. La intensidad especular se activa en los autos.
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
        gl.clearColor(0, 0, 0, 0);  // Agua y adornos detrás de la escena.
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

        // Tell webgl to cull faces
        gl.enable(gl.CULL_FACE);
        gl.enable(gl.DEPTH_TEST);

        this.camera.checkKeys();  // Aplica el movimiento antes de enviar la posición al shader.

        // luces de los semaforos
        // ref 05_multiple_lights.ts repo
        const NUM_TRAFFIC_LIGHTS = 100; 
        let trafficLightPositions: number[] = [];
        let trafficLightColors: number[] = [];
        for (const light of this.trafficLightSources) {
            trafficLightPositions = trafficLightPositions.concat(...light.posArray);
            trafficLightColors = trafficLightColors.concat(...light.diffuse.slice(0, 3)); // solo 3 por que usamos vec3, y no agregamos specular ya que no queremos brillo
        }

        // rellenamos con luces negras hasta llegar a 100 ya que el shader siempre lee 100 luces, las que no existen van en negro para que no se vean y de 0 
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

            // luces de los semaforos, es lo que espera el fragment shader, mismos nombres que sus uniforms
            u_trafficLightPosition: trafficLightPositions,
            u_trafficLightColor: trafficLightColors,
            // valores probados al tanteo
            u_constant: 1.0, // kc -> brillo pegado al semaforo
            u_linear: 0.22, // kl -> modifica el radio de luz alrededor, para que sea mas chico o grande
            u_quadratic: 0.20, // kq -> apaga la luz rapido a lo lejos, evita que llegue a otros cruces
        }
      
        for (const [_name, program] of this.programs) {
            gl.useProgram(program.program);
            twgl.setUniforms(program, globalUniforms);
        }

        const viewProjectionMatrix = this.camera.setupViewProjection(gl);

        this.renderRoads(viewProjectionMatrix);
        this.renderDestinations(viewProjectionMatrix);
        this.renderObstacles(viewProjectionMatrix, deltaTime);
        this.elapsed += deltaTime;  // Suma los milisegundos transcurridos antes de dibujar este fotograma.
        this.renderAgents(viewProjectionMatrix);  // Dibuja los autos en el punto correspondiente de su transición.
        this.renderTrafficLights(viewProjectionMatrix);  

        // Update the scene after the elapsed duration
        if (!this.updatePending && this.elapsed >= this.settings.updateDelay) {  // Pide otro step cuando terminal el intervalo
            this.updatePending = true;  // Para no duplicados
            try {  
                //this.interpolateAgents = (await update(this, 'cube', showTrafficMetrics)) === true;  // Actualiza el panel y espera las posiciones antes de interpolar.
                this.interpolateAgents = (await update(this, carGeometryName, showTrafficMetrics, this.settings.spawnInterval)) === true;
                this.elapsed = 0;  // Reinicia el reloj, así el movimiento empieza desde la pos anterior
                if (this.trafficLights?.length !== 0) await this.refreshTrafficLights();  //Semáforos se actualizan primero
            } finally {  
                this.updatePending = false;  
            } 
        }  

        return 0;
    }

    // Semáforo rojo o verde
    private renderTrafficLights(viewProjectionMatrix: Mat4): void {
        for (const light of this.trafficLights ?? []) {
            const name = light.state ? 'signal-green' : 'signal-red';  // Elige el color
            const signal = this.getObject(name);  // Reutiliza el modelo del estado actual.
            signal.setPosition(light.x, light.y - 0.5, light.z);  // Apoya el poste en el piso.
            this.prepareObject(signal, viewProjectionMatrix, name);
        }
    }

    // Para dibujar las calles ya cargadas sin volver a consultar la API.
    private renderRoads(viewProjectionMatrix: Mat4): void {
        for (const road of this.roads) {
            this.prepareObject(road, viewProjectionMatrix, 'road');  // Aplica la posición de esta pieza y dibuja la geometría.
        }

        // rayas de carril
        for (const mark of this.roadMarks) {
            this.prepareObject(mark, viewProjectionMatrix, 'road-mark');
        }
    }

    // Dibujar los D (destinos)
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

    // Interpolación 
    renderAgents(viewProjectionMatrix: Mat4): void {  
        const duration = this.settings.updateDelay;  
        const progress = this.interpolateAgents && duration > 0 ? Math.min(this.elapsed / duration, 1) : 1;  // Calcula el avance de 0 a 1 y hace un cambio inmediato con duración cero.
        for (const object of agents) {  //Autos
            const [x, y, z] = object.posArray;  
            const [oldX, oldY, oldZ] = object.oldPosArray;  
            const position = V3.create( 
                //Calcula el avance de X, Y, y Z
                oldX + (x - oldX) * progress,
                oldY + (y - oldY) * progress, 
                oldZ + (z - oldZ) * progress, 
            ); 
            //this.prepareObject(object, viewProjectionMatrix, 'cube', position); 
            this.prepareObject(object, viewProjectionMatrix, carGeometryName, position);  // carGeometryName PARÁMETRO PRUEBA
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

    const gl = canvas.getContext('webgl2', { alpha: true });  // Fondo transparente para ver el agua y los adornos 
    if (!gl) {
        throw new Error('WebGL2 is not supported by this browser');
    }

    const mapSize = await initAgentsModel();
    const download = document.querySelector<HTMLAnchorElement>('#metrics-csv');  // Busca el enlace del panel.
    if (download) download.href = metricsCsvUrl;  // Lo conecta al CSV de la simulación activa.
    const scene = new APIConnectionScene(gl, mapSize);  // Cámara depende del tamaño del mapa
    await scene.loadRoads();
    await scene.loadDestinations();

    // Get the agents and obstacles
    //await getAgents(scene, 'cube');
    await getAgents(scene, carGeometryName);  // CarGeometryName LÍNEA PRUEBA
    await getObstacles(scene, ['building3', 'building11', 'building12']);
    await scene.refreshTrafficLights();  

    scene.setupUI();
    scene.draw(0);

    return 0;
}

main()
