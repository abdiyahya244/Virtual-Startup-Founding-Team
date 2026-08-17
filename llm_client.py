import json
import os
import time
from abc import ABC, abstractmethod
from typing import Any, Literal

from dotenv import load_dotenv
from pydantic import BaseModel, ValidationError


VALID_AGENT_VALUES = ("CEO", "CTO", "CFO", "CMO")
VALID_ROUTE_VALUES = ("CEO", "CTO", "CFO", "CMO", "FINAL")
VALID_DECISION_VALUES = ("approve", "revise", "continue", "finalize")
DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


class FinalPlan(BaseModel):
    startup_name: str
    problem: str
    solution: str
    value_proposition: str
    target_customers: str
    mvp_features: str
    technology_architecture: str
    business_model: str
    marketing_strategy: str
    financial_considerations: str
    key_risks: str
    important_agent_critiques: str
    revisions_made: str
    unresolved_issues: str
    final_recommendation: Literal["GO", "REVISE", "NO-GO"]


class AgentResponse(BaseModel):
    agent: Literal["CEO", "CTO", "CFO", "CMO"]
    decision: Literal["approve", "revise", "continue", "finalize"]
    route_to: Literal["CEO", "CTO", "CFO", "CMO", "FINAL"]
    reason: str
    content: str
    feedback: str
    final_plan: FinalPlan | None = None


class LLMError(RuntimeError):
    pass


class LLMConfigurationError(LLMError):
    pass


class LLMClient(ABC):
    @abstractmethod
    def complete(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        """Return one validated agent response dictionary."""


class GeminiClient(LLMClient):
    def __init__(self, model: str | None = None, max_retries: int = 2) -> None:
        from google import genai

        load_dotenv()
        self.api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not self.api_key or is_placeholder_key(self.api_key):
            raise LLMConfigurationError("GEMINI_API_KEY is missing or still set to a placeholder value.")

        self.model = model or os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip() or DEFAULT_GEMINI_MODEL
        self.max_retries = max_retries
        self.client = genai.Client(api_key=self.api_key)

    def complete(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        from google.genai import types

        last_error: Exception | None = None
        for attempt in range(self.max_retries + 1):
            try:
                response = self.client.models.generate_content(
                    model=self.model,
                    contents=user_prompt,
                    config=types.GenerateContentConfig(
                        system_instruction=system_prompt,
                        response_mime_type="application/json",
                        response_schema=AgentResponse,
                        temperature=0.3,
                    ),
                )
                if not response.text:
                    raise LLMError("Gemini returned an empty response.")
                return AgentResponse.model_validate_json(response.text).model_dump()
            except (ValidationError, json.JSONDecodeError) as exc:
                raise LLMError(f"Gemini returned a malformed structured response: {exc}") from exc
            except Exception as exc:
                last_error = exc
                if attempt >= self.max_retries or not is_transient_error(exc):
                    raise LLMError(f"Gemini API request failed: {clean_error(exc)}") from exc
                time.sleep(1.5 * (attempt + 1))

        raise LLMError(f"Gemini API request failed: {clean_error(last_error)}")


class DemoLLMClient(LLMClient):
    """Deterministic mock client for tests and explicit demo mode only."""

    def complete(self, system_prompt: str, user_prompt: str) -> dict[str, Any]:
        agent = self._agent_from_prompt(system_prompt)
        revision_count = self._revision_count(user_prompt)

        if agent == "CEO":
            if "max revision limit" in user_prompt.lower() or "maximum agent turns" in user_prompt.lower():
                return self._response(
                    "CEO",
                    "finalize",
                    "FINAL",
                    "A safety limit was reached, so CEO is producing the best possible final synthesis.",
                    self._final_plan(),
                    "",
                )
            if (
                "CEO should tighten the initial beachhead market and positioning" in user_prompt
                and "Positioning revised by CEO" not in user_prompt
            ):
                return self._response(
                    "CEO",
                    "continue",
                    "CMO",
                    "CEO revised the strategy using CMO feedback and needs market approval.",
                    "Business Strategy: Positioning revised by CEO. Focus first on final-year university students who need internships within the next 3-6 months. The product should be positioned as an internship navigation assistant, not a broad job board.",
                    "CMO should review whether the revised beachhead market and positioning are specific enough.",
                )
            if all(field not in user_prompt for field in ['"technology_plan": ""', '"financial_plan": ""', '"marketing_plan": ""']):
                return self._response("CEO", "finalize", "FINAL", "The team has enough input.", self._final_plan(), "")
            return self._response(
                "CEO",
                "continue",
                "CTO",
                "Initial strategy is ready and needs technical feasibility review.",
                "Business Strategy: Serve university students who struggle to find relevant internships.",
                "CTO should design a lean MVP and avoid expensive architecture.",
            )

        if agent == "CTO":
            return self._response(
                "CTO",
                "continue",
                "CFO",
                "The technical plan is ready for cost review.",
                "Technology Plan: Build a Python web MVP with simple storage and controlled LLM calls.",
                "CFO should check whether the proposed stack is affordable.",
            )

        if agent == "CFO":
            if revision_count == 0:
                return self._response(
                    "CFO",
                    "revise",
                    "CTO",
                    "The first technical proposal may still rely too much on paid managed services.",
                    "Financial Plan Draft: Keep monthly tools under a small student-project budget.",
                    "CTO should revise toward cheaper local-first development and clearer cost controls.",
                )
            return self._response(
                "CFO",
                "approve",
                "CMO",
                "The revised MVP is financially realistic enough to test.",
                "Financial Plan: Use free tiers and manual data collection at first.",
                "CMO should validate audience, positioning, and acquisition channels.",
            )

        if agent == "CMO":
            if revision_count < 2:
                return self._response(
                    "CMO",
                    "revise",
                    "CEO",
                    "The strategy should be clearer about the first target customer segment.",
                    "Marketing Plan Draft: Start with final-year university students and career offices.",
                    "CEO should tighten the initial beachhead market and positioning.",
                )
            return self._response(
                "CMO",
                "approve",
                "CEO",
                "The positioning is now clear enough for a final plan.",
                "Marketing Plan: Launch through career centers, student societies, and employer partnerships.",
                "CEO can prepare the final decision.",
            )

        return self._response("CEO", "finalize", "FINAL", "Fallback finalization.", self._final_plan(), "")

    def _agent_from_prompt(self, prompt: str) -> str:
        for agent in VALID_AGENT_VALUES:
            if f"Agent name: {agent}" in prompt:
                return agent
        return "CEO"

    def _revision_count(self, prompt: str) -> int:
        marker = '"revision_count":'
        if marker not in prompt:
            return 0
        after = prompt.split(marker, 1)[1].strip()
        digits = ""
        for char in after:
            if char.isdigit():
                digits += char
            elif digits:
                break
        return int(digits or "0")

    def _response(self, agent: str, decision: str, route_to: str, reason: str, content: str, feedback: str) -> dict[str, Any]:
        return {
            "agent": agent,
            "decision": decision,
            "route_to": route_to,
            "reason": reason,
            "content": content,
            "feedback": feedback,
        }

    def _final_plan(self) -> str:
        return """Startup Name
InternPilot

Problem
Students waste time searching scattered internship sources.

Solution
A focused AI-assisted internship matching MVP.

Value Proposition
Students get clearer internship options and practical application guidance.

Target Customers
Final-year university students, then career offices and small employers.

MVP Features
Student profile, listings, matching score, explanations, and checklist.

Technology Architecture
Simple Python web app, relational data store, lightweight UI, and controlled LLM calls.

Business Model
Free student access initially; future paid employer postings or university dashboard.

Marketing Strategy
Career centers, student societies, LinkedIn groups, and pilot partnerships.

Financial Considerations
Use free tiers, avoid expensive infrastructure, and limit LLM usage.

Key Risks
Data quality, employer adoption, API costs, and crowded market.

Important Agent Critiques
CFO requested lower-cost architecture; CMO requested clearer positioning.

Revisions Made
CTO reduced cost assumptions and CEO tightened the beachhead audience.

Unresolved Issues
Real employer demand still needs validation.

Final Recommendation
GO"""


def build_llm_client() -> LLMClient:
    load_dotenv()
    provider = os.getenv("LLM_PROVIDER", "gemini").strip().lower()
    if provider in {"", "gemini"}:
        return GeminiClient()
    if provider == "demo":
        return DemoLLMClient()
    raise LLMConfigurationError(f"Unsupported LLM_PROVIDER: {provider}. Use 'gemini' or 'demo'.")


def is_placeholder_key(value: str) -> bool:
    lowered = value.lower()
    return "your_" in lowered or "placeholder" in lowered or lowered in {"changeme", "change_me"}


def is_transient_error(exc: Exception) -> bool:
    text = str(exc).lower()
    return any(marker in text for marker in ["timeout", "temporarily", "unavailable", "rate", "429", "500", "502", "503", "504"])


def clean_error(exc: Exception | None) -> str:
    if exc is None:
        return "Unknown error."
    text = str(exc)
    api_key = os.getenv("GEMINI_API_KEY", "")
    if api_key:
        text = text.replace(api_key, "[redacted]")
    return text
