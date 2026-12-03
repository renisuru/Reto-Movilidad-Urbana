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
        self.created_step = model.steps  # Record the starting step to measure trip duration.
        self.arrival_step = None 
        self.destination = destination
        self.path = a_star(self.model.road_graph, self.cell.coordinate, self.destination)
        self.N = 10
        self.direction = None
        self.update_direction()

    def update_direction(self):
        # Find the Road agent in the cell.
        for obj in self.cell.agents:
            if isinstance(obj, Road):
                # Read the road heading.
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

    # Build a lookup of occupied cells and their congestion penalties from the car's observations.
    def view_penalty(self): # The car has access to its cell, route, and model.

        penalty = {} # Start with an empty penalty lookup.
        P = 5 # extra cost for busy cell

        # Check the eight neighboring cells.
        for cell in self.cell.neighborhood:
            if any(isinstance(obj, Car) for obj in cell.agents): # Check whether a neighboring cell contains a Car.
                penalty[cell.coordinate] = P # Record the occupied coordinate with the congestion penalty.

        # Check the next three cells on the route.
        for coord in self.path[0:3:1]:
            next_cell = self.model.grid[coord] # Look up the cell at this coordinate.
            if any(isinstance(obj, Car) for obj in next_cell.agents): # Check for a car ahead.
                penalty[coord] = P # Record the occupied coordinate with the congestion penalty.
        return penalty # Return the complete penalty lookup.
        
    def step(self):
        """
        Determines the new direction it will take, and then moves

        Layer 1
        On arrival, remove the car from the simulation and end the step.
        """
        if self.cell.coordinate == self.destination:
            self.record_arrival()  # Handle a car that starts at its destination.
            self.remove()
            return 

        # Layer 2
        # Replan with A* after repeated waits behind a car and reset the wait counter.
        if self.wait_counter > self.N: # Check whether the car has waited long enough to replan.
            new_route = a_star(self.model.road_graph, self.cell.coordinate, self.destination, penalty=self.view_penalty()) # Find a route from the current cell using the observed congestion penalties.
            if new_route is not None: # Check whether A* found a new route.
                print(self.unique_id, "recalcula", self.cell.coordinate, "cambia?:", new_route != self.path)
                self.model.recalculations += 1 # Count the route recalculation.
                self.path = new_route # Replace the old path with the new route.
            self.wait_counter = 0 # Reset the wait counter.

        # Layer 3
        # Avoid collisions by waiting when the next cell is blocked. Count the wait only if there is no red signal in the next three route cells.
        next_cell = self.model.grid[self.path[0]]
        if any(isinstance(obj, Car) for obj in next_cell.agents): # Check whether the next cell contains a Car.
            red_in_front = False
            for coord in self.path[0:3:1]:
                cell = self.model.grid[coord] 
                if any(isinstance(obj, Traffic_Light) and obj.state == False for obj in cell.agents):
                    red_in_front = True
            if not red_in_front:
                self.wait_counter += 1 # Increment the wait counter.
                # print(self.unique_id, self.cell.coordinate, self.path[0])
            return # End the step without moving.

        # Layer 4
        # Wait if the traffic signal in the next cell is red.
        if any(isinstance(obj, Traffic_Light) and obj.state == False for obj in next_cell.agents):
            return # End the step without moving.

        # Layer 5
        # Follow the route when no earlier rule applies and reset the wait counter.
        self.move() # Move to the next cell.
        self.wait_counter = 0 # Reset the counter because it tracks consecutive waits.
        if self.cell.coordinate == self.destination: 
            self.record_arrival() # Record the arrival on this exact step.

   # Trip duration metric.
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
