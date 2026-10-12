"""
Astrix AI - Self-Correction Fine-Tuning Dataset Collector & Exporter

Logs successful (Attempt X -> Attempt Y) self-correction pairs into JSONL format
and exports them for fine-tuning local open-source LLMs (Qwen 2.5 Coder, Llama 3, DeepSeek Coder)
in Alpaca, ShareGPT, or Hugging Face dataset formats.
"""

import json
import os
import time
from typing import Dict, Any, List, Optional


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

    def get_statistics(self) -> Dict[str, Any]:
        """
        Calculates dataset metrics: total samples, distribution by language, etc.
        """
        if not os.path.exists(self.dataset_path):
            return {"total_samples": 0, "languages": {}, "file_size_kb": 0}

        total = 0
        lang_counts: Dict[str, int] = {}
        with open(self.dataset_path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    data = json.loads(line)
                    total += 1
                    lang = data.get("language", "unknown")
                    lang_counts[lang] = lang_counts.get(lang, 0) + 1
                except Exception:
                    pass

        size_kb = os.path.getsize(self.dataset_path) / 1024
        return {
            "total_samples": total,
            "languages": lang_counts,
            "file_size_kb": round(size_kb, 2)
        }

    def export_dataset(self, output_path: str, export_format: str = "alpaca") -> int:
        """
        Exports the collected dataset to Alpaca, ShareGPT, or Hugging Face JSON format.
        Returns the number of exported items.
        """
        if not os.path.exists(self.dataset_path):
            return 0

        exported: List[Dict[str, Any]] = []
        with open(self.dataset_path, "r", encoding="utf-8") as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    entry = json.loads(line)
                    if export_format == "alpaca":
                        exported.append({
                            "instruction": "Fix the provided code based on the compiler diagnostic errors so that it compiles with 0 errors.",
                            "input": f"Language: {entry.get('language')}\nCompiler Log:\n{entry.get('error_diagnostics')}",
                            "output": entry["messages"][2]["content"]
                        })
                    elif export_format == "sharegpt":
                        exported.append({
                            "conversations": [
                                {
                                    "from": "human",
                                    "value": f"Fix compilation errors:\n{entry.get('error_diagnostics')}"
                                },
                                {
                                    "from": "gpt",
                                    "value": entry["messages"][2]["content"]
                                }
                            ]
                        })
                    else:  # raw / huggingface jsonl
                        exported.append(entry)
                except Exception:
                    pass

        with open(output_path, "w", encoding="utf-8") as out:
            if export_format in ("alpaca", "sharegpt"):
                json.dump(exported, out, indent=2, ensure_ascii=False)
            else:
                for item in exported:
                    out.write(json.dumps(item, ensure_ascii=False) + "\n")

        return len(exported)
