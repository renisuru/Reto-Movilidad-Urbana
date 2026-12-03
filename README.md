# Reto de Movilidad Urbana

Simulación de tráfico urbano para **TC2008B — Modelación de sistemas multiagentes con gráficas computacionales**. El proyecto explora cómo el cálculo de rutas con costos por congestión y la coordinación de semáforos afectan la circulación. El modelo corre en **Mesa**, Flask expone su estado y el frontend lo visualiza en **WebGL 2**.

**Equipo 10**

- Renata Uruchurtu Ransom · A01786687
- Sofía Campos Güitrón · A01277013

## Ejecutar la simulación

Necesitas **Conda**, **Node.js 22.12+ o 24 LTS** y un navegador con WebGL 2. Abre dos terminales en la raíz del repositorio y mantenlas abiertas durante la corrida.

**Terminal 1 · Backend de tráfico**

```bash
conda env create -f environment.yml
conda activate tc2008b
cd BaseProject/TrafficBackend
python city_server.py
```

Crea el entorno solo la primera vez. Si ya tienes `tc2008b`, empieza con `conda activate tc2008b`. Flask escucha en `http://localhost:8585`.

**Terminal 2 · Frontend**

```bash
cd BaseProject/Frontend
npm ci
npm run dev
```

Abre [la simulación](http://localhost:5173/). Al cargar la página, el frontend inicializa una corrida nueva. En el panel de controles, **Generar cada (pasos)** ajusta cada cuántos pasos se intenta generar autos (de 1 a 60). **updateDelay** ajusta el intervalo visual entre actualizaciones en milisegundos.

## Elegir un mapa

El mapa predeterminado es `2025_base.txt`. El repositorio incluye los mapas de [2021 a 2025](BaseProject/TrafficBackend/city_files). Para usar otro, detén Flask con **Ctrl+C**, fija `CITY_MAP` en esa terminal y vuelve a iniciarlo. Recarga el frontend para iniciar la nueva corrida.

| Terminal | Comando para seleccionar 2024 |
| --- | --- |
| PowerShell | `$env:CITY_MAP = "2024_base.txt"` |
| CMD | `set "CITY_MAP=2024_base.txt"` |
| Bash | `export CITY_MAP=2024_base.txt` |

Puedes colocar un mapa nuevo en `city_files/` y pasar su nombre, o pasar una ruta absoluta. El TXT debe ser un rectángulo sin filas vacías y utilizar los símbolos de [mapDictionary.json](BaseProject/TrafficBackend/city_files/mapDictionary.json). La generación de autos parte de las esquinas y depende de que desde ellas se pueda llegar a un destino.

## Qué implementamos

| Componente | Cómo funciona | Dónde está |
| --- | --- | --- |
| Mapa y grafo vial | Las flechas definen un grafo dirigido. Los semáforos heredan sentidos de calles cercanas y los destinos son terminales. Se permiten giros compatibles y cambios diagonales hacia adelante entre carriles paralelos del mismo sentido. | [model.py](BaseProject/TrafficBackend/traffic_base/model.py) |
| A* y congestión | El costo de cada paso puede incluir una penalización por autos observados al recalcular. La heurística usa Manhattan dividida entre dos y redondeada hacia arriba para admitir diagonales. A igual costo se prefieren rutas con menos cambios de carril. | [a_star.py](BaseProject/TrafficBackend/traffic_base/a_star.py) |
| Autos | Nacen en esquinas libres con destinos alcanzables. Siguen su ruta, esperan si hay un auto en la celda siguiente o si el semáforo está en rojo, recalculan tras esperas consecutivas y registran su llegada. | [agent.py](BaseProject/TrafficBackend/traffic_base/agent.py) · [model.py](BaseProject/TrafficBackend/traffic_base/model.py) |
| Semáforos | Se agrupan los carriles contiguos de un mismo acceso. En un cruce coordinado, cada fase da verde a un acceso y mantiene en rojo los demás. | [traffic_signals.py](BaseProject/TrafficBackend/traffic_base/traffic_signals.py) |
| Visualización | Los autos interpolan entre posiciones y giran según su rumbo. La cámara encuadra el mapa usando sus dimensiones y la proporción del canvas. Hay modelos OBJ/MTL, marcas de carril, destinos amarillos e iluminación Phong con luces puntuales de semáforo. | [random_agents.ts](BaseProject/Frontend/src/random_agents.ts) · [camera3d.ts](BaseProject/Frontend/libs/camera3d.ts) · [shaders](BaseProject/Frontend/assets/shaders) |

## API de tráfico

| Método y ruta | Respuesta o efecto |
| --- | --- |
| `GET /init`, `POST /init` | Inicializan la corrida y devuelven el mapa y sus dimensiones. El POST acepta `{"NAgents": 1}`. |
| `GET /update` | Avanza un paso y devuelve `currentStep` y las métricas. Acepta `?spawnInterval=10`. |
| `GET /getAgents` | Devuelve ID, posición y rumbo de los autos. |
| `GET /getRoads`, `GET /getDestinations`, `GET /getObstacles` | Devuelven las posiciones de los elementos del mapa. Las calles incluyen su sentido. |
| `GET /getTrafficLights` | Devuelve las posiciones y estados de los semáforos. |
| `GET /getMetricsCsv` | Descarga el historial de métricas de la corrida activa. |

## Métricas y mapa de calor

El panel en vivo muestra el paso, las llegadas acumuladas, la duración promedio de los viajes completados, los autos detenidos en ese paso y los recálculos de ruta. **Descargar CSV** exporta el historial de la misma corrida e incluye también los autos generados y los autos activos. Hay un [CSV de ejemplo](BaseProject/Tests/traffic_metrics.csv) en el repositorio.

Para generar un mapa de calor, activa `tc2008b` y ejecuta lo siguiente desde `BaseProject/TrafficBackend`. También puedes fijar `CITY_MAP` para elegir el mapa.

```bash
python heatmap.py
```

El script corre una simulación independiente de hasta 1000 pasos y guarda `heatmap_<nombre-del-mapa>.png`. El color representa **ocupación acumulada**. Por ejemplo, un auto que permanece cinco pasos en una celda aporta cinco al conteo de esa celda. Consulta la [imagen de ejemplo de 2025](BaseProject/TrafficBackend/heatmap_2025_base.png).

## Proyecto base y créditos

`BaseProject/Backend` conserva el ejemplo **Random Agents** del curso. El reto usa `BaseProject/TrafficBackend`. El [README dentro de BaseProject](BaseProject/README.md#ejecutar-el-reto-con-docker-compose) explica cómo levantar Flask y Vite juntos con Docker Compose.

El modelo de coche es **Sedan**, de [Kenney, Car Kit 3.1](https://kenney.nl/assets/car-kit), bajo licencia **CC0 1.0**. Adaptamos su escala y convertimos los colores de la textura a materiales MTL para el cargador del curso.
