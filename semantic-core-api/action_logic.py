# /semantic-core-api/action_logic.py

import random

# --- CORE ACTIONS ---

def execute_imbue(session, player_name: str, target_name: str, motif: str):
    """
    Imbues a target object with one of the player's own Motifs. This is the fundamental
    act of writing a memory or emotion onto the world.
    (NOTE: The logic to update regional tone has been REMOVED, as the Loom's
    Atmospheric Weaver now handles emergent calculation automatically.)
    """
    print(f"ACTION LOGIC: Executing IMBUE by {player_name} with Motif '{motif}' on '{target_name}'")
    
    # This query validates that the player possesses the motif they wish to imbue.
    result = session.run("""
        // 1. Find the Player, Target Object, and the Motif in the Player's soul
        MATCH (p:Player {name: $p_name}), (wo:WorldObject {name: $t_name})
        WHERE (p)-[:HAS_MOTIF]->(:Motif {name: $motif})

        // 2. Ensure the Motif node exists in the graph
        MERGE (m:Motif {name: $motif})

        // 3. Create the relationship, adding metadata for history and gravity
        MERGE (wo)-[r:HAS_MOTIF]->(m)
        SET r.imbued_by = $p_name, 
            r.timestamp = timestamp(),
            r.potency = 5 // Player-imbued motifs have a higher base potency
        
        // NO STEP 4: The regional tone update is now obsolete. The Loom's weaver will sense this change.
        
        RETURN wo.name AS objectName
        """, p_name=player_name, t_name=target_name, motif=motif).single()

    if not result:
        return {"status": "failure", "detail": "Imbuement failed. The resonance was not strong enough."}

    return {"status": "success", "detail": f"The {target_name} now resonates with the memory of '{motif}'."}

def execute_whisper(session, player_name: str, target_name: str, glimmer_motif: str):
    """
    Creates a new Glimmer (a rumor, idea, or story) in the world, attached to a target.
    This is the primary way players create and spread new, unverified information.
    """
    print(f"ACTION LOGIC: Executing WHISPER by {player_name} about '{glimmer_motif}' on '{target_name}'")

    # The text of the glimmer is derived from the motif itself for consistency.
    glimmer_text = glimmer_motif.replace(":", " ").replace("_", " ")

    # This query creates a new Glimmer node and links it to its author and subject.
    session.run("""
        MATCH (p:Player {name: $p_name}), (wo:WorldObject {name: $t_name})
        CREATE (g:Glimmer {
            text: $text,
            veracity: 0.2, // Glimmers start as unverified whispers
            whispered_by: $p_name,
            timestamp: timestamp()
        })
        MERGE (p)-[:AUTHORED]->(g)
        MERGE (wo)-[:IS_SUBJECT_OF]->(g)
        """, p_name=player_name, t_name=target_name, text=glimmer_text)
    
    return {"status": "success", "detail": "A new whisper echoes in the world."}

def execute_shatter(session, player_name: str, target_name: str, motif_to_shatter: str):
    """
    A dangerous and unpredictable attempt to erase a Motif from an object.
    This action is defined by its potential for unintended consequences.
    """
    print(f"ACTION LOGIC: Executing SHATTER by {player_name} on Motif '{motif_to_shatter}' on '{target_name}'")

    # First, validate that the object actually has the motif to be shattered.
    validation = session.run("MATCH (:WorldObject {name: $t_name})-[r:HAS_MOTIF]->(:Motif {name: $m_name}) RETURN r",
                             t_name=target_name, m_name=motif_to_shatter).single()
    if not validation:
        return {"status": "failure", "detail": "The memory is not present to be shattered."}

    # --- Probabilistic Outcome ---
    outcome = random.uniform(0, 1)

    # 1. Success (60% chance) - The Motif is cleanly erased.
    if outcome <= 0.60:
        session.run("""
            MATCH (:WorldObject {name: $t_name})-[r:HAS_MOTIF]->(:Motif {name: $m_name})
            DELETE r
            """, t_name=target_name, m_name=motif_to_shatter)
        return {"status": "success", "detail": f"The memory of '{motif_to_shatter}' has been erased from the {target_name}."}

    # 2. Backlash (20% chance) - The memory is not erased, and the player is scarred by the attempt.
    elif outcome <= 0.80:
        scar_motif = f"Curse:Shattered_Echo_of_{motif_to_shatter.split(':')[0]}"
        session.run("""
            MATCH (p:Player {name: $p_name})
            MERGE (m:Motif {name: $scar})
            MERGE (p)-[:HAS_MOTIF]->(m)
            """, p_name=player_name, scar=scar_motif)
        return {"status": "failure", "detail": f"The memory resisted. Its echo has scarred your soul."}
    
    # 3. Transformation (20% chance) - The Motif is not erased, but twisted into something new.
    else:
        transformed_motif = f"{motif_to_shatter}:Hollowed"
        session.run("""
            MATCH (:WorldObject {name: $t_name})-[r:HAS_MOTIF]->(m:Motif {name: $m_name})
            SET m.name = $new_name
            """, t_name=target_name, m_name=motif_to_shatter, new_name=transformed_motif)
        return {"status": "partial_success", "detail": f"You could not erase the memory, but you twisted it into a new, hollow shape."}


# --- EMERGENT & ARCHETYPE-LIKE ACTIONS ---

def execute_gravewalk(session, player_name: str, target_name: str):
    """
    An example of an emergent action available to players whose Soul's Constellation
    shows an affinity for the past and its echoes. It allows them to pull a specific
    memory from an object's history into the present.
    """
    print(f"ACTION LOGIC: Executing GRAVEWALK by {player_name} on '{target_name}'")
    
    # This query finds the most recent person to have imbued the object and creates
    # a Glimmer about their final thoughts or feelings.
    result = session.run("""
        MATCH (wo:WorldObject {name: $t_name})-[r:HAS_MOTIF]->()
        WHERE r.imbued_by IS NOT NULL
        WITH r ORDER BY r.timestamp DESC LIMIT 1
        
        WITH r.imbued_by AS ghost_name
        CREATE (g:Glimmer {
            text: "An echo of " + ghost_name + " lingers here, whispering of their final moments...",
            veracity: 0.5, // Gravewalking uncovers more truth than a mere whisper
            whispered_by: 'The_Past',
            timestamp: timestamp()
        })
        
        MATCH (p:Player {name: $p_name})
        MERGE (p)-[:DISCOVERED]->(g)
        RETURN g.text AS echo_text
        """, p_name=player_name, t_name=target_name).single()

    if not result:
        return {"status": "failure", "detail": "You listen, but the echoes of the past are silent."}

    return {"status": "success", "detail": "You reached into the object's past and pulled forth an echo: " + result["echo_text"]}
