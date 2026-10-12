"""
Astrix AI - Self-Correction Fine-Tuning Dataset Collector

Logs successful (Attempt X -> Attempt Y) self-correction pairs into JSONL format
for fine-tuning local open-source LLMs (qwen2.5-coder, llama3, codellama).
"""

import json
import os
import time
from typing import Dict, Any, Optional


class AstrixDatasetCollector:
    """
    Collects self-correction dataset samples for LLM fine-tuning.
    """

    def __init__(self, dataset_path: str = "astrix_dataset.jsonl"):
        self.dataset_path = dataset_path

    def log_correction_sample(
        self,
        language: str,
        user_prompt: str,
        error_log: str,
        attempt: int,
        corrected_code: str
    ) -> bool:
        """
        Appends a fine-tuning sample in OpenAI / Alpaca JSONL format.
        """
        try:
            sample = {
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "language": language,
                "user_prompt": user_prompt,
                "error_diagnostics": error_log,
                "attempt_number": attempt,
                "messages": [
                    {
                        "role": "system",
                        "content": "You are Astrix AI code corrector. Correct the code according to compiler diagnostic errors."
                    },
                    {
                        "role": "user",
                        "content": f"Compiler Error Log:\n{error_log}\n\nFix the code."
                    },
                    {
                        "role": "assistant",
                        "content": corrected_code
                    }
                ]
            }

            with open(self.dataset_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(sample, ensure_ascii=False) + "\n")
            return True
        except Exception:
            return False
