import heapq

# calculates the heuristic with the manhattan distance
def heuristic(a, b):  # Receive the current position and destination.
    x1, y1 = a
    x2, y2 = b

    manhattan = abs(x2 - x1) + abs(y2 - y1)  # Sum the coordinate differences on both axes.
    return (manhattan + 1) // 2  # Divide by two and round up because a diagonal lane change can reduce Manhattan distance by two.

# f -> total estimated cost from start to goal: f(n) = g(n) + h(n)
# g -> steps taken from the start to the cell

def a_star(road_graph, start, goal, penalty=None ):

    if penalty is None: # if someone called a_star function but didn't send penalty -> none
        # penalty gets changed for an empty dictionary so everythime the function runs without it, it's worth 0 for all cells
        # this helps our a_Star to behave exactly as normal when penalty is not neede
        penalty = {}

    # frontier -> cells discovered but not yet expanded, ordered by f, min f
    frontier = []

    best_cost = {}

    # the start node: g = 0, so f = h
    best_cost[start] = (0, 0)  # Track accumulated cost and lane changes from the start.
    f = heuristic(start, goal)
    # [] is the path taken so far (empty at the start)
    heapq.heappush(frontier, (f, 0, 0, start, []))  # Sort by estimated cost, then by lane changes.

    # while the frontier is not empty
    while frontier:
        # pop the node with the smallest f and make it the current node
        _, lane_changes, g, current, path = heapq.heappop(frontier)  # Read the accumulated number of lane changes as well.

        # a cell can be in the frontier more than once: if a better path (smaller g)
        # to it is found later, it is pushed again and best_cost is updated
        # when the old copy comes out, its g is greater than best_cost, so it is a worse path and we skip it
        if (g, lane_changes) != best_cost[current]:  # Skip candidates that a better path has replaced.
            continue

        # if the current node is the goal, return the path that led us here
        if current == goal:
            return path


        # if it wasn't the goal, explore the neighbor cells
        for neighbor in road_graph[current]:
            new_g = g + 1 + penalty.get(neighbor, 0) # we add the penalty if the car sees a car on that cell or 0 if it didnt
            diagonal = current[0] != neighbor[0] and current[1] != neighbor[1]  # Movement along both axes represents a lane change.
            new_lane_changes = lane_changes + int(diagonal)  # Count a diagonal only when the route uses one.
            new_cost = (new_g, new_lane_changes)  # Compare step and congestion costs first, then lane changes.

            # only continue if it is a better way to get to this cell
            # compare the new cost with the best one we had for it
            if new_cost >= best_cost.get(neighbor, (float("inf"), 0)):  # Prefer staying in the lane when costs are equal.
                continue
            best_cost[neighbor] = new_cost  # Store the best score for the neighboring cell.

            # create a neighbor node and push it onto the frontier
            new_f = new_g + heuristic(neighbor, goal)
            new_path = path + [neighbor]
            heapq.heappush(frontier, (new_f, new_lane_changes, new_g, neighbor, new_path))  # Prioritize fewer diagonals when estimated costs tie.

    # the frontier is empty and we never reached the goal, meaning there is no path
    return None

# tests
if __name__ == "__main__":
    from traffic_base.model import CityModel
    graph = CityModel(1).road_graph

    print(a_star(graph, (0,0), (0,0)))
    print(a_star(graph, (23,11), (25,10)))
    print(len(a_star(graph, (0,0), (8,15)))) # len returns how many elements are in the list so basically number of steps
    print(len(a_star(graph, (5,0), (20,15))))
