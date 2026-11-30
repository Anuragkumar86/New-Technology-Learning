from typing import Literal

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()
client = genai.Client(http_options=types.HttpOptions(api_version="v1beta"))


# 1. Define your Pydantic v2 Schema (matches your Shop API ProductCreate structure!)
class ProductExtract(BaseModel):
    name: str = Field(description="Clean product name without marketing adjectives")
    category: Literal["Electronics", "Audio", "Office", "Other"] = Field(
        description="Closest store category"
    )
    price: float = Field(description="Unit price in USD as a decimal number")
    stock: int = Field(description="Available quantity in warehouse; 0 if out of stock")
    tags: list[str] = Field(description="2 to 4 lowercase search keywords")


# 2. Messy multi-product supplier email
supplier_email = """
Hi team, here is today's warehouse shipment update:
1) Sony WH-1000XM5 Noise Cancelling Headphones — 15 units arrived, priced at $349.99.
2) Logitech MX Master 3S Wireless Mouse — 42 units in stock at $99.00 each.
3) Herman Miller Aeron Ergonomic Chair — currently backordered (0 available), retail $1250.00.
"""

# 3. Pass list[ProductExtract] directly to response_schema!
response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=f"Extract every product mentioned in this supplier email:\n{supplier_email}",
    config=types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=list[ProductExtract],  # Enforces a JSON array of ProductExtract objects!
        temperature=0.0,
        thinking_config=types.ThinkingConfig(thinking_budget=0),
    ),
)

# 4. Access response.parsed directly as typed Python Pydantic objects!
products: list[ProductExtract] = response.parsed

if not products:
    raise RuntimeError(f"Failed to parse structured output! Raw text: {response.text}")

print(f"Extracted {len(products)} validated products:\n")
for p in products:
    # Full IDE autocomplete and real Python types (float, int, list[str])!
    print(f"- {p.name} [{p.category}] | ${p.price:.2f} | Stock: {p.stock} | Tags: {p.tags}")
    # Ready to pass straight into SQLAlchemy: ProductDB(**p.model_dump())!