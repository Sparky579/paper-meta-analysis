from openai import OpenAI
import json
from typing import Dict, Any, Optional
from .config import API_KEY, MODEL_NAME

class LLMClient:
    def __init__(self):
        self.client = OpenAI(api_key=API_KEY)
        self.model = MODEL_NAME

    def chat_complete(self, system_prompt: str, user_prompt: str, temperature: float = 1.0) -> str:
        """
        Standard chat completion.
        """
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            # temperature=temperature # Not supported by gpt-5-mini
        )
        return response.choices[0].message.content

    def chat_complete_json(self, system_prompt: str, user_prompt: str, temperature: float = 1.0) -> Dict[str, Any]:
        """
        Chat completion that enforces JSON output.
        """
        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt + "\n\nIMPORTANT: Output ONLY valid JSON."},
                {"role": "user", "content": user_prompt}
            ],
            # temperature=temperature, # Not supported by gpt-5-mini
            response_format={"type": "json_object"}
        )
        content = response.choices[0].message.content
        try:
            return json.loads(content)
        except json.JSONDecodeError:
            # Fallback or error handling
            print(f"Error decoding JSON from LLM response: {content}")
            return {}
