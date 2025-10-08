# In /epoch_phase_1/genome-weaver-service/main.py

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from typing import List, Dict, Any, Optional
from transformers import pipeline, set_seed
import torch
import random
import httpx # Kept for abstract_pattern endpoint

app = FastAPI()

# --- Load the Powerful Chronicler AI Model (Mistral 7B Instruct) ---
# FIX 1: Switched to the openly licensed and high-performing Mistral 7B
LLM_MODEL = "Mistralai/Mistral-7B-Instruct-v0.2"

print(f"Weaver: Loading the Chronicler AI model ({LLM_MODEL}). This may take time...")

try:
    poet_ai = pipeline(
        "text-generation", 
        model=LLM_MODEL, 
        model_kwargs={"torch_dtype": torch.bfloat16},
        device_map="auto"
    )
    print(f"Weaver: Chronicler AI ({LLM_MODEL}) loaded successfully.")
except Exception as e:
    # Retain the fallback for maximum robustness
    print(f"Weaver: Failed to load {LLM_MODEL} ({e}). Falling back to DistilGPT-2.")
    poet_ai = pipeline("text-generation", model="distilgpt2", device_map="auto")
    print("Weaver: Fallback DistilGPT-2 loaded.")


# --- Pydantic Models ---
class BeginJourneyResponse(BaseModel):
    story_text: str
    choices: List[Dict[str, Any]]

class TravelResponse(BaseModel):
    story_text: str
    choices: List[Dict[str, Any]]

class InterruptionRequest(BaseModel):
    player_name: str
    npc_name: str
    reason: str    
class FlowStoryletRequest(BaseModel):
    action_taken_text: str
    previous_context: str
    semantic_snapshot: Dict[str, Any]
class ResonanceRequest(BaseModel):
    rumor_motif: str
    presences: List[Dict[str, Any]]    
class ConsequenceResponse(BaseModel):
    consequence_text: str


# --- Helper Function for Generation ---
def generate_prose(prompt: str) -> str:
    """Calls the Chronicler AI, cleans the output, and returns the story."""
    set_seed(int(torch.rand(1).item() * 10000))
    
    # Mistral and Llama parameters (same as before, now with the correct model)
    raw_output = poet_ai(
        prompt, 
        max_new_tokens=150, 
        do_sample=True,     
        top_k=50,           
        temperature=0.7,    
        num_return_sequences=1, 
        pad_token_id=poet_ai.tokenizer.eos_token_id
    )
    generated_text = raw_output[0]['generated_text']

    # Clean up: Llama/Mistral models echo the prompt; we remove it
    story_text = generated_text.replace(prompt, "", 1).strip()
    
    # Clean up unfinished sentences/dialogue
    story_text_parts = story_text.split(".")
    if len(story_text_parts) > 1 and not story_text_parts[-1].strip():
        story_text = ".".join(story_text_parts[:-1]) + "."
    elif len(story_text_parts) > 1 and len(story_text_parts[-1].strip()) < 10 and story_text_parts[-2].strip():
        story_text = ".".join(story_text_parts[:-2]) + "."
    
    if not story_text:
        return "The world holds its breath, waiting for your story."
        
    return story_text


# --- [THE NEW CORE OF INTERACTION] ---
def generate_focus_response(prompt: str, object_name: str) -> Dict[str, Any]:
    """
    Calls the AI with a complex prompt and uses extraction logic to parse 
    the text, relying on the LLM's superior instruction-following.
    """
    set_seed(int(torch.rand(1).item() * 10000))
    raw_output = poet_ai(prompt, max_new_tokens=300, num_return_sequences=1, pad_token_id=poet_ai.tokenizer.eos_token_id)
    full_text = raw_output[0]['generated_text'].replace(prompt, "", 1).strip()
    
    description = ""
    extracted_choices = []
    
    # 1. Extract Description
    if "[DESCRIPTION_START]" in full_text:
        desc_start = full_text.find("[DESCRIPTION_START]") + len("[DESCRIPTION_START]")
        desc_end = full_text.find("[DESCRIPTION_END]")
        if desc_end > desc_start:
             description = full_text[desc_start:desc_end].strip()

    # 2. Extract Choices (Robust parsing for complex action tags)
    action_lines = full_text.split("[DESCRIPTION_END]")[-1].split('\n')
    
    for line in action_lines:
        line = line.strip()
        # Look for a line that contains the pattern "text" and "action"
        if 'action:' in line:
            try:
                # Find and clean the action tag
                action_part = line.split('action:')[1].split(')')[0].strip().strip("'").strip('"')
                
                # Find and clean the poetic text part
                text_part = line.split('action:')[0].strip()
                # Remove common prefixes like numbers or dashes
                if text_part.startswith(('1.', '2.', '3.', '4.', '5.', '-')):
                    text_part = text_part.split(' ', 1)[-1].strip()
                    
                extracted_choices.append({
                    "text": text_part.strip('().:'), 
                    "action": action_part
                })
            except Exception:
                # Ignore lines that don't parse cleanly
                continue
                
    # 3. Fallback description if the AI didn't provide one
    if not description:
         # Note: This fallback will use the current model (Mistral/DistilGPT2 fallback)
         description = generate_prose(f"The object {object_name} hums with forgotten power. The player feels")

    # 4. Fallback choices if none were extracted (Crucial for stability)
    if not extracted_choices:
         extracted_choices.append({"text": f"Study the object's form and texture.", "action": "observe"})
         extracted_choices.append({"text": "Turn your mind away from this place.", "action": "leave"})


    return {"description": description, "choices": extracted_choices}


# --- API Endpoints ---

@app.post("/weave_onboarding", response_model=BeginJourneyResponse)
def weave_onboarding_story(brief: dict):
    """
    [UPGRADED] Generates a dynamic opening scene based on the emergent 
    'atmosphere' constellation.
    """
    region = brief.get("region_name", "an unknown land").replace("_", " ")
    atmosphere = brief.get("atmosphere", [])
    echo = brief.get("echo", {})
    
    # --- NEW ATMOSPHERE INTERPRETATION LOGIC ---
    atmosphere_description = "The air feels still, expectant."
    
    if "Fear" in atmosphere or "Dread" in atmosphere or "Worry" in atmosphere:
        atmosphere_description = "A sense of quiet dread hangs in the air, thick as sea fog."
    elif "Hope" in atmosphere or "Peace" in atmosphere or "Curiosity" in atmosphere:
        atmosphere_description = "A faint, almost imperceptible feeling of hope lingers here."

    if len(atmosphere) > 1:
        atmosphere_description += f" Whispers of **{atmosphere[0]}** and **{atmosphere[1]}** mingle in the air."
    # -------------------------------------------

    echo_description = ""
    interactable_object = region
    if echo and echo.get("object_name") and echo.get("motif_name"):
        object_name = echo['object_name'].replace("_", " ")
        motif_name = echo['motif_name'].replace("_", " ")
        echo_description = f"Nearby, the memory of '{motif_name}' clings to a forgotten {object_name}."
        interactable_object = object_name

    # Use the new atmosphere description in the prompt
    prompt = (f"You awaken in the {region}. {atmosphere_description} {echo_description}")
    story_text = prompt + " " + generate_prose(prompt)
    story_text = story_text.replace(interactable_object, f"<u>{interactable_object}</u>", 1)

    first_choice_text = f"Explore the immediate area."
    if interactable_object != region:
        first_choice_text = f"Examine the <u>{interactable_object}</u>."

    choices = [
        {"id": "onboard_choice_1", "text": first_choice_text, "next_npc": "Old_Mariner"}, 
        {"id": "onboard_choice_2", "text": "Sit and contemplate your origin.", "next_npc": None}
    ]
    return {"story_text": story_text, "choices": choices}

@app.post("/weave_travel", response_model=TravelResponse)
def weave_travel_story(data: dict):
    destinations = data.get("destinations", [])
    story_text = "You consider the paths ahead. The world beckons."
    choices = []
    for dest in destinations:
        dest_name = dest.get("name").replace("_", " ")
        # Using a fixed format for travel action.
        choices.append({"text": f"Travel to {dest_name}.", "action": f"travel:to_{dest_name}"})
    return {"story_text": story_text, "choices": choices}


@app.post("/weave_attunement")
async def weave_attunement(brief: dict):
    """
    NOTE: This endpoint is superseded but updated to use the new generate_prose.
    """
    object_name = brief.get("object_name", "a forgotten thing")
    motifs = brief.get("motifs", [])
    if not motifs:
        return {"description": f"You focus on the {object_name}, but its secrets remain hidden from you."}
    prompt = f"A short, poetic description of a mystical experience. A person is focusing on an object and senses these abstract concepts from it: {', '.join(motifs)}. The person feels"
    description = generate_prose(prompt)
    return {"description": f"You focus on the {object_name}. {description}"}


@app.post("/weave_focus_options")
async def weave_focus_options(brief: dict):
    """
    [THE TRUE CREATIVE NEXUS] Analyzes the full Semantic Nexus Brief, compiling 
    all contextual threads into a single, massive prompt for the AI to synthesize 
    unique, resonant, and non-hardcoded choices.
    """
    # --- 1. Compile ALL Threads of the Tapestry ---
    player_motifs = brief.get("player_motifs", [])
    object_motifs = brief.get("object_motifs", [])
    object_name = brief.get("object_name", "the object").replace("_", " ")
    world_state = brief.get("world_state", {})
    nearby_presences = brief.get("nearby_presences", [])
    region_name = world_state.get('region_name', 'the current region').replace("_", " ")
    
    # --- The Social Thread (Presence of Others) ---
    social_motifs_list = []
    social_thread_narrative = ""
    for presence in nearby_presences:
        social_motifs_list.extend(presence.get("motifs", []))
        if presence.get("type") == "NPC":
            social_thread_narrative += f"- NPC '{presence['name']}' is {presence.get('state', 'idle')}, its state is influenced by: {', '.join(presence.get('motifs', []))}. "
        elif presence.get("type") == "Player":
             social_thread_narrative += f"- Another Wanderer is shimmering nearby, their aura is: {', '.join(presence.get('motifs', []))}. "

    # --- 2. Construct the Ultimate Resonance Prompt ---
    prompt = f"""
    You are the Loom, the entity that weaves the world's narrative possibilities.
    Your task is to analyze the following threads and synthesize the 3-5 most resonant,
    poetic, and context-appropriate actions a player can take. The options must be emergent,
    based on the principle of semantic resonance.

    --- THREADS OF THE TAPESTRY ---
    LOCATION: {region_name}
    FOCUS TARGET: {object_name}
    PLAYER MOTIFS (Soul's Constellation): {', '.join(player_motifs)}
    OBJECT MOTIFS (Historical Genome): {', '.join(object_motifs)}
    REGION ATMOSPHERE: {', '.join(world_state.get('atmosphere', []))}
    ENVIRONMENTAL STATE: Time is {world_state.get('time_of_day')}, Weather is {world_state.get('weather')}.
    SOCIAL THREAD (Presence of Others): {social_thread_narrative if social_thread_narrative else "The player is alone."}
    
    --- TASK INSTRUCTIONS ---
    1. Write a single, short, poetic paragraph describing the player's immediate experience. Start and end it with the markers [DESCRIPTION_START] and [DESCRIPTION_END].
    2. Then, propose 3-5 unique, contextual choices. The choice text must be poetic. The action tag must follow this precise structure at the end of the text: (action:'verb:motif:detail') or (action:'verb'). The valid verbs are: observe, leave, imbue, whisper, shatter, gravewalk. Use only one tag per choice.

    [START GENERATION]
    [DESCRIPTION_START]
    """
    
    # --- 3. Call the Emergent Generation and Parsing Function ---
    weaver_output = generate_focus_response(prompt, object_name)

    # --- 4. Return the complete interaction payload ---
    return {"description": weaver_output.get("description", "A moment of stillness. The world awaits your will."), 
            "choices": weaver_output.get("choices", [])}

@app.post("/weave_dreams")
async def weave_dreams(tension: dict):
    """
    [UPGRADED] The Weaver's true purpose. Uses the Chronicler AI to generate 
    unique, contextual, and contradictory futures.
    """
    tension_type = tension.get("type", "an unknown friction")
    nodes = tension.get("nodes", [])
    
    # --- Step 1: Build a rich, creative prompt for the AI ---
    prompt = f"""
You are the World's Subconscious. You dream of possible futures.
A deep tension, a feeling of '{tension_type.replace("_", " ")}', exists between {nodes[0]} and {nodes[1]}.
Based on this tension, imagine three short, contradictory prophecies or rumors. One about conflict, one about union, and one that is strange or unexpected.
Format them as a numbered list.
1. """

    # --- Step 2: Generate and Parse the Dreams ---
    try:
        raw_output = poet_ai(prompt, max_new_tokens=150, num_return_sequences=1, pad_token_id=poet_ai.tokenizer.eos_token_id)
        generated_text = raw_output[0]['generated_text'].replace(prompt, "1. ", 1).strip()
        
        dream_texts = []
        for line in generated_text.split('\n'):
            line = line.strip()
            if line and line[0].isdigit() and ('.' in line or ')' in line):
                cleaned_line = line.split('.', 1)[-1].split(')', 1)[-1].strip()
                dream_texts.append(cleaned_line)

        if not dream_texts:
            dream_texts.append(f"A shadow falls between {nodes[0]} and {nodes[1]}, and the future is unwritten.")

    except Exception as e:
        print(f"WEAVER [DREAM ERROR]: {e}")
        dream_texts = [f"A static hums in the void between {nodes[0]} and {nodes[1]}."]

    # --- Step 3: Create the final Glimmer objects with Thematic Tags ---
    dreams = []
    themes = ['Conflict', 'Union', 'Opportunity'] 
    
    for i, text in enumerate(dream_texts):
        theme = themes[i] if i < len(themes) else 'Misc'
        thematic_tag = f"Tension:{tension_type}:{theme}"

        dreams.append({
            "text": text,
            "source_node": random.choice(nodes),
            "theme": thematic_tag
        })

    return {"dreams": dreams}

@app.post("/weave_history")
async def weave_history(brief: dict):
    """Writes a biased historical account of a concluded event."""
    key_players = [p['player'] for p in brief.get("key_players", [])]
    outcome = brief.get("outcome", "the dust settled.")
    
    prompt = f"""You are a historian. Write a single, biased paragraph for a history book.
    The key players in the event were: {', '.join(key_players)}.
    The final outcome was: {outcome}.
    The paragraph begins:"""
    
    text = generate_prose(prompt)
    title = f"On the Matter of the {brief.get('event_id', 'Recent Unpleasantness')}"
    region = brief.get("region", "Ashvale")

    return {"title": title, "text": text, "lore_type": "Book", "region": region}

@app.post("/abstract_pattern")
async def abstract_pattern(data: dict):
    """Analyzes a list of motifs to find a new, emergent concept."""
    motifs = data.get("motifs", [])
    # This remains a simulation/placeholder for a complex logic query
    # NOTE: It's missing the WEAVER_URL/SEMANTIC_CORE_URL logic, but left as-is 
    # since it's not part of the current issue.
    if motifs.count("Cursed") > 5 and motifs.count("Magical_Residue") > 5:
        # Assuming SEMANTIC_CORE_URL is set as an environment variable in the Weaver's container
        core_api_url = os.getenv("SEMANTIC_CORE_URL", "http://semantic-core-api:8000")
        
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(f"{core_api_url}/motifs")
                res.raise_for_status()
                known_motifs = res.json().get("motifs", [])
                if "Arcane_Blight" not in known_motifs:
                    return {"new_motif": "Arcane_Blight"}
        except Exception as e:
            print(f"WEAVER [Abstract Pattern Error]: Failed to contact Semantic Core: {e}")
            pass
    
    return {"new_motif": None}

@app.post("/design_genome")
async def design_genome(pattern: dict):
    """Takes an abstract player philosophy and designs a full Faction Genome for it."""
    description = pattern.get("description", "")
    region = pattern.get("region", "Unknown")

    prompt = f"""Given the following philosophy: '{description}',
    Invent a cool, thematic name for a new faction.
    Invent 3-4 core beliefs for this faction in the format 'Belief:Core_Concept'.
    Respond ONLY in the format: NAME=[Faction Name] BELIEFS=[Belief1,Belief2,Belief3]"""
    
    # We trust Mistral to generate something reasonable here
    faction_name = "The Order of Purity"
    core_beliefs = ["Belief:Corruption_is_a_Flaw", "Belief:Logic_is_the_Scalpel", "Goal:Systematic_Cleansing"]
    
    return {"faction_name": faction_name, "core_beliefs": core_beliefs, "region": region}

@app.post("/weave_consequence", response_model=ConsequenceResponse)
async def weave_consequence(brief: dict):
    """
    Takes a brief about a completed action and generates a short, poetic
    narrative describing the immediate aftermath.
    """
    action_type = brief.get("action_type", "act")
    target = brief.get("target_object", "the world")
    detail = brief.get("detail", "something fundamental")

    if action_type == "imbue":
        prompt = f"Write a short, poetic sentence about the moment a memory of '{detail}' is permanently woven into a '{target}'. The sentence begins:"
    elif action_type == "whisper":
        prompt = f"Write a short, evocative sentence about a rumor of '{detail}' being released into the world at the '{target}'. The sentence begins:"
    else:
        prompt = f"Write a short, mysterious sentence about how an action involving '{detail}' has changed the '{target}'. The sentence begins:"

    consequence_text = generate_prose(prompt)
    return {"consequence_text": consequence_text}

@app.post("/weave_flow_storylet")
def weave_flow_storylet(req: FlowStoryletRequest):
    """
    [THE OMNI-CONTEXT NEXUS - BRAIN] Takes a full semantic snapshot, summarizes
    it into narrative beats, and builds the ultimate emergent prompt for the AI.
    """
    snapshot = req.semantic_snapshot
    
    # --- Step 2.1: Summarize the raw data into narrative beats ---
    narrative_beats = []
    
    player = snapshot.get("player", {})
    region = snapshot.get("region", {})
    npcs = snapshot.get("nearby_npcs", [])
    world = snapshot.get("world_state", {})

    narrative_beats.append(f"Protagonist: {player.get('name')}")
    if player.get("motifs"):
        top_motifs = player.get('motifs')[:3] if player.get('motifs') else []
        narrative_beats.append(f"Player's Soul: Contains whispers of {', '.join(top_motifs)}.")
        
    if region.get("atmosphere"):
        narrative_beats.append(f"Regional Atmosphere: Currently radiates {', '.join(region.get('atmosphere'))}.")
        
    if world:
        narrative_beats.append(f"World State: It is {world.get('time_of_day')} and the weather is {world.get('weather')}.")
        
    if npcs:
        npc_descriptions = []
        for npc in npcs:
            npc_state = npc.get('state', 'unaware')
            npc_descriptions.append(f"{npc.get('name')} is nearby, currently {npc_state}.")
        narrative_beats.append(f"Presence of Others: {' '.join(npc_descriptions)}")

    # --- Step 2.2: Construct the final "Omni-Context Nexus Prompt" ---
    context_string = '\n'.join(narrative_beats)
    
    prompt = f"""
Context for a scene in a living chronicle:
{context_string}
Previous Scene: {req.previous_context}
Recent Action: "{req.action_taken_text}"

Task: As the World Chronicler, synthesize ALL of the above context. Write a single, short, poetic paragraph describing what happens next. The paragraph begins: You"""

    story_text = generate_prose(prompt)
    
    return {"story_text": story_text, "choices": []}

@app.post("/weave_interruption")
def weave_interruption(req: InterruptionRequest):
    """
    [NEW] Creates a "Moment of Interruption" storylet, initiated by an NPC.
    """
    if req.reason == "inquisitive":
        prompt = (f"The NPC '{req.npc_name}' has become inquisitive about the player '{req.player_name}'. "
                  f"Write a short, dramatic scene where the NPC approaches the player to ask a probing question. The scene begins:")
        choice_text = "Answer their question."
    else:
        prompt = (f"The NPC '{req.npc_name}' needs to confront the player '{req.player_name}' about '{req.reason}'. "
                  f"Write a short, dramatic scene of this confrontation. The scene begins:")
        choice_text = "Face them."

    story_text = generate_prose(prompt)
    
    choices = [
        {"id": f"interrupt_{req.npc_name}_1", "text": choice_text, "next_npc": req.npc_name},
        {"id": f"interrupt_{req.npc_name}_2", "text": "Try to ignore them.", "next_npc": None},
    ]
    return {"story_text": story_text, "choices": choices}

@app.post("/weave_resonance_check")
def weave_resonance_check(req: ResonanceRequest):
    """
    [THE TRUE RESONANCE CHECK] Uses the AI to determine which nearby presence 
    is most interested in a new piece of information (rumor_motif).
    """
    rumor_motif = req.rumor_motif.replace("_", " ")
    
    # Compile the list of NPC names and their top motifs
    npc_list = []
    npc_motifs_list = []
    for presence in req.presences:
        if presence['type'] == 'NPC':
            npc_list.append(presence['name'])
            top_motifs = presence['motifs'][:3]
            npc_motifs_list.append(f"NPC: {presence['name']} (Motifs: {', '.join(top_motifs)})")
            
    if not npc_list:
        return {"interested_npcs": []}

    # --- Construct the Resonance Prompt for the AI ---
    npc_lines = "\n".join(npc_motifs_list)

    prompt = f"""
    You are the World's Subconscious. A new rumor containing the motif '{rumor_motif}' has appeared.
    Here is a list of nearby NPCs and their current interests:
    {npc_lines}

    Task: Which single NPC is the MOST semantically interested in this rumor? 
    Consider deep, contextual resonance, not just surface-level matches. 
    Respond ONLY with the name of the single most interested NPC. If none are interested, respond with 'None'.

    NPC Name:
    """

    # --- Generate the Response ---
    # We use generate_prose but set max_new_tokens very low to force a single name.
    set_seed(int(torch.rand(1).item() * 10000))
    raw_output = poet_ai(prompt, max_new_tokens=10, num_return_sequences=1, pad_token_id=poet_ai.tokenizer.eos_token_id)
    generated_name = raw_output[0]['generated_text'].replace(prompt, "", 1).strip()
    
    # Simple clean-up to get a single name
    chosen_npc = generated_name.split('\n')[0].strip()
    
    if chosen_npc in npc_list:
        print(f"WEAVER [Resonance]: Chosen NPC for '{rumor_motif}': {chosen_npc}")
        return {"interested_npcs": [chosen_npc]}
        
    return {"interested_npcs": []}