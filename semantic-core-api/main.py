# In /semantic-core-api/main.py

from fastapi import FastAPI, HTTPException, Request
from neo4j import GraphDatabase
from pydantic import BaseModel # Corrected typo from 'pantic'
from typing import List, Dict, Any, Optional
from fastapi.templating import Jinja2Templates
from fastapi.responses import HTMLResponse
from datetime import datetime, timezone, timedelta
import httpx
import action_logic
import asyncio
import os

WEAVER_URL = os.getenv("WEAVER_API_URL", "http://localhost:8001")


from contextlib import asynccontextmanager

# --- [NEW] Application Lifespan Manager ---
# This is the modern, correct way to manage resources like database connections.
@asynccontextmanager
async def lifespan(app: FastAPI):
    print("--- Semantic Core API: Preparing to connect to database... ---")
    
    db_driver = None
    max_retries = 10
    retry_delay = 3 # seconds

    for i in range(max_retries):
        try:
            db_driver = GraphDatabase.driver("bolt://database:7687", auth=("neo4j", "password"))
            with db_driver.session() as session:
                session.run("RETURN 1") # Verify connection is live
            print(f"--- Semantic Core API: Database connection verified on attempt {i+1}. ---")
            app.state.driver = db_driver
            break 
        except Exception as e:
            print(f"  - DB connection attempt {i+1}/{max_retries} failed: {e}")
            # [FIXED] Corrected typo from 'max_trie' to 'max_retries'
            if i == max_retries - 1:
                raise e
            print(f"  - Retrying in {retry_delay} seconds...")
            # [FIXED] Use asyncio.sleep in an async function
            await asyncio.sleep(retry_delay)

    yield # The application is now running

    if hasattr(app.state, 'driver') and app.state.driver:
        app.state.driver.close()
        print("--- Semantic Core API: Database driver disconnected. ---")
app = FastAPI(lifespan=lifespan)

templates = Jinja2Templates(directory="templates")

# --- Pydantic Models ---
class WorldObject(BaseModel): name: str; region: str; motifs: List[str]
class Player(BaseModel): name: str; starting_region: str
class Region(BaseModel): name: str
class Faction(BaseModel): name: str
class NPC(BaseModel): name: str; region: str; initial_state: Optional[str] = "idle"
class StoryletCreate(BaseModel): storylet_id: str; npc_name: str; text: str; choices: List[Dict[str, Any]]
class ChoiceMade(BaseModel): choice_id: str
class BeginJourneyRequest(BaseModel): region_name: str
class BorderRequest(BaseModel): region_a: str; region_b: str
class ActionRequest(BaseModel):
    target_object: str
    action_tag: str
class NPCStateUpdate(BaseModel):
    state: str
    context: Optional[str] = None
class GlimmerSeed(BaseModel):
    text: str
    veracity: float = 0.1 # Dreams start as very faint
    source_node: str # The object/location the glimmer should be attached to
    theme: Optional[str] = None # <-- ADD THIS LINE  
class LoreObject(BaseModel):
    title: str
    text: str
    lore_type: str = "Book" # Could also be "Monument", "Song", etc.
    region: str

class NewMotif(BaseModel):
    new_motif: str

class FactionGenome(BaseModel):
    faction_name: str
    core_beliefs: List[str]
    region: str    
class NodeMotifRequest(BaseModel):
    node_id: int
    motif_name: str

class TensionProposal(BaseModel):
    node1_name: str
    node2_name: str
    tension_type: str    
class WorldEventCreate(BaseModel):
    type: str
    detail: str  
class TensionPoint(BaseModel):
    type: str
    nodes: List[str]    
class AtmosphereUpdate(BaseModel):
    atmosphere: List[str]    


# --- Dashboard & Admin Endpoints ---
# ... (This entire section is correct and unchanged) ...
@app.get("/dashboard", response_class=HTMLResponse)
async def get_dashboard(request: Request):
    return templates.TemplateResponse("dashboard.html", {"request": request})

@app.get("/world_state")
def get_world_state(request: Request):
    with request.app.state.driver.session() as session:
        try:
            player_count = session.run("MATCH (p:Player) RETURN count(p) AS count").single()["count"]
            npc_count = session.run("MATCH (n:NPC) RETURN count(n) AS count").single()["count"]
            region_count = session.run("MATCH (r:Region) RETURN count(r) AS count").single()["count"]
        except Exception:
            return {"player_count": 0, "npc_count": 0, "region_count": 0}
        return {"player_count": player_count, "npc_count": npc_count, "region_count": region_count}

@app.get("/motifs")
def get_all_motifs(request: Request):
    with request.app.state.driver.session() as session:
        result = session.run("MATCH (m:Motif) RETURN collect(DISTINCT m.name) AS names").single()
        return {"motifs": result["names"] if result else []}

@app.post("/admin/run_decay")
def run_decay(request: Request):
    with request.app.state.driver.session() as session:
        session.run("MATCH (g:Glimmer) WHERE g.veracity > 0.1 SET g.veracity = g.veracity * 0.9")
    return {"status": "decay process complete"}

@app.post("/admin/simulate_gravity_tick")
def simulate_gravity_tick(request: Request):
    with request.app.state.driver.session() as session:
        session.run("""
            MATCH (beacon:WorldObject)-[r:HAS_MOTIF]->(m:Motif)
            WHERE m.name CONTAINS 'Hope' AND r.potency > 4 
            WITH beacon
            MATCH (npc:NPC) 
            WHERE (npc)-[:RESIDES_IN]->(:Region)<-[:LOCATED_IN]-(beacon)
            SET npc.mood = coalesce(npc.mood, 0) + 1
            """)
    return {"status": "semantic gravity simulated"}


# --- World Setup Endpoints ---
@app.post("/regions")
def create_region(region: Region, request: Request):
    """[UPGRADED] Creates a new Region, now with an empty 'atmosphere' list."""
    with request.app.state.driver.session() as session:
        # No longer sets hope, fear, etc. Initializes with an atmosphere list.
        session.run("MERGE (r:Region {name: $name}) ON CREATE SET r.atmosphere = []", name=region.name)
    return {"status": "region created", "name": region.name}


@app.post("/regions/add_border")
def add_border(req: BorderRequest, request: Request):
    with request.app.state.driver.session() as session:
        session.run("MATCH (a:Region {name: $region_a}) MATCH (b:Region {name: $region_b}) MERGE (a)-[:BORDERS_ON]-(b)", region_a=req.region_a, region_b=req.region_b)
    return {"status": "border created", "between": [req.region_a, req.region_b]}

@app.post("/factions")
def create_faction(faction: Faction, request: Request):
    with request.app.state.driver.session() as session:
        # [MODIFIED] No longer sets obsolete tone properties
        session.run("MERGE (f:Faction {name: $name})", name=faction.name)
    return {"status": "faction created", "name": faction.name}

@app.post("/npcs")
def create_npc(npc: NPC, request: Request):
    with request.app.state.driver.session() as session:
        session.run("MATCH (r:Region {name: $region}) MERGE (n:NPC {name: $name}) ON CREATE SET n.state = $state MERGE (n)-[:RESIDES_IN]->(r)", name=npc.name, region=npc.region, state=npc.initial_state)
    return {"status": "npc created", "name": npc.name}

@app.post("/objects")
def create_object(obj: WorldObject, request: Request):
    with request.app.state.driver.session() as session:
        session.run("""
            MATCH (r:Region {name: $region_name}) 
            MERGE (wo:WorldObject {name: $name}) 
            MERGE (wo)-[:LOCATED_IN]->(r) 
            WITH wo UNWIND $motifs AS motif_name 
            MERGE (m:Motif {name: motif_name}) 
            MERGE (wo)-[rel:HAS_MOTIF]->(m) 
            ON CREATE SET rel.potency = 1 
            """, name=obj.name, region_name=obj.region, motifs=obj.motifs)
    return {"status": "created", "name": obj.name, "region": obj.region}

@app.post("/storylets")
def create_storylet(story: StoryletCreate, request: Request):
    with request.app.state.driver.session() as session:
        session.run("MATCH (n:NPC {name: $npc_name}) MERGE (s:Storylet {id: $storylet_id, text: $text}) MERGE (n)-[:OFFERS {state: 'idle'}]->(s) WITH s UNWIND $choices AS choice_data CREATE (c:Choice {id: randomUUID(), text: choice_data.text, grants_motif: choice_data.text, sets_npc_state: choice_data.text}) CREATE (s)-[:LEADS_TO]->(c)", npc_name=story.npc_name, storylet_id=story.storylet_id, text=story.text, choices=[c for c in story.choices])
    return {"status": "storylet created", "id": story.storylet_id}


# --- Player Endpoints ---
# ... (This entire section is correct and unchanged) ...
@app.post("/players")
def create_player(player: Player, request: Request):
    with request.app.state.driver.session() as session:
        session.run("""
            MATCH (r:Region {name: $region}) 
            MERGE (p:Player {name: $name}) 
            MERGE (p)-[:LOCATED_IN]->(r) 
            WITH p 
            MERGE (m1:Motif {name: 'Hope'}) 
            MERGE (m2:Motif {name: 'Curiosity'}) 
            MERGE (p)-[rel1:HAS_MOTIF]->(m1) 
            ON CREATE SET rel1.potency = 3
            MERGE (p)-[rel2:HAS_MOTIF]->(m2)
            ON CREATE SET rel2.potency = 3
            """, name=player.name, region=player.starting_region)
    return {"status": "player created", "name": player.name, "location": player.starting_region}

@app.post("/awaken")
async def awaken_new_player(request: Request):
    """
    [UPGRADED] The Point of Entry and Birth Certificate logic now uses the
    emergent 'atmosphere' property instead of the old hardcoded tones.
    """
    chosen_region_name = "Ashvale" # A safe fallback

    print("AWAKEN: Running Point of Entry Algorithm...")
    with request.app.state.driver.session() as session:
        # This query no longer needs to calculate intensity from hope/fear etc.
        # It can be simplified in the future. For now, it will still work.
        result = session.run("""
            MATCH (r:Region)
            OPTIONAL MATCH (r)<-[:LOCATED_IN]-(wo:WorldObject)-[rel:HAS_MOTIF]->()
            WHERE rel.timestamp >= $since
            RETURN r.name as name, count(rel) as recent_events
            ORDER BY recent_events DESC
            LIMIT 1
            """, since=(datetime.now(timezone.utc) - timedelta(hours=1)).timestamp() * 1000).single()
        
        if result and result["name"]:
            chosen_region_name = result["name"]
        else:
             # Fallback if no events, choose a random region
             random_region = session.run("MATCH (r:Region) RETURN r.name as name SKIP toInteger(rand() * count(r)) LIMIT 1").single()
             if random_region: chosen_region_name = random_region['name']
        print(f"AWAKEN: The world has chosen '{chosen_region_name}' as the starting point.")


    timestamp_utc = datetime.now(timezone.utc).isoformat()
    # Fetch the new 'atmosphere' constellation
    region_atmosphere = []
    with request.app.state.driver.session() as session:
        res = session.run("MATCH (r:Region {name: $name}) RETURN r.atmosphere as atmosphere", name=chosen_region_name).single()
        if res: region_atmosphere = res['atmosphere']
    
    echo_residue = None
    with request.app.state.driver.session() as session:
        res = session.run("""
            MATCH (o:WorldObject)-[:LOCATED_IN]->(r:Region {name: $region_name})
            OPTIONAL MATCH (o)-[rel:HAS_MOTIF]->(m:Motif)
            WHERE m.name STARTS WITH 'Mystery' OR rel.imbued_by IS NOT NULL
            WITH o, rel, m
            ORDER BY rel.timestamp DESC LIMIT 1
            RETURN o.name as object_name, m.name as motif_name
            """, region_name=chosen_region_name).single()
        if res: echo_residue = res.data()

    # --- The 'semantic_brief' is now simpler and more powerful ---
    semantic_brief = {
        "timestamp": timestamp_utc, 
        "region_name": chosen_region_name, 
        "atmosphere": region_atmosphere, # <-- USES NEW PROPERTY
        "echo": echo_residue
    }

    # --- Step 3: Calling the Weaver to Write the First Verse ---
    print(f"AWAKEN: Sending brief to Weaver: {semantic_brief}")
    weaver_url = f"{WEAVER_URL}/weave_onboarding"
    async with httpx.AsyncClient() as client:
        response = await client.post(weaver_url, json=semantic_brief, timeout=300.0)
        if response.status_code != 200:
            raise HTTPException(status_code=503, detail="The Genome Weaver is unresponsive.")
        story_data = response.json()
    
    # --- Step 4: Etching the Player into the Chronicle ---
    player_name = f"Wanderer_{int(datetime.now(timezone.utc).timestamp())}"
    storylet_id = f"onboarding_{player_name}"
    
    with request.app.state.driver.session() as session:
        # Create the Player node
        session.run("""
            MATCH (r:Region {name: $region})
            CREATE (p:Player {name: $name})
            MERGE (p)-[:LOCATED_IN]->(r)
            WITH p
            MERGE (m1:Motif {name: 'Hope'})
            MERGE (m2:Motif {name: 'Curiosity'})
            MERGE (p)-[rel1:HAS_MOTIF]->(m1)
            ON CREATE SET rel1.potency = 3 
            MERGE (p)-[rel2:HAS_MOTIF]->(m2)
            ON CREATE SET rel2.potency = 3 
            """, name=player_name, region=chosen_region_name)
        
        # Create the unique starting Storylet for this player
        session.run("""
            MATCH (p:Player {name: $player_name})
            CREATE (s:Storylet {id: $storylet_id, text: $story_text})
            MERGE (p)-[:IS_EXPERIENCING]->(s)
            WITH s
            UNWIND $choices AS choice_data
            CREATE (c:Choice {id: choice_data.id, text: choice_data.text, next_npc: choice_data.next_npc})
            MERGE (s)-[:LEADS_TO]->(c)
            """, player_name=player_name, storylet_id=storylet_id, 
                 story_text=story_data["story_text"], choices=story_data["choices"])
    
    print(f"AWAKEN: New player '{player_name}' created in the Chronicle.")

    # --- Step 5: Return the Final Experience to the Player ---
    story_data["player_name"] = player_name
    return story_data

@app.get("/npcs/{name}/interaction")
def get_interaction(name: str, request: Request):
    with request.app.state.driver.session() as session:
        result = session.run("MATCH (n:NPC {name: $name}) MATCH (n)-[:OFFERS {state: n.state}]->(s:Storylet) MATCH (s)-[:LEADS_TO]->(c:Choice) RETURN s.text as story_text, collect({id: c.id, text: c.text}) as choices", name=name).single()
        if not result: return {"story_text": "The person has nothing more to say.", "choices": []}
        return result.data()

@app.post("/players/{name}/make_choice")
async def make_choice(name: str, choice: ChoiceMade, request: Request):
    """
    [OMNI-CONTEXT NEXUS ORCHESTRATOR] This endpoint now orchestrates the full
    perceive -> weave -> respond loop.
    """
    # Step 1: Execute the choice (this is unchanged)
    with request.app.state.driver.session() as session:
        result = session.run("""
            MATCH (p:Player {name: $player_name})-[r:IS_EXPERIENCING]->(s:Storylet)
            MATCH (s)-[:LEADS_TO]->(c:Choice {id: $choice_id})
            MATCH (p)-[:LOCATED_IN]->(region:Region)
            OPTIONAL MATCH (p)-[:HAS_MOTIF]->(m:Motif)
            DELETE r
            WITH p, c, s, region, collect(m.name) as player_motifs
            OPTIONAL MATCH (n:NPC)-[:OFFERS]->(s)
            RETURN c.text as chosen_text, 
                   s.text as previous_context,
                   region.atmosphere as region_atmosphere,
                   player_motifs
            """, player_name=name, choice_id=choice.choice_id).single()

    if not result:
        raise HTTPException(status_code=404, detail="Choice not found or already made.")

    # --- Step 2: Get the COMPLETE Semantic Snapshot of the new reality ---
    snapshot = httpx.get(f"http://genome-weaver-service:8001/players/{name}/perceive", timeout=30.0).json()

    # --- Step 3: Send the snapshot to the Weaver's Brain ---
    flow_brief = {
        "action_taken_text": result["chosen_text"],
        "previous_context": result["previous_context"],
        "semantic_snapshot": snapshot
    }
    weaver_url = f"{WEAVER_URL}/weave_flow_storylet"
    async with httpx.AsyncClient() as client:
        response = await client.post(weaver_url, json=flow_brief)
        # ... (error handling and return is the same)
        story_data = response.json()
        
    return story_data
@app.get("/players/{name}/travel_options")
async def get_travel_options(name: str, request: Request):
    travel_destinations = []
    with request.app.state.driver.session() as session:
        # [MODIFIED] Now returns the region's name and its emergent 'atmosphere'
        result = session.run("""
            MATCH (p:Player {name: $name})-[:LOCATED_IN]->(current_region:Region) 
            MATCH (current_region)-[:BORDERS_ON]-(destination:Region) 
            RETURN destination { .name, .atmosphere } AS destination_data
        """, name=name)
        for record in result: 
            # Ensure atmosphere is a list, even if null in DB
            data = record["destination_data"]
            data["atmosphere"] = data.get("atmosphere", [])
            travel_destinations.append(data)
            
    if not travel_destinations: return {"story_text": "You see no clear paths from this place.", "choices": []}
    
    # The Weaver now gets a cleaner list of destinations with atmosphere
    weaver_url = f"{WEAVER_URL}/weave_travel"
    async with httpx.AsyncClient() as client:
        response = await client.post(weaver_url, json={"destinations": travel_destinations})
        story_data = response.json()
    return story_data


@app.get("/players/{player_name}/perceive")
def perceive_surroundings(player_name: str, request: Request):
    """
    [THE OMNI-CONTEXT NEXUS - SENSES] Gathers a complete 'Semantic Snapshot'
    of the player's immediate reality.
    """
    snapshot = {}
    with request.app.state.driver.session() as session:
        # 1. Get Player, Region, and their direct motifs/atmosphere
        result = session.run("""
            MATCH (p:Player {name: $name})-[:LOCATED_IN]->(r:Region)
            OPTIONAL MATCH (p)-[:HAS_MOTIF]->(m:Motif)
            RETURN p, r, collect(m.name) as player_motifs
            """, name=player_name).single()
        
        if not result:
            raise HTTPException(status_code=404, detail="Player not found.")
        
        snapshot["player"] = {"name": result["p"]["name"], "motifs": result["player_motifs"]}
        snapshot["region"] = {"name": result["r"]["name"], "atmosphere": result["r"].get("atmosphere", [])}

        # 2. Get Nearby NPCs and their most potent motif
        nearby_npcs = session.run("""
            MATCH (p:Player {name: $name})-[:LOCATED_IN]->(r:Region)
            MATCH (npc:NPC)-[:RESIDES_IN]->(r)
            // A simple distance check could be added here in a real game
            OPTIONAL MATCH (npc)-[rel:HAS_MOTIF]->(m:Motif)
            WITH npc, m ORDER BY rel.potency DESC
            RETURN npc.name as name, npc.state as state, collect(m.name)[0] as potent_motif
            LIMIT 5
            """, name=player_name).data()
        snapshot["nearby_npcs"] = nearby_npcs

        # 3. Get Nearby Players and their "Aura" (most potent public motif)
        # This is a placeholder for a more complex query
        snapshot["nearby_players"] = [] 
        
        # 4. Get World State (Time, Weather) - assuming these are on the Region node
        snapshot["world_state"] = {
            "time_of_day": result["r"].get("time_of_day", "Day"),
            "weather": result["r"].get("weather", "Clear")
        }

    return snapshot

# --- UNIFIED AND EXPANDED INTERACTION LOGIC ---
# ... (focus_on_object, get_player_motifs, and perform_action are correct and unchanged) ...
@app.get("/players/{name}/motifs")
def get_player_motifs(name: str, request: Request):
    with request.app.state.driver.session() as session:
        result = session.run("""
            MATCH (p:Player {name: $name})-[:HAS_MOTIF]->(m:Motif)
            RETURN collect(m.name) AS motifs
            """, name=name).single()
        if not result:
            raise HTTPException(status_code=404, detail="Player not found.")
        return {"player_name": name, "motifs": result["motifs"]}

@app.post("/players/{player_name}/focus_on_object")
async def focus_on_object(player_name: str, data: Dict[str, str], request: Request):
    object_name = data.get("object_name")
    db_object_name = object_name.replace(" ", "_")
    
    # --- The FULL Nexus Brief is compiled here ---
    with request.app.state.driver.session() as session:
        
        # [THE OMNI-CONTEXT NEXUS QUERY]
        # This single query gathers ALL threads for the Loom's Tapestry:
        # 1. Player Motifs (Personal)
        # 2. Object Motifs and History (Historical)
        # 3. Region/Atmosphere/Weather (Environmental)
        # 4. Nearby NPC/Player Motifs (Social)
        result = session.run("""
            MATCH (p:Player {name: $p_name})-[:LOCATED_IN]->(r:Region)
            
            // --- 1. Personal Thread (Player Motifs) ---
            OPTIONAL MATCH (p)-[:HAS_MOTIF]->(pm:Motif)
            WITH p, r, collect(DISTINCT pm.name) AS player_motifs
            
            // --- 2. Historical Thread (Object Motifs & Location) ---
            MATCH (wo:WorldObject {name: $obj_name})-[:LOCATED_IN]->(r) // Ensure object is in player's region
            OPTIONAL MATCH (wo)-[rel:HAS_MOTIF]->(om:Motif)
            WITH p, r, wo, player_motifs, 
                 collect(DISTINCT om.name) AS object_motifs, 
                 collect({motif: om.name, rel_type: type(rel), props: properties(rel)}) AS object_motif_details
            
            // --- 3. Environmental Thread (Region Details) ---
            // The region node now holds the new 'atmosphere' and old environmentals
            
            // --- 4. Social Thread (Nearby Presences) ---
            OPTIONAL MATCH (social_n) 
            WHERE (social_n:NPC OR social_n:Player) AND (social_n)-[:RESIDES_IN|:LOCATED_IN]->(r) AND social_n <> p
            OPTIONAL MATCH (social_n)-[:HAS_MOTIF]->(sm:Motif)
            WITH r, wo, player_motifs, object_motifs, object_motif_details,
                 collect({
                     name: social_n.name, 
                     type: labels(social_n)[0], 
                     state: social_n.state, 
                     motifs: collect(DISTINCT sm.name)
                 }) AS nearby_presences
                 
            RETURN 
                r.atmosphere AS region_atmosphere,
                r.weather AS weather,
                r.time_of_day AS time_of_day,
                player_motifs, 
                object_motifs,
                object_motif_details,
                nearby_presences
        """, p_name=player_name, obj_name=db_object_name).single()
        
        if not result:
            raise HTTPException(status_code=404, detail="Object or Player not found.")

    # --- 5. Assemble the FINAL, Comprehensive Nexus Brief ---
    # This brief now contains all the necessary threads for the Loom's synthesis.
    nexus_brief = {
        # Personal Thread
        "player_motifs": result["player_motifs"],
        
        # Historical Thread
        "object_name": object_name,
        "object_motifs": result["object_motifs"],
        "object_motif_details": result["object_motif_details"], # Raw detail for Shatter logic
        
        # Environmental Thread
        "world_state": {
            "region_name": region, # Added for clarity
            "atmosphere": result.get("region_atmosphere", []),
            "weather": result.get("weather", "Clear"),
            "time_of_day": result.get("time_of_day", "Day"),
        },
        
        # Social Thread
        "nearby_presences": result["nearby_presences"]
    }
    
    # --- 6. Send the Rich Brief to the Weaver ---
    weaver_url = f"{WEAVER_URL}/weave_focus_options"
    async with httpx.AsyncClient() as client:
        response = await client.post(weaver_url, json=nexus_brief, timeout=300.0)
        interaction_data = response.json()
    return interaction_data

@app.post("/players/{player_name}/perform_action")
async def perform_action(player_name: str, req: ActionRequest, request: Request):
    """
    [CRITICALLY UPGRADED] This endpoint now implements the "Moment of Flow"
    and logs its actions to the Chronicle.
    1. It executes the player's action, permanently changing the database.
    2. [NEW] It creates a permanent `(:WorldEvent)` node to log this action for the Chronicle.
    3. It then asks the Genome Weaver to write a poetic description of the consequence.
    4. It returns both the success status and the narrative text to the client.
    """
    action_parts = req.action_tag.split(':', 1)
    action_type = action_parts[0]
    detail = action_parts[1] if len(action_parts) > 1 else None
    
    target_name_db = req.target_object.replace(" ", "_")
    
    # --- [REFACTORED] All database operations now happen in one session ---
    with request.app.state.driver.session() as session:
        # --- Step 1: Execute the action's consequence in the database ---
        if action_type == "imbue":
            result = action_logic.execute_imbue(session, player_name, target_name_db, detail)
        elif action_type == "whisper":
            result = action_logic.execute_whisper(session, player_name, target_name_db, detail)
        elif action_type == "shatter":
            result = action_logic.execute_shatter(session, player_name, target_name_db, detail)
        elif action_type == "gravewalk":
            result = action_logic.execute_gravewalk(session, player_name, target_name_db)
        else:
            result = {"status": "acknowledged", "detail": "The world notices your choice."}

        # --- [UPGRADE] Step 1.5: Log the consequence of ALL actions as a WorldEvent ---
        # If the action was successful, write it into the permanent Chronicle.
        if "failure" not in result.get("status", ""):
            event_detail = result.get("detail", f"Player {player_name} performed '{action_type}'.")
            
            if action_type == "imbue":
                event_detail = f"Player {player_name} imbued {req.target_object} with [{detail}]."
            elif action_type == "whisper":
                event_detail = f"A new whisper about '{detail}' was started by {player_name} at {req.target_object}."
            elif action_type == "shatter":
                event_detail = f"Player {player_name} attempted to shatter the memory of [{detail}] from {req.target_object}."
            elif action_type == "gravewalk":
                event_detail = f"Player {player_name} listened to the echoes of the past at {req.target_object}."

            session.run("""
                CREATE (:WorldEvent {
                    type: 'Player Action',
                    detail: $detail,
                    timestamp: timestamp(),
                    source_player: $player_name
                })
                """, detail=event_detail, player_name=player_name)

    # --- End of database session ---

    if "failure" in result.get("status", ""):
        raise HTTPException(status_code=400, detail=result.get("detail"))

    # --- Step 2: Ask the Weaver to describe the consequence ---
    consequence_brief = {
        "action_type": action_type,
        "target_object": req.target_object,
        "detail": detail
    }
    weaver_url = f"{WEAVER_URL}/weave_consequence"
    async with httpx.AsyncClient() as client:
        response = await client.post(weaver_url, json=consequence_brief)
        consequence_data = response.json()
    
    # --- Step 3: Combine and return the full result ---
    result["consequence_text"] = consequence_data.get("consequence_text", "And so, the chronicle turns a page.")
    return result

# --- [NEW] LOOM SUPPORT ENDPOINTS ---

@app.get("/world/recent_changes")
def get_recent_changes(request: Request):
    """
    [UPGRADED & SIMPLIFIED] The Loom's primary sense. 
    This function no longer hunts for clues. It now reads the official logbook
    of (:WorldEvent) nodes created by players to see what has happened.
    It returns the unique ID of each event so the Loom can create causal links.
    """
    one_minute_ago = (datetime.now(timezone.utc) - timedelta(minutes=1)).timestamp() * 1000
    
    with request.app.state.driver.session() as session:
        # This is now ONE simple and powerful query.
        # It finds all WorldEvent nodes created by players in the last minute.
        player_actions = session.run("""
            MATCH (e:WorldEvent)
            WHERE e.timestamp >= $since AND e.type = 'Player Action'
            RETURN 
                id(e) as event_id, 
                e.detail as detail, 
                e.source_player as source_player
            """, since=one_minute_ago).data()
            
    return {"changes": player_actions}

@app.post("/npcs/{name}/set_state")
def set_npc_state(name: str, update: NPCStateUpdate, request: Request):
    """
    [UPGRADED] Can now optionally create a causal link from the WorldEvent
    it generates back to the player action that sparked it.
    """
    # The Loom will now include the sparking_event_id in its request body.
    sparking_event_id = update.context.get("sparking_event_id") if update.context else None

    with request.app.state.driver.session() as session:
        result = session.run("""
            MATCH (n:NPC {name: $name})
            SET n.state = $state, n.context = $context.detail
            
            // Create the event node for the Loom's action
            CREATE (loom_event:WorldEvent {
                type: 'Loom Ripple',
                detail: 'The Loom changed the state of ' + $name + ' to ' + $state + '.',
                timestamp: timestamp()
            })
            
            // --- NEW: Create the causality link if an ID was provided ---
            WITH loom_event
            OPTIONAL MATCH (player_event:WorldEvent) WHERE id(player_event) = $spark_id
            FOREACH (_ IN CASE WHEN player_event IS NOT NULL THEN [1] ELSE [] END |
                MERGE (loom_event)-[:SPARKED_BY]->(player_event)
            )
            
            RETURN n.name as name
            """, name=name, state=update.state, context=update.context, spark_id=sparking_event_id).single()
        if not result:
            raise HTTPException(status_code=404, detail="NPC not found.")
    return {"status": "success", "npc": name, "new_state": update.state}


@app.get("/objects/{object_name}/nearby_presences_data") # <--- RENAMED FOR CLARITY
def get_nearby_presences_data(object_name: str, request: Request):
    """
    [THE UNFILTERED THREADS] A helper for the Loom. Finds all NPCs and Players 
    in the same region as an object and returns their full semantic signatures 
    (Motifs, State). This provides the raw 'social thread' data for the Weaver.
    """
    db_object_name = object_name.replace(" ", "_")
    
    with request.app.state.driver.session() as session:
        # Find the region of the object, then find all presences in that region.
        result = session.run("""
            MATCH (wo:WorldObject {name: $obj_name})-[:LOCATED_IN]->(r:Region)
            MATCH (p) 
            WHERE (p:NPC OR p:Player) AND (p)-[:RESIDES_IN|:LOCATED_IN]->(r)
            
            // Gather all motifs for each presence
            OPTIONAL MATCH (p)-[:HAS_MOTIF]->(m:Motif)
            
            WITH p, collect(DISTINCT m.name) AS motifs
            
            RETURN {
                name: p.name, 
                type: labels(p)[0], 
                state: p.state, // Only valid for NPC/Player, but safe to include
                motifs: motifs
            } AS presence_data
            """, obj_name=db_object_name).data()
    
    # Return a list of all raw presence data (NPCs and Players)
    return {"presences": [r['presence_data'] for r in result]}

@app.post("/system/create_world_event")
def create_world_event(event: WorldEventCreate, request: Request):
    """
    A generic endpoint for any system (like the Loom) to log a significant
    event in the chronicle.
    """
    with request.app.state.driver.session() as session:
        session.run("""
            CREATE (:WorldEvent {
                type: $type,
                detail: $detail,
                timestamp: timestamp()
            })
        """, type=event.type, detail=event.detail)
    return {"status": "event logged"}

@app.post("/world/check_saturation")
def check_saturation(tension: TensionPoint, request: Request):
    """
    Implements the Law of Narrative Saturation. Checks if there are already
    enough active, recent rumors about a specific tension.
    """
    SATURATION_THRESHOLD = 2 # If there are 3 or more active rumors, it's saturated.
    one_day_ago = (datetime.now(timezone.utc) - timedelta(hours=24)).timestamp() * 1000

    # The theme prefix is based on the tension type, e.g., "Tension:PovertyVsWealth"
    theme_prefix = f"Tension:{tension.type}"

    with request.app.state.driver.session() as session:
        # This query counts recent, high-veracity Glimmers with a matching theme.
        result = session.run("""
            MATCH (g:Glimmer)
            WHERE g.theme STARTS WITH $theme_prefix
              AND g.timestamp >= $since
              AND g.veracity > 0.3
            RETURN count(g) as active_rumor_count
            """, theme_prefix=theme_prefix, since=one_day_ago).single()

    active_rumor_count = result["active_rumor_count"] if result else 0
    
    is_saturated = active_rumor_count > SATURATION_THRESHOLD
    
    return {"is_saturated": is_saturated, "active_rumor_count": active_rumor_count}

# Testing endpoints
@app.post("/players/{player_name}/add_motif")
def add_motif_to_player(player_name: str, data: Dict[str, str], request: Request):
    motif_name = data.get("name")
    with request.app.state.driver.session() as session:
        session.run("""
            MATCH (p:Player {name: $p_name})
            MERGE (m:Motif {name: $m_name})
            MERGE (p)-[:HAS_MOTIF]->(m)
        """, p_name=player_name, m_name=motif_name)
    return {"status": f"Motif '{motif_name}' given to {player_name}."}

@app.post("/npcs/{npc_name}/add_motif")
@app.post("/npcs/{npc_name}/add_motif")
def add_motif_to_npc(npc_name: str, data: Dict[str, str], request: Request):
    motif_name = data.get("name")
    with request.app.state.driver.session() as session:
        session.run("""
            MATCH (n:NPC {name: $n_name})
            MERGE (m:Motif {name: $m_name})
            MERGE (n)-[rel:HAS_MOTIF]->(m)
            ON CREATE SET rel.potency = 1 // Default potency for initial assignment
        """, n_name=npc_name, m_name=motif_name)
    return {"status": f"Motif '{motif_name}' given to NPC {npc_name}."}

@app.post("/regions/{region_name}/calculate_atmosphere")
def calculate_region_atmosphere(region_name: str, request: Request):
    """
    [THE TRUE SYSTEM'S ENGINE] This endpoint runs the complex "Influence Score"
    query for a specific region. It determines the top 5 most influential
    motifs and then calls the /set_atmosphere endpoint to update the state.
    This is designed to be called by the Loom's Atmospheric Weaver.
    """
    with request.app.state.driver.session() as session:
        # This is the "Sense" query. It's the heart of the new logic.
        result = session.run("""
            MATCH (r:Region {name: $name})<-[:LOCATED_IN]-(n)
            MATCH (n)-[rel:HAS_MOTIF]->(m:Motif)

            // Determine the potency of each motif relationship
            WITH m, rel, n,
                CASE
                    WHEN rel.imbued_by IS NOT NULL THEN 5
                    WHEN n:Player THEN 3
                    WHEN n:NPC THEN 2
                    ELSE 1
                END AS potency_score

            // Calculate the final influence score for each unique motif
            WITH m.name AS motif_name, (count(rel) * avg(potency_score)) AS influence_score

            // Return the top 5 most influential motifs
            RETURN motif_name
            ORDER BY influence_score DESC
            LIMIT 5
        """, name=region_name).data()

    # Extract the list of motif names from the query result
    new_atmosphere = [record['motif_name'] for record in result]

    # Now, trigger the update via an internal API call.
    # This is good practice as it re-uses our existing update and logging logic.
    update_payload = {"atmosphere": new_atmosphere}
    httpx.post(
        f"http://localhost:8000/regions/{region_name}/set_atmosphere",
        json=update_payload
    )

    return {"status": f"New atmosphere calculated for {region_name}", "atmosphere": new_atmosphere}


@app.post("/regions/{region_name}/set_atmosphere")
def set_region_atmosphere(region_name: str, update: AtmosphereUpdate, request: Request):
    """
    [THE TRUE SYSTEM'S HAND] Sets the new, emergent atmospheric constellation for
    a region and logs the change to the Chronicle. This replaces the old set_tone logic.
    """
    with request.app.state.driver.session() as session:
        old_atmosphere_result = session.run("MATCH (r:Region {name: $name}) RETURN r.atmosphere as old", name=region_name).single()
        old_atmosphere = old_atmosphere_result['old'] if old_atmosphere_result and old_atmosphere_result['old'] else []

        session.run("MERGE (r:Region {name: $name}) SET r.atmosphere = $atmosphere",
                    name=region_name, atmosphere=update.atmosphere)
        
        new_motifs = [m for m in update.atmosphere if m not in old_atmosphere]
        detail = f"The atmosphere in {region_name} has shifted. Dominant whispers: {', '.join(update.atmosphere)}."
        if new_motifs:
            detail = f"The atmosphere in {region_name} has shifted. New whispers of '{', '.join(new_motifs)}' are rising."

        session.run("""
            CREATE (:WorldEvent {
                type: 'Atmosphere',
                detail: $detail,
                timestamp: timestamp()
            })
        """, detail=detail)

    return {"status": f"Atmosphere updated for {region_name}"}

# --- ADD this new endpoint for the dashboard under "Dashboard & Admin Endpoints" ---
@app.get("/admin/regions/atmospheres")
def get_all_region_atmospheres(request: Request):
    """Provides the current atmospheric constellation for all regions."""
    with request.app.state.driver.session() as session:
        results = session.run("MATCH (r:Region) WHERE r.atmosphere IS NOT NULL RETURN r.name as name, r.atmosphere as atmosphere").data()
        return {"atmospheres": {r['name']: r['atmosphere'] for r in results}}

@app.post("/admin/wipe_world")
def wipe_world(request: Request):
    """
    [DANGEROUS] Wipes the entire database clean by deleting all nodes and
    relationships. This is the "clean slate" function for the Genesis Event.
    """
    with request.app.state.driver.session() as session:
        # First, delete all relationships
        session.run("MATCH ()-[r]-() DELETE r")
        # Then, delete all nodes
        session.run("MATCH (n) DELETE n")
        
    print("--- WORLD DATABASE WIPED CLEAN ---")
    return {"status": "The chronicle has been wiped clean. A new age may begin."}

@app.get("/world/tension_points")
def get_tension_points(request: Request):
    """
    The Loom's proactive sense. Finds nodes in the graph that represent
    narrative potential or conflict.
    """
    with request.app.state.driver.session() as session:
        # Example Query: Find a poor region bordering a wealthy one.
        results = session.run("""
            MATCH (poor:Region)-[:BORDERS_ON]-(rich:Region)
            WHERE poor.fear > 5 AND rich.hope > 5
            RETURN 'PovertyVsWealth' as type, [poor.name, rich.name] as nodes
            LIMIT 5
            """).data()
    return {"tension_points": results}

@app.post("/system/seed_glimmer")
def seed_glimmer(seed: GlimmerSeed, request: Request):
    """
    [UPGRADED] Allows a system like the Loom to plant a new Glimmer in the world,
    now including an optional 'theme' property. It also logs the action as a 
    WorldEvent for the Chronicle to see.
    """
    with request.app.state.driver.session() as session:
        # The Cypher query now includes `SET g.theme = $theme`
        session.run("""
            MATCH (n) WHERE n.name = $source_node
            CREATE (g:Glimmer {
                text: $text,
                veracity: $veracity,
                whispered_by: 'The_World',
                timestamp: timestamp()
            })
            SET g.theme = $theme  // <-- NEW LOGIC HERE
            MERGE (n)-[:IS_SUBJECT_OF]->(g)
            """, 
            source_node=seed.source_node, 
            text=seed.text, 
            veracity=seed.veracity,
            theme=seed.theme  # <-- NEW PARAMETER HERE
        )

        # The existing logging logic for the Chronicle Feed
        detail_text = f"Loom seeded a new dream: \"{seed.text}\""
        session.run("""
            CREATE (:WorldEvent {
                type: 'Loom Dream',
                detail: $detail,
                timestamp: timestamp()
            })
        """, detail=detail_text)

    return {"status": "dream seeded and chronicled"}
# --- [UPGRADE] This endpoint becomes the heart of the Ecosystem Simulation ---
@app.post("/admin/simulation_tick")
def simulate_tick(request: Request): # Renamed for clarity
    """
    [UPGRADED] Simulates one hour of world evolution and LOGS significant
    changes as WorldEvent nodes for the Chronicle Feed to find.
    """
    with request.app.state.driver.session() as session:
        # 1. Semantic Gravity (unchanged)
        session.run("""
            MATCH (beacon:WorldObject)-[r:HAS_MOTIF]->(m:Motif) WHERE m.name CONTAINS 'Hope' AND r.potency > 4
            WITH beacon LIMIT 5
            MATCH (npc:NPC) WHERE (npc)-[:RESIDES_IN]->(:Region)<-[:LOCATED_IN]-(beacon)
            SET npc.mood = coalesce(npc.mood, 0) + 1
            """)
        
        # 2. Ecology Simulation (NOW LOGS THE EVENT)
        session.run("""
            MATCH (r:Region) WHERE r.weather = 'Drought' AND r.fertility > 0
            SET r.fertility = r.fertility - 1
            // Create an event node to log this change
            CREATE (:WorldEvent {
                type: 'Ecosystem', 
                detail: 'The drought worsens in ' + r.name + ', sapping the land of its vitality.', 
                timestamp: timestamp()
            })
            """)

        # 3. Economic Simulation (NOW LOGS THE EVENT)
        session.run("""
            MATCH (m:Mine) WHERE m.resources > 0
            SET m.resources = m.resources - 5
            WITH m WHERE m.resources <= 0
            // Create an event only when the mine is fully depleted
            CREATE (:WorldEvent {
                type: 'Ecosystem', 
                detail: 'The ' + m.name + ' has been depleted of all its resources.', 
                timestamp: timestamp()
            })
            """)

        # [NEW] Add a cleanup step for old event logs to keep DB fast
        one_day_ago = (datetime.now(timezone.utc) - timedelta(hours=24)).timestamp() * 1000
        session.run("MATCH (e:WorldEvent) WHERE e.timestamp < $yesterday DETACH DELETE e", yesterday=one_day_ago)

    return {"status": "world simulation tick complete"}

# --- [NEW] Phase 3: Creative World Endpoints ---

@app.get("/world/resolved_cascades")
def get_resolved_cascades(request: Request):
    """Finds major events that have recently concluded."""
    # This is a placeholder. A real query would look for complex conditions.
    # For now, we'll imagine an "Ashvale Civil War" event that just ended.
    # We mark events as 'unprocessed' for the Loom.
    with request.app.state.driver.session() as session:
        events = session.run("""
            MATCH (e:Event {status: 'resolved', processed_by_loom: false})
            SET e.processed_by_loom = true
            RETURN e.id as id, e.name as name, e.region as region
            """).data()
    return {"events": events}

@app.get("/world/history_of_event")
def get_history_of_event(event_id: str, request: Request):
    """Assembles a 'Historical Brief' of a past event for the Historian."""
    # Placeholder query: find the top 3 players who imbued 'Vow:Vengeance'
    # during the event timeframe.
    with request.app.state.driver.session() as session:
        players = session.run("""
            MATCH (p:Player)-[r:HAS_MOTIF]->(:Motif {name: 'Vow:Vengeance'})
            // WHERE r.timestamp > event_start AND r.timestamp < event_end
            RETURN p.name as player, count(r) as impact
            ORDER BY impact DESC LIMIT 3
            """).data()
    return {"event_id": event_id, "key_players": players, "outcome": "The Regent was overthrown."}

@app.post("/system/create_lore_object")
def create_lore_object(lore: LoreObject, request: Request):
    """Creates a new Book, Monument, or other lore object in the world."""
    with request.app.state.driver.session() as session:
        session.run("""
            MATCH (r:Region {name: $region})
            MERGE (b:Book {title: $title})
            SET b.text = $text
            MERGE (b)-[:LOCATED_IN]->(r)
            """, region=lore.region, title=lore.title, text=lore.text)
    return {"status": "lore object created"}

@app.get("/world/cascade_aftermath")
def get_cascade_aftermath(event_id: str, region: str, request: Request):
    """Gathers all motifs from a region after an event for the Linguist."""
    with request.app.state.driver.session() as session:
        # Get a sample of up to 500 motifs from objects in the region
        motifs = session.run("""
            MATCH (wo:WorldObject)-[:LOCATED_IN]->(:Region {name: $region})
            MATCH (wo)-[:HAS_MOTIF]->(m:Motif)
            RETURN m.name as motif
            LIMIT 500
            """).data()
    return {"event_id": event_id, "motifs": [m['motif'] for m in motifs]}

@app.post("/system/create_motif")
def create_motif(concept: NewMotif, request: Request):
    """Adds a new, learned Motif to the database, expanding the world's vocabulary."""
    with request.app.state.driver.session() as session:
        session.run("MERGE (:Motif {name: $name})", name=concept.new_motif)
    return {"status": "new motif learned"}

@app.get("/world/player_patterns")
def get_player_patterns(request: Request):
    """Finds deep, long-term patterns of player behavior for the Demiurge."""
    # Placeholder query: find players who are both logical (Clocktenet) and have healed something.
    with request.app.state.driver.session() as session:
        patterns = session.run("""
            MATCH (p:Player)-[:HAS_MOTIF]->(:Motif {name: 'Faction:Clocktenet'})
            MATCH (p)-[:HAS_MOTIF]->(m:Motif) WHERE m.name STARTS WITH 'Deed:Healed'
            RETURN 'Logical Healers' as name, 'Iron_Belt' as region,
                   'A faction that believes corruption is a logical error to be systematically purged.' as description
            LIMIT 1
            """).data()
    return {"patterns": patterns}

@app.post("/system/create_faction_from_genome")
def create_faction_from_genome(genome: FactionGenome, request: Request):
    """The Genesis Event: creates a new faction and its first NPC from a generated genome."""
    with request.app.state.driver.session() as session:
        # Create the Faction and its core beliefs
        session.run("""
            MERGE (f:Faction {name: $name})
            WITH f
            UNWIND $beliefs AS belief
            MERGE (m:Motif {name: belief})
            MERGE (f)-[:HOLDS_BELIEF]->(m)
            """, name=genome.faction_name, beliefs=genome.core_beliefs)
        
        # Create its first Herald
        npc_name = f"Herald_of_the_{genome.faction_name.replace(' ', '_')}"
        session.run("""
            MATCH (r:Region {name: $region}), (f:Faction {name: $faction})
            CREATE (n:NPC {name: $name, state: 'proclaiming'})
            MERGE (n)-[:RESIDES_IN]->(r)
            MERGE (n)-[:HAS_ALLEGIANCE]->(f)
            """, region=genome.region, faction=genome.faction_name, name=npc_name)
    return {"status": "a new faction has been born"}

@app.post("/system/create_npc_intent")
def create_npc_intent(data: dict, request: Request):
    """Creates a temporary HAS_INTENT relationship from an NPC to a Player."""
    with request.app.state.driver.session() as session:
        session.run("""
            MATCH (n:NPC {name: $npc_name}), (p:Player {name: $player_name})
            MERGE (n)-[r:HAS_INTENT]->(p)
            SET r.type = $intent_type, r.context = $context, r.timestamp = timestamp()
        """, **data)
    return {"status": "intent created"}

@app.get("/players/{player_name}/check_interruptions")
async def check_interruptions(player_name: str, request: Request):
    """
    [UPGRADED for 'Moment of Interruption'] When an intent is found, this
    endpoint now asks the Weaver to generate the full interruption scene.
    """
    with request.app.state.driver.session() as session:
        result = session.run("""
            MATCH (p:Player {name: $p_name})-[:LOCATED_IN]->(r:Region)
            MATCH (n:NPC)-[:RESIDES_IN]->(r)
            MATCH (n)-[intent:HAS_INTENT]->(p)
            WITH n, intent ORDER BY intent.timestamp ASC LIMIT 1
            DELETE intent
            RETURN n.name as npc_name, intent.type as reason
            """, p_name=player_name).single()

    if not result:
        return {"interruption": None}

    # An interruption was found! Ask the Weaver to generate the scene.
    interruption_brief = {
        "npc_name": result["npc_name"],
        "player_name": player_name,
        "reason": result["reason"]
    }
    weaver_url = f"{WEAVER_URL}/weave_interruption"
    async with httpx.AsyncClient() as client:
        response = await client.post(weaver_url, json=interruption_brief)
        storylet_data = response.json()

    return {"interruption": storylet_data}
# --- [NEW] Dashboard & Writer's Room Endpoints ---

# --- "The Orrery" (God Mode) Endpoints ---

@app.get("/admin/graph_snapshot")
def get_graph_snapshot(request: Request):
    """
    [FINAL ROBUST VERSION v2] This version's labeling logic is now also aware
    of WorldEvent nodes and uses their '.detail' property for a label.
    """
    nodes_list = []
    links_list = []

    with request.app.state.driver.session() as session:
        # Query 1: Get ALL nodes cleanly
        node_results = session.run("""
            MATCH (n) 
            RETURN id(n) as id, labels(n) as labels, n as properties
        """).data()

        for record in node_results:
            node_id = record['id']
            labels = record['labels']
            properties = record['properties']
            
            label = f"Node_{node_id}"
            group = labels[0] if labels else 'Node'

            # --- UPGRADED: Final Intelligent Labeling Logic ---
            if 'name' in properties:
                label = properties.get('name')
            elif 'text' in properties:
                text = properties.get('text', '')
                label = text[:30] + '...' if len(text) > 30 else text
            elif 'detail' in properties:  # <-- THE CRITICAL FIX IS HERE
                # For WorldEvents
                detail = properties.get('detail', '')
                label = detail[:30] + '...' if len(detail) > 30 else detail
            
            nodes_list.append({"id": node_id, "name": label.replace("_", " "), "group": group})

        # Query 2: Get ALL relationships cleanly
        link_results = session.run("""
            MATCH ()-[r]->()
            RETURN id(startNode(r)) as `from`, id(endNode(r)) as `to`, type(r) as label
        """).data()
        links_list = link_results

    return {"nodes": nodes_list, "links": links_list}

@app.get("/admin/nodes/{node_id}/inspect")
def inspect_node(node_id: int, request: Request):
    """
    [DEFINITIVELY FIXED] The history query now correctly searches for the
    user-friendly node name (with spaces) within the WorldEvent log,
    resolving the space vs. underscore mismatch.
    """
    one_day_ago = (datetime.now(timezone.utc) - timedelta(hours=24)).timestamp() * 1000
    history = []
    
    with request.app.state.driver.session() as session:
        # Query 1: Get basic properties and motifs (this part is correct).
        main_result = session.run("""
            MATCH (n) WHERE id(n) = $node_id
            OPTIONAL MATCH (n)-[:HAS_MOTIF]->(m:Motif)
            RETURN n as node, collect(m.name) as motifs
            """, node_id=node_id).single()
        
        if not main_result or not main_result["node"]:
            raise HTTPException(status_code=404, detail="Node not found.")

        node_data = main_result["node"]
        
        # --- THE CRITICAL FIX IS HERE ---
        # Get the database name (e.g., "The_Ashen_Throne")
        db_name = node_data.get('name', f"Node_{node_id}")
        # Convert it to the user-friendly search name (e.g., "The Ashen Throne")
        search_name = db_name.replace("_", " ")
        # --- END OF FIX ---

        # Query 2: Search the history log using the CORRECT (space-containing) name.
        history_result = session.run("""
            MATCH (e:WorldEvent)
            WHERE e.timestamp >= $since AND e.detail CONTAINS $node_name
            RETURN e.type as type, e.detail as detail, e.timestamp as ts
            ORDER BY e.timestamp DESC
            LIMIT 10
            """, since=one_day_ago, node_name=search_name).data() # Use search_name here

        # Format the history log (this part is correct).
        for event in history_result:
            dt_object = datetime.fromtimestamp(event['ts'] / 1000, tz=timezone.utc)
            time_str = dt_object.strftime('%H:%M:%S UTC')
            event_type = event.get('type', 'Event')
            detail = event.get('detail', 'an unknown event occurred.')
            history.append(f"[{time_str}] [{event_type}] {detail}")

        properties = dict(node_data)
        properties['labels'] = list(node_data.labels)

        return {
            "properties": properties, 
            "motifs": main_result["motifs"],
            "history": history
        }
         
@app.post("/admin/nodes/add_motif")
def admin_add_motif(req: NodeMotifRequest, request: Request):
    """Directly adds a motif to any node in the graph."""
    with request.app.state.driver.session() as session:
        session.run("""
            MATCH (n) WHERE id(n) = $node_id
            MERGE (m:Motif {name: $motif_name})
            MERGE (n)-[:HAS_MOTIF]->(m)
            """, node_id=req.node_id, motif_name=req.motif_name)
    return {"status": f"Motif '{req.motif_name}' added to node {req.node_id}."}

@app.post("/admin/nodes/remove_motif")
def admin_remove_motif(req: NodeMotifRequest, request: Request):
    """Directly removes a motif from any node in the graph."""
    with request.app.state.driver.session() as session:
        session.run("""
            MATCH (n)-[r:HAS_MOTIF]->(m:Motif {name: $motif_name})
            WHERE id(n) = $node_id
            DELETE r
            """, node_id=req.node_id, motif_name=req.motif_name)
    return {"status": f"Motif '{req.motif_name}' removed from node {req.node_id}."}

@app.get("/world/events")
def get_world_events(request: Request):
    """
    [CRITICAL FIX] This is the final, correct version of the feed query.
    It gathers all events from the single, unified WorldEvent nodes.
    """
    five_minutes_ago = (datetime.now(timezone.utc) - timedelta(minutes=5)).timestamp() * 1000
    
    with request.app.state.driver.session() as session:
        results = session.run("""
            MATCH (e:WorldEvent)
            WHERE e.timestamp >= $since
            RETURN e.type as type, e.timestamp as timestamp, e.detail as detail
            ORDER BY e.timestamp DESC
        """, since=five_minutes_ago).data()

    # Format the timestamp for display
    for event in results:
        dt_object = datetime.fromtimestamp(event['timestamp'] / 1000, tz=timezone.utc)
        event['time_str'] = dt_object.strftime('%H:%M:%S')

    return {"events": results}

@app.get("/loom/status")
def get_loom_status(request: Request):
    """Provides a snapshot of the Loom's current activity."""
    # In a production system, the Loom would push its status to a Redis cache.
    # For now, we'll return a placeholder. The Loom script could also write to a file
    # that this endpoint reads.
    return {"status": "active", "current_activity": "Perceiving recent changes..."}

@app.get("/admin/regions/atmospheres")
def get_all_region_atmospheres(request: Request):
    """Provides the current atmospheric constellation for all regions."""
    with request.app.state.driver.session() as session:
        results = session.run("MATCH (r:Region) WHERE r.atmosphere IS NOT NULL RETURN r.name as name, r.atmosphere as atmosphere").data()
        return {"atmospheres": {r['name']: r['atmosphere'] for r in results}}
        
@app.get("/admin/political_map")
def get_political_map(request: Request):
    with request.app.state.driver.session() as session:
        results = session.run("""
            MATCH (n) WHERE n:Player OR n:NPC
            OPTIONAL MATCH (n)-[:HAS_ALLEGIANCE]->(f:Faction)
            RETURN id(n) as node_id, f.name as faction_name
        """).data()
        return {"political_map": {r['node_id']: r['faction_name'] for r in results}}

@app.post("/admin/run_decay")
def run_decay(request: Request):
    """
    Simulates the fading of old, un-reinforced rumors.
    This is the Law of Fading Echoes.
    """
    with request.app.state.driver.session() as session:
        # Lower veracity of all glimmers
        session.run("""
            MATCH (g:Glimmer)
            WHERE g.veracity > 0.01
            SET g.veracity = g.veracity * 0.95
        """)
        # Remove glimmers that have faded completely
        result = session.run("""
            MATCH (g:Glimmer)
            WHERE g.veracity <= 0.01
            WITH g, g.text as detail
            DETACH DELETE g
            RETURN count(g) as deleted_count, collect(detail) as deleted_details
        """).single()

    # Log that this cleanup happened
    if result and result['deleted_count'] > 0:
        session.run("""
            CREATE (:WorldEvent {
                type: 'Ecosystem',
                detail: $detail,
                timestamp: timestamp()
            })
        """, detail=f"{result['deleted_count']} old whispers have faded into silence.")

    return {"status": "decay process complete", "faded_whispers": result['deleted_count']}

@app.get("/world/recent_activity_heatmap")
def get_activity_heatmap(request: Request):
    one_hour_ago = (datetime.now(timezone.utc) - timedelta(hours=1)).timestamp() * 1000
    with request.app.state.driver.session() as session:
        # Count recent imbuements and whispers on objects
        results = session.run("""
            MATCH (wo:WorldObject)
            OPTIONAL MATCH (wo)-[r]->() WHERE r.timestamp >= $since
            RETURN id(wo) as node_id, count(r) as activity
        """, since=one_hour_ago).data()
        return {"heatmap": {r['node_id']: r['activity'] for r in results if r['activity'] > 0}}        

# --- "The Gardener's Shed" (Writer's Room) Endpoints ---

@app.post("/writer/seed_glimmer")
def writer_seed_glimmer(seed: GlimmerSeed, request: Request):
    """Allows a writer to plant a new Glimmer in the world."""
    with request.app.state.driver.session() as session:
        # Using MERGE on the source node to prevent errors if it doesn't exist.
        session.run("""
            MERGE (n {name: $source_node})
            CREATE (g:Glimmer {
                text: $text,
                veracity: $veracity,
                whispered_by: 'A_Writer',
                timestamp: timestamp()
            })
            MERGE (n)-[:IS_SUBJECT_OF]->(g)
            """, source_node=seed.source_node, text=seed.text, veracity=seed.veracity)
    return {"status": "Glimmer seeded successfully."}

@app.post("/writer/propose_tension")
def propose_tension(proposal: TensionProposal, request: Request):
    """Allows a writer to nudge the Loom's Subconscious by creating a tension relationship."""
    with request.app.state.driver.session() as session:
        session.run("""
            MATCH (a {name: $node1}), (b {name: $node2})
            MERGE (a)-[r:HAS_TENSION]->(b)
            SET r.type = $tension_type, r.proposed_by = 'writer'
            """, node1=proposal.node1_name, node2=proposal.node2_name, tension_type=proposal.tension_type)
    
    # After proposing, we update the tension points query to recognize this.
    # Note: This is an example of evolving your core logic based on new features.
    # You would add "OR (a)-[:HAS_TENSION]-(b)" to your get_tension_points query.
    
    return {"status": "Tension proposed to the Loom."}

# The /writer/create_catalyst_object functionality can be handled by your existing
# /objects endpoint, which is already robust. No need to duplicate it.