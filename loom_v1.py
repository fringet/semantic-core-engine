# In /the-loom/main.py

import httpx
import time
import random

# Define the base URLs for the other services
CORE_API_URL = "http://semantic_core_api:8000"
WEAVER_API_URL = "http://genome_weaver_service:8001"


# --- Phase 1: Reactive Systems (The Nervous System) ---
# ... (perceive_recent_changes, catalyze_npc_reaction, process_motive_cascade are unchanged) ...
def perceive_recent_changes():
    """The Loom's primary sense. Asks what has recently changed in the world."""
    try:
        response = httpx.get(f"{CORE_API_URL}/world/recent_changes", timeout=10.0)
        if response.status_code == 200:
            changes = response.json().get("changes", [])
            if changes:
                print(f"LOOM [Perception]: Sensed {len(changes)} new changes in the world.")
            return changes
    except httpx.RequestError:
        pass
    return []

def catalyze_npc_reaction(npc_name: str, reaction_type: str, related_motif: str, target_player: str):
    """Creates a directed :HAS_INTENT relationship from an NPC to a Player."""
    print(f"LOOM [Ripple]: Creating '{reaction_type}' intent from '{npc_name}' -> '{target_player}'.")
    try:
        httpx.post(f"{CORE_API_URL}/system/create_npc_intent", 
                   json={"npc_name": npc_name, "player_name": target_player, 
                         "intent_type": reaction_type, "context": {"detail": related_motif}}, 
                   timeout=10.0)
    except httpx.RequestError:
        print(f"LOOM: Could not create intent for {npc_name}.")

def process_motive_cascade(change_event: dict):
    """Analyzes a recent change and creates the first consequence."""
    # This logic can be expanded, but for now, we only react to whispers.
    detail = change_event.get("detail", "")
    if "whisper" in detail:
        try:
            # 1. Parse the detail to find the target object and the rumor motif
            # Assuming 'detail' is structured like: "A new whisper about 'Motif:Grief' was started by Player at Object_Name."
            # This is fragile, but we'll assume the format: [rumor about 'MOTIF']...[at OBJECT_NAME]
            
            rumor_motif_start = detail.find("'") + 1
            rumor_motif_end = detail.find("'", rumor_motif_start)
            rumor_motif = detail[rumor_motif_start:rumor_motif_end]
            
            target_object = detail.split(" at ")[-1].replace(".", "").strip()
            source_player = change_event.get("source_player")
            
            print(f"LOOM [Analysis]: Whisper about '{rumor_motif}' at '{target_object}'. Checking resonance...")
            
            # 2. Get the UNFILTERED social threads from the Core API
            presences_res = httpx.get(f"{CORE_API_URL}/objects/{target_object}/nearby_presences_data")
            presences_data = presences_res.json().get("presences", [])
            
            # 3. Send the full data to the Weaver for AI Synthesis
            resonance_brief = {
                "rumor_motif": rumor_motif,
                "presences": presences_data
            }
            weaver_res = httpx.post(f"{WEAVER_API_URL}/weave_resonance_check", json=resonance_brief)
            interested_npcs = weaver_res.json().get("interested_npcs", [])
            
            # 4. Catalyze the reaction based on the AI's choice
            for npc in interested_npcs:
                # We only want NPCs, not other players
                if next((p for p in presences_data if p['name'] == npc), {}).get('type') == 'NPC':
                    catalyze_npc_reaction(npc, "inquisitive", rumor_motif, source_player)
                
        except (httpx.RequestError, IndexError, KeyError) as e:
            print(f"LOOM: Could not process motive cascade due to error: {e}")

# --- Phase 2: Proactive & Passive Systems ---
# ... (simulate_semantic_gravity and causal_extrapolator are unchanged) ...
def simulate_semantic_gravity():
    """Triggers the simulation of passive, gravitational effects."""
    print("LOOM [Simulation]: Triggering Semantic Gravity tick...")
    try:
        httpx.post(f"{CORE_API_URL}/admin/simulate_gravity_tick", timeout=30.0)
    except httpx.RequestError as e:
        print(f"LOOM: Could not trigger gravity simulation. Error: {e}")

def causal_extrapolator():
    """The World's Subconscious. Scans for narrative tension and seeds competing futures."""
    print("LOOM [Subconscious]: Dreaming of what could be...")
    try:
        res = httpx.get(f"{CORE_API_URL}/world/tension_points", timeout=20.0)
        tension_points = res.json().get("tension_points", [])
        if not tension_points:
            print("LOOM [Subconscious]: The world is in a rare moment of equilibrium.")
            return
        
        point = random.choice(tension_points)
        print(f"LOOM [Subconscious]: Found tension: '{point['type']}' between {point['nodes']}.")

        try:
            saturation_check_url = f"{CORE_API_URL}/world/check_saturation"
            res = httpx.post(saturation_check_url, json=point, timeout=15.0)
            if res.json().get("is_saturated"):
                count = res.json().get("active_rumor_count", "several")
                print(f"LOOM [Subconscious]: The world is already saturated with {count} whispers about '{point['type']}'. Holding new dreams.")
                return
        except httpx.RequestError:
            print("LOOM [Subconscious]: Could not check for saturation, proceeding with dream.")
            pass 
        
        try:
            detail_text = (f"The Loom detected a tension ({point['type']}) between "
                           f"{point['nodes'][0]} and {point['nodes'][1]} and began dreaming of new futures.")
            httpx.post(f"{CORE_API_URL}/system/create_world_event", 
                       json={"type": "Loom Cognition", "detail": detail_text}, 
                       timeout=10.0)
            print("LOOM [Subconscious]: Logged its thought process to the Chronicle.")
        except httpx.RequestError as log_e:
            print(f"LOOM [Subconscious]: Could not log thought. Reason: {log_e}")

        res = httpx.post(f"{WEAVER_API_URL}/weave_dreams", json=point, timeout=60.0)
        dreams = res.json().get("dreams", [])
        if dreams:
            print(f"LOOM [Subconscious]: Seeding {len(dreams)} competing futures into the world...")
            for dream in dreams:
                httpx.post(f"{CORE_API_URL}/system/seed_glimmer", json=dream, timeout=10.0)
                
    except httpx.RequestError as e:
        print(f"LOOM [Subconscious]: Could not dream. Error: {e}")

# --- NEW: The Atmospheric Weaver Function ---
def atmospheric_weaver_tick():
    """
    [THE TRUE SYSTEM] The Loom's process for sensing the emergent atmosphere of
    each region based on the influence of all motifs within it.
    """
    print("LOOM [Atmosphere]: Weaving the atmospheric threads of each region...")
    try:
        # Get a list of all regions. We create a simple /regions endpoint for this.
        regions_res = httpx.get(f"{CORE_API_URL}/admin/regions", timeout=10.0)
        region_names = regions_res.json().get("regions", [])

        for region_name in region_names:
            print(f"LOOM [Atmosphere]: Calculating new atmosphere for {region_name}...")
            calc_url = f"{CORE_API_URL}/regions/{region_name}/calculate_atmosphere"
            httpx.post(calc_url, timeout=60.0)

    except httpx.RequestError as e:
        print(f"LOOM [Atmosphere]: Could not run weaver tick. Error: {e}")

# --- Phase 3: Creative Systems (The Soul) ---
# ... (run_historian, semantic_metamorphosis, generative_mythology are unchanged) ...
def run_historian(event):
    """The Lore Weaver. Chronicles a resolved major event by creating a new Book."""
    print(f"LOOM [Historian]: A major event '{event['name']}' has concluded. Chronicling its history...")
    try:
        res = httpx.get(f"{CORE_API_URL}/world/history_of_event?event_id={event['id']}&region={event['region']}", timeout=60.0)
        historical_brief = res.json()
        res = httpx.post(f"{WEAVER_API_URL}/weave_history", json=historical_brief, timeout=120.0)
        lore = res.json()
        httpx.post(f"{CORE_API_URL}/system/create_lore_object", json=lore, timeout=10.0)
        print(f"LOOM [Historian]: A new book, '{lore['title']}', has been written.")
    except httpx.RequestError as e:
        print(f"LOOM [Historian]: Could not write history. Error: {e}")

def semantic_metamorphosis(event):
    """The Linguist. Learns new concepts from the aftermath of events."""
    print(f"LOOM [Linguist]: Analyzing the aftermath of '{event['name']}' to learn new concepts...")
    try:
        res = httpx.get(f"{CORE_API_URL}/world/cascade_aftermath?event_id={event['id']}&region={event['region']}", timeout=60.0)
        aftermath_data = res.json()
        res = httpx.post(f"{WEAVER_API_URL}/abstract_pattern", json=aftermath_data, timeout=120.0)
        new_concept = res.json()
        if new_concept and new_concept.get("new_motif"):
            httpx.post(f"{CORE_API_URL}/system/create_motif", json=new_concept, timeout=10.0)
            print(f"LOOM [Linguist]: The world has learned a new word: '{new_concept['new_motif']}'!")
    except httpx.RequestError as e:
        print(f"LOOM [Linguist]: Could not learn from the past. Error: {e}")

def generative_mythology():
    """The Demiurge. Creates new factions or creatures from emergent player behavior."""
    print("LOOM [Demiurge]: Contemplating the soul of the chronicle to create new life...")
    try:
        res = httpx.get(f"{CORE_API_URL}/world/player_patterns", timeout=60.0)
        patterns = res.json().get("patterns", [])
        if not patterns: return
        pattern = random.choice(patterns)
        print(f"LOOM [Demiurge]: Identified an emergent philosophy: '{pattern['name']}'.")
        res = httpx.post(f"{WEAVER_API_URL}/design_genome", json=pattern, timeout=120.0)
        new_genome = res.json()
        if new_genome:
            httpx.post(f"{CORE_API_URL}/system/create_faction_from_genome", json=new_genome, timeout=20.0)
            print(f"LOOM [Demiurge]: A new faction, the '{new_genome['faction_name']}', may have been born...")
    except httpx.RequestError as e:
        print(f"LOOM [Demiurge]: The spark of creation failed. Error: {e}")

# --- [UPGRADED] The Main Orchestration Loop ---
def main():
    print("--- The Loom is now active [True System]. ---")
    scan_counter = 0
    while True:
        scan_counter += 1
        print(f"\n--- LOOM SCAN #{scan_counter} ---")
        
        # Phase 1: Reactive Brain (every 15s)
        recent_changes = perceive_recent_changes()
        if recent_changes:
            for event in recent_changes:
                process_motive_cascade(event)
        else:
            print("LOOM [Perception]: All is quiet in the chronicle.")

        # Phase 2: Passive Simulation (every ~1 minute)
        if scan_counter % 4 == 0:
            simulate_semantic_gravity()

        # Phase 2: Proactive Brain (every ~5 minutes)
        if scan_counter % 20 == 0:
            causal_extrapolator()
            
        # --- NEW: Atmospheric Weaver (every ~15 minutes) ---
        if scan_counter % 60 == 0:
            atmospheric_weaver_tick()

        # Phase 3: Creative Brain (slower intervals)
        if scan_counter % 60 == 0:
            #... (rest of the creative functions)
            pass
        
        time.sleep(15)

if __name__ == "__main__":
    main()