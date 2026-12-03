# File: my-ai-app/lesson21_gemini_function_calling.py
from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(http_options=types.HttpOptions(api_version="v1beta"))


# Define two clean Python tools with type hints and clear docstrings
def get_product_stock(product_id: int) -> dict:
    """Returns the product name, current warehouse stock, and price in USD for a product ID."""
    fake_db = {
        101: {"name": "Wireless Mechanical Keyboard", "stock": 14, "price": 89.0},
        102: {"name": "USB-C Fast Cable", "stock": 0, "price": 19.0},
    }
    return fake_db.get(product_id, {"error": f"Product {product_id} not found"})


def calculate_discount_price(price: float, discount_percent: float) -> dict:
    """Calculates the final discounted price given an original price and discount percentage."""
    final_price = round(price * (1 - discount_percent / 100), 2)
    return {"original_price": price, "discount_percent": discount_percent, "final_price": final_price}


# ==============================================================================
# PART 1: Automatic Function Calling via Chat (Recommended by google-genai!)
# ==============================================================================
print("=== PART 1: Automatic Function Calling (AFC via Chat) ===")

chat = client.chats.create(
    model="gemini-2.5-flash",
    config=types.GenerateContentConfig(
        # Tell Gemini to execute tools immediately without asking permission first!
        system_instruction="You are a helpful store assistant. Call the provided tools immediately to answer user requests without asking for confirmation.",
        tools=[get_product_stock, calculate_discount_price],
        temperature=0.0,
    ),
)

# send_message() runs the automatic tool loop cleanly with ZERO SDK warnings!
auto_response = chat.send_message(
    "Check stock for product 101, and if available, calculate its price with a 15% VIP discount."
)

print("Final Answer:\n", auto_response.text.strip())


# ==============================================================================
# PART 2: Manual Function Calling (Full Backend Control + FunctionResponse)
# ==============================================================================
print("\n=== PART 2: Manual Function Calling (2-Step Round Trip) ===")
user_prompt = "How many units of product 102 are left in stock?"

manual_config = types.GenerateContentConfig(
    tools=[get_product_stock],
    automatic_function_calling=types.AutomaticFunctionCallingConfig(disable=True),
    temperature=0.0,
)

# Turn 1: Ask Gemini -> Gemini returns a FunctionCall instead of text
turn1_res = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=user_prompt,
    config=manual_config,
)

call = turn1_res.function_calls[0]
print(f"Step 1 -> Gemini requested: {call.name}({call.args})")

# Step 2: Execute locally in Python (here you can check auth, log to DB, etc.)
db_output = get_product_stock(**call.args)
print(f"Step 2 -> Local DB returned: {db_output}")

# Step 3: Send the conversation + Gemini's FunctionCall + our FunctionResponse back to Gemini!
turn2_res = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=[
        types.Content(role="user", parts=[types.Part.from_text(text=user_prompt)]),
        turn1_res.candidates[0].content,  # Must include Gemini's exact FunctionCall turn!
        types.Content(
            role="user",
            parts=[
                types.Part.from_function_response(
                    name=call.name,
                    response=db_output,  # Must be a Python dict!
                )
            ],
        ),
    ],
    config=manual_config,
)

print("Step 3 -> Final Human Answer:", turn2_res.text.strip())