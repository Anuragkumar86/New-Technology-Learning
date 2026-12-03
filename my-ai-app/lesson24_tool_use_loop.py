# File: my-ai-app/lesson24_tool_use_loop.py
import asyncio

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client()


# ==============================================================================
# 1. Three Chained Tools (Step 1: Search -> Step 2: Stock -> Step 3: Discount)
# ==============================================================================
async def find_product_id(product_name: str) -> dict:
    """Searches the catalog by product name and returns its numeric product_id."""
    catalog = {
        "wireless mechanical keyboard": 101,
        "usb-c fast cable": 102,
        "noise-cancelling headphones": 103,
    }
    for name, pid in catalog.items():
        if product_name.lower() in name:
            return {"product_id": pid, "matched_name": name}
    return {"error": f"No product found matching '{product_name}'"}


async def get_product_stock(product_id: int) -> dict:
    """Returns current stock quantity and USD price for a given numeric product_id."""
    inventory = {
        101: {"name": "Wireless Mechanical Keyboard", "stock": 14, "price": 89.0},
        102: {"name": "USB-C Fast Cable", "stock": 0, "price": 19.0},
        103: {"name": "Noise-Cancelling Headphones", "stock": 6, "price": 249.0},
    }
    return inventory.get(product_id, {"error": f"Invalid product_id {product_id}"})


async def calculate_discount(price: float, discount_percent: float) -> dict:
    """Calculates the final price after applying a percentage discount."""
    final_price = round(price * (1 - discount_percent / 100), 2)
    return {"original_price": price, "discount_percent": discount_percent, "final_price": final_price}


# Registry mapping tool names -> actual async functions
TOOL_REGISTRY = {
    "find_product_id": find_product_id,
    "get_product_stock": get_product_stock,
    "calculate_discount": calculate_discount,
}


# ==============================================================================
# 2. Safe Single-Tool Executor (Catches errors instead of crashing the loop!)
# ==============================================================================
async def execute_tool_safely(call: types.FunctionCall) -> dict:
    func = TOOL_REGISTRY.get(call.name)
    if func is None:
        return {"error": f"Unknown tool '{call.name}'"}

    try:
        # Run the async Python function with Gemini's chosen arguments
        result = await func(**call.args)
        return result
    except Exception as exc:
        # Feed error back to Gemini so it can recover or explain gracefully
        return {"error": f"Tool execution error: {str(exc)}"}


# ==============================================================================
# 3. Complete Multi-Step Tool Use Loop (Reusable across any FastAPI route!)
# ==============================================================================
async def run_agent_loop(user_prompt: str, max_steps: int = 5) -> str:
    # Start conversation history with the user's prompt
    messages: list[types.Content] = [
        types.Content(role="user", parts=[types.Part.from_text(text=user_prompt)])
    ]

    config = types.GenerateContentConfig(
        system_instruction=(
            "You are a helpful TechShop assistant. Use tools step-by-step to gather "
            "all needed facts before giving a clear, concise final answer."
        ),
        tools=[find_product_id, get_product_stock, calculate_discount],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        temperature=0.0,
    )

    for step in range(1, max_steps + 1):
        print(f"\n--- Loop Iteration #{step} ---")

        # 1. Send full conversation history to Gemini
        response = await client.aio.models.generate_content(
            model="gemini-2.5-flash",
            contents=messages,
            config=config,
        )

        # 2. Save Gemini's response turn into history (required for multi-turn protocol!)
        model_content = response.candidates[0].content
        messages.append(model_content)

        # 3. Check if Gemini requested any tools
        calls = response.function_calls or []
        if not calls:
            # No more tool calls! Gemini has finished reasoning and produced final text.
            print("Gemini finished all tool calls. Returning final answer!")
            return (response.text or "").strip()

        # 4. Execute all requested tools concurrently (supports both 1 call and parallel calls!)
        tasks = [execute_tool_safely(call) for call in calls]
        results = await asyncio.gather(*tasks)

        # 5. Pair each FunctionCall with its matching FunctionResponse and append to history
        response_parts: list[types.Part] = []
        for call, result in zip(calls, results):
            print(f"  Executed: {call.name}({call.args})  -->  {result}")
            part = types.Part.from_function_response(name=call.name, response=result)
            response_parts.append(part)

        messages.append(types.Content(role="user", parts=response_parts))

    # Safety fallback if Gemini hit max_steps without finishing
    return "Sorry, I needed too many steps to complete your request. Please try a simpler question."


if __name__ == "__main__":
    # Notice: Gemini does NOT know the product_id yet!
    # It must chain 3 steps: find_product_id -> get_product_stock -> calculate_discount!
    question = "Check if the Wireless Mechanical Keyboard is in stock, and if so, give me its price with a 20% discount."
    final_answer = asyncio.run(run_agent_loop(question))
    print(f"\n=== FINAL USER RESPONSE ===\n{final_answer}")