from mesa.discrete_space import CellAgent, FixedAgent
from .a_star import a_star

class Car(CellAgent):
    """
    Agent that moves randomly.
    Attributes:
        unique_id: Agent's ID
    """
    def __init__(self, model, cell, unique_id, destination):
        """
        Creates a new random agent.
        Args:
            model: Model reference for the agent
            cell: Reference to its position within the grid
            unique_id: The agent's ID
        """
        super().__init__(model)
        self.cell = cell
        self.unique_id = unique_id
        self.steps_taken = 0
        self.wait_counter = 0
        self.created_step = model.steps  # Primer paso para medir la duración del viaje
        self.arrival_step = None 
        self.destination = destination
        self.path = a_star(self.model.road_graph, self.cell.coordinate, self.destination)
        self.N = 10
        self.direction = None
        self.update_direction()

    def update_direction(self):
        # buscamos entre los agentes de la celda el que sea road
        for obj in self.cell.agents:
            if isinstance(obj, Road):
                # leemos la direccion del road
                self.direction = obj.direction

    def move(self):
        """
        Determines if the agent can move in the direction that was chosen
        """
        #print(self.cell.agents)
        
        # of all the agents in the car cell, store in roads the ones that are roads
        # self.cell.agents -> list of all the agents in the same cell as the car 
        # roads = [obj for obj in self.cell.agents if isinstance(obj, Road)]

        # if there's no existing path (already arrived or A* didn't find any) -> dont move
        if not self.path:
            return

        next_coord = self.path.pop(0) # pop the next coordinate of the path
        self.cell = self.model.grid[next_coord] # move the car to that cell
        self.steps_taken += 1
        self.update_direction()

        # OLD VERSION
        """
        
        if self.random.random() < 0.5:
            # Checks which grid cells are empty
            next_moves = self.cell.neighborhood.select(
                lambda cell: any(isinstance(obj, (Road, Traffic_Light)) for obj in cell.agents)
                and not any(isinstance(obj, Car) for obj in cell.agents))
            
            if len(next_moves.cells) > 0:
                self.cell = next_moves.select_random_cell()
                self.steps_taken+=1

        """

    # metodo que convierte lo que el auto ve en un diccionario de celdas ocupadas por otros autos con su respectivo penalty
    def view_penalty(self): # recibe self (el auto) y tiene acceso a su celda, ruta y modelo

        penalty = {} # empieza vacío por que aún no ve ningún auto
        P = 5 # extra cost for busy cell

        # checamos las 8 celdas vecinas
        for cell in self.cell.neighborhood:
            if any(isinstance(obj, Car) for obj in cell.agents): # si hay algun Car en la celda vecina
                penalty[cell.coordinate] = P # si si, guardamos su coordenada con costo penalty de 5

        # las 3 celdas de adelante en la ruta
        for coord in self.path[0:3:1]:
            next_cell = self.model.grid[coord] # convertimos la coordenada en cell
            if any(isinstance(obj, Car) for obj in next_cell.agents): # si hay algun auto adelante
                penalty[coord] = P # guardamos su coordenada con costo penalty de 5
        return penalty # regresamos diccionario completo
        
    def step(self):
        """
        Determines the new direction it will take, and then moves

        Capa 1
        Llegar al destino: si la celda es mi destino -> salir de la simulación (quitar el coche y terminar el step)
        """
        if self.cell.coordinate == self.destination:
            self.record_arrival()  # Caso en que el auto comienza en su destino
            self.remove()
            return 

        # Capa 2
        # Recalcular ruta: si llevo más de N steps atorado por un coche -> recalcular ruta con A* y regresar el contador a 0
        if self.wait_counter > self.N: # si llevo más de N steps seguidos atorado atrás de un auto 
            new_route = a_star(self.model.road_graph, self.cell.coordinate, self.destination, penalty=self.view_penalty()) # pedimos una ruta nueva desde donde esta ahora, self.view_penalty ejecuta el metodo y le pasa a a_star el diccionario
            if new_route is not None: # si se encontro una nueva ruta, 
                print(self.unique_id, "recalcula", self.cell.coordinate, "cambia?:", new_route != self.path)
                self.model.recalculations += 1 # metrica -> un recalculo mas
                self.path = new_route # el camino se reemplaza con la nueva ruta
            self.wait_counter = 0 # reiniciamos contador

        # Capa 3
        # No chocar: si hay un coche u obstaculo en la celda de enfrente -> esperar (contador +1, solo si no hay un semáforo en rojo en mis 3 celdas de adelante)
        next_cell = self.model.grid[self.path[0]]
        if any(isinstance(obj, Car) for obj in next_cell.agents): # si hay algun Car en la celda de enfrente
            red_in_front = False
            for coord in self.path[0:3:1]:
                cell = self.model.grid[coord] 
                if any(isinstance(obj, Traffic_Light) and obj.state == False for obj in cell.agents):
                    red_in_front = True
            if not red_in_front:
                self.wait_counter += 1 # agregamos tiempo al contador de espera
                # print(self.unique_id, self.cell.coordinate, self.path[0])
            return # si si, termino el step sin moverme, espero

        # Capa 4
        # Esperar el semáforo: si el semáforo de la celda de enfrente esta en rojo -> esperar
        if any(isinstance(obj, Traffic_Light) and obj.state == False for obj in next_cell.agents):
            return # si si, termino el step sin moverme, espero

        # Capa 5
        # Seguir la ruta: si ninguna capa de arriba se activó -> avanzar a la siguiente celda de mi ruta y regresar el contador a 0
        self.move() # si no, avanzo
        self.wait_counter = 0 # reiniciamos el contador al moverse, solo cuenta esperas seguidas
        if self.cell.coordinate == self.destination: 
            self.record_arrival() # registramos la llegada en el step exacto

   #Métrica: duración del viaje
    def record_arrival(self):  
        if self.arrival_step is None:  
            self.arrival_step = self.model.steps  
            self.model.record_trip(self.arrival_step - self.created_step) 

class Traffic_Light(FixedAgent):
    """
    Traffic light. Where the traffic lights are in the grid.
    """
    def __init__(self, model, cell, state = False, timeToChange = 10):
        """
        Creates a new Traffic light.
        Args:
            model: Model reference for the agent
            cell: The initial position of the agent
            state: Whether the traffic light is green or red
            timeToChange: After how many step should the traffic light change color 
        """
        super().__init__(model)
        self.cell = cell
        self.state = state
        self.initial_state = state  
        self.timeToChange = timeToChange

class Destination(FixedAgent):
    """
    Destination agent. Where each car should go.
    """
    def __init__(self, model, cell):
        """
        Creates a new destination agent
        Args:
            model: Model reference for the agent
            cell: The initial position of the agent
        """
        super().__init__(model)
        self.cell = cell

class Obstacle(FixedAgent):
    """
    Obstacle agent. Just to add obstacles to the grid.
    """
    def __init__(self, model, cell):
        """
        Creates a new obstacle.
        
        Args:
            model: Model reference for the agent
            cell: The initial position of the agent
        """
        super().__init__(model)
        self.cell = cell

class Road(FixedAgent):
    """
    Road agent. Determines where the cars can move, and in which direction.
    """
    def __init__(self, model, cell, direction= "Left"):
        """
        Creates a new road.
        Args:
            model: Model reference for the agent
            cell: The initial position of the agent
        """
        super().__init__(model)
        self.cell = cell
        self.direction = direction
