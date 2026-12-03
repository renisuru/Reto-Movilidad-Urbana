
import json # Read the JSON mapping for map symbols.
from pathlib import Path # Handle file paths across operating systems.
from mesa import Model
from mesa.discrete_space import OrthogonalMooreGrid

# Nuestros agentes
from .agent import Car, Destination, Obstacle, Road, Traffic_Light
from .traffic_signals import apply_signal_phase, build_signal_groups  # Detect intersections and update their traffic signals.
from .a_star import a_star

# Ubica city_files 
CITY_FILES = Path(__file__).resolve().parents[1] / "city_files"
# Map each direction to a displacement (dx, dy).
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

    def __init__(self, N=1, seed=42, map_path="2025_base.txt"): # Default map path for 2025.

        super().__init__(seed=seed)

        # Open the symbol dictionary in UTF-8.
        with (CITY_FILES / "mapDictionary.json").open(encoding="utf-8") as dictionary_file:
            symbols = json.load(dictionary_file) #Parse the file into a Python dictionary.

        self.map_path = CITY_FILES / map_path #nombre o ruta
        rows = self.map_path.read_text(encoding="utf-8-sig").splitlines() 
        if not rows or not rows[0] or any(len(row) != len(rows[0]) for row in rows): # Reject invalid map dimensions.
            raise ValueError(f"Map {self.map_path.name} must be a nonempty rectangle")

        self.width = len(rows[0])
        self.height = len(rows)
        self.grid = OrthogonalMooreGrid(
            [self.width, self.height], capacity=100, torus=False
        )
        self.num_agents = N
        self.spawn_interval = 10
        self.last_spawn_step = 0
        self.next_car_id = 1000 # Store the next car ID on the model so it persists across steps.
        self.traffic_lights = []
        # Simulation metrics.
        self.arrived_cars = 0  # Number of cars that completed their trips.
        self.total_trip_steps = 0  # Sum of the duration of completed trips.
        self.recalculations = 0 # Number of route recalculations.
        self.spawned_cars = 0 # Total cars spawned.
        self.active_cars = 0 # Cars active in the current step.
        self.metrics = []  # 1 fila csv = 1 step
        # Map data to collect.
        road_directions = {} # Store each road heading by coordinate.
        light_positions = set() # Unique traffic signal coordinates.
        self.destinations = set() # Keep unique destination coordinates on the model throughout the simulation.


        # Traverse the map.
        for row_index, row in enumerate(rows):
            for column, symbol in enumerate(row):
                coordinate = (column, self.height - row_index - 1)
                cell = self.grid[coordinate]
                # Road.
                if symbol in "v^><":
                    direction = symbols[symbol] # Translate the arrow into its named direction using the JSON dictionary.
                    Road(self, cell, direction) # Create a Road agent with that direction and place it in the cell.
                    road_directions[coordinate] = DIRECTION_STEPS[direction] # Record the road displacement for building the graph.
                # Traffic signal.
                elif symbol in "Ss":
                    light = Traffic_Light(
                        self, cell, symbol == "s", int(symbols[symbol]) # Lowercase s starts green. The symbol dictionary provides the switching interval.
                    )
                    self.traffic_lights.append(light)
                    light_positions.add(coordinate)
                # Obstacle.
                elif symbol == "#":
                    Obstacle(self, cell)
                # Destination.
                elif symbol == "D":
                    Destination(self, cell)
                    self.destinations.add(coordinate) # Destination node in the graph.
                # Reject unsupported map symbols.
                else:
                    raise ValueError(
                        f"Unknown map symbol {symbol!r} at row {row_index + 1}, "
                        f"column {column + 1} in {self.map_path.name}"
                    )
        # Build the graph after reading every cell.
        directions = self._get_lane_directions(road_directions, light_positions)  # Headings for roads and traffic signals.
        self.road_graph = self._build_road_graph(directions, self.destinations, road_directions)  # Add forward moves, turns, and lane changes.
        lights = {light.cell.coordinate: light for light in self.traffic_lights}  # Index traffic signals by coordinate.
        self.signal_groups = build_signal_groups(lights, directions)  # Group the traffic signals.
        for group in self.signal_groups: 
            apply_signal_phase(group, 0)  # Apply the initial phase to each group.

        # Reject a map without roads when cars were requested.
        if N and not road_directions:
            raise ValueError(f"Map {self.map_path.name} has no streets for cars")
        """
        # Keep the original starting cell when it is a street.
        # Use (0, 0) if it is a road, otherwise use the first road or None if the map has none.
        start = (0, 0) if (0, 0) in road_directions else next(iter(road_directions), None)
        for i in range(self.num_agents):
            # Convert the destination set to a sequence for random.choice.
            destination = self.random.choice(list(self.destinations))
        """
        self.running = True

    
    # Share the map headings between the road graph and intersection detection.
    @staticmethod  
    def _get_lane_directions(road_directions, light_positions): 
        # Initialize each road with its single known heading.
        directions = {position: {heading} for position, heading in road_directions.items()}

        # Traffic signals.
        for x, y in sorted(light_positions):
            headings = set() # Possible traffic headings.
            road_sides = set() # Sides where a road was found.
            for dx, dy in DIRECTION_STEPS.values(): # Search along each neighboring direction.
                nx, ny = x + dx, y + dy # Start at the neighboring cell in the current search direction.
                while (nx, ny) in light_positions: # Keep searching on the same line past adjacent signals.
                    nx, ny = nx + dx, ny + dy  # Advance one more cell to find the road beyond the signals.
                heading = road_directions.get((nx, ny)) # Look up the heading of the road at the resulting coordinate.
                if heading is None:# Check whether the search ended without finding a road.
                    continue
                road_sides.add((dx, dy)) # Record the side where a road was found.
                if heading in ((dx, dy), (-dx, -dy)):# Check whether the road heading aligns with the search axis in either direction.
                    headings.add(heading) # Add the road heading to the signal's possible headings.


            # Handle the special case of a signal between opposite roads.
            # Use the inferred headings or fall back to the opposite-road rule.
            directions[(x, y)] = headings or {
                # Allow movement only when a road was also found on the opposite side.
                (dx, dy) for dx, dy in road_sides if (-dx, -dy) in road_sides
            }
        return directions  

    @staticmethod 
    def _build_road_graph(directions, destinations, road_directions):  # Use map arrows to confirm which lanes run in parallel.
        graph = {coordinate: [] for coordinate in destinations} 
        for (x, y), headings in directions.items():  # Iterate over the drivable cells and their permitted headings.
            outgoing = graph[(x, y)] = [] # Create and store the list of outgoing edges for this cell.
            for dx, dy in DIRECTION_STEPS.values(): # Check the four orthogonal moves.
                neighbor = (x + dx, y + dy) # Calculate the neighboring cell's coordinate.
                movement = (dx, dy) # Record the displacement from the current cell to its neighbor.
                # Apply the special rule for a destination neighbor.
                if neighbor in destinations:
                    if any(heading != (-dx, -dy) for heading in headings): # Allow entry when the move is forward or sideways for at least one current heading.
                        outgoing.append(neighbor)  # Add the destination as a valid outgoing edge.
                    continue # Move on to the next neighbor after applying the destination rule.

                if any( # Find at least one pair of headings that makes the move legal.
                    CityModel._can_follow(heading, next_heading, movement) # Evaluate the move for the current and neighboring headings.
                    for heading in headings # Try each possible heading of the current cell.
                    for next_heading in directions.get(neighbor, ()) # Try each neighbor heading and skip cells without recorded headings.
                ):
                    outgoing.append(neighbor) # Add the neighboring coordinate as an allowed move.
        CityModel._add_lane_changes(graph, road_directions)  # Add diagonal lane changes after orthogonal edges.
        return graph # Return the coordinate-to-outgoing-edges lookup.

    # Lane changes.
    @staticmethod  
    def _add_lane_changes(graph, road_directions):  
        for (x, y), (dx, dy) in road_directions.items():  
            for side in (-1, 1):  # Try a lane change to either side.
                sx, sy = -dy * side, dx * side  # Calculate the lateral displacement perpendicular to travel.
                adjacent = (x + sx, y + sy)  # Find the adjacent lane at the car's current position.
                diagonal = (adjacent[0] + dx, adjacent[1] + dy)  # Move one cell forward in that lane.
                if road_directions.get(adjacent) == road_directions.get(diagonal) == (dx, dy):  # Require the adjacent lane to exist and continue in the same direction.
                    graph[(x, y)].append(diagonal)  

    # Decide whether a forward move or turn between two cells is valid.
    def _can_follow(heading, next_heading, movement):
        if heading == next_heading: # Check whether both cells have the same heading.
            return movement == heading #Solo acepta moverte hacia adelante
        # A zero dot product indicates perpendicular headings.
        perpendicular = heading[0] * next_heading[0] + heading[1] * next_heading[1] == 0
        # Allow the turn only if the headings are perpendicular and the move matches one of them.
        return perpendicular and movement in (heading, next_heading)

    # Accumulate data from each completed trip.
    def record_trip(self, duration):  
        self.arrived_cars += 1  
        self.total_trip_steps += duration 

    def step(self):
        """Advance the model by one step."""
        for group in self.signal_groups: 
            apply_signal_phase(group, self.steps) # Update traffic signals before moving cars.

        # Count from the last attempt so the spawn interval can change during a run.
        if self.steps - self.last_spawn_step >= self.spawn_interval:
            self.last_spawn_step = self.steps

            # The four corners of the map.
            # esquina inferior izq, esquina inferior der, esquina superior izq, esquina superior der
            corners = [(0,0), (self.width -1, 0), (0, self.height -1) , (self.width -1, self.height -1)]

            # Find corner cells that contain no Car agent.
            free_corners = []
            for coord in corners:
                cell = self.grid[coord] # Look up the cell by coordinate.
                if not any(isinstance(obj, Car) for obj in cell.agents): # Check whether the cell has no Car agent.
                    free_corners.append(cell) # Add the cell to the list of free corners.

            # Stop the simulation if every spawn corner is occupied.
            if not free_corners:
                self.running = False
                return

            
            for spawn_cell in free_corners:
                # Find destinations reachable from the spawn cell.
                reachable = [dest for dest in self.destinations if a_star(self.road_graph, spawn_cell.coordinate, dest ) is not None]

                # Create a car only if at least one destination is reachable.
                if reachable:
                    # Pick a destination from the reachable ones.
                    destination = self.random.choice(reachable)
                    # Spawn the car in the selected cell with a string ID starting at 1000 and a random destination.
                    Car(self, cell=spawn_cell, unique_id=str(self.next_car_id), destination = destination)
                    self.next_car_id += 1 # Advance the ID for the next car.
                    self.spawned_cars += 1 # Count the newly spawned car.

        positions_before = {  
            car: car.cell.coordinate  
            for car in self.agents if isinstance(car, Car) and car.arrival_step is None  # Exclude cars that have already arrived.
        }  

        # Step all agents so cars can follow their paths.
        
        self.agents.shuffle_do("step")
        stopped_cars = sum(  # Count cars that ended the step in the same cell.
            positions_before[car] == car.cell.coordinate  # Check whether the car stayed in place.
            for car in self.agents if car in positions_before and car.arrival_step is None  # Include only trips that are still active.
        )  

        self.active_cars = self.spawned_cars - self.arrived_cars # Cars still in transit.
        average = self.total_trip_steps / self.arrived_cars if self.arrived_cars else None  # Leave the average unset until the first arrival.
        self.metrics.append({  # Save the metrics for the current step.
            "step": self.steps,  # Current step.
            "arrived_cars": self.arrived_cars,  # Total arrivals.
            "average_trip_steps": average,  # Average duration of completed trips.
            "stopped_cars": stopped_cars,  # Active cars that did not move.
            "recalculations": self.recalculations, # Total route recalculations.
            "spawned_cars": self.spawned_cars, # Total cars spawned.
            "active_cars": self.active_cars, # Cars active in the simulation.
        })  
