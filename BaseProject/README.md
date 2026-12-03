# BaseProject

El repositorio contiene la simulación de tráfico del reto y el backend de demostración de clase. Para instalar el entorno, elegir un mapa y conocer la API, consulta el [README principal](../README.md).

| Carpeta | Contenido |
| --- | --- |
| `TrafficBackend/` | Modelo vial de Mesa, API Flask, mapas y script del mapa de calor. |
| `Frontend/` | Cliente de tráfico con Vite, TypeScript y WebGL 2. |
| `Backend/` | Servidor original de la demostración **Random Agents**. |
| `Tests/` | CSV de métricas de ejemplo. |

## Ejecutar el reto con Docker Compose

Instala y abre [Docker Desktop para Windows](https://docs.docker.com/desktop/setup/install/windows-install/). Incluye Docker Compose. Desde la raíz del repositorio, ejecuta:

```bash
cd BaseProject
docker compose up --build
```

Abre [la simulación](http://localhost:5173/) cuando ambos servicios estén arriba. Flask escucha en `http://localhost:8585`. Docker instala las dependencias dentro de los contenedores.

Para usar el mapa de 2024, detén la corrida con **Ctrl+C** y ejecuta en PowerShell:

```powershell
$env:CITY_MAP = "2024_base.txt"
docker compose up
```

Recarga la página para inicializar el mapa nuevo. El mapa predeterminado es `2025_base.txt`. Si agregas un mapa a `TrafficBackend/city_files/`, vuelve a ejecutar `docker compose up --build` para incluir el archivo en la imagen.

Para detener y retirar los contenedores del proyecto, ejecuta `docker compose down` desde `BaseProject/`.
