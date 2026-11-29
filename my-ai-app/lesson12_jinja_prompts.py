from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types
from jinja2 import Environment, FileSystemLoader, StrictUndefined

load_dotenv()
client = genai.Client(http_options=types.HttpOptions(api_version="v1beta"))

# 1. Configure Jinja2 Environment ONCE at startup
PROMPTS_DIR = Path(__file__).parent / "prompts"

jinja_env = Environment(
    loader=FileSystemLoader(PROMPTS_DIR),
    autoescape=False,           # False because we are generating plain text/XML prompts, NOT HTML web pages!
    trim_blocks=True,           # Removes extra newline after {% ... %} tags
    lstrip_blocks=True,         # Strips leading spaces before {% ... %} tags
    undefined=StrictUndefined,  # CRITICAL: Raises an immediate error if you forget to pass a variable!
)


def render_prompt(template_name: str, **context) -> str:
    """Loads a .j2 file from prompts/ and renders it with the provided variables."""
    template = jinja_env.get_template(template_name)
    return template.render(**context).strip()


# 2. Sample data (in your Shop API, this comes straight from SQLAlchemy ProductDB rows!)
db_products = [
    {"id": 1, "name": "Wireless Mechanical Keyboard", "price": 89.00, "stock": 14},
    {"id": 2, "name": "USB-C Fast Charging Cable", "price": 19.00, "stock": 0},
]

# 3. Render both System and User prompts dynamically from .j2 templates!
system_prompt = render_prompt(
    "support_system.j2",
    store_name2="TechShop",
    max_sentences=2,
    is_vip_customer=False,  # Toggle this to False to see the prompt rule change automatically!
)

user_prompt = render_prompt(
    "support_user.j2",
    products=db_products,
    customer_question="Is the keyboard in stock, and how much will shipping cost me?",
)

print("=== RENDERED SYSTEM PROMPT ===")
print(system_prompt)
print("\n=== RENDERED USER PROMPT ===")
print(user_prompt)

# 4. Send the rendered prompts to Google Gemini
response = client.models.generate_content(
    model="gemini-2.5-flash",
    contents=user_prompt,
    config=types.GenerateContentConfig(
        system_instruction=system_prompt,
        temperature=0.0,
        thinking_config=types.ThinkingConfig(thinking_budget=0),
    ),
)

print("\n=== GEMINI RESPONSE ===")
print(response.text.strip())