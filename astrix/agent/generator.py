"""
Astrix AI - Layer 1 Generator Component

Handles generation requests, string cleaning, and robust JSON schema extraction
from LLM responses.
"""

from dataclasses import dataclass
import json
import re
import logging
from typing import Dict, Any, Optional
from astrix.agent.llm_provider import BaseLLMProvider
from astrix.agent.prompt import ASTRIX_SYSTEM_PROMPT, build_initial_prompt, build_self_correction_prompt

logger = logging.getLogger("Astrix.Generator")


@dataclass
class AstrixGeneratedCode:
    file_name: str
    language: str
    code: str
    raw_response: str
    estimated_tokens: int = 0


class AstrixCodeGenerator:
    """
    Agent Layer class responsible for managing LLM interactions and JSON extraction.
    """

    def __init__(self, provider: BaseLLMProvider):
        self.provider = provider

    def generate_initial(self, user_request: str, target_language: str) -> AstrixGeneratedCode:
        prompt = build_initial_prompt(user_request, target_language)
        raw_response = self.provider.generate(ASTRIX_SYSTEM_PROMPT, prompt)
        return self._parse_json_response(raw_response)

    def generate_corrected(self, error_log: str, attempt: int) -> AstrixGeneratedCode:
        prompt = build_self_correction_prompt(error_log, attempt)
        raw_response = self.provider.generate(ASTRIX_SYSTEM_PROMPT, prompt)
        return self._parse_json_response(raw_response)

    def _parse_json_response(self, raw_response: str) -> AstrixGeneratedCode:
        """
        Parses raw text into AstrixGeneratedCode structure.
        Strips markdown code block wrappers (```json ... ```) if present
        and extracts the JSON object using regex.
        """
        cleaned = raw_response.strip()
        
        # Remove markdown fences if present
        if "```" in cleaned:
            match = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", cleaned, re.DOTALL)
            if match:
                cleaned = match.group(1)
            else:
                cleaned = re.sub(r"^```[a-zA-Z]*\n?", "", cleaned)
                cleaned = re.sub(r"\n?```$", "", cleaned).strip()

        # Extract outermost JSON object {...}
        json_match = re.search(r"(\{.*\})", cleaned, re.DOTALL)
        if json_match:
            cleaned = json_match.group(1)

        try:
            data = json.loads(cleaned)
            file_name = data.get("file_name", "output.txt")
            language = data.get("language", "generic").lower()
            code = data.get("code", "")
        except json.JSONDecodeError as e:
            logger.warning(f"Standard json.loads failed ({e}). Attempting resilient regex extraction...")
            file_name_match = re.search(r'"file_name"\s*:\s*"([^"]+)"', cleaned)
            lang_match = re.search(r'"language"\s*:\s*"([^"]+)"', cleaned)
            
            code_match = re.search(r'"code"\s*:\s*[@`"]*\s*\n?(.*?)\n?[`"]*\s*\}', cleaned, re.DOTALL)
            if not code_match:
                code_match = re.search(r'"code"\s*:\s*[@`"]*\s*\n?(.*)', cleaned, re.DOTALL)
            
            if code_match:
                file_name = file_name_match.group(1) if file_name_match else "output.txt"
                language = lang_match.group(1).lower() if lang_match else "generic"
                code_str = code_match.group(1).strip()
                code_str = re.sub(r'[\s`"]*\}$', '', code_str).strip()
                if code_str.startswith('`') or code_str.startswith('"'):
                    code_str = code_str[1:]
                code = code_str
            else:
                logger.error(f"Failed to parse LLM JSON response: {e}\nRaw output:\n{raw_response}")
                raise ValueError(
                    f"Astrix JSON Parse Error: LLM violated strictly typed JSON schema. Detail: {e}"
                )

        # Estimate token usage roughly (1 token ~ 4 chars)
        estimated_tokens = len(raw_response) // 4

        return AstrixGeneratedCode(
            file_name=file_name,
            language=language,
            code=code,
            raw_response=raw_response,
            estimated_tokens=estimated_tokens
        )
