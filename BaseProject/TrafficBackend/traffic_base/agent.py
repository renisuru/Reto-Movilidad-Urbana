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
        self.destination = destination
        self.path = a_star(self.model.road_graph, self.cell.coordinate, self.destination)

    def move(self):
        """
        Determines if the agent can move in the direction that was chosen
        """
        print(self.cell.agents)
        
        # of all the agents in the car cell, store in roads the ones that are roads
        # self.cell.agents -> list of all the agents in the same cell as the car 
        # roads = [obj for obj in self.cell.agents if isinstance(obj, Road)]

        # if there's no existing path (already arrived or A* didn't find any) -> dont move
        if not self.path:
            return

        next_coord = self.path.pop(0) # pop the next coordinate of the path
        self.cell = self.model.grid[next_coord] # move the car to that cell
        self.steps_taken += 1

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
        
    def step(self):
        """
        Determines the new direction it will take, and then moves

        Capa 1
        Llegar al destino: si la celda es mi destino -> salir de la simulación (quitar el coche y terminar el step)
        """
        if self.cell.coordinate == self.destination:
            self.remove()
            return
            
        self.move()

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
        self.timeToChange = timeToChange

    def step(self):
        """ 
        To change the state (green or red) of the traffic light in case you consider the time to change of each traffic light.
        """
        if self.model.steps % self.timeToChange == 0:
            self.state = not self.state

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
