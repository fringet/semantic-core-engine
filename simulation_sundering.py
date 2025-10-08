# In /epoch_phase_1/simulation_sundering.py

import httpx
import time

def make_request(method, url, json=None, print_output=True):
    try:
        response = httpx.request(method, url, json=json, timeout=10.0)
        response.raise_for_status()
        if print_output: print(response.json())
        return response.json()
    except httpx.HTTPStatusError as e:
        print(f"SIMULATION ERROR: {e.response.status_code} - {e.response.text}")
    except httpx.RequestError as e:
        print(f"SIMULATION ERROR: Could not connect. {e}")

def main():
    print("--- BEGINNING THE SUNDERING SIMULATION ---")
    
    # --- Setup ---
    print("SIM: Creating historical actors...")
    make_request("post", "http://localhost:8000/players", json={"name": "Arion_the_King"})
    make_request("post", "http://localhost:8000/players", json={"name": "Lira_the_Rebel"})
    make_request("post", "http://localhost:8000/objects", 
                 json={"name": "Ashvale_Monolith", "region": "Ashvale", "motifs": ["Ancient","Stone","Sacred"]})

    print("SIM: Aligning actors with their core ideologies...")
    make_request("post", "http://localhost:8000/players/Arion_the_King/join_faction", json={"name": "Clocktenet"})
    make_request("post", "http://localhost:8000/players/Lira_the_Rebel/join_faction", json={"name": "Ember_Pact"})
    
    # --- THE FIX: Grant the proto-players the motifs they need to act ---
    print("SIM: Granting core motifs to historical actors...")
    make_request("post", "http://localhost:8000/players/Arion_the_King/add_deed", json={"deed_motif": "Order"})
    make_request("post", "http://localhost:8000/players/Lira_the_Rebel/add_deed", json={"deed_motif": "Chaos"})
    
    print("\nEVENT: The War of Ideologies begins in Ashvale...")
    # For 5 'turns', Arion and Lira 'fight' by imbuing the monolith
    for i in range(5):
        print(f"  Turn {i+1}:")
        
        print("  > Arion enforces Order...")
        make_request("post", "http://localhost:8000/objects/Ashvale_Monolith/imbue", 
                     json={"player_name": "Arion_the_King", "motif_to_imbue": "Order"}, print_output=False)
        time.sleep(0.2)
        
        print("  > Lira incites Chaos...")
        make_request("post", "http://localhost:8000/objects/Ashvale_Monolith/imbue", 
                     json={"player_name": "Lira_the_Rebel", "motif_to_imbue": "Chaos"}, print_output=False)
        time.sleep(0.2)

    print("\n--- SUNDERING SIMULATION COMPLETE ---")
    print("Ashvale is now forever scarred by this conflict.")
    # You can now use the CLI to `check_tone Ashvale` to see the results.

if __name__ == "__main__":
    main()