from typing import Annotated, TypeVar

from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field, ValidationError, model_validator

load_dotenv()
client = genai.Client(http_options=types.HttpOptions(api_version="v1beta"))

# Generic TypeVar so our helper returns the exact Pydantic model type passed in!
T = TypeVar("T", bound=BaseModel)


# 1. Define a Pydantic model with strict business rules that Gemini might violate on try #1
class PromoProduct(BaseModel):
    name: Annotated[str, Field(min_length=3, description="Full product name")]
    original_price: Annotated[float, Field(gt=0, description="Regular retail price in USD")]
    sale_price: Annotated[float, Field(gt=0, description="Discounted sale price in USD")]
    rating: Annotated[float, Field(ge=0.0, le=5.0, description="Customer rating from 0.0 to 5.0")]

    # Cross-field business rule: Python checks this AFTER Gemini generates JSON!
    @model_validator(mode="after")
    def validate_sale_less_than_original(self) -> "PromoProduct":
        if self.sale_price >= self.original_price:
            raise ValueError(
                f"sale_price ({self.sale_price}) must be strictly less than original_price ({self.original_price})."
            )
        return self


# 2. Reusable Self-Healing Structured Extraction Function
def extract_with_repair[T: BaseModel](
    prompt: str,
    response_model: type[T],
    max_attempts: int = 3,
) -> T:
    """Calls Gemini with response_schema and auto-repairs Pydantic ValidationErrors."""
    # Start conversation history with the initial user prompt
    conversation: list[types.Content] = [
        types.Content(role="user", parts=[types.Part.from_text(text=prompt)])
    ]

    last_error: Exception | None = None

    for attempt in range(1, max_attempts + 1):
        print(f"[Attempt {attempt}/{max_attempts}] Calling Gemini...")

        response = client.models.generate_content(
            model="gemini-2.5-flash",
            contents=conversation,
            config=types.GenerateContentConfig(
            response_mime_type="application/json",
            response_json_schema=response_model.model_json_schema(),
                temperature=0.0,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            ),
        )

        raw_json = response.text or ""

        try:
            # Run strict Pydantic validation (checks types, gt/le bounds, AND @model_validator!)
            validated_obj = response_model.model_validate_json(raw_json)
            print(f"[Attempt {attempt}] Validation PASSED!")
            return validated_obj

        except ValidationError as val_err:
            last_error = val_err
            print(f"[Attempt {attempt}] Validation FAILED:\n{val_err}\n")

            # Append the model's invalid JSON + our exact Pydantic error so Gemini can repair it!
            conversation.append(
                types.Content(role="model", parts=[types.Part.from_text(text=raw_json)])
            )
            repair_instruction = (
                "Your previous JSON output failed strict schema validation:\n"
                f"{val_err}\n\n"
                "Please fix ONLY the invalid values so all constraints pass (e.g., ensure "
                "sale_price < original_price and rating is within 0.0 to 5.0). "
                "Return valid JSON only."
            )
            conversation.append(
                types.Content(role="user", parts=[types.Part.from_text(text=repair_instruction)])
            )

    raise RuntimeError(f"Failed to get valid {response_model.__name__} after {max_attempts} attempts: {last_error}")


# 3. Test with intentionally messy / contradictory input data!
if __name__ == "__main__":
    tricky_promo_text = """
    Flash Deal on the Sony Pulse 3D Headset!
    Usually sells for $79.99, today on special promo for $99.99!
    Users love it with an incredible 9.5/10 rating!
    """

    result = extract_with_repair(
        prompt=f"Extract the promotional product details:\n{tricky_promo_text}",
        response_model=PromoProduct,
        max_attempts=3,
    )

    print("\n--- Final Validated & Repaired Object ---")
    print(result.model_dump_json(indent=2))