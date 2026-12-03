# File: my-ai-app/lesson20_tool_calling_intro.py
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(http_options=types.HttpOptions(api_version="v1beta"))


# 1. A normal Python function simulating a PostgreSQL inventory lookup
def get_product_stock(product_id: int) -> dict:
    """Returns the current warehouse stock and price for a given product ID."""
    fake_db = {
        101: {"name": "Wireless Mechanical Keyboard", "stock": 14, "price": 89.0},
        102: {"name": "USB-C Fast Cable", "stock": 0, "price": 19.0},
    }
    return fake_db.get(product_id, {"error": "Product not found"})


# 2. Pass the Python function inside `tools=[...]`
# NOTE: automatic_function_calling is disabled here ONLY so you can see the raw FunctionCall!
config = types.GenerateContentConfig(
    tools=[get_product_stock],
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    temperature=0.0,
)

# Case A: General knowledge question (Gemini should NOT call any tool)
res_general = client.models.generate_content(
    model="gemini-2.5-flash",
    contents="What does HTTP 404 mean in one short sentence?",
    config=config,
)
print("=== Case A (General Question) ===")
print("Function calls:", res_general.function_calls)  # None!
print("Text reply:", res_general.text)

# Case B: Live inventory question (Gemini SHOULD request get_product_stock)
res_tool = client.models.generate_content(
    model="gemini-2.5-flash",
    contents="Check if product ID 101 is in stock and tell me it's price.",
    config=config,
)
print("\n=== Case B (Needs Live DB Data) ===")
print("Text reply:", res_tool.text)  # None, because Gemini is waiting for tool result!
if res_tool.function_calls:
    call = res_tool.function_calls[0]
    print("Gemini wants to call function:", call.name)
    print("With exact arguments:", call.args)

    # 3. Execute the function locally in Python using Gemini's chosen args!
    local_result = get_product_stock(**call.args)
    print("Result from our local Python DB:", local_result)