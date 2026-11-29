from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import types
from jinja2 import Environment, FileSystemLoader, StrictUndefined

load_dotenv()
client = genai.Client(http_options=types.HttpOptions(api_version="v1beta"))

PROMPTS_DIR = Path(__file__).parent / "prompts"
jinja_env = Environment(
    loader=FileSystemLoader(PROMPTS_DIR),
    autoescape=False,
    trim_blocks=True,
    lstrip_blocks=True,
    undefined=StrictUndefined,
)


# 1. Bundle Prompt Template + Model Config Together as an Immutable Version!
@dataclass(frozen=True)
class PromptSpec:
    version_id: str
    template_path: str
    model: str
    temperature: float
    thinking_budget: int


# 2. Central Prompt Registry (Single source of truth for all versions)
PROMPT_REGISTRY: dict[str, PromptSpec] = {
    "triage:v1": PromptSpec(
        version_id="triage:v1",
        template_path="ticket_triage/v1.j2",
        model="gemini-2.5-flash",
        temperature=0.0,
        thinking_budget=0,
    ),
    "triage:v2": PromptSpec(
        version_id="triage:v2",
        template_path="ticket_triage/v2.j2",
        model="gemini-2.5-flash",
        temperature=0.0,
        thinking_budget=0,
    ),
}


def run_versioned_prompt(version_key: str, **variables) -> dict:
    """Executes a specific prompt version and returns output + observability metadata."""
    spec = PROMPT_REGISTRY[version_key]
    template = jinja_env.get_template(spec.template_path)
    rendered_prompt = template.render(**variables).strip()

    response = client.models.generate_content(
        model=spec.model,
        contents=rendered_prompt,
        config=types.GenerateContentConfig(
            temperature=spec.temperature,
            thinking_config=types.ThinkingConfig(thinking_budget=spec.thinking_budget),
        ),
    )

    # Always return 'prompt_version' so your FastAPI endpoint can log/store it!
    return {
        "prompt_version": spec.version_id,
        "model": spec.model,
        "tokens_used": response.usage_metadata.total_token_count,
        "output": response.text.strip(),
    }


# 3. Compare v1 vs. v2 on the exact same customer message before promoting v2!
if __name__ == "__main__":
    sample_ticket = "My credit card was charged twice for Order #9912 and I need this fixed urgently!"

    print("--- Running Production Baseline (triage:v1) ---")
    res_v1 = run_versioned_prompt("triage:v1", customer_message=sample_ticket)
    print(res_v1)

    print("\n--- Running Candidate Upgrade (triage:v2) ---")
    res_v2 = run_versioned_prompt("triage:v2", customer_message=sample_ticket)
    print(res_v2)