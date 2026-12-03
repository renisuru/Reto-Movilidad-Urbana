
import json # Lee el JSON que traduce los símbolos del mapa.
from pathlib import Path # Manipula rutas de archivos de forma compatible con distintos sistemas.
from mesa import Model
from mesa.discrete_space import OrthogonalMooreGrid

# Nuestros agentes
from .agent import Car, Destination, Obstacle, Road, Traffic_Light
from .traffic_signals import apply_signal_phase, build_signal_groups  # Detecta cruces y actualiza las luces
from .a_star import a_star

# Ubica city_files 
CITY_FILES = Path(__file__).resolve().parents[1] / "city_files"
# Dirección = desplazamiento (dx, dy) 
DIRECTION_STEPS = {
    "Right": (1, 0),
    "Left": (-1, 0),
    "Up": (0, 1),
    "Down": (0, -1),
}


class CityModel(Model):
    """
    Creates a model based on a city map.

    Args:
        N: Number of agents in the simulation
        seed: Random seed for the model
        map_path: Absolute path or filename relative to city_files
    """

    def __init__(self, N=1, seed=42, map_path="2025_base.txt"): #map path por default 2025

        super().__init__(seed=seed)

        # Abre el diccionario de símbolos en UTF-8
        with (CITY_FILES / "mapDictionary.json").open(encoding="utf-8") as dictionary_file:
            symbols = json.load(dictionary_file) #Contenido convertido a diccionario de python

        self.map_path = CITY_FILES / map_path #nombre o ruta
        rows = self.map_path.read_text(encoding="utf-8-sig").splitlines() 
        if not rows or not rows[0] or any(len(row) != len(rows[0]) for row in rows): #error por formato inválido
            raise ValueError(f"Map {self.map_path.name} must be a nonempty rectangle")

        self.width = len(rows[0])
        self.height = len(rows)
        self.grid = OrthogonalMooreGrid(
            [self.width, self.height], capacity=100, torus=False
        )
        self.num_agents = N
        self.spawn_interval = 10
        self.last_spawn_step = 0
        self.next_car_id = 1000 # ID que recibirá el proximo auto que nazca, lleva self. para que el modelo lo recuerde entre steps
        self.traffic_lights = []
        #MÉTRICAS
        self.arrived_cars = 0  # de autos que ya completaron su viaje.
        self.total_trip_steps = 0  # Duración de los viajes completados (acumulada)
        self.recalculations = 0 # numéro de autos que recalcularon su ruta
        self.spawned_cars = 0 # autos generados en total
        self.active_cars = 0 # autos en la simulación en este paso
        self.metrics = []  # 1 fila csv = 1 step
        # 'Qué va a guardar'
        road_directions = {} # dirección de cada calle usando su coordenada como llave.
        light_positions = set() # coordenadas de los semáforos sin duplicados.
        self.destinations = set() # coordenadas de los destinos sin duplicados. Agregamos self para que los destinos se guarden en el modelo durante toda la simulacion


        #Recorrer el mapa
        for row_index, row in enumerate(rows):
            for column, symbol in enumerate(row):
                coordinate = (column, self.height - row_index - 1)
                cell = self.grid[coordinate]
                #Calle
                if symbol in "v^><":
                    direction = symbols[symbol] # Traduce la flecha al nombre de su dirección mediante el diccionario JSON.
                    Road(self, cell, direction) # Crea un agente de calle con esa dirección y lo coloca en la celda.
                    road_directions[coordinate] = DIRECTION_STEPS[direction] # Registra el desplazamiento de esa calle para construir el grafo.
                #Semáforo
                elif symbol in "Ss":
                    light = Traffic_Light(
                        self, cell, symbol == "s", int(symbols[symbol]) #Verde para s, simbols[simbol] es el intervalo de cambio
                    )
                    self.traffic_lights.append(light)
                    light_positions.add(coordinate)
                #Obstáculo
                elif symbol == "#":
                    Obstacle(self, cell)
                #Destino
                elif symbol == "D":
                    Destination(self, cell)
                    self.destinations.add(coordinate) #Nodo de llegada en el grafo
                # Bloque de eror si hay carácter no permitido
                else:
                    raise ValueError(
                        f"Unknown map symbol {symbol!r} at row {row_index + 1}, "
                        f"column {column + 1} in {self.map_path.name}"
                    )
        # Construye el grafo una vez que se han leído todas las celdas.
        directions = self._get_lane_directions(road_directions, light_positions)  # Sentidos de las calles y los semáforos.
        self.road_graph = self._build_road_graph(directions, self.destinations, road_directions)  # Agrega avances, giros y cambios de carril.
        lights = {light.cell.coordinate: light for light in self.traffic_lights}  # Coordenadas del semáforo
        self.signal_groups = build_signal_groups(lights, directions)  # Agrupa los semáforos 
        for group in self.signal_groups: 
            apply_signal_phase(group, 0)  # Aplic luz a los semáforos, compatible en todo el mapa

        # Error si se pidieron autos y el mapa no tiene calles.
        if N and not road_directions:
            raise ValueError(f"Map {self.map_path.name} has no streets for cars")
        """
        # Keep the original starting cell when it is a street.
        # Elige (0, 0) cuando es una calle∶ si no, usa la primera calle leída o None si no hay calles.
        start = (0, 0) if (0, 0) in road_directions else next(iter(road_directions), None)
        for i in range(self.num_agents):
            # convertimos a lista porque self.destinations es un set y random.choice necesita una lista
            destination = self.random.choice(list(self.destinations))
        """
        self.running = True

    
    # Propósito: compartir los sentidos del mapa entre el grafo vial y la detección de cruces.
    @staticmethod  
    def _get_lane_directions(road_directions, light_positions): 
        # Inicializa cada calle con un conjunto que contiene su única dirección conocida.
        directions = {position: {heading} for position, heading in road_directions.items()}

        #Semáforos
        for x, y in sorted(light_positions):
            headings = set() #Sentidos de tránsito
            road_sides = set() #Lados en los que se encuentre una calle.
            for dx, dy in DIRECTION_STEPS.values(): #Para examinar direcciones de las celdas vecinas
                nx, ny = x + dx, y + dy # Empieza la búsqueda en la celda vecina de la dirección que está examinando.
                while (nx, ny) in light_positions: # Si encuentra otro semáforo contiguo, sigue buscando en la misma línea.
                    nx, ny = nx + dx, ny + dy  # Avanza una celda más para intentar encontrar la calle detrás de los semáforos.
                heading = road_directions.get((nx, ny)) # Consulta si en la posición alcanzada hay una calle con dirección conocida.
                if heading is None:# Comprueba si se llegó a una celda que carece de calle.
                    continue
                road_sides.add((dx, dy)) # Registra el lado en el que sí se encontró una calle.
                if heading in ((dx, dy), (-dx, -dy)):# Comprueba si la flecha de la calle está alineada con la línea de búsqueda, en cualquiera de sus dos sentidos.
                    headings.add(heading) # Añade el sentido de esa flecha como dirección posible del semáforo.


            # El caso especial se aplica cuando un semáforo queda entre dos calles opuestas.
            # Usa los sentidos deducidos o, si no hay ninguno, aplica la regla de calles opuestas.
            directions[(x, y)] = headings or {
                # En ese caso permite un desplazamiento solo cuando también encontró una calle del lado opuesto.
                (dx, dy) for dx, dy in road_sides if (-dx, -dy) in road_sides
            }
        return directions  

    @staticmethod 
    def _build_road_graph(directions, destinations, road_directions):  # Usa las flechas del TXT para confirmar los carriles paralelos.
        graph = {coordinate: [] for coordinate in destinations} 
        for (x, y), headings in directions.items():  # Recorre las posiciones transitables y los sentidos de avance permitidos en cada una.
            outgoing = graph[(x, y)] = [] # Crea la lista de salidas de la posición y la guarda en el grafo.
            for dx, dy in DIRECTION_STEPS.values(): # Revisa las cuatro opciones de movimiento de una celda.
                neighbor = (x + dx, y + dy) # Calcula la coordenada de la celda vecina.
                movement = (dx, dy) # Guarda el desplazamiento que se evaluará entre la celda actual y su vecina.
                # Regla especial cuando la celda vecina es un destino.
                if neighbor in destinations:
                    if any(heading != (-dx, -dy) for heading in headings): # Permite entrar si para algún sentido de la celda actual el movimiento no es hacia atrás.
                        outgoing.append(neighbor)  # Registra el destino como una salida válida de la celda actual.
                    continue # Pasa al siguiente vecino porque el destino ya se evaluó con su propia regla.

                if any( # Busca al menos una combinación de sentidos para la que el movimiento sea legal.
                    CityModel._can_follow(heading, next_heading, movement) # Evalúa el movimiento con un sentido de origen y uno de llegada.
                    for heading in headings # Prueba cada sentido posible de la celda actual.
                    for next_heading in directions.get(neighbor, ()) # Prueba cada sentido de la vecina y omite celdas sin direcciones registradas.
                ):
                    outgoing.append(neighbor) # Agrega la coordenada vecina como una salida permitida.
        CityModel._add_lane_changes(graph, road_directions)  # Agrega las diagonales después de las conexiones ortogonales.
        return graph # Devuelve el diccionario de coordenadas y sus listas de salidas.

    # Cambios de carril
    @staticmethod  
    def _add_lane_changes(graph, road_directions):  
        for (x, y), (dx, dy) in road_directions.items():  
            for side in (-1, 1):  # Prueba un cambio hacia cada lado.
                sx, sy = -dy * side, dx * side  # Calcula el desplazamiento lateral, perpendicular al avance.
                adjacent = (x + sx, y + sy)  # Ubica el carril vecino a la altura del auto.
                diagonal = (adjacent[0] + dx, adjacent[1] + dy)  # Avanza una celda en ese carril.
                if road_directions.get(adjacent) == road_directions.get(diagonal) == (dx, dy):  # Exige que el carril vecino exista y continúe en el mismo sentido.
                    graph[(x, y)].append(diagonal)  

    # Define la regla que evalúa un avance o giro entre dos celdas.
    def _can_follow(heading, next_heading, movement):
        if heading == next_heading: #Comprueba si ambas celdas circulan hacia el mismo lado
            return movement == heading #Solo acepta moverte hacia adelante
        # Comprueba si los sentidos forman un ángulo de 90 grados con un producto punto igual a cero.
        perpendicular = heading[0] * next_heading[0] + heading[1] * next_heading[1] == 0
        # Permite el giro solo si los sentidos son perpendiculares y el desplazamiento coincide con uno de ellos.
        return perpendicular and movement in (heading, next_heading)

    # Propósito: acumular los datos de cada viaje que termina.
    def record_trip(self, duration):  
        self.arrived_cars += 1  
        self.total_trip_steps += duration 

    def step(self):
        """Advance the model by one step."""
        for group in self.signal_groups: 
            apply_signal_phase(group, self.steps) #Las luces se deben actualizar antes de mover a los autos

        # Cuenta desde el último intento para que el intervalo pueda cambiar durante la corrida.
        if self.steps - self.last_spawn_step >= self.spawn_interval:
            self.last_spawn_step = self.steps

            # las 4 esquinas del mapa
            # esquina inferior izq, esquina inferior der, esquina superior izq, esquina superior der
            corners = [(0,0), (self.width -1, 0), (0, self.height -1) , (self.width -1, self.height -1)]

            # obtener las esquinas libres, queremos las celdas que no tienen ningún Car
            free_corners = []
            for coord in corners:
                cell = self.grid[coord] # convertimos coordenada a celda
                if not any(isinstance(obj, Car) for obj in cell.agents): # si no hay ningun Car
                    free_corners.append(cell) # la agregamos a la lista de esquinas libres

            # si ninguna esquina está libre, ya no se puede agregar ningún auto, detenemos la simulación
            if not free_corners:
                self.running = False
                return

            
            for spawn_cell in free_corners:
                # destinos a los que si hay ruta desde donde nace el auto
                reachable = [dest for dest in self.destinations if a_star(self.road_graph, spawn_cell.coordinate, dest ) is not None]

                # solo si hay al menos un destino alcanzable, se crea el auto
                if reachable:
                    # elige un destino solo entre los alcanzables
                    destination = self.random.choice(reachable)
                    # Crea cada auto en la celda elegida y le da un ID de texto a partir de 1000 y un destino aleatorio
                    Car(self, cell=spawn_cell, unique_id=str(self.next_car_id), destination = destination)
                    self.next_car_id += 1 # el siguiente auto recibira el num que le siga
                    self.spawned_cars += 1 # metrica de un auto generado mas

        positions_before = {  
            car: car.cell.coordinate  
            for car in self.agents if isinstance(car, Car) and car.arrival_step is None  # Excluye los autos que ya llegaron.
        }  

        # mover a todos los agentes (coches siguen su camino)
        
        self.agents.shuffle_do("step")
        stopped_cars = sum(  # Cuenta los autos que terminaron el paso en la misma celda.
            positions_before[car] == car.cell.coordinate  # Comprueba si el auto se quedó en su lugar.
            for car in self.agents if car in positions_before and car.arrival_step is None  # Solo considera viajes que siguen activos.
        )  

        self.active_cars = self.spawned_cars - self.arrived_cars # autos que siguen en camino
        average = self.total_trip_steps / self.arrived_cars if self.arrived_cars else None  # Promedio vacío hasta la primera llegada.
        self.metrics.append({  # Guarda las tres métricas para el paso actual.
            "step": self.steps,  # Step actual
            "arrived_cars": self.arrived_cars,  # Total de llegadas
            "average_trip_steps": average,  # Duración media de los viajes que ya llegaron a su destino
            "stopped_cars": stopped_cars,  # Autos pendientes que no avanzaron
            "recalculations": self.recalculations, # recalculos acumulados
            "spawned_cars": self.spawned_cars, # autos generados
            "active_cars": self.active_cars, # autos activos en la simulación
        })  
