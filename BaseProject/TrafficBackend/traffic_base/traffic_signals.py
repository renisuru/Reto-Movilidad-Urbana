from itertools import combinations  # Compare each pair of approaches once.


# Group parallel lanes that share a stop line.
def _group_approaches(lights, directions): 
    pending = set(lights)  # Keep the signal positions not yet assigned to an approach.
    approaches = []  # Detected approaches.
    while pending: 
        start = min(pending)  # Punto inicial
        pending.remove(start)
        headings = directions[start]  # Possible headings.
        positions = [start]  # Start the group with one signal.

        if headings and len({dx != 0 for dx, _ in headings}) == 1:  # Group lanes that travel along the same axis.
            horizontal = next(iter(headings))[0] != 0  
            for x, y in positions:  
                side_x, side_y = (0, 1) if horizontal else (1, 0)  # Find the axis perpendicular to the lane.

                for sign in (-1, 1):  # Search for a parallel lane on each side.
                    neighbor = (x + sign * side_x, y + sign * side_y)  # Celda lateral.

                    if neighbor in pending and directions[neighbor] == headings:  # Include only adjacent signals with identical headings.
                        pending.remove(neighbor)  # Prevent the signal from being assigned to another group.
                        positions.append(neighbor)  # Add the lane to the same approach.
        approaches.append((tuple(sorted(positions)), headings))  # Store the approach coordinates and headings.

    return approaches  # Approaches may contain one or more lanes.


# Check the intersection cells.
def _approaches_cross(first, second, drivable):  
    # Unpack the first and second approaches.
    first_positions, first_headings = first
    second_positions, second_headings = second 

    for x, y in first_positions:  
        for u, v in second_positions:  
            # Try each heading for the two signals.
            for dx, dy in first_headings: 
                for ex, ey in second_headings: 
                    if (dx == 0) == (ex == 0):  # Compare only perpendicular paths.
                        continue 

                    crossing = (u, y) if dx else (x, v)  # Calculate where the two lane paths intersect.
                    cx, cy = crossing  # Unpack the intersection cell coordinates.
                    # Measure how far each lane travels before reaching the intersection.
                    first_distance = (cx - x) * dx + (cy - y) * dy  
                    second_distance = (cx - u) * ex + (cy - v) * ey  

                    if not 0 <= first_distance <= len(second_positions) + 1:  # Limit the distance to the width of the other approach plus one cell.
                        continue 

                    if not 0 <= second_distance <= len(first_positions) + 1: 
                        continue 

                    # Check that each cell along the route to the intersection is drivable.
                    first_reaches = all(  
                        (x + i * dx, y + i * dy) in drivable for i in range(1, first_distance + 1) 
                    ) 
                    second_reaches = all(  
                        (u + i * ex, v + i * ey) in drivable for i in range(1, second_distance + 1)  
                    ) 

                    if first_reaches and second_reaches:  
                        return True  # These signals share a phase cycle.
    return False  # The paths do not meet the intersection rule.


# Group approaches that need coordination and preserve their initial order.
def build_signal_groups(lights, directions): 
    approaches = _group_approaches(lights, directions)  # Build approaches from individual signals.
    conflicts = [set() for _ in approaches]  # Track conflicting approaches for each approach.

    for i, j in combinations(range(len(approaches)), 2):  # Compare each pair once.
        if _approaches_cross(approaches[i], approaches[j], directions):  # Check whether the two approaches cross.
            conflicts[i].add(j)  # Record the conflict from the first approach.
            conflicts[j].add(i)  # Conflicto inverso.

    pending = set(range(len(approaches)))  # Keep the approach indices that still need a group.
    groups = []  # Collect intersections and isolated approaches.

    # Continue until every approach belongs to a group.
    while pending:  
        component = [min(pending)]  
        pending.remove(component[0])  

        for index in component:  # Follow the conflict links.
            neighbors = sorted(conflicts[index] & pending)  # Find conflicting approaches that are still unassigned.
            pending.difference_update(neighbors)  # Prevent those approaches from appearing twice.
            component.extend(neighbors)  # Add the newly discovered approaches.

        group = [tuple(lights[p] for p in approaches[index][0]) for index in component]  # Retrieve the signal agents for each approach.
        group.sort(key=lambda approach: not all(light.state for light in approach))  # Give the first turn to an approach that starts green.
        groups.append(tuple(group))  # Store the intersection with its ordered approaches.
    return groups  # Return the grouped approaches and their signals.


# Set the signal colors for an intersection at the current step.
# Turn every signal on the selected approach green and keep the other approaches red.
def apply_signal_phase(approaches, step): 
    durations = [max(light.timeToChange for light in approach) for approach in approaches]  # Get the phase duration for each approach.

    if len(approaches) == 1:  # Preserve the timing for a signal without a conflicting approach.
        approach = approaches[0]  
        duration = durations[0]  
        green = approach[0].initial_state != bool((step // duration) % 2)  # Alternate the approach based on its initial color.

        for light in approach:  # Update each lane.
            light.state = green  
        return 
    
    remaining = step % sum(durations) 
    active = 0 

    while remaining >= durations[active]:  
        remaining -= durations[active] 
        active += 1 

    for index, approach in enumerate(approaches): 
        if index != active: 
            for light in approach: 
                light.state = False  # Set the other approaches to red before granting green.

    for light in approaches[active]:  
        light.state = True  # Update the state read by the cars and Flask.
