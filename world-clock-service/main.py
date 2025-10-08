# world-clock-service/main.py

import httpx
import time
from datetime import datetime

CORE_API_URL = "http://semantic_core_api:8000"

def execute_faction_turn(faction_name):
    print(f"CLOCK: It is time for {faction_name} to act...")
    try:
        httpx.post(f"{CORE_API_URL}/factions/{faction_name}/execute_turn", timeout=30.0)
    except httpx.RequestError as e:
        print(f"CLOCK: Could not reach Core API to execute turn. Error: {e}")

def run_simulation_tick():
    """Triggers the hourly ecosystem and world simulation."""
    print("CLOCK: Triggering hourly simulation tick...")
    try:
        httpx.post(f"{CORE_API_URL}/admin/simulation_tick", timeout=60.0)
    except httpx.RequestError as e:
        print(f"CLOCK: Could not run simulation tick. Error: {e}")

def main():
    print("--- World Clock is active. The ages begin. ---")
    while True:
        # This will now run the simulation every hour.
        run_simulation_tick()
        time.sleep(3600) # Sleep for one hour

if __name__ == "__main__":
    main()