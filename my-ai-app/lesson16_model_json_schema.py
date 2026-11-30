import json
from typing import Annotated, Literal

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()
client = genai.Client(http_options=types.HttpOptions(api_version="v1beta"))


# 1. Nested Pydantic Schema matching your Shop API style (Annotated + Field)
class SupplierInfo(BaseModel):
    vendor_name: str = Field(description="Name of the supplier company")
    lead_time_days: int = Field(ge=1, description="Delivery time in days")


class ProductCatalogEntry(BaseModel):
    name: Annotated[str, Field(min_length=2, max_length=100, description="Product title")]
    category: Literal["Electronics", "Audio", "Office", "Other"]
    price: Annotated[float, Field(gt=0, description="Unit price in USD")]
    stock: Annotated[int, Field(default=0, ge=0)]
    tags: Annotated[list[str], Field(default_factory=list)]
    supplier: SupplierInfo | None = Field(
        default=None,
        description="Supplier details if mentioned in the text, otherwise null",
    )


# 2. Inspect the exact JSON Schema Pydantic generates under the hood!
generated_schema = ProductCatalogEntry.model_json_schema()

print("=== 1. GENERATED JSON SCHEMA (ProductCatalogEntry.model_json_schema()) ===")
print(json.dumps(generated_schema, indent=2))


# 3. Send to Gemini using response_json_schema (accepts standard JSON Schema directly!)
sample_note = """
New shipment from AudioTech Distributors (takes 4 days to restock):
We received 30 units of the Sennheiser Momentum 4 headphones priced at $299.95.
Tag them as wireless and anc.
"""

response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=f"Extract product catalog data:\n{sample_note}",
    config=types.GenerateContentConfig(
        response_mime_type="application/json",
        response_json_schema=generated_schema,  # Passes the raw JSON Schema dict directly!
        temperature=0.0,
        thinking_config=types.ThinkingConfig(thinking_budget=0),
    ),
)

print("\n=== 2. RAW GEMINI JSON RESPONSE ===")
print(response.text)

# 4. Validate the returned JSON string with Pydantic's model_validate_json()
validated_product = ProductCatalogEntry.model_validate_json(response.text)
print("\n=== 3. VALIDATED PYDANTIC OBJECT ===")
print(validated_product)