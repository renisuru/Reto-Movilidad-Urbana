import heapq

# calculates the heuristic with the manhattan distance
def heuristic(a, b):  # Recibe la posición actual y el destino.
    x1, y1 = a
    x2, y2 = b

    manhattan = abs(x2 - x1) + abs(y2 - y1)  # Suma la diferencia de celdas en los dos ejes.
    return (manhattan + 1) // 2  # Divide entre dos y redondea hacia arriba porque una diagonal (un cambio de carril) puede reducir Manhattan en dos.

# f -> total estimated cost from start to goal: f(n) = g(n) + h(n)
# g -> steps taken from the start to the cell

def a_star(road_graph, start, goal, penalty=None ):

    if penalty is None: # if someone called a_star function but didn't send penalty -> none
        # penalty gets changed for an empty dictionary so everythime the function runs without it, it's worth 0 for all cells
        # this helps our a_Star to behave exactly as normal when penalty is not neede
        penalty = {}

    # frontier -> cells discovered but not yet expanded, ordered by f, min f
    frontier = []

    # best cost -> best g found for each cell
    best_cost = {}

    # the start node: g = 0, so f = h
    best_cost[start] = 0
    f = heuristic(start, goal)
    # [] is the path taken so far (empty at the start)
    heapq.heappush(frontier, (f, 0, start, [])) # inserts the start node into the frontier (priority queue)

    # while the frontier is not empty
    while frontier:
        # pop the node with the smallest f and make it the current node
        f, g, current, path = heapq.heappop(frontier)

        # a cell can be in the frontier more than once: if a better path (smaller g)
        # to it is found later, it is pushed again and best_cost is updated
        # when the old copy comes out, its g is greater than best_cost, so it is a worse path and we skip it
        if g > best_cost[current]:
            continue

        # if the current node is the goal, return the path that led us here
        if current == goal:
            return path


        # if it wasn't the goal, explore the neighbor cells
        for neighbor in road_graph[current]:
            new_g = g + 1 + penalty.get(neighbor, 0) # we add the penalty if the car sees a car on that cell or 0 if it didnt

            # only continue if it is a better way to get to this cell
            # compare the new cost with the best one we had for it
            if new_g >= best_cost.get(neighbor, float("inf")):
                continue
            best_cost[neighbor] = new_g

            # create a neighbor node and push it onto the frontier
            new_f = new_g + heuristic(neighbor, goal)
            new_path = path + [neighbor]
            heapq.heappush(frontier, (new_f, new_g, neighbor, new_path))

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