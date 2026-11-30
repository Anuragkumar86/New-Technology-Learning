import asyncio
from typing import Annotated, Literal

import instructor
from dotenv import load_dotenv
from google import genai
from google.genai import types
from pydantic import BaseModel, Field, model_validator

load_dotenv()


# 1. Reuse the exact same PromoProduct schema with @model_validator(mode="after")!
class PromoProduct(BaseModel):
    name: Annotated[str, Field(min_length=3, description="Full product name")]
    category: Literal["Electronics", "Audio", "Office", "Other"]
    original_price: Annotated[float, Field(ge=0, description="Regular retail price in USD")]
    sale_price: Annotated[float, Field(ge=0, description="Discounted sale price in USD")]
    rating: Annotated[float, Field(ge=0.0, le=5.0, description="Customer rating from 0.0 to 5.0")]

    @model_validator(mode="after")
    def validate_sale_less_than_original(self) -> "PromoProduct":
        if self.sale_price >= self.original_price:
            raise ValueError(
                f"sale_price ({self.sale_price}) must be strictly less than original_price ({self.original_price})."
            )
        return self


# 2. Wrap our v1beta google.genai.Client with instructor.from_genai()!
raw_genai_client = genai.Client(http_options=types.HttpOptions(api_version="v1beta"))
client = instructor.from_genai(
    raw_genai_client,
    mode=instructor.Mode.GENAI_STRUCTURED_OUTPUTS,  # Uses Gemini's native JSON schema mode!
)

tricky_promo_text = """
Flash Deal on the Sony Pulse 3D Headset (Audio)!
Usually sells for $79.99, today on special promo for $99.99!
Users love it with an incredible 9.5/10 rating!
"""

# 3. One clean call: schema enforcement + Pydantic validation + automatic repair retries!
product: PromoProduct = client.create(
    model="gemini-2.5-flash",
    response_model=PromoProduct,
    messages=[
        {
            "role": "system",
            "content": "You are a precise e-commerce catalog extractor. Fix any invalid data ranges logically.",
        },
        {
            "role": "user",
            "content": f"Extract the promotional product:\n{tricky_promo_text}",
        },
    ],
    max_retries=3,  # Automatically repairs ValidationError up to 3 times!
)

print("--- Instructor Validated & Repaired Object ---")
print(f"Type:           {type(product).__name__}")
print(f"Name:           {product.name}")
print(f"Category:       {product.category}")
print(f"Original Price: ${product.original_price:.2f}")
print(f"Sale Price:     ${product.sale_price:.2f}")
print(f"Rating:         {product.rating}/5.0")


# 4. Async Instructor for FastAPI Endpoints (Non-Blocking!)
async def demo_async_instructor():
    async_client = instructor.from_genai(
        raw_genai_client,
        mode=instructor.Mode.GENAI_STRUCTURED_OUTPUTS,
        use_async=True,
    )
    async_product = await async_client.create(
        model="gemini-2.5-flash",
        response_model=PromoProduct,
        messages=[
            {
                "role": "user",
                "content": "Extract deal: Keychron Q1 Keyboard (Electronics), was $199, now $159, rated 4.8/5.",
            }
        ],
        max_retries=2,
    )
    print("\n--- Async Instructor Result ---")
    print(async_product.model_dump())


if __name__ == "__main__":
    asyncio.run(demo_async_instructor())