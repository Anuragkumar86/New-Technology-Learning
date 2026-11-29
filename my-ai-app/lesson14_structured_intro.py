import json

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(http_options=types.HttpOptions(api_version="v1beta"))

messy_supplier_note = """
Update from supplier: The new Keychron Q1 Pro wireless mechanical keyboard just arrived!
We have 18 units ready to list at $199.50 each. Put it under Electronics and tag it with
wireless, mechanical, and custom.
"""

# 1. Define a strict JSON Schema dictionary describing the exact shape we want back
product_json_schema = {
    "type": "OBJECT",
    "properties": {
        "name": {
            "type": "STRING",
            "description": "Clean product name without marketing fluff",
        },
        "category": {
            "type": "STRING",
            "enum": ["Electronics", "Home", "Office", "Other"],
            "description": "Must pick the closest matching store category",
        },
        "price": {
            "type": "NUMBER",
            "description": "Unit price in USD as a decimal float",
        },
        "stock": {
            "type": "INTEGER",
            "description": "Exact integer quantity available",
        },
        "tags": {
            "type": "ARRAY",
            "items": {"type": "STRING"},
            "description": "Lowercase search tags",
        },
    },
    "required": ["name", "category", "price", "stock", "tags"],
}

# 2. Pass BOTH response_mime_type="application/json" AND response_schema to Gemini!
response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=f"Extract the product record from this supplier note:\n{messy_supplier_note}",
    config=types.GenerateContentConfig(
        response_mime_type="application/json",  # Forces pure JSON output (no ```json markdown!)
        response_schema=product_json_schema,     # Enforces exact keys, types & enum values!
        temperature=0.0,
        thinking_config=types.ThinkingConfig(thinking_budget=0),
    ),
)

print("--- Raw Guaranteed JSON String From Gemini ---")
print(response.text)

# 3. Parse directly into a real Python dictionary with zero regex cleanup!
product_dict = json.loads(response.text)
print("\n--- Parsed Python Dict Types ---")
print(f"Name:     {product_dict['name']} ({type(product_dict['name']).__name__})")
print(f"Category: {product_dict['category']} ({type(product_dict['category']).__name__})")
print(f"Price:    {product_dict['price']} ({type(product_dict['price']).__name__})")
print(f"Stock:    {product_dict['stock']} ({type(product_dict['stock']).__name__})")
print(f"Tags:     {product_dict['tags']} ({type(product_dict['tags']).__name__})")