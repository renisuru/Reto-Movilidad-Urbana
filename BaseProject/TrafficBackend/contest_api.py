import requests
import json

url = "http://localhost:5000/api/"
endpoint = "validate_attempt"

data = {
    "year" : 2026,
    "classroom" : 322,
    "name" : "Equipo 10",
    "current_cars": current_cars,
    "total_arrived": total_arrived,
    "total_spawned": total_spawned
}

headers = {
    "Content-Type": "application/json"
}

response = requests.post(url+endpoint, data=json.dumps(data), headers=headers)

print("Request " + "successful" if response.status_code == 200 else "failed", "Status code:", response.status_code)
print("Response:", response.json())