import httpx
import sys
import json
import os

SESSION_FILE = ".player_session.json"
CHOICE_CACHE_FILE = ".choice_cache.json"

def make_request(method, url, json_data=None, print_output=True):
    """A robust helper function to make API requests, with retries."""
    try:
        response = httpx.request(method, url, json=json_data, timeout=60.0)
        response.raise_for_status()
        if print_output:
            print(json.dumps(response.json(), indent=2))
        return response.json()
    except httpx.HTTPStatusError as e:
        print(f"Error: {e.response.status_code} - {e.response.text}")
    except httpx.RequestError as e:
        print(f"Connection Error: {e}. Is the system running?")

def get_current_player():
    """Reads the current player's name from the session file."""
    if not os.path.exists(SESSION_FILE):
        print("Error: No active player session. Use the 'awaken' command to start a new journey.")
        return None
    with open(SESSION_FILE, "r") as f:
        return json.load(f).get("player_name")

def display_interaction(interaction, target_object=None):
    """Helper to display story text and choices from the API."""
    text = interaction.get('description') or interaction.get('story_text', 'You see nothing special.')
    print(f"\n{text}\n")
    
    choices = interaction.get('choices')
    if not choices:
        print("  (There are no clear actions to take.)")
    else:
        cache_data = {"target_object": target_object, "choices": choices}
        with open(CHOICE_CACHE_FILE, "w") as f:
            json.dump(cache_data, f)
        for i, choice in enumerate(choices):
            print(f"  > [{i+1}] {choice['text']}")
    print()

# --- Player Journey ---

def awaken():
    """Begins a new journey by calling the /awaken endpoint."""
    print("--- You close your eyes and let the chronicle find you... ---")
    response = make_request("post", "http://localhost:8000/awaken", print_output=False)
    if response:
        player_name = response.get("player_name")
        with open(SESSION_FILE, "w") as f:
            json.dump({"player_name": player_name}, f)
        print(f"A new soul is born into the world: {player_name}")
        display_interaction(response)

# --- In-World Actions (Session-Aware) ---

def focus(object_name):
    """Calls the Nexus of Interaction for the current player."""
    player_name = get_current_player()
    if not player_name: return
    
    print(f"\n--- {player_name} focuses on {object_name} ---")
    interaction = make_request("post", f"http://localhost:8000/players/{player_name}/focus_on_object",
                               json_data={"object_name": object_name}, print_output=False)
    if interaction:
        display_interaction(interaction, target_object=object_name)

def act(choice_number_str):
    """
    [UPGRADED] This command is now intelligent. It checks the type of choice
    and calls the correct API endpoint, handling both Story Choices (from awaken/NPCs)
    and Action Choices (from focus).
    """
    player_name = get_current_player()
    if not player_name: return

    try:
        choice_index = int(choice_number_str) - 1
        with open(CHOICE_CACHE_FILE, "r") as f: cache_data = json.load(f)
        
        choices = cache_data['choices']
        
        if not (0 <= choice_index < len(choices)):
            print("Error: Invalid choice number.")
            return

        selected_choice = choices[choice_index]

        # --- NEW: Intelligent Routing Logic ---
        if "action" in selected_choice:
            # This is an Action Choice (from focusing on an object)
            target_object = cache_data.get('target_object')
            if not target_object:
                print("Error: No target object found for this action. Please 'focus' again.")
                return
            
            action_tag = selected_choice['action']
            print(f"\n--- {player_name} chose to perform an action... ---")
            make_request("post", f"http://localhost:8000/players/{player_name}/perform_action",
                         json_data={"target_object": target_object, "action_tag": action_tag})

        elif "id" in selected_choice:
            # This is a Story Choice (from awaken or an NPC)
            choice_id = selected_choice['id']
            print(f"\n--- {player_name} chose to advance the story... ---")
            make_request("post", f"http://localhost:8000/players/{player_name}/make_choice",
                         json_data={"choice_id": choice_id})
        else:
            print("Error: The selected choice is malformed.")

    except (FileNotFoundError, json.JSONDecodeError, ValueError, KeyError):
        print("Error: Invalid choice or cache file. Please use 'awaken' or 'focus' first.")

def check_deeds():
    """Checks the motifs of the current player."""
    player_name = get_current_player()
    if not player_name: return
    print(f"--- Checking Soul's Constellation for {player_name} ---")
    make_request("get", f"http://localhost:8000/players/{player_name}/motifs")

# --- World Seeding (Dev Tools) ---

def create_player(name, region):
    """Dev tool to create a specific, named player character."""
    make_request("post", f"http://localhost:8000/players", json_data={"name": name, "starting_region": region})

def create_region(name):
    make_request("post", f"http://localhost:8000/regions", json_data={"name": name})

def create_npc(name, region, state="idle"):
    make_request("post", f"http://localhost:8000/npcs", json_data={"name": name, "region": region, "initial_state": state})

def create_object(name, region, motifs_json_str):
    try:
        motifs = json.loads(motifs_json_str)
        make_request("post", "http://localhost:8000/objects", json_data={"name": name, "region": region, "motifs": motifs})
    except json.JSONDecodeError:
        print("Error: Invalid JSON format for motifs. Use single quotes around the list, double quotes inside.")
        print("Example: '[\"Motif_One\",\"Motif_Two\"]'")

def give_motif(player_name, motif_name):
    """Dev tool to grant a motif directly to a player."""
    print(f"Giving motif '{motif_name}' to Player {player_name}...")
    make_request("post", f"http://localhost:8000/players/{player_name}/add_motif", json_data={"name": motif_name})

def give_motif_npc(npc_name, motif_name):
    """Dev tool to grant a motif directly to an NPC."""
    print(f"Giving motif '{motif_name}' to NPC {npc_name}...")
    make_request("post", f"http://localhost:8000/npcs/{npc_name}/add_motif", json_data={"name": motif_name})

def set_region_tone(region_name, tone_json_str):
    """Dev tool to set a region's emotional vectors."""
    try:
        tone = json.loads(tone_json_str)
        print(f"Setting tone for {region_name}...")
        make_request("post", f"http://localhost:8000/regions/{region_name}/set_tone", json_data=tone)
    except json.JSONDecodeError:
        print("Error: Invalid JSON format for tone. Example: '{\"fear\": 5, \"hope\": 1}'")

def check_for_interruptions():
    """Manually checks if the world has an event for the player."""
    player_name = get_current_player()
    if not player_name: return

    print("\n--- You pause, listening to the breath of the world... ---")
    response = make_request("get", f"http://localhost:8000/players/{player_name}/check_interruptions", print_output=False)
    
    if response and response.get("interruption"):
        print("\n--- The world acts! An unexpected event unfolds... ---")
        display_interaction(response.get("interruption"))
    else:
        print("...but all is quiet for now.")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("\n--- EPOCH CLI CLIENT ---\n")
        print("Usage:")
        print("  Player Journey:")
        print("    awaken                  - Start a new journey as a Wanderer.")
        print("\n  In-World Actions (uses current player session):")
        print("    focus <object_name>     - Focus on an object to see choices.")
        print("    act <choice_number>     - Perform an action from the choices.")
        print("    check_deeds             - View your current Soul's Constellation.")
        print("\n  World Seeding (Dev Tools):")
        print("    create_region <name>")
        print("    create_player <name> <region>")
        print("    create_npc <name> <region>")
        print("    create_object <name> <region> '<motifs_json>'")
        print("    give_motif <player_name> <motif_name>")
        print("    give_motif_npc <npc_name> <motif_name>")
        print("    set_region_tone <region> '<tone_json>'\n")
        sys.exit(1)

    command = sys.argv[1]
    
    # The complete mapping of command strings to functions
    actions = {
        "awaken": awaken,
        "focus": lambda: focus(sys.argv[2].replace("_", " ")),
        "act": lambda: act(sys.argv[2]),
        "check": check_for_interruptions,
        "check_deeds": check_deeds,
        "create_region": lambda: create_region(sys.argv[2]),
        "create_player": lambda: create_player(sys.argv[2], sys.argv[3]),
        "create_npc": lambda: create_npc(sys.argv[2], sys.argv[3]),
        "create_object": lambda: create_object(sys.argv[2], sys.argv[3], sys.argv[4]),
        "give_motif": lambda: give_motif(sys.argv[2], sys.argv[3]),
        "give_motif_npc": lambda: give_motif_npc(sys.argv[2], sys.argv[3]),
        "set_region_tone": lambda: set_region_tone(sys.argv[2], sys.argv[3]),
    }
    
    action = actions.get(command)
    if action:
        try:
            action()
        except IndexError:
            print(f"Error: Not enough arguments for command '{command}'. Check usage.")
    else:
        print(f"Unknown command: {command}")