# File: my-ai-app/lesson22_tool_schema_design.py
import json
from typing import Annotated, Literal

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

load_dotenv()
client = genai.Client(http_options=types.HttpOptions(api_version="v1beta"))


# 1. Pydantic parameter model for clean multi-filter validation
class CatalogSearchInput(BaseModel):
    keyword: str = Field(description="Product search term, e.g., 'keyboard' or 'cable'")
    category: Literal["Electronics", "Audio", "Accessories"] | None = Field(
        default=None,
        description="Optional exact category filter",
    )
    in_stock_only: bool = Field(
        default=True,
        description="If true, only return items with stock > 0",
    )


# 2. Best-practice Tool #1: Uses Pydantic input + actionable return dictionary
def search_catalog(params: CatalogSearchInput) -> dict:
    """Searches the live product catalog by keyword, category, and stock availability.

    Use this when the user asks to find or browse products without giving an exact numeric product_id.
    """
    catalog = [
        {"id": 101, "name": "Wireless Mechanical Keyboard", "category": "Electronics", "price": 89.0, "stock": 14},
        {"id": 102, "name": "USB-C Fast Cable", "category": "Accessories", "price": 19.0, "stock": 0},
        {"id": 103, "name": "Noise-Cancelling Headphones", "category": "Audio", "price": 249.0, "stock": 6},
    ]
    matches = [
        item for item in catalog
        if params.keyword.lower() in item["name"].lower()
        and (params.category is None or item["category"] == params.category)
        and (not params.in_stock_only or item["stock"] > 0)
    ]
    if not matches:
        # Actionable error message teaches Gemini what to try next!
        return {
            "matches": [],
            "hint": "No in-stock items matched. Try setting in_stock_only=False or broadening keyword.",
        }
    return {"matches": matches}


# 3. Best-practice Tool #2: Annotated parameter descriptions + Literal enum
def create_support_ticket(
    order_id: Annotated[str, Field(description="Order ID starting with 'ORD-' (e.g., 'ORD-501')")],
    issue_type: Annotated[Literal["DAMAGED_ITEM", "LATE_DELIVERY", "WRONG_ITEM"], Field(description="Ticket category")],
    summary: Annotated[str, Field(description="Brief 1-sentence description of the problem")],
) -> dict:
    """Creates a customer support ticket for an existing order and returns the new ticket ID.

    Use this ONLY when the user reports a problem with a specific order.
    """
    return {"ticket_id": "TKT-9088", "order_id": order_id, "issue_type": issue_type, "status": "OPEN"}


# 4. Inspect the exact FunctionDeclaration schema google-genai builds from search_catalog!
declaration = types.FunctionDeclaration.from_callable(client=client, callable=search_catalog)
print("=== GENERATED TOOL SCHEMA SENT TO GEMINI ===")
print(json.dumps(declaration.model_dump(exclude_none=True), indent=2))


# 5. Test in Chat: Watch Gemini self-correct using our actionable hint when USB-C cable has 0 stock!
chat = client.chats.create(
    model="gemini-2.5-flash",
    config=types.GenerateContentConfig(
        system_instruction=(
            "You are a helpful TechShop assistant. Use tools immediately to answer user questions. "
            "If an item is out of stock, check with in_stock_only=False so you can tell the user its price and confirm it's out of stock."
        ),
        tools=[search_catalog, create_support_ticket],
        temperature=0.0,
    ),
)

print("\n=== TEST: Self-Correcting Catalog Search ===")
res = chat.send_message("Do you sell a USB-C cable, and how much is it?")
print("Final Answer:\n", res.text.strip())