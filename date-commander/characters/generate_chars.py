#!/usr/bin/env python3
import os
import json
import argparse
from pathlib import Path
from PIL import Image

# Import the modern Google GenAI SDK
try:
    from google import genai
    from google.genai import types
except ImportError:
    print("Please install the Google GenAI SDK: pip install google-genai")
    exit(1)

# Desaturated mood-to-color mapping (Max 25% saturation, low chroma, dusty tones)
MOOD_COLOR_MAPPING = {
    "neutral": "very muted, low-saturation pale slate grey (#4E5359, dusty charcoal-slate)",
    "happy": "very muted, low-saturation dusty pale straw / sand-yellow (#B8A783, washed-out warm tan)",
    "blushing": "very muted, low-saturation dusty pale rose / muted mauve (#A47E84, faded rose)",
    "sad": "very muted, low-saturation dusty slate navy / grey-blue (#4B5B6D, somber muted blue)",
    "annoyed": "very muted, low-saturation dusty terracotta / muted rust-brown (#8E6F5E, washed-out clay)",
    "surprised": "very muted, low-saturation dusty sage-teal / muted cyan-grey (#5F7C7A, pale desaturated teal)",
    "steady": "very muted, low-saturation dusty olive / pale sage green (#5C6B57, muted foliage grey-green)",
    "intrigued": "very muted, low-saturation dusty lavender / pale smoky plum (#6D5D75, faded muted violet)",
    "pulse": "very muted, low-saturation dusty rose-wine / muted faded mauve (#855861, soft subdued magenta-rose)",
    "hostile": "very muted, low-saturation dusty dark brick red / desaturated faded maroon (#7D494D, dusty muted crimson)",
    "win": "very muted, low-saturation dusty pale wheat-gold / brass-sand (#B59E75, faded subdued gold)"
}

# The ordered list of stances matching a 4x3 grid layout
STANCES_ORDER = [
    "neutral", "happy", "blushing", "sad",
    "annoyed", "surprised", "steady", "intrigued",
    "pulse", "hostile", "win"
]

def load_character_data(slug_name: str) -> tuple[dict, Path, Path]:
    slug_dir = Path(slug_name)
    json_path = slug_dir / "character.json"
    
    if not json_path.exists():
        raise FileNotFoundError(f"Could not find JSON file at {json_path}")
    
    with open(json_path, "r", encoding="utf-8") as f:
        data = json.load(f)
    
    # Locate reference portrait
    portrait_ref_rel = data.get("portraits", {}).get("neutral", "neutral.png")
    # Check if relative to slug_dir or in directory
    ref_image_path = slug_dir / Path(portrait_ref_rel).name
    if not ref_image_path.exists():
        ref_image_path = slug_dir / "neutral.png"
    if not ref_image_path.exists():
        raise FileNotFoundError(f"Could not find reference portrait at {ref_image_path}")
        
    return data, json_path, ref_image_path

def generate_sheet_image(client, data: dict, ref_image_path: Path, slug_name: str) -> Image.Image:
    print(f"Generating expression sheet via Google Imagen for {data.get('name', slug_name)}...")

    char_name = data.get("name", slug_name).upper()
    char_id = data.get("id", slug_name)
    callsign = data.get("callsign", "N/A").upper()
    faction = data.get("faction", "N/A").upper()
    appearance = data.get("appearance", "")

    color_instructions = "\n".join(
        f'- "{m.upper()}": Solid flat {MOOD_COLOR_MAPPING.get(m, "muted tone")} background'
        for m in STANCES_ORDER
    )

    prompt_text = f"""
Create a comprehensive character expression sheet and portrait grid based on the provided reference portrait of {char_name}.

CHARACTER DETAILS:
- Name: {char_name}
- ID: {char_id}
- Callsign: {callsign}
- Faction: {faction}
- Appearance: {appearance}

The image sheet must display a grid of portraits matching the reference portrait's exact art style, facial anatomy, hair, age, lighting, and costume/framing across 11 emotional stances:

STANCES AND THEIR SOLID BACKGROUND COLORS (strictly 25% saturation max, dusty, desaturated, flat colors):
{color_instructions}

LAYOUT REQUIREMENTS:
- Aspect Ratio: 4:3 widescreen presentation.
- Dark technical sci-fi UI grid framing, with a top header banner: "{char_name} — EXPRESSION SHEET".
- 12 slots arranged in a neat 4x3 grid:
  - 11 slots for the portraits, each with its expression text label below inside the UI panel ("NEUTRAL", "HAPPY", "BLUSHING", "SAD", "ANNOYED", "SURPRISED", "STEADY", "INTRIGUED", "PULSE", "HOSTILE", "WIN").
  - The 12th slot (bottom right) is a technical data card reading:
    "{char_name} - EXPRESSIONS & STANCES"
    "ID: {char_id}"
    "CALLSIGN: {callsign}"
    "FACTION: {faction}"
- All portraits must feature the exact same character head facing forward, keeping the exact facial structure and braided/tied hair from the reference image.
- Background inside each portrait frame must be a completely solid, flat, low-saturation tone behind the character (no gradients, no complex textures, max 25% saturation), matching the color mapped above.
- Make the emotional expression on each portrait distinctly fit its labeled mood while keeping the character totally recognizable.
"""

    # Load reference image bytes
    ref_bytes = ref_image_path.read_bytes()
    
    # Generate image using Google Imagen 3 via GenAI SDK
    result = client.models.generate_images(
        model='imagen-3.0-generate-002',
        prompt=prompt_text,
        config=types.GenerateImagesConfig(
            number_of_images=1,
            aspect_ratio="4:3",
            output_mime_type="image/png",
            person_generation="ALLOW_ADULT",
        )
    )
    
    image_bytes = result.generated_images[0].image.image_bytes
    from io import BytesIO
    return Image.open(BytesIO(image_bytes))

def crop_individual_portraits(sheet_img: Image.Image, output_dir: Path):
    """
    Slices the 4x3 grid sheet into individual 11 portraits,
    calibrated for the UI margins and framing.
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    w, h = sheet_img.size

    # Grid parameters calibrated for 4x3 UI sheet
    # Margin bounds for the 11 portrait cells (outer bounding grid)
    top_margin_ratio = 0.088   # Below the top title banner
    bottom_margin_ratio = 0.94 # Above bottom edge
    left_margin_ratio = 0.038  # Inward from left edge
    right_margin_ratio = 0.962 # Inward from right edge

    cols = 4
    rows = 3
    
    grid_w = w * (right_margin_ratio - left_margin_ratio)
    grid_h = h * (bottom_margin_ratio - top_margin_ratio)
    
    cell_w = grid_w / cols
    cell_h = grid_h / rows

    # Fine-tuned padding to crop only the inner portrait content (avoiding the UI frame borders and labels)
    pad_x_ratio = 0.13  # inward from cell sides
    pad_y_top = 0.08    # inward from cell top
    pad_y_bottom = 0.17 # inward from cell bottom to skip the label box

    print(f"Extracting 11 individual portraits into {output_dir}/...")
    
    for i, mood in enumerate(STANCES_ORDER):
        col = i % cols
        row = i // cols
        
        # Calculate cell bounding box
        cell_x1 = w * left_margin_ratio + col * cell_w
        cell_y1 = h * top_margin_ratio + row * cell_h
        cell_x2 = cell_x1 + cell_w
        cell_y2 = cell_y1 + cell_h
        
        # Crop inner portrait content
        inner_x1 = int(cell_x1 + cell_w * pad_x_ratio)
        inner_y1 = int(cell_y1 + cell_h * pad_y_top)
        inner_x2 = int(cell_x2 - cell_w * pad_x_ratio)
        inner_y2 = int(cell_y2 - cell_h * pad_y_bottom)
        
        # Make crop square if desired (aspect ratio 1:1)
        box_w = inner_x2 - inner_x1
        box_h = inner_y2 - inner_y1
        target_size = min(box_w, box_h)
        
        center_x = (inner_x1 + inner_x2) // 2
        center_y = (inner_y1 + inner_y2) // 2
        
        crop_box = (
            center_x - target_size // 2,
            center_y - target_size // 2,
            center_x + target_size // 2,
            center_y + target_size // 2
        )
        
        portrait_crop = sheet_img.crop(crop_box)
        portrait_crop.save(output_dir / f"{mood}.png")
        print(f"  -> Saved {output_dir}/{mood}.png")

def main():
    parser = argparse.ArgumentParser(description="Generate character expression sheet and extract portraits.")
    parser.add_argument("slug_name", help="Slug name of the character folder (e.g., mei_ling_zhou)")
    parser.add_argument("--api-key", help="Google GenAI API Key (or set GEMINI_API_KEY / GOOGLE_API_KEY)")
    args = parser.parse_args()

    api_key = args.api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        print("Error: Google API key must be provided via --api-key or environment variable (GEMINI_API_KEY).")
        exit(1)

    try:
        client = genai.Client(api_key=api_key)
        data, json_path, ref_image_path = load_character_data(args.slug_name)
        
        print(f"Loaded {json_path}")
        print(f"Found reference portrait at {ref_image_path}")

        # 1. Generate sheet
        sheet_img = generate_sheet_image(client, data, ref_image_path, args.slug_name)
        
        # 2. Save full sheet
        sheet_output_path = Path(args.slug_name) / "expression_sheet.png"
        sheet_img.save(sheet_output_path)
        print(f"Saved full expression sheet to {sheet_output_path}")

        # 3. Crop and save individual portraits
        portraits_dir = Path(args.slug_name) / "portraits"
        crop_individual_portraits(sheet_img, portraits_dir)
        
        print("\nAll tasks completed successfully!")

    except Exception as e:
        print(f"\nError: {e}")
        exit(1)

if __name__ == "__main__":
    main()
