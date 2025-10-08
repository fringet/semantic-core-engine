# In genesis_event.py

import httpx
import json
import time

CORE_API_URL = "http://localhost:8000"

# ... (make_request, verify_connection, create_npc_with_motifs functions are unchanged) ...
def make_request(method, endpoint, payload=None, retries=3, delay=2):
    """A robust helper that retries on failure and prints success."""
    for i in range(retries):
        try:
            url = f"{CORE_API_URL}{endpoint}"
            res = httpx.request(method, url, json=payload, timeout=30.0)
            res.raise_for_status()
            print(f"  SUCCESS: {method.upper()} {endpoint}")
            return res.json()
        except (httpx.RequestError, httpx.HTTPStatusError) as e:
            if i < retries - 1:
                print(f"  - Attempt {i+1}/{retries} failed for {method.upper()} {endpoint}. Retrying in {delay}s...")
            else:
                print(f"\nFATAL ERROR: Could not execute {method.upper()} {endpoint}.")
                if isinstance(e, httpx.HTTPStatusError):
                    print(f"  - Final Response: {e.response.status_code} - {e.response.text}")
                return None
            time.sleep(delay)
    return None

def verify_connection():
    """ Actively waits for the API to be healthy before proceeding. """
    print("Verifying connection to API and Database...")
    start_time = time.time()
    while time.time() - start_time < 60:
        try:
            res = httpx.get(f"{CORE_API_URL}/motifs", timeout=2.0)
            if res.status_code == 200:
                print("Connection verified. API and Database are ready.")
                return True
        except httpx.RequestError:
            pass
        print("  - API not ready, waiting...")
        time.sleep(3)
    print("FATAL ERROR: Could not verify database connection through API.")
    return False

def create_npc_with_motifs(name, region, motifs):
    if make_request("post", "/npcs", {"name": name, "region": region}):
        for motif in motifs:
            make_request("post", f"/npcs/{name}/add_motif", {"name": motif})

def main():
    print("--- BEGINNING THE COMPREHENSIVE GENESIS EVENT ---")
    
    if not verify_connection():
        return

    # --- Layer 0 [NEW]: Wiping the Chronicle Clean ---
    print("\n--- Layer 0: Wiping the Chronicle for a Fresh Start ---")
    make_request("post", "/admin/wipe_world")
    # Add a small delay to ensure the database is ready for new writes
    time.sleep(2) 

    # --- Layer 1: Forging the Geography & Societies ---
    print("\n--- Layer 1: Forging the Geography & Societies ---")
    regions = ["Ashvale", "Gleamreach", "The_Hollow_Sea", "The_Iron_Belt", "Umbradawn"]
    for region in regions: make_request("post", "/regions", {"name": region})
    factions = ["Kindred_Star", "Null_Choir", "Clocktenet", "Ember_Pact"]
    for faction in factions: make_request("post", "/factions", {"name": faction})
    make_request("post", "/regions/add_border", {"region_a": "Ashvale", "region_b": "Gleamreach"})
    make_request("post", "/regions/add_border", {"region_a": "Ashvale", "region_b": "The_Iron_Belt"})
    make_request("post", "/regions/add_border", {"region_a": "The_Hollow_Sea", "region_b": "Gleamreach"})

    # --- Layer 2: Seeding Key Inhabitants ---
    print("\n--- Layer 2: Seeding Key Inhabitants ---")
    create_npc_with_motifs("The_Archivist", "Gleamreach", ["Knowledge:Ancient", "Curiosity", "Belief:Memory_is_Key"])
    create_npc_with_motifs("General_Kotor", "Ashvale", ["Loyalty:Old_Regime", "Grief:Fallen_King", "Order:Military"])
    create_npc_with_motifs("Zealot_Vosh", "Umbradawn", ["Faction:Null_Choir", "Belief:Purity_of_the_Void", "Action:Erased_a_Memory"])
    create_npc_with_motifs("Old_Man_Hemlock", "The_Hollow_Sea", ["Memory:Leviathan's_Song", "Fear:The_Deep"])

    # --- Layer 3: Seeding Echoes of the Past ---
    print("\n--- Layer 3: Seeding the Echoes that Define the Initial Atmosphere ---")
    make_request("post", "/objects", {"name": "The_Ashen_Throne", "region": "Ashvale", "motifs": ["Historic", "Symbol:Fallen_Kingdom", "Grief:Absence", "Vow:Vengeance"]})
    make_request("post", "/objects", {"name": "Tattered_War_Banner", "region": "Ashvale", "motifs": ["Order:Military", "Grief:Lost_Battle", "Decay"]})
    make_request("post", "/objects", {"name": "Shattered_Orrery", "region": "Gleamreach", "motifs": ["Ancient", "Crystalline", "Broken", "Mystery:Broken_Prophecy", "Hope:Lingering"]})
    make_request("post", "/objects", {"name": "Whispering_Fountain", "region": "Gleamreach", "motifs": ["Hope:Community", "Chaos:Wild_Magic", "Artistry"]})
    make_request("post", "/objects", {"name": "Leviathan's_Ribcage", "region": "The_Hollow_Sea", "motifs": ["Ancient", "Grief:Colossal", "Memory:The_Last_Song", "Fear:The_Deep"]})

    # --- Layer 4: The First Sunrise ---
    print("\n--- Layer 4: Commanding the First Sunrise ---")
    print("Waking the Atmospheric Weaver to discover the world's initial soul...")
    for region in regions:
        make_request("post", f"/regions/{region}/calculate_atmosphere")

    # --- Layer 5: Planting the Seeds of Future Stories ---
    print("\n--- Layer 5: Planting the Seeds of Future Stories ---")
    make_request("post", "/writer/propose_tension", {"node1_name": "Clocktenet", "node2_name": "Ember_Pact", "tension_type": "Logic_vs_Passion"})
    make_request("post", "/writer/propose_tension", {"node1_name": "Null_Choir", "node2_name": "Kindred_Star", "tension_type": "Oblivion_vs_Memory"})
    make_request("post", "/writer/seed_glimmer", {"text": "They say the Sundering was not an accident, but a choice. A question asked, and a price paid.", "source_node": "The_Archivist", "veracity": 0.5})
    
    print("\n--- GENESIS EVENT COMPLETE ---")
    print("The chronicle has been wiped clean, and a new world is born.")

if __name__ == "__main__":
    main()