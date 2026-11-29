from dotenv import load_dotenv
from google import genai
from google.genai import types

load_dotenv()
client = genai.Client(http_options=types.HttpOptions(api_version="v1beta"))

# A tricky refund policy logic problem with multiple conditions!
policy_problem = """
TechShop Refund Policy:
- Electronics can be returned within 14 days ONLY if unopened.
- Opened electronics can be returned within 7 days ONLY if defective, with a 15% restocking fee.
- Cables and accessories are non-returnable once opened.

Customer Case:
Priya bought a $200 Wireless Mechanical Keyboard (Electronics) 5 days ago.
She opened the box, discovered the spacebar key is broken (defective), and wants a refund.
Is she eligible, and if so, what exact dollar amount will she be refunded?
"""

# ==============================================================================
# APPROACH 1: Manual Chain-of-Thought (With thinking_budget=0)
# Great when you want fast speed AND an explicit "reasoning" audit trail in JSON!
# ==============================================================================
cot_prompt = f"""
{policy_problem}

Analyze this case step-by-step and reply ONLY with raw JSON using these exact keys:
1. "step_by_step_reasoning": Walk through each policy rule and math calculation briefly.
2. "eligible": true or false
3. "refund_amount_usd": number
"""

cot_response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=cot_prompt,
    config=types.GenerateContentConfig(
        temperature=0.0,
        thinking_config=types.ThinkingConfig(thinking_budget=0),  # Native thinking OFF
    ),
)

print("--- APPROACH 1: Manual CoT Inside JSON (Fast + Auditable) ---")
print(cot_response.text.strip())


# ==============================================================================
# APPROACH 2: Native Reasoning Model (Clean Goal Prompt + thinking_budget=1024)
# Notice: We do NOT write "think step by step"—we just state the clear goal!
# ==============================================================================
clean_goal_prompt = f"""
{policy_problem}

State clearly in 2 short sentences whether Priya is eligible and the exact refund amount.
"""

reasoning_response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=clean_goal_prompt,
    config=types.GenerateContentConfig(
        temperature=0.0,
        thinking_config=types.ThinkingConfig(
            thinking_budget=1024,    # Native internal reasoning ON!
            include_thoughts=False,  # Keep internal monologue out of final response.text
        ),
    ),
)

print("\n--- APPROACH 2: Native Reasoning Model (Clean Goal Prompt) ---")
print(reasoning_response.text.strip())
print(f"(Internal thinking tokens used silently: {reasoning_response.usage_metadata.thoughts_token_count})")