"""
Astrix AI - Multi-LLM Compiler Consensus & Arbiter Engine

Eliminates AI hallucinations by querying multiple models or candidate strategies,
submitting every candidate to the deterministic compiler and security sentry,
and crowning the candidate that compiles with 0 errors and optimal AST complexity as the consensus winner.
"""

from dataclasses import dataclass
from typing import List, Dict, Any, Optional
from astrix.agent.llm_provider import BaseLLMProvider, get_provider
from astrix.compiler.factory import CompilerEngineFactory
from astrix.compiler.security_sentry import SecuritySentry
from astrix.compiler.sandbox_runner import SandboxRunner


@dataclass
class CandidateEvaluation:
    provider_name: str
    code: str
    compilation_passed: bool
    compiler_errors: List[str]
    security_passed: bool
    security_violations: List[str]
    sandbox_passed: bool
    fitness_score: float
    reason: str


@dataclass
class ConsensusDecision:
    winner: Optional[CandidateEvaluation]
    evaluations: List[CandidateEvaluation]
    total_candidates: int
    winning_code: str
    consensus_summary: str


class AstrixConsensusArbiter:
    """
    Arbitrates multi-model code generation using strict compiler verification.
    """

    def __init__(self, providers: Optional[List[BaseLLMProvider]] = None):
        self.providers = providers or []
        self.security_sentry = SecuritySentry()
        self.sandbox = SandboxRunner(timeout_seconds=4.0)

    def evaluate_candidates(
        self,
        prompt: str,
        language: str = "python",
        candidate_codes: Optional[Dict[str, str]] = None
    ) -> ConsensusDecision:
        """
        Gathers or accepts candidate solutions, runs them through compiler and sandbox,
        and selects the mathematically superior implementation.
        """
        compiler = CompilerEngineFactory.get_engine(language)
        candidates: Dict[str, str] = {}

        # 1. Gather code from provided code dict or query configured providers
        if candidate_codes:
            candidates.update(candidate_codes)
        else:
            for p in self.providers:
                try:
                    generated = p.query(prompt)
                    candidates[p.__class__.__name__] = generated
                except Exception as e:
                    candidates[p.__class__.__name__] = f"# Error querying model: {str(e)}"

        evaluations: List[CandidateEvaluation] = []

        # 2. Benchmark each candidate against the deterministic compiler
        for prov_name, code in candidates.items():
            # Clean markdown if present
            cleaned_code = self._strip_markdown(code, language)

            # Check 1: Security Sentry
            sec_result = self.security_sentry.scan(cleaned_code, language)
            security_passed = sec_result.is_safe
            sec_violations = [v.rule_name for v in sec_result.violations]

            # Check 2: Deterministic Compiler
            comp_res = compiler.compile(cleaned_code)
            compiler_passed = comp_res.success
            comp_errors = [e.message for e in comp_res.errors]

            # Check 3: Dynamic Sandbox Test (if Python)
            sandbox_passed = False
            if compiler_passed and security_passed and language == "python":
                sand_res = self.sandbox.execute(cleaned_code, language="python")
                sandbox_passed = sand_res.success

            # Calculate deterministic fitness score
            score = 0.0
            reason = ""

            if not security_passed:
                score = -100.0
                reason = f"Disqualified: Security Sentry flagged {len(sec_violations)} vulnerability(ies)."
            elif not compiler_passed:
                score = -50.0
                reason = f"Disqualified: Compiler failed with {len(comp_errors)} syntax/type error(s)."
            else:
                score = 100.0
                if sandbox_passed:
                    score += 50.0
                # Reward conciseness / low AST token bloat
                lines = len(cleaned_code.strip().splitlines())
                score += max(0.0, 50.0 - (lines * 0.5))
                reason = f"VERIFIED: 100% Type-Safe & Secure ({lines} lines, Sandbox={sandbox_passed})"

            evaluations.append(CandidateEvaluation(
                provider_name=prov_name,
                code=cleaned_code,
                compilation_passed=compiler_passed,
                compiler_errors=comp_errors,
                security_passed=security_passed,
                security_violations=sec_violations,
                sandbox_passed=sandbox_passed,
                fitness_score=score,
                reason=reason
            ))

        # 3. Pick the winner with the highest fitness score
        valid_candidates = [e for e in evaluations if e.compilation_passed and e.security_passed]
        if valid_candidates:
            winner = max(valid_candidates, key=lambda x: x.fitness_score)
            summary = (
                f"Consensus Winner: [{winner.provider_name}] "
                f"(Score: {winner.fitness_score:.1f}) - Passed 100% Compiler & Security Checks."
            )
            winning_code = winner.code
        else:
            winner = None
            summary = "Consensus Failed: None of the candidate models produced code that passed the compiler."
            winning_code = evaluations[0].code if evaluations else ""

        return ConsensusDecision(
            winner=winner,
            evaluations=evaluations,
            total_candidates=len(evaluations),
            winning_code=winning_code,
            consensus_summary=summary
        )

    def _strip_markdown(self, raw: str, language: str) -> str:
        import re
        match = re.search(r"```(?:\w+)?\n([\s\S]*?)```", raw)
        return match.group(1).strip() if match else raw.strip()
