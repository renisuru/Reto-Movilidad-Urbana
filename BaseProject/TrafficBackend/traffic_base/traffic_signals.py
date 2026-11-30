from itertools import combinations  # Permite comparar cada par de accesos una sola vez.


# Agruga: carriles paralelos con misma línea de alto 
def _group_approaches(lights, directions): 
    pending = set(lights)  # Luces que todavía no pertenecen a un acceso.
    approaches = []  # Accesos detectados.
    while pending: 
        start = min(pending)  # Punto inicial
        pending.remove(start)
        headings = directions[start]  # Sentidos posibles
        positions = [start]  # Inicia el grupo con una sola luz.

        if headings and len({dx != 0 for dx, _ in headings}) == 1:  # Agrupa carriles con mismo eje
            horizontal = next(iter(headings))[0] != 0  
            for x, y in positions:  
                side_x, side_y = (0, 1) if horizontal else (1, 0)  #Eje lateral al carril.

                for sign in (-1, 1):  # Busca un carril paralelo a cada lado.
                    neighbor = (x + sign * side_x, y + sign * side_y)  # Celda lateral.

                    if neighbor in pending and directions[neighbor] == headings:  # Solo luces contiguas con mismo sentidos
                        pending.remove(neighbor)  # Evita asignar la luz a otro grupo.
                        positions.append(neighbor)  # Añade el carril al mismo acceso.
        approaches.append((tuple(sorted(positions)), headings))  # Guarda coordenadas y sentidos del acceso.

    return approaches  # Accesos de uno o varios carriles.


# Comprobar celdas de cruce
def _approaches_cross(first, second, drivable):  
    #Separa primer y segundo acceso
    first_positions, first_headings = first
    second_positions, second_headings = second 

    for x, y in first_positions:  
        for u, v in second_positions:  
            #Prueba cada sentido ppara la primera y segunda luz
            for dx, dy in first_headings: 
                for ex, ey in second_headings: 
                    if (dx == 0) == (ex == 0):  # Descarta trayectorias que usan el mismo eje, para solo comparar perpendiculares
                        continue 

                    crossing = (u, y) if dx else (x, v)  # Calcula dónde se intersectan las líneas de ambos carriles.
                    cx, cy = crossing  # Separa los ejes de la celda de intersección.
                    #Mide cuántas celdas avanza el primer y segundo carril
                    first_distance = (cx - x) * dx + (cy - y) * dy  
                    second_distance = (cx - u) * ex + (cy - v) * ey  

                    if not 0 <= first_distance <= len(second_positions) + 1:  # Limita el alcance al ancho del otro acceso + una celda, y así descarta cruces atrás o muy lejos
                        continue 

                    if not 0 <= second_distance <= len(first_positions) + 1: 
                        continue 

                    # Comprueba la llegada al cruce y revisa cada celda hasta la intersección
                    first_reaches = all(  
                        (x + i * dx, y + i * dy) in drivable for i in range(1, first_distance + 1) 
                    ) 
                    second_reaches = all(  
                        (u + i * ex, v + i * ey) in drivable for i in range(1, second_distance + 1)  
                    ) 

                    if first_reaches and second_reaches:  
                        return True  # Luces comparte ciclo de fases
    return False  # No se encontró un cruce basado en la regla.


# Juntar los accesos que se deben coordinar y conservar su orden inicial.
def build_signal_groups(lights, directions): 
    approaches = _group_approaches(lights, directions)  #Luces individuales = accesos.
    conflicts = [set() for _ in approaches]  # Guarda los accesos incompatibles para cada acceso

    for i, j in combinations(range(len(approaches)), 2):  # Compara pares sin repetirlos.
        if _approaches_cross(approaches[i], approaches[j], directions):  # Busca un cruce entre ambos accesos.
            conflicts[i].add(j)  # Conflicto desde el primer acceso.
            conflicts[j].add(i)  # Conflicto inverso.

    pending = set(range(len(approaches)))  # Accesos que todavía no tienen grupo.
    groups = []  # Cruces y los accesos aislados.

    # Sigue hasta colocar todos los accesos.
    while pending:  
        component = [min(pending)]  
        pending.remove(component[0])  

        for index in component:  # Sigue los conflictos
            neighbors = sorted(conflicts[index] & pending)  # Accesos incompatibles aún pendientes.
            pending.difference_update(neighbors)  # Evita que esos accesos aparezcan dos veces.
            component.extend(neighbors)  # Accesos encontrados.

        group = [tuple(lights[p] for p in approaches[index][0]) for index in component]  # Recupera los agentes de cada acceso.
        group.sort(key=lambda approach: not all(light.state for light in approach))  # Da el primer turno a un acceso que inicia en verde.
        groups.append(tuple(group))  # Guarda el cruce con sus accesos ordenados.
    return groups  # Grupos de cruces: accesos y luces.


# Color de las luces de un cruce en cada step
# Si un acceso está en verde, todos los semáforos de ese grupo vana estar en verde y deja en rojo los otros
def apply_signal_phase(approaches, step): 
    durations = [max(light.timeToChange for light in approach) for approach in approaches]  # Duración por acceso.

    if len(approaches) == 1:  # Conserva un step para una señal sin cruce.
        approach = approaches[0]  
        duration = durations[0]  
        green = approach[0].initial_state != bool((step // duration) % 2)  # Alterna el acceso dependiendo su color inicial

        for light in approach:  # Actualiza cada carril 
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
                light.state = False  # Pone en rojo los otros accesos antes de dar el verde.

    for light in approaches[active]:  
        light.state = True  # Actualiza el estado que leen los autos y Flask.
