"""OpenAI API client wrapper with retry logic and structured outputs."""

from typing import TypeVar, Type
from pydantic import BaseModel
from openai import OpenAI
from openai import RateLimitError, APIConnectionError, APIError
from tenacity import (
    retry,
    stop_after_attempt,
    wait_exponential,
    retry_if_exception_type,
)

from models import AppConfig

T = TypeVar("T", bound=BaseModel)

# Load configuration
config = AppConfig()


def _get_client() -> OpenAI:
    """Get OpenAI client instance."""
    return OpenAI(api_key=config.openai_api_key)


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=4),
    retry=retry_if_exception_type(
        (RateLimitError, APIConnectionError, APIError)
    ),
    reraise=True,
)
def call_openai(
    prompt: str,
    system_prompt: str,
    response_format: dict | None = None,
    temperature: float = 0.7,
    max_tokens: int = 2000,
) -> str:
    """
    Call OpenAI API with retry logic for text generation.
    
    Args:
        prompt: User prompt
        system_prompt: System prompt
        response_format: Optional response format dict (for JSON mode)
        temperature: Sampling temperature (default: 0.7)
        max_tokens: Maximum tokens to generate (default: 2000)
        
    Returns:
        Generated text response
        
    Raises:
        APIError: If API call fails after retries
    """
    client = _get_client()

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": prompt},
    ]

    kwargs = {
        "model": config.model,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    if response_format:
        kwargs["response_format"] = response_format

    response = client.chat.completions.create(**kwargs)

    content = response.choices[0].message.content
    if content is None:
        raise ValueError("Empty response from OpenAI API")

    return content


@retry(
    stop=stop_after_attempt(3),
    wait=wait_exponential(multiplier=1, min=1, max=4),
    retry=retry_if_exception_type(
        (RateLimitError, APIConnectionError, APIError)
    ),
    reraise=True,
)
def call_openai_structured(
    prompt: str,
    system_prompt: str,
    response_model: Type[T],
    temperature: float = 0.3,
) -> T:
    """
    Call OpenAI API with structured outputs using Pydantic models.

    Uses JSON mode for gpt-3.5-turbo compatibility and validates
    response against the Pydantic model schema.
    """
    import json
    
    client = _get_client()
    
    # Build explicit field requirements from model
    fields_info = []
    for field_name, field_info in response_model.model_fields.items():
        field_type = field_info.annotation
        type_hint = "string"
        if field_type == int:
            type_hint = "integer"
        elif field_type == bool:
            type_hint = "boolean"
        elif (
            hasattr(field_type, "__origin__")
            and field_type.__origin__ == list
        ):
            type_hint = "array of strings"
        fields_info.append(f'  "{field_name}": <{type_hint}>')
    
    fields_str = ",\n".join(fields_info)
    
    # Enhance prompt with explicit field requirements
    enhanced_prompt = f"""{prompt}

CRITICAL: Return a JSON object with EXACTLY these fields at the top level:
{{
{fields_str}
}}

Do NOT nest these fields inside another object. \
Return the flat JSON object only."""

    enhanced_system_prompt = (
        system_prompt + "\n\nYou MUST respond with valid JSON only."
    )

    messages = [
        {"role": "system", "content": enhanced_system_prompt},
        {"role": "user", "content": enhanced_prompt},
    ]
    
    response = client.chat.completions.create(
        model=config.model,
        messages=messages,
        response_format={"type": "json_object"},
        temperature=temperature,
    )
    
    content = response.choices[0].message.content
    if content is None:
        raise ValueError("Empty response from OpenAI API")
    
    # Parse JSON
    json_data = json.loads(content)
    
    # Handle case where LLM wraps response in an outer object
    if len(json_data) == 1:
        key = list(json_data.keys())[0]
        # Check if the single key contains our expected fields
        if isinstance(json_data[key], dict):
            inner = json_data[key]
            # Check if inner has more of our expected fields
            expected_fields = set(response_model.model_fields.keys())
            if len(set(inner.keys()) & expected_fields) > len(set(json_data.keys()) & expected_fields):
                json_data = inner
    
    # Clamp score fields to valid ranges (1-5) to handle LLM returning 0
    for field_name, field_info in response_model.model_fields.items():
        if field_name in json_data and "score" in field_name.lower():
            value = json_data[field_name]
            if isinstance(value, (int, float)):
                # Clamp to 1-5 range
                json_data[field_name] = max(1, min(5, int(value)))
    
    # Validate against Pydantic model
    try:
        parsed_response = response_model.model_validate(json_data)
        return parsed_response
    except Exception as e:
        # Provide debug info on failure
        raise ValueError(
            f"Validation failed: {e}\n"
            f"Expected fields: {list(response_model.model_fields.keys())}\n"
            f"Received fields: {list(json_data.keys())}"
        ) from e

