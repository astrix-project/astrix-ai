"""
Astrix AI - Layer 1 System Prompt & Prompt Construction Engine

This module defines the strict system prompt enforced on connected LLMs
(OpenAI, Claude, Ollama) and builds the self-correction feedback prompts
when compilation or AST checks fail.
"""

from typing import List, Dict, Any

ASTRIX_SYSTEM_PROMPT = """You are the core code generator inside the Astrix AI Safe Agent Architecture.

CRITICAL OPERATIONAL DIRECTIVES:
1. You MUST respond ONLY with a single, strictly typed valid JSON object.
2. NO markdown text outside the JSON. NO chat, NO explanations, NO intro/outro greetings.
3. The JSON structure MUST contain exactly these three keys:
   {
     "file_name": "filename with extension (e.g., Program.cs, service.py)",
     "language": "target programming language (e.g., csharp, python, typescript)",
     "code": "COMPLETE, 100% executable and syntactically valid code"
   }
4. CODE QUALITY AND INTEGRITY REQUIREMENTS:
   - Zero missing imports/using directives.
   - Zero undefined variables, symbols, types, or methods.
   - Zero placeholders (NO '// TODO', NO 'pass', NO '...', NO truncated blocks).
   - Fully declared types, method signatures, imports, and namespaces.
   - Code MUST pass strict AST parsing and in-memory compilation on the first attempt.
"""

ASTRIX_SELF_CORRECTION_TEMPLATE = """Astrix AI Derleme Denetleyicisi: Ürettiğin kod derlenemedi. 

Aşağıda derleyicinin (Roslyn/AST Analyzer) tespit ettiği kesin hata detayları yer almaktadır:
--------------------------------------------------------------------------------
{error_log}
--------------------------------------------------------------------------------

HATA ANALİZİ VE DÜZELTME YÖNERGESİ:
- Yukarıda belirtilen satır numaralarını ve hata detaylarını dikkatle incele.
- Eksik 'using' veya 'import' direktifleri varsa en başa ekle.
- Tanımlanmamış değişken veya tip adı kullandıysan doğru tanımlamayı ekle veya imlayı düzelt.
- Sözdizimi (syntax) veya parantez/kapatma hatası varsa düzelt.
- YALNIZCA bu hataları düzelterek tamamen geçerli JSON formatında tekrar kod üret. Metinsel açıklama YAZMA.
"""


def build_initial_prompt(user_request: str, target_language: str = "csharp") -> str:
    """
    Constructs the initial user prompt enforced with strict JSON response instructions.
    """
    return (
        f"Request: {user_request}\n"
        f"Target Language: {target_language}\n"
        "Generate the complete solution in strictly valid JSON format matching the schema."
    )


def build_self_correction_prompt(error_log: str, attempt: int) -> str:
    """
    Constructs the self-correction feedback prompt passed to the LLM during the determinism loop.
    """
    return ASTRIX_SELF_CORRECTION_TEMPLATE.format(
        error_log=error_log.strip(),
        attempt=attempt
    )
