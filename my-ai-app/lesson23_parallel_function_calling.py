# File: my-ai-app/lesson23_parallel_function_calling.py
import asyncio
import time

from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(http_options=types.HttpOptions(api_version="v1beta"))

# 1. Two async tools simulating real I/O (e.g., PostgreSQL + External Shipping API)
async def get_product_details(product_id: int) -> dict:
    """Fetches product name, price in USD, weight in kg, and current stock for a product ID."""
    await asyncio.sleep(0.6)  # Simulates 600ms async PostgreSQL query
    db = {
        101: {"id": 101, "name": "Wireless Mechanical Keyboard", "price": 89.0, "weight_kg": 0.9, "stock": 14},
        102: {"id": 102, "name": "USB-C Fast Cable", "price": 19.0, "weight_kg": 0.1, "stock": 0},
        103: {"id": 103, "name": "Noise-Cancelling Headphones", "price": 249.0, "weight_kg": 0.4, "stock": 6},
    }
    return db.get(product_id, {"error": f"Product {product_id} not found"})


async def get_shipping_rate(destination_country: str, express: bool = False) -> dict:
    """Returns flat shipping fee in USD and estimated delivery days for a destination country."""
    await asyncio.sleep(0.6)  # Simulates 600ms external logistics API call
    base = 12.0 if destination_country.upper() == "INDIA" else 8.0
    fee = base * 2 if express else base
    days = "2-3 business days" if express else "6-8 business days"
    return {"country": destination_country, "express": express, "shipping_fee_usd": fee, "eta": days}


# Map tool names to our async Python functions
ASYNC_TOOL_REGISTRY = {
    "get_product_details": get_product_details,
    "get_shipping_rate": get_shipping_rate,
}


async def run_parallel_demo():
    prompt = (
        "Compare the price and stock of product 101 and product 103, "
        "and also tell me the express shipping fee to India."
    )

    config = types.GenerateContentConfig(
        system_instruction="Use tools immediately to gather all requested data.",
        tools=[get_product_details, get_shipping_rate],
        automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
        temperature=0.0,
    )

    # Step 1: Send user prompt -> Gemini detects 3 independent calls at once!
    t0 = time.perf_counter()
    res1 = await client.aio.models.generate_content(
        model="gemini-2.5-flash",
        contents=prompt,
        config=config,
    )

    calls = res1.function_calls or []
    print(f"=== Turn 1: Gemini requested {len(calls)} tools in PARALLEL ===")
    for c in calls:
        print(f"  -> {c.name}({c.args})")

    # Step 2: Execute ALL requested tools concurrently using asyncio.gather!
    # Notice: 3 tasks x 0.6s each will finish in ~0.6s total instead of 1.8s!
    exec_start = time.perf_counter()
    coroutines = [ASYNC_TOOL_REGISTRY[c.name](**c.args) for c in calls]
    results = await asyncio.gather(*coroutines)
    print(f"\nAll {len(results)} local async tools finished in {time.perf_counter() - exec_start:.2f}s!")

    # Step 3: Pack ALL 3 FunctionResponse parts into ONE single user Content turn!
    response_parts = [
        types.Part.from_function_response(name=call.name, response=result)
        for call, result in zip(calls, results)
    ]

    res2 = await client.aio.models.generate_content(
        model="gemini-2.5-flash",
        contents=[
            types.Content(role="user", parts=[types.Part.from_text(text=prompt)]),
            res1.candidates[0].content,  # Contains all 3 FunctionCall parts!
            types.Content(role="user", parts=response_parts),  # Contains all 3 FunctionResponse parts!
        ],
        config=config,
    )

    print(f"\n=== Final Answer (Total end-to-end: {time.perf_counter() - t0:.2f}s) ===")
    print(res2.text.strip())


if __name__ == "__main__":
    asyncio.run(run_parallel_demo())