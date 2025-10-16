# File: vn_generator.py
import asyncio
import json
import random
import re
import os
from typing import Dict, List, Any
from openai import AsyncOpenAI  # You'll need to pip install openai

import os
import tempfile
import replicate
import base64
import requests
from io import BytesIO
from PIL import Image

# Add this to the global variables section
# Cache for generated images to avoid regenerating them
IMAGE_CACHE = {
    "characters": {},
    "backgrounds": {}
}

## langage
SUPPORTED_LANGUAGES = ['en', 'zh', 'es', 'fr', 'ja']  # support language
DEFAULT_LANG = 'en'

# Global cache for story continuation
STORY_CACHE = {
    "book_analysis": None,      # Store book analysis for reference
    "generated_scenes": {},     # Cache of all generated scenes
    "scene_graph": {},          # Map showing connections between scenes
    "in_progress_scenes": set() # Set of scenes currently being generated
}

async def generate_visual_novel(book_analysis: dict,target_lang:str) -> dict:
    """
    Generate a visual novel script with branching paths from the book analysis
    Returns a structured visual novel script
    """
    try:
        # Store book analysis in global cache for future reference
        STORY_CACHE["book_analysis"] = book_analysis
        STORY_CACHE["target_lang"] = book_analysis
        STORY_CACHE["generated_scenes"] = {}
        STORY_CACHE["scene_graph"] = {}
        STORY_CACHE["in_progress_scenes"] = set()
        
        # Initialize OpenAI client
        api_key = os.environ.get("OPENAI_API_KEY", "your-openai-api-key")
        client = AsyncOpenAI(api_key=api_key)
        
        # Use the optimized approach
        script_data = await generate_initial_script(book_analysis, client,target_lang)
        
        # Enhance with visual elements
        script_data = await enhance_visual_novel(script_data, book_analysis.get("characters", []),target_lang)
        
        # Validate scene connections
        script_data = validate_and_fix_scene_connections(script_data)
        
        # Update the scene graph
        update_scene_graph(script_data)
        
        return script_data
        
    except Exception as e:
        print(f"Error generating script: {str(e)}")
        return await generate_placeholder_script(book_analysis,target_lang)

def update_scene_graph(script_data):
    """Update global scene graph with the latest scene connections"""
    scene_graph = STORY_CACHE["scene_graph"]
    
    # Map all scenes
    for scene in script_data["scenes"]:
        scene_id = scene["id"]
        
        # Save to generated scenes cache
        STORY_CACHE["generated_scenes"][scene_id] = scene
        
        # Create entry in scene graph if not exists
        if scene_id not in scene_graph:
            scene_graph[scene_id] = {
                "outgoing": [],
                "incoming": []
            }
        
        # Find all outgoing connections from this scene
        for dialogue in scene["dialogue"]:
            if "choices" in dialogue:
                for choice in dialogue["choices"]:
                    if "nextScene" in choice and choice["nextScene"] != "exit":
                        # Add outgoing connection
                        if choice["nextScene"] not in [c["target"] for c in scene_graph[scene_id]["outgoing"]]:
                            scene_graph[scene_id]["outgoing"].append({
                                "target": choice["nextScene"],
                                "text": choice["text"]
                            })
                        
                        # Add target scene to graph if not exists
                        if choice["nextScene"] not in scene_graph:
                            scene_graph[choice["nextScene"]] = {
                                "outgoing": [],
                                "incoming": []
                            }
                        
                        # Add incoming connection to target
                        if scene_id not in [c["source"] for c in scene_graph[choice["nextScene"]]["incoming"]]:
                            scene_graph[choice["nextScene"]]["incoming"].append({
                                "source": scene_id,
                                "text": choice["text"]
                            })
    
    # Update the global cache
    STORY_CACHE["scene_graph"] = scene_graph

async def generate_initial_script(book_analysis: dict, client,target_lang:str) -> dict:
    """
    Generate the initial visual novel script with the first set of scenes
    """
    print("Generating initial script skeleton...")
    
    # Create an outline for the first 5 scenes
    outline = await generate_script_outline(book_analysis, client,target_lang, scene_limit=5)
    
    # Initialize the visual novel script
    vn_script = {
           "title": book_analysis['metadata'].get('title', 'Untitled') + ": Interactive Edition",
           "language": target_lang,
           "scenes": []
    }
    
    # Generate the first 5 scenes based on the outline
    initial_scenes = []
    
    # Process all planned scenes in parallel
    tasks = []
    for scene_outline in outline.get("scenes", [])[:5]:
        tasks.append(generate_scene_from_outline(scene_outline, book_analysis, client,target_lang))
    
    # Wait for all scenes to complete
    initial_scenes = await asyncio.gather(*tasks)
    
    # Add scenes to the script
    for scene in initial_scenes:
        if scene:  # Only add successfully generated scenes
            vn_script["scenes"].append(scene)
    
    print(f"Generated initial script with {len(vn_script['scenes'])} scenes")
    return vn_script

async def generate_script_outline(book_analysis: dict, client, target_lang:str,scene_limit=10) -> dict:
    """Generate an outline for the script with planned scenes"""
    ## add prompt for language
    lang_config = LOCALIZED_TEXTS.get(target_lang, LOCALIZED_TEXTS['en'])
    prompt = f"""
      Create a detailed outline for an interactive visual novel adaptation of this book IN {target_lang.upper()}.
      LANGUAGE REQUIREMENTS:
          1. Generate all text content in {target_lang.upper()}
          2. Keep proper nouns untranslated
          3. Use appropriate terminology for literary analysis in target language
          4. Maintain original cultural references and idioms

      # Extract key elements from the book analysis

      TITLE: {book_analysis['metadata'].get('title', 'Untitled')}

      KEY CHARACTERS:
      {character_info}

      PLOT SUMMARY:
      {plot_summary}

      CENTRAL CONFLICT:
      {central_conflict}

      KEY PLOT POINTS:
      {', '.join(key_points[:8])}

      POTENTIAL BRANCHING POINTS:
      {branching_info}

      THEMES: {', '.join(book_analysis.get('themes', ['adventure'])[:3])}
      TONE: {book_analysis.get('tone', 'neutral')}

      CRITICAL REQUIREMENTS FOR VISUAL NOVEL ADAPTATION:
      1. PACING: Create a SLOW, DELIBERATE story progression that allows readers to fully immerse
      2. SCENE DEVELOPMENT: Each scene should thoroughly establish setting, mood, and character emotions
      3. FORESHADOWING: Important plot elements (like the snake in Sherlock Holmes) must be properly established before appearing
      4. NARRATIVE DEPTH: Every scene should include 6-10 dialogue exchanges to develop characters and plot
      5. BRANCHING STRUCTURE: Create meaningful choice points with consequences

      FORMAT REQUIREMENTS:
      Create exactly {scene_limit} scenes that follow a clear narrative path with branching options.

      For each scene, provide:
      1. Scene ID (e.g., "scene_1", "scene_forest")
      2. Detailed description of what happens (4-5 sentences)
      3. Characters present
      4. Setting and atmosphere
      5. How it connects to other scenes

      Output in this JSON format:
      {{
        "scenes": [
          {{
            "id": "scene_id",
            "description": "Detailed description of what happens in this scene",
            "characters": ["char1", "char2"],
            "setting": "Detailed setting description",
            "atmosphere": "Mood and tone of the scene",
            "dialogue_count": 6-10,
            "connects_to": ["scene_id_1", "scene_id_2"]
          }},
          ...
        ]
      }}
      """
    
    try:
        # Generate the outline
        response = await client.chat.completions.create(
            model="gpt-4-turbo",
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": "You are an expert narrative designer specializing in adapting literary works into interactive visual novels."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.7,
            max_tokens=2500
        )
        
        # Parse the response
        outline_text = response.choices[0].message.content
        outline_data = json.loads(outline_text)
        
        print(f"Generated script outline with {len(outline_data.get('scenes', []))} planned scenes")
        return outline_data
        
    except Exception as e:
        print(f"Error generating script outline: {str(e)}")
        # Return a basic outline if failed
        return {
            "scenes": [
                {
                    "id": "scene_1",
                    "description": "Introduction to the story and main characters",
                    "characters": ["protagonist"],
                    "setting": "The main setting of the story",
                    "atmosphere": "Establishes the tone of the narrative",
                    "dialogue_count": 8,
                    "connects_to": ["scene_2a", "scene_2b"]
                },
                {
                    "id": "scene_2a",
                    "description": "The protagonist takes an active approach",
                    "characters": ["protagonist", "supporting"],
                    "setting": "A location that presents challenges",
                    "atmosphere": "Tense and action-oriented",
                    "dialogue_count": 7,
                    "connects_to": ["scene_3"]
                }
            ]
        }

import asyncio
import json
import random

async def generate_scene_from_outline(scene_outline, book_analysis, client, target_lang: str):
    """Generate a full scene from its outline description"""

    scene_id = scene_outline.get("id", f"scene_{random.randint(1000, 9999)}")
    lang_config = LOCALIZED_TEXTS.get(target_lang, LOCALIZED_TEXTS['en'])

    # Prevent duplicate generation
    if scene_id in STORY_CACHE["generated_scenes"]:
        print(f"Scene {scene_id} already exists in cache, using cached version")
        return STORY_CACHE["generated_scenes"][scene_id]

    # Check if already being generated
    if scene_id in STORY_CACHE["in_progress_scenes"]:
        print(f"Scene {scene_id} is already being generated, waiting...")
        for _ in range(30):
            await asyncio.sleep(1)
            if scene_id in STORY_CACHE["generated_scenes"]:
                return STORY_CACHE["generated_scenes"][scene_id]
        print(f"Timed out waiting for scene {scene_id}, will generate now")

    # Mark as in progress
    STORY_CACHE["in_progress_scenes"].add(scene_id)

    try:
        # Collect character info
        characters = []
        for char_id in scene_outline.get("characters", []):
            char_data = next((c for c in book_analysis.get("characters", [])
                              if c.get("id") == char_id or c.get("name").lower() == char_id.lower()), None)
            if char_data:
                characters.append(char_data)

        character_info = ""
        for char in characters:
            character_info += (
                f"- {char.get('name', 'Unknown')}:\n"
                f"  * Role: {char.get('role', 'A character in the story')}\n"
                f"  * Description: {char.get('description', 'No description')}\n"
                f"  * Personality: {char.get('personality', '')}\n"
                f"  * Speech patterns: {char.get('speech_patterns', '')}\n"
                f"  * Motivations: {char.get('motivations', 'Unknown')}\n"
            )

        if not character_info:
            character_info = "No specific characters identified for this scene."

        connections_info = ", ".join(scene_outline.get("connects_to", [])) or "None specified"
        dialogue_count = scene_outline.get("dialogue_count", random.randint(6, 10))

        # Construct prompt
        prompt = f"""
        Generate a detailed scene for a visual novel with rich dialogue and atmosphere.

        SCENE INFORMATION:
        - ID: {scene_id}
        - Description: {scene_outline.get('description', 'A scene in the story')}
        - Setting: {scene_outline.get('setting', 'An important location')}
        - Atmosphere: {scene_outline.get('atmosphere', 'Creates a specific mood')}

        CHARACTERS PRESENT:
        {character_info}

        CONNECTIONS:
        This scene should connect to these scenes: {connections_info}

        //IMPORTANT REQUIREMENTS:
        LANGUAGE REQUIREMENTS:
        1. CREATE EXACTLY {dialogue_count} DIALOGUE EXCHANGES (not just lines) for a slow, immersive pace
        2. WRITE RICH, ENGAGING TEXT with detailed descriptions and natural dialogue
        3. MAINTAIN CHARACTER VOICE - each character should speak in their distinctive pattern
        4. INCLUDE DESCRIPTIVE NARRATION between dialogue to establish mood and setting
        5. CREATE MEANINGFUL CHOICES that connect to the specified scenes
        6. IF A CRITICAL PLOT ELEMENT (like a weapon, creature, or revelation) appears, PROPERLY FORESHADOW it

        FORMAT:
        Return a JSON object for this single scene following this exact structure:
        {{
          "id": "{scene_id}",
          "background": "Detailed description of the setting and visuals",
          "characters": [
            {{ "id": "character_id", "image": "Detailed character appearance" }}
          ],
          "dialogue": [
            {{
              "speaker": "Character Name",
              "text": "Rich, detailed dialogue that feels natural and reflects character's voice",
              "character": "character_id" (optional)
            }},
            {{
              "speaker": "Narrator",
              "text": "Descriptive narration that establishes mood, setting, and character emotions"
            }},
            ... ({dialogue_count} total dialogue entries)
            {{
              "speaker": "Character Name",
              "text": "Final choice prompt with depth and consequence",
              "character": "character_id" (optional),
              "choices": [
                {{ "text": "Meaningful choice with clear implication", "nextScene": "target_scene_id" }}
              ]
            }}
          ]
        }}
        FOCUS ON QUALITY: Create dialogue that is engaging, natural, and reflects the character's voice.
        """

        response = await client.chat.completions.create(
            model="gpt-4-turbo",
            response_format={"type": "json_object"},
            messages=[
                {"role": "system", "content": "You are a master writer of interactive fiction, specializing in creating immersive, literary-quality scenes with authentic dialogue."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.8,
            max_tokens=3500,
            timeout=90
        )

        scene_text = response.choices[0].message.content

        try:
            scene_data = json.loads(scene_text)
            print(f"Successfully generated scene {scene_id} with {len(scene_data.get('dialogue', []))} dialogue lines")

            STORY_CACHE["generated_scenes"][scene_id] = scene_data
            STORY_CACHE["in_progress_scenes"].remove(scene_id)
            return scene_data

        except json.JSONDecodeError as e:
            print(f"Error parsing scene JSON: {e}")

            try:
                fixed_text = attempt_json_repair(scene_text)
                if fixed_text != scene_text:
                    scene_data = json.loads(fixed_text)
                    print(f"Fixed JSON for scene {scene_id}")

                    STORY_CACHE["generated_scenes"][scene_id] = scene_data
                    STORY_CACHE["in_progress_scenes"].remove(scene_id)
                    return scene_data
            except Exception:
                print(f"Failed to fix JSON for scene {scene_id}")

            placeholder_scene = create_placeholder_scene(scene_id, scene_outline, book_analysis, target_lang)
            STORY_CACHE["generated_scenes"][scene_id] = placeholder_scene
            STORY_CACHE["in_progress_scenes"].remove(scene_id)
            return placeholder_scene

    except Exception as e:
        print(f"Error generating scene {scene_id}: {str(e)}")
        placeholder_scene = create_placeholder_scene(scene_id, scene_outline, book_analysis, target_lang)
        STORY_CACHE["generated_scenes"][scene_id] = placeholder_scene
        if scene_id in STORY_CACHE["in_progress_scenes"]:
            STORY_CACHE["in_progress_scenes"].remove(scene_id)
        return placeholder_scene
def create_placeholder_scene(scene_id, scene_outline, book_analysis, target_lang: str):
    """Create a placeholder scene when generation fails"""

    # Standardize language key
    processed_lang = str(target_lang).lower().strip()

    # Localized text options
    LOCALIZED_TEXTS = {
        'en': {
            'setting_template': "{location} | Mood: {mood}",
            'default_choice': "Continue story",
            'path_choice': "Go to {scene}",
            'narrator_prompt': "What action will you take?",
            'generic_dialogue': "This situation requires careful consideration.",
            'unknown_character': "Mysterious figure"
        },
        'zh': {
            'setting_template': "{location}｜氛围：{mood}",
            'default_choice': "继续故事",
            'path_choice': "前往{scene}",
            'narrator_prompt': "接下来要采取什么行动？",
            'generic_dialogue': "当前形势需要慎重考虑。",
            'unknown_character': "神秘人物"
        },
        'ja': {
            'setting_template': "{location}｜雰囲気：{mood}",
            'default_choice': "続ける",
            'path_choice': "{scene}へ進む",
            'narrator_prompt': "どの行動を取りますか？",
            'generic_dialogue': "慎重な判断が必要です。",
            'unknown_character': "謎の人物"
        },
        'fr': {
            'setting_template': "{location} | Ambiance : {mood}",
            'default_choice': "Continuer",
            'path_choice': "Aller à {scene}",
            'narrator_prompt': "Quelle action allez-vous prendre ?",
            'generic_dialogue': "Cette situation nécessite une réflexion approfondie.",
            'unknown_character': "Personnage mystérieux"
        },
        'es': {
            'setting_template': "{location} | Ambiente: {mood}",
            'default_choice': "Continuar",
            'path_choice': "Ir a {scene}",
            'narrator_prompt': "¿Qué acción tomarás?",
            'generic_dialogue': "Esta situación requiere consideración cuidadosa.",
            'unknown_character': "Figura misteriosa"
        }
    }

    DEFAULT_LANG = 'en'
    lang_config = LOCALIZED_TEXTS.get(processed_lang, LOCALIZED_TEXTS[DEFAULT_LANG])

    # Collect characters
    characters = []
    for char_id in scene_outline.get("characters", []):
        char = next((c for c in book_analysis.get("characters", []) if c.get("id") == char_id or c.get("name", "").lower() == char_id.lower()), None)
        if char:
            characters.append({
                "id": char.get("id", char_id),
                "image": char.get("description", lang_config['unknown_character'])  # fallback if no description
            })

    # If no characters, add generic one
    if not characters:
        characters.append({
            "id": "character",
            "image": lang_config['unknown_character']
        })

    # Scene metadata
    description = scene_outline.get("description", "A scene in the story")
    setting = scene_outline.get("setting", "An important location")
    atmosphere = scene_outline.get("atmosphere", "Creates a specific mood")

    # Dialogue
    dialogue = [
        {
            "speaker": "Narrator",
            "text": f"{setting}. {atmosphere}."
        },
        {
            "speaker": "Narrator",
            "text": description
        }
    ]

    if characters:
        char = characters[0]
        dialogue.append({
            "speaker": char.get("id", "Character"),
            "text": lang_config['generic_dialogue'],
            "character": char.get("id")
        })

    # Choices
    connections = scene_outline.get("connects_to", [])
    choices = []

    if connections:
        for conn in connections:
            choices.append({
                "text": lang_config['path_choice'].format(scene=conn),
                "nextScene": conn
            })
    else:
        choices.append({
            "text": lang_config['default_choice'],
            "nextScene": "scene_next"
        })

    dialogue.append({
        "speaker": "Narrator",
        "text": lang_config['narrator_prompt'],
        "choices": choices
    })

    # Final scene object
    placeholder_scene = {
        "id": scene_id,
        "background": setting,
        "characters": characters,
        "dialogue": dialogue
    }

    return placeholder_scene
async def enhance_visual_novel(script_data, characters,target_lang):
    """Add visual elements to the script using AI-generated images"""
    print("Enhancing visual novel with AI-generated images...")
    
    # Check if Replicate API token is available
    replicate_api_token = os.environ.get("REPLICATE_API_TOKEN")
    use_ai_images = replicate_api_token is not None
    
    if use_ai_images:
        print("Using Replicate for AI image generation")
    else:
        print("REPLICATE_API_TOKEN not found, using SVG placeholders instead")
    
    # Generate backgrounds for different settings if needed
    await generate_backgrounds(script_data, use_ai_images, target_lang)
    
    # Generate character images
    await generate_character_images(script_data, characters, use_ai_images,target_lang)
    
    print("Visual enhancement complete")
    return script_data

async def generate_backgrounds(script_data, use_ai_images, target_lang: str):
    """Generate background images for scenes"""
    #get local config
    lang_config=LOCALIZED_TEXTS.get(target_lang,LOCALIZED_TEXTS['en'])
    # Default SVG backgrounds for fallback
    default_backgrounds = {
        "main": "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 800 600'><rect width='800' height='600' fill='%23243b55'/><path d='M0 450 Q 400 400 800 450 L 800 600 L 0 600 Z' fill='%23141e30'/></svg>",
        "secondary": "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 800 600'><rect width='800' height='600' fill='%232c3e50'/><path d='M0 450 Q 400 400 800 450 L 800 600 L 0 600 Z' fill='%23141e30'/></svg>",
        "dark": "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 800 600'><rect width='800' height='600' fill='%231a1a2e'/><path d='M0 450 Q 400 400 800 450 L 800 600 L 0 600 Z' fill='%230f0f1a'/></svg>",
        "light": "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 800 600'><rect width='800' height='600' fill='%23e0e0e0'/><path d='M0 450 Q 400 400 800 450 L 800 600 L 0 600 Z' fill='%23c0c0c0'/></svg>",
        "forest": "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 800 600'><rect width='800' height='600' fill='%23234010'/><path d='M0 450 Q 400 400 800 450 L 800 600 L 0 600 Z' fill='%23132010'/></svg>"
    }
    
    scene_types = list(default_backgrounds.keys())
    unique_backgrounds = set()
    
    # First pass: collect all unique background descriptions
    for scene in script_data["scenes"]:
        # Extract background description if available, otherwise use scene ID
        background_desc = scene.get("background", "")
        if isinstance(background_desc, str) and not background_desc.startswith("data:"):
            unique_backgrounds.add(background_desc)
    
    # Generate AI backgrounds for unique descriptions
    if use_ai_images and unique_backgrounds:
        print(f"Generating {len(unique_backgrounds)} unique AI backgrounds")
        
        for background_desc in unique_backgrounds:
            # Skip if already in cache
            if background_desc in IMAGE_CACHE["backgrounds"]:
                continue
                
            # Skip if it's an empty or very short description
            if len(background_desc) < 10:
                continue
            
            try:
                # Generate an AI image for this background
                ##prompt = f"A detailed atmospheric scene: {background_desc}. Suitable as a visual novel background, high quality, detailed."
                prompt=lang_config['background_prompt'].format(description=background_desc)
                # Try to get from cache first
                if background_desc in IMAGE_CACHE["backgrounds"]:
                    print(f"Using cached background for: {background_desc[:30]}...")
                else:
                    print(f"Generating background for: {background_desc[:30]}...")
                    image_url = await generate_image_with_replicate(prompt,target_lang)
                    if image_url:
                        # Convert to data URI for embedding
                        data_uri = await url_to_data_uri(image_url)
                        IMAGE_CACHE["backgrounds"][background_desc] = data_uri
            except Exception as e:
                print(f"Error generating background image: {str(e)}")
    
    # Second pass: assign backgrounds to scenes
    for i, scene in enumerate(script_data["scenes"]):
        background_desc = scene.get("background", "")
        
        # If it's already a data URI, keep it
        if isinstance(background_desc, str) and background_desc.startswith("data:"):
            continue
            
        # Use AI-generated background if available
        if use_ai_images and background_desc in IMAGE_CACHE["backgrounds"]:
            scene["background"] = IMAGE_CACHE["backgrounds"][background_desc]
        else:
            # Fall back to SVG placeholder
            scene_type = scene_types[i % len(scene_types)]
            scene["background"] = default_backgrounds[scene_type]

async def generate_character_images(script_data, characters, use_ai_images,target_lang:str):
    """Generate character images based on descriptions"""
    #get LOCALIZED_TEXTS
    lang_config=LOCALIZED_TEXTS.get(target_lang,LOCALIZED_TEXTS['en'])

    # Default SVG character template
    colors = ["f9d5e5", "b06ab3", "6a0572", "d1d1e0", "800000", "333333", "e6ccb2", "7b7554", "c0d6df", "4a6fa5"]
    
    # Create a map of character IDs to descriptions
    character_descriptions = {}
    for char in characters:
        char_id = char.get("id", "")
        # Combine name, description, and any physical attributes for better image generation
        description = f"{char.get('name', 'Character')}: {char.get('description', '')}"
        if 'personality' in char:
            description += f". Personality: {char['personality']}"
        character_descriptions[char_id] = description
    
    # Get unique character IDs from all scenes
    unique_characters = set()
    for scene in script_data["scenes"]:
        for char in scene.get("characters", []):
            unique_characters.add(char.get("id", ""))
    
    # Generate AI character images
    if use_ai_images:
        print(f"Generating {len(unique_characters)} unique AI character images")
        
        for char_id in unique_characters:
            # Skip if already in cache
            if char_id in IMAGE_CACHE["characters"]:
                continue
            
            # Get description from the character info
            description = character_descriptions.get(char_id, f"Character {char_id}")
            
            try:
                # Try to get from cache first
                if char_id in IMAGE_CACHE["characters"]:
                    print(f"Using cached character image for {char_id}")
                else:
                    print(f"Generating character image for {char_id}: {description[:30]}...")
                    # Enhance prompt for better character images
                    ##prompt = f"Portrait of {description}. Full-body portrait, high-quality, detailed, visual novel style, well-lit, clear features, expressive pose."
                    prompt =lang_config['character_prompt'].format(description=description)
                    image_url = await generate_image_with_replicate(prompt,target_lang)
                    if image_url:
                        # Convert to data URI for embedding
                        data_uri = await url_to_data_uri(image_url)
                        IMAGE_CACHE["characters"][char_id] = data_uri
            except Exception as e:
                print(f"Error generating character image: {str(e)}")
    
    # Now update all character references in all scenes
    for scene in script_data["scenes"]:
        for char in scene.get("characters", []):
            char_id = char.get("id", "")
            
            # If we have an AI-generated image, use it
            if use_ai_images and char_id in IMAGE_CACHE["characters"]:
                char["image"] = IMAGE_CACHE["characters"][char_id]
            else:
                # Fall back to SVG placeholder
                color_idx = hash(char_id) % len(colors)
                char["image"] = f"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 250'><rect x='35' y='20' width='30' height='30' rx='15' fill='%23{colors[color_idx]}'/><rect x='30' y='50' width='40' height='60' fill='%23{colors[(color_idx+1) % len(colors)]}'/><rect x='25' y='110' width='50' height='50' fill='%23{colors[(color_idx+2) % len(colors)]}'/><rect x='25' y='110' width='20' height='70' rx='5' fill='%23{colors[(color_idx+2) % len(colors)]}'/><rect x='55' y='110' width='20' height='70' rx='5' fill='%23{colors[(color_idx+2) % len(colors)]}'/></svg>"

async def generate_image_with_replicate(prompt,target_lang:str):
    """Generate an image using Replicate API"""
    try:
        # Run the SDXL Lightning model with the provided prompt
        output = replicate.run(
            "bytedance/sdxl-lightning-4step:5599ed30703defd1d160a25a63321b4dec97101d98b4674bcc56e41f62f35637",
            input={
                "width": 1024,
                "height": 1024,
                "prompt": prompt,
                "scheduler": "K_EULER",
                "num_outputs": 1,
                "guidance_scale": 0,
                ##"negative_prompt": "worst quality, low quality, blurry, distorted features",
                "negative_prompt": LOCALIZED_TEXTS.get(target_lang, {}).get('narrator_prompt', 'low quality, blurry'),
                "num_inference_steps": 4
            }
        )
        
        # The output is a list of URLs
        if output and len(output) > 0:
            return output[0]  # Return the first image URL
        
        return None
    except Exception as e:
        print(f"Error generating image with Replicate: {str(e)}")
        return None

async def url_to_data_uri(url):
    """Convert an image URL to a data URI for embedding in HTML"""
    try:
        response = requests.get(url)
        if response.status_code == 200:
            # Get the image and convert it to base64
            image_content = response.content
            image = Image.open(BytesIO(image_content))
            
            # Resize for reasonable file size
            max_size = (800, 800)
            image.thumbnail(max_size)
            
            # Convert to JPEG with reasonable quality
            buffer = BytesIO()
            image.save(buffer, format="JPEG", quality=85)
            base64_image = base64.b64encode(buffer.getvalue()).decode('utf-8')
            
            # Create the data URI
            return f"data:image/jpeg;base64,{base64_image}"
        else:
            print(f"Failed to download image: {response.status_code}")
            return None
    except Exception as e:
        print(f"Error converting image to data URI: {str(e)}")
        return None
        
def validate_and_fix_scene_connections(script_data, target_lang: str ):
    """
    Validate and fix scene connections to ensure all nextScene references
    point to valid scenes and all scenes are reachable
    """
    print("Validating scene connections...")
    
    # Get all scene IDs
    scene_ids = set(scene["id"] for scene in script_data["scenes"])
    print(f"Found {len(scene_ids)} scenes: {', '.join(scene_ids)}")
    
    # Find all nextScene references in choices
    next_scene_refs = []
    
    for scene in script_data["scenes"]:
        for dialogue in scene["dialogue"]:
            if "choices" in dialogue:
                for choice in dialogue["choices"]:
                    if "nextScene" in choice:
                        next_scene_refs.append({
                            "source_scene": scene["id"],
                            "choice_text": choice["text"],
                            "next_scene": choice["nextScene"]
                        })

    print(f"Found {len(next_scene_refs)} nextScene references")
    
    # Check for invalid references
    invalid_refs = [ref for ref in next_scene_refs if ref["next_scene"] not in scene_ids and ref["next_scene"] != "exit"]
    print(f"Found {len(invalid_refs)} invalid nextScene references")
    
    # Fix invalid references
    for ref in invalid_refs:
        print(f"Invalid reference from {ref['source_scene']} -> {ref['next_scene']} in choice '{ref['choice_text']}'")
        
        # Try to find a similar scene ID
        similar_ids = [sid for sid in scene_ids if ref["next_scene"] in sid or sid in ref["next_scene"]]
        
        # Update the reference in the script
        for scene in script_data["scenes"]:
            if scene["id"] == ref["source_scene"]:
                for dialogue in scene["dialogue"]:
                    if "choices" in dialogue:
                        for choice in dialogue["choices"]:
                            if choice.get("text") == ref["choice_text"] and choice.get("nextScene") == ref["next_scene"]:
                                if similar_ids:
                                    choice["nextScene"] = similar_ids[0]
                                    print(f"  Fixed by changing to {similar_ids[0]}")
                                else:
                                    # Default to the first scene as fallback
                                    choice["nextScene"] = list(scene_ids)[0]
                                    print(f"  Fixed by changing to {list(scene_ids)[0]} (fallback)")
    
    # Check for unreachable scenes
    reachable = set(["scene_intro", "scene_1"])  # Assuming scene_intro or scene_1 is the starting point
    
    # If neither scene_intro nor scene_1 exists, use the first scene
    if not any(id in scene_ids for id in reachable):
        reachable = set([next(iter(scene_ids))])
    
    # Keep expanding the set of reachable scenes until no new scenes are added
    old_size = 0
    while len(reachable) > old_size:
        old_size = len(reachable)
        
        for ref in next_scene_refs:
            if ref["source_scene"] in reachable and ref["next_scene"] != "exit":
                reachable.add(ref["next_scene"])
    
    unreachable = scene_ids - reachable
    
    if unreachable:
        print(f"Warning: Found {len(unreachable)} unreachable scenes: {', '.join(unreachable)}")
        # Add connections to unreachable scenes
        for scene_id in unreachable:
            # Add a way to reach this scene from a random reachable scene
            source_scene_id = random.choice(list(reachable))
            print(f"  Adding connection from {source_scene_id} to unreachable scene {scene_id}")
            
            # Find the source scene
            for scene in script_data["scenes"]:
                if scene["id"] == source_scene_id:
                    # Add a new choice to the last dialogue if it has choices
                    for dialogue in reversed(scene["dialogue"]):
                        if "choices" in dialogue:
                            dialogue["choices"].append({
                                "text": f"Explore a different path",
                                "nextScene": scene_id
                            })
                            break
    
    return script_data

# Helper function to attempt to repair broken JSON
def attempt_json_repair(json_text):
    """Attempt to fix common JSON errors"""
    # Try to fix unclosed quotes
    json_text = re.sub(r'([^\\])"([^"]*)$', r'\1"\2"', json_text)
    
    # Try to fix missing closing braces
    open_braces = json_text.count('{')
    close_braces = json_text.count('}')
    if open_braces > close_braces:
        json_text += '}' * (open_braces - close_braces)
    
    # Try to fix missing closing brackets
    open_brackets = json_text.count('[')
    close_brackets = json_text.count(']')
    if open_brackets > close_brackets:
        json_text += ']' * (open_brackets - close_brackets)
    
    return json_text

# Placeholder script generator for when AI fails
async def generate_placeholder_script(book_analysis: dict,target_lang:str) -> dict:
    """Fallback script generator"""

    # Processing language
    processed_lang= str(target_lang).lower().strip()
    if processed_lang not in SUPPORTED_LANGUAGES:
        processed_lang=DEFAULT_LANG
    lang_config=LOCALIZED_TEXTS.get(processed_lang,LOCALIZED_TEXTS[DEFAULT_LANG])

    #generate title
    title =book_analysis["metadata"].get("title",lang_config["default_title"])
    vn_script ={
       "title":lang_config["title_template"].format(title=title),
       "scene":[]
    }
    #dynamically generate characters
    print("Using placeholder script generator as fallback")
    
    # Create placeholder for visual novel script

    title =book_analysis["metadata"].get("title",lang_config["default_title"])
    vn_script ={
           "title":lang_config["title_template"].format(title=title),
           "scene":[]
        }
    # Generate SVG backgrounds for different settings
    backgrounds = {
        "main": "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 800 600'><rect width='800' height='600' fill='%23243b55'/><path d='M0 450 Q 400 400 800 450 L 800 600 L 0 600 Z' fill='%23141e30'/></svg>",
        "secondary": "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 800 600'><rect width='800' height='600' fill='%232c3e50'/><path d='M0 450 Q 400 400 800 450 L 800 600 L 0 600 Z' fill='%23141e30'/></svg>",
        "dark": "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 800 600'><rect width='800' height='600' fill='%231a1a2e'/><path d='M0 450 Q 400 400 800 450 L 800 600 L 0 600 Z' fill='%230f0f1a'/></svg>"
    }
    
    # Generate SVG character images for each character
    character_images = {}
    colors = ["f9d5e5", "b06ab3", "6a0572", "d1d1e0", "800000", "333333", "e6ccb2", "7b7554", "c0d6df", "4a6fa5"]
    
    characters = book_analysis.get("characters", []) or lang_config["default_characters"]
    if not characters:
        characters = [
            {"id": "protagonist", "name": lang_config.get("protagonist_name","Protagonist"), "description":lang_config.get("protagonist_desc","The main character")},
            {"id": "supporting", "name": lang_config.get("supporting_name","Supporting Character"), "description":lang_config.get("supporting_desc", "A helpful friend")},
            {"id": "antagonist", "name": lang_config.get("antagonist_name","Antagonist"), "description": lang_config.get("antagonist_desc","The opposition")}
        ]
    
    for i, character in enumerate(characters):
        color_idx = i % len(colors)
        character_images[character["id"]] = f"data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 250'><rect x='35' y='20' width='30' height='30' rx='15' fill='%23{colors[color_idx]}'/><rect x='30' y='50' width='40' height='60' fill='%23{colors[(color_idx+1) % len(colors)]}'/><rect x='25' y='110' width='50' height='50' fill='%23{colors[(color_idx+2) % len(colors)]}'/><rect x='25' y='110' width='20' height='70' rx='5' fill='%23{colors[(color_idx+2) % len(colors)]}'/><rect x='55' y='110' width='20' height='70' rx='5' fill='%23{colors[(color_idx+2) % len(colors)]}'/></svg>"
    
    # Get character names
    character_names = {char["id"]: char["name"] for char in characters}
    
    # Create intro scene
    intro_scene = {
        "id": "scene_1",
        "background": backgrounds["main"],
        "characters": [],
        "dialogue": [
            {
                "speaker": "Narrator",
                "text": f"Welcome to the world of {title}."
            },
            {
                "speaker": "Narrator",
                "text": book_analysis.get("plot", {}).get("summary", "An exciting adventure awaits!")
            }
        ]
    }
    # Add character introductions
    for character in characters[:2]:  # Limit to first 2 characters to keep it simple
        intro_scene["dialogue"].append({
            "speaker": lang_config["narrator_label"],
            ##"text": f"Meet {character['name']}, {character['description']}."
            "text":lang_config["welcome_template"].format(title=title)
        })
        # add plot_summary
        plot_summary=book_analysis.get("plot",{}).get(
        "summary",
        lang_config["default_summary"]
        )
        intro_scene["dialogue"].append({
        "speaker":lang_config["narrator_label"],
        "text":plot_summary
        })
        # Add introduce for characters
        for char in characters[:2]:
            intro_scene["dialogue"].append({
                 "speaker":lang_config["narrator_label"],
                 "text":lang_config["character_intro_template"].format(
                 name=char["name"],
                 description=char["description"])
            })
    # Add choice to the intro
    intro_scene["dialogue"].append({
        "speaker": lang_config["narrator_label"],
        "text": lang_config["intro_question"],
        "choices": [
            {"text": lang_config["choice_courage"], "nextScene": "scene_2"},
            {"text": lang_config["choice_caution"], "nextScene": "scene_3"},
            {"text": lang_config["choice_fate"], "nextScene": "scene_4"}
        ]
    })
    
    vn_script["scenes"].append(intro_scene)
    
    # Create main character path
    main_char = characters[0] if characters else {"id": "protagonist", "name": "Protagonist"}
    
    main_scene = {
        "id": "scene_2",
        "background": backgrounds["main"],
        "characters": [
            {"id": main_char["id"], "image": character_images[main_char["id"]]}
        ],
        "dialogue": [
            {
                "speaker":main_char["name"],
                "text":lang_config["main_char_dialogue1"],
                "character":main_char["id"]
            },
            {
               "speaker": lang_config["narrator_label"],
               "text": lang_config["narrative_progress1"]
            },
            {
                "speaker": character_names.get(main_char["id"], "Protagonist"),
                "text": "What path should I take?",
                "character": main_char["id"],
                "choices": [
                    {"text": lang_config["choice_direct"], "nextScene": "scene_5"},
                    {"text": lang_config["choice_allies"], "nextScene": "scene_6"},
                    {"text": lang_config["choice_research"], "nextScene": "scene_7"}
                ]
            }
        ]
    }
    
    vn_script["scenes"].append(main_scene)
    
    # Add a few more scenes to ensure there's enough content
    planning_scene = {
        "id": "scene_3",
        "background": backgrounds["secondary"],
        "characters": [
            {"id": main_char["id"], "image": character_images[main_char["id"]]}
        ],
        "dialogue": [
            {
                "speaker": character_names.get(main_char["id"], "Protagonist"),
                "text": "I need to plan carefully before proceeding.",
                "character": main_char["id"]
            },
            {
                "speaker": "Narrator",
                "text": "Taking your time to consider options might reveal hidden paths."
            },
            {
                "speaker": character_names.get(main_char["id"], "Protagonist"),
                "text": "What should I focus on first?",
                "character": main_char["id"],
                "choices": [
                    {"text": "Study the situation", "nextScene": "scene_8"},
                    {"text": "Prepare equipment", "nextScene": "scene_9"},
                    {"text": "Consult with others", "nextScene": "scene_10"}
                ]
            }
        ]
    }
    
    vn_script["scenes"].append(planning_scene)
    
    # Add fate scene
    fate_scene = {
        "id": "scene_4",
        "background": backgrounds["dark"],
        "characters": [],
        "dialogue": [
            {
                "speaker": "Narrator",
                "text": "You surrender to the flow of the story, letting fate guide your journey."
            },
            {
                "speaker": "Narrator",
                "text": "Sometimes the most interesting paths are those we don't choose ourselves."
            },
            {
                "speaker": "Narrator",
                "text": "As you drift with the current of the narrative, you find yourself drawn to...",
                "choices": [
                    {"text": "A mysterious encounter", "nextScene": "scene_7"},
                    {"text": "An unexpected opportunity", "nextScene": "scene_8"},
                    {"text": "A moment of revelation", "nextScene": "scene_9"}
                ]
            }
        ]
    }
    
    vn_script["scenes"].append(fate_scene)
    
    # Add several more placeholder scenes for other paths
    basic_scenes = [
        {"id": "scene_5", "background": backgrounds["main"]},
        {"id": "scene_6", "background": backgrounds["secondary"]},
        {"id": "scene_7", "background": backgrounds["dark"]},
        {"id": "scene_8", "background": backgrounds["secondary"]},
        {"id": "scene_9", "background": backgrounds["main"]},
        {"id": "scene_10", "background": backgrounds["dark"]}
    ]
    
    # Populate basic scenes with simple content
    for i, scene_info in enumerate(basic_scenes):
        scene = {
            "id": scene_info["id"],
            "background": scene_info["background"],
            "characters": [],
            "dialogue": [
                {
                    "speaker": "Narrator",
                    "text": f"Your journey continues along this path..."
                },
                {
                    "speaker": "Narrator",
                    "text": "What would you like to do next?",
                    "choices": [
                        {"text": "Return to the beginning", "nextScene": "scene_1"},
                        {"text": "Continue on this path", "nextScene": "scene_1"}
                    ]
                }
            ]
        }
        
        # Add a character to some scenes
        if i % 2 == 0 and characters:
            char = characters[i % len(characters)]
            scene["characters"].append({
                "id": char["id"],
                "image": character_images[char["id"]]
            })
            
            # Add character dialogue
            scene["dialogue"].insert(1, {
                "speaker": character_names.get(char["id"], "Character"),
                "text": "This path has its own challenges and rewards.",
                "character": char["id"]
            })
        
        vn_script["scenes"].append(scene)
    
    return vn_script

# New function for runtime scene generation
async def generate_next_scene(next_scene_id, client,target_lang):
    # check language support

    if target_lang not in SUPPORTED_LANGUAGES:
        target_lang="en"
    #adding configuration
    lang_config=LOCALIZED_TEXTS.get(target_lang,{})
    final_config={
            "fallback_description": lang_config.get("fallback_description", "Continuation of the adventure"),
            "default_setting": lang_config.get("default_setting", "A location within the story world"),
             "default_atmosphere": lang_config.get(
                        "default_atmosphere",
                        "Consistent with the narrative tone"  # add new configuration
                    )}
    """
    Generate a new scene at runtime if it doesn't exist yet
    This is called by the frontend when a scene is needed but not yet generated
    """
    # Check if we already have this scene in cache
    if next_scene_id in STORY_CACHE["generated_scenes"]:
        return STORY_CACHE["generated_scenes"][next_scene_id]
    
    # Check if this scene is referenced in the scene graph
    scene_graph = STORY_CACHE["scene_graph"]
    if next_scene_id in scene_graph:
        # Get info about incoming connections to help generate context
        incoming = scene_graph[next_scene_id]["incoming"]
        
        # Create a simple outline for this scene
        scene_outline = {
            "id": next_scene_id,
            "description": f"Continuation of the story from {', '.join([conn['source'] for conn in incoming])}",
            "characters": [],  # Will be populated based on context
            "setting": "A location appropriate to the story progression",
            "atmosphere": "Consistent with the narrative tone",
            "dialogue_count": random.randint(7, 10),
            "connects_to": []  # Will be filled dynamically
        }
        
        # Get the book analysis from cache
        book_analysis = STORY_CACHE["book_analysis"]
        
        # Try to determine characters based on incoming scenes
        for conn in incoming:
            source_id = conn["source"]
            if source_id in STORY_CACHE["generated_scenes"]:
                source_scene = STORY_CACHE["generated_scenes"][source_id]
                for char in source_scene.get("characters", []):
                    char_id = char.get("id")
                    if char_id and char_id not in scene_outline["characters"]:
                        scene_outline["characters"].append(char_id)
        
        # Generate the scene
        return await generate_scene_from_outline(scene_outline, book_analysis, client,target_lang)
    
    # If we don't have any info about this scene, create a generic one
    print(f"No context available for scene {next_scene_id}, creating generic scene")
    
    # Create a simple outline
    scene_outline = {
        "id": next_scene_id,
        "description":lang_config.get('fallback_description','Continuation of the adventure'),
        "characters": [],
        "setting": "A location within the story world",
        "atmosphere": "Consistent with theh narrative",
        "dialogue_count": 8,
        "connects_to": ["scene_next", "scene_alt"]
    }
    
    # Generate the scene using available book analysis
    book_analysis = STORY_CACHE["book_analysis"]
    return await generate_scene_from_outline(scene_outline, book_analysis, client,target_lang)