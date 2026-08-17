import json
import os
from pathlib import Path
from typing import Any, Callable

from llm_client import LLMClient
from state import StartupState, VALID_AGENTS, VALID_DECISIONS, VALID_ROUTES


AGENT_FILES = {
    "CEO": "ceo.md",
    "CTO": "cto.md",
    "CFO": "cfo.md",
    "CMO": "cmo.md",
}

FINAL_PLAN_FIELDS = [
    ("startup_name", "Startup Name"),
    ("problem", "Problem"),
    ("solution", "Solution"),
    ("value_proposition", "Value Proposition"),
    ("target_customers", "Target Customers"),
    ("mvp_features", "MVP Features"),
    ("technology_architecture", "Technology Architecture"),
    ("business_model", "Business Model"),
    ("marketing_strategy", "Marketing Strategy"),
    ("financial_considerations", "Financial Considerations"),
    ("key_risks", "Key Risks"),
    ("important_agent_critiques", "Important Agent Critiques"),
    ("revisions_made", "Revisions Made"),
    ("unresolved_issues", "Unresolved Issues"),
    ("final_recommendation", "Final Recommendation"),
]

VALID_FINAL_RECOMMENDATIONS = {"GO", "REVISE", "NO-GO"}


class OrchestrationError(Exception):
    pass


class StartupOrchestrator:
    def __init__(self, llm_client: LLMClient, agent_dir: str | Path = "agents") -> None:
        self.llm_client = llm_client
        self.agent_dir = Path(agent_dir)
        self.agent_prompts = self._load_agent_prompts()
        self.debug = os.getenv("DEBUG", "false").lower() == "true"

    def run(
        self,
        startup_idea: str,
        max_revisions: int = 3,
        max_agent_turns: int = 15,
        verbose: bool = True,
        event_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> StartupState:
        state = StartupState(
            startup_idea=startup_idea,
            max_revisions=max_revisions,
            max_agent_turns=max_agent_turns,
        )
        self._emit(event_callback, {"type": "start", "message": f"Startup idea: {startup_idea}"})
        if verbose:
            print(f"\n[START] Startup idea: {startup_idea}\n")

        while state.status == "running":
            if state.revision_count >= state.max_revisions:
                self._force_final_ceo_review(state, "Max revisions reached.", verbose, event_callback)
                break
            if state.agent_turn_count >= state.max_agent_turns:
                self._force_final_ceo_review(state, "Maximum agent turns reached.", verbose, event_callback)
                break

            current_agent = state.current_agent
            self._emit(event_callback, {"type": "thinking", "agent": current_agent, "message": "Thinking with shared state"})
            if verbose:
                print(f"[Turn {state.agent_turn_count + 1}] [{current_agent}] analyzing...")

            response = self.call_agent(current_agent, state)
            self.apply_agent_response(state, response)
            self._emit(event_callback, {"type": "agent_response", "response": response})
            if verbose:
                self._print_response(state, response)

            if response["route_to"] == "FINAL" or response["decision"] == "finalize":
                state.status = "final"
                state.final_business_plan = response["content"]
                state.final_plan = response.get("final_plan")
                break

            previous_agent = current_agent
            state.current_agent = response["route_to"]
            self._record_route(state, previous_agent, state.current_agent, response)
            self._emit(event_callback, {"type": "route", "from": previous_agent, "to": state.current_agent})
            if verbose:
                print(f"[ROUTER] {previous_agent} -> {state.current_agent}\n")

        return state

    def call_agent(self, agent: str, state: StartupState) -> dict[str, Any]:
        if agent not in VALID_AGENTS:
            raise OrchestrationError(f"Unknown agent: {agent}")

        system_prompt = self.agent_prompts[agent]
        user_prompt = self._build_user_prompt(state)
        response = self._complete_and_validate(agent, state, system_prompt, user_prompt)
        if response["route_to"] == agent:
            correction_prompt = self._build_user_prompt(
                state,
                self._correction_instruction(agent, response, "Agents may not normally route to themselves."),
            )
            try:
                response = self._complete_and_validate(agent, state, system_prompt, correction_prompt)
            except OrchestrationError:
                response = self._safe_self_route_response(agent, response)
            if response["route_to"] == agent:
                response = self._safe_self_route_response(agent, response)
        self._validate_final_response(response)
        return response

    def parse_agent_response(self, raw_response: dict[str, Any] | str) -> dict[str, Any]:
        if isinstance(raw_response, dict):
            parsed = dict(raw_response)
        else:
            cleaned = raw_response.strip()
            if cleaned.startswith("```"):
                cleaned = cleaned.strip("`")
                cleaned = cleaned.removeprefix("json").strip()
            try:
                parsed = json.loads(cleaned)
            except json.JSONDecodeError as exc:
                raise OrchestrationError("Agent returned invalid JSON.") from exc

        required = {"agent", "decision", "route_to", "reason", "content", "feedback"}
        missing = required - set(parsed)
        if missing:
            raise OrchestrationError(f"Agent response is missing fields: {sorted(missing)}")

        parsed["agent"] = str(parsed["agent"]).upper()
        parsed["decision"] = str(parsed["decision"]).lower()
        parsed["route_to"] = str(parsed["route_to"]).upper()
        parsed["reason"] = self._stringify_field(parsed["reason"])
        parsed["content"] = self._stringify_field(parsed["content"])
        parsed["feedback"] = self._stringify_field(parsed["feedback"])

        if parsed["agent"] not in VALID_AGENTS:
            raise OrchestrationError(f"Invalid agent name: {parsed['agent']}")
        if parsed["decision"] not in VALID_DECISIONS:
            raise OrchestrationError(f"Invalid decision: {parsed['decision']}")
        if parsed["route_to"] not in VALID_ROUTES:
            raise OrchestrationError(f"Invalid route_to: {parsed['route_to']}")
        if parsed.get("final_plan") is not None:
            parsed["final_plan"] = self._normalize_final_plan(parsed["final_plan"])

        return parsed

    def apply_agent_response(self, state: StartupState, response: dict[str, Any]) -> None:
        state.agent_turn_count += 1
        response["turn"] = state.agent_turn_count
        agent = response["agent"]
        content = response["content"]
        self._sync_final_plan_with_revision_state(state, response)
        content = response["content"]

        if agent == "CEO":
            if response["decision"] == "finalize" or response["route_to"] == "FINAL":
                state.final_business_plan = content
                state.final_plan = response.get("final_plan")
            else:
                state.business_strategy = content
        elif agent == "CTO":
            state.technology_plan = content
        elif agent == "CFO":
            state.financial_plan = content
        elif agent == "CMO":
            state.marketing_plan = content

        if response["decision"] == "revise" and self._counts_as_revision_request(response):
            state.revision_count += 1

        if response["feedback"]:
            state.feedback_history.append(
                {
                    "turn": state.agent_turn_count,
                    "from": agent,
                    "to": response["route_to"],
                    "feedback": response["feedback"],
                    "decision": response["decision"],
                    "reason": response["reason"],
                }
            )

        state.agent_decisions.append(
            {
                "turn": state.agent_turn_count,
                "agent": agent,
                "decision": response["decision"],
                "reason": response["reason"],
                "route_to": response["route_to"],
                "content": response["content"],
                "feedback": response["feedback"],
            }
        )

    def _complete_and_validate(
        self,
        agent: str,
        state: StartupState,
        system_prompt: str,
        user_prompt: str,
    ) -> dict[str, Any]:
        raw_response = self.llm_client.complete(system_prompt, user_prompt)
        try:
            response = self.parse_agent_response(raw_response)
            self._validate_called_agent(agent, response)
            self._validate_final_response(response)
            return response
        except OrchestrationError as exc:
            correction_prompt = self._build_user_prompt(
                state,
                self._correction_instruction(agent, raw_response, str(exc)),
            )
            corrected_response = self.parse_agent_response(self.llm_client.complete(system_prompt, correction_prompt))
            self._validate_called_agent(agent, corrected_response)
            self._validate_final_response(corrected_response)
            return corrected_response

    def _force_final_ceo_review(
        self,
        state: StartupState,
        reason: str,
        verbose: bool = True,
        event_callback: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self._emit(event_callback, {"type": "safety", "message": f"{reason} Routing to CEO for final decision."})
        if verbose:
            print(f"[SAFETY] {reason} Routing to CEO for final decision.\n")
        state.current_agent = "CEO"
        final_instruction = (
            f"{reason} CEO must finalize the best possible business plan and clearly list unresolved risks, "
            "disagreements, or missing agent perspectives."
        )
        system_prompt = self.agent_prompts["CEO"]
        response = self._complete_and_validate("CEO", state, system_prompt, self._build_user_prompt(state, final_instruction))
        response["decision"] = "finalize"
        response["route_to"] = "FINAL"
        self.apply_agent_response(state, response)
        self._emit(event_callback, {"type": "agent_response", "response": response})
        if verbose:
            self._print_response(state, response)
        state.status = "final"
        state.final_business_plan = response["content"]
        state.final_plan = response.get("final_plan")

    def _build_user_prompt(self, state: StartupState, extra_instruction: str = "") -> str:
        context = json.dumps(state.to_context(), indent=2)
        return f"""CURRENT SHARED STATE:
{context}

EXTRA INSTRUCTION:
{extra_instruction or self._default_agent_instruction()}"""

    def _record_route(self, state: StartupState, previous_agent: str, next_agent: str, response: dict[str, Any]) -> None:
        state.routing_history.append(
            {
                "turn": response["turn"],
                "from": previous_agent,
                "to": next_agent,
                "decision": response["decision"],
                "reason": response["reason"],
            }
        )

    def _load_agent_prompts(self) -> dict[str, str]:
        prompts = {}
        for agent, filename in AGENT_FILES.items():
            path = self.agent_dir / filename
            if not path.exists():
                raise OrchestrationError(f"Missing agent file: {path}")
            prompts[agent] = path.read_text(encoding="utf-8")
        return prompts

    def _print_response(self, state: StartupState, response: dict[str, Any]) -> None:
        print(f"[{response['agent']}]")
        print(f"Turn: {state.agent_turn_count}/{state.max_agent_turns}")
        print(f"Revision: {state.revision_count}/{state.max_revisions}")
        print(f"Decision: {response['decision'].upper()}")
        print(f"Route: {response['route_to']}")
        print(f"Reason: {response['reason']}")
        if response["feedback"]:
            print(f"Feedback: {response['feedback']}")
        if self.debug:
            print("Debug Response:")
            print(json.dumps({k: v for k, v in response.items() if k != "content"}, indent=2))
        print()

    def _emit(self, event_callback: Callable[[dict[str, Any]], None] | None, event: dict[str, Any]) -> None:
        if event_callback:
            event_callback(event)

    def _stringify_field(self, value: Any) -> str:
        if isinstance(value, str):
            return value
        return json.dumps(value, indent=2)

    def _validate_called_agent(self, expected_agent: str, response: dict[str, Any]) -> None:
        if response["agent"] != expected_agent:
            raise OrchestrationError(
                f"Agent identity mismatch: called {expected_agent}, but response said {response['agent']}"
            )

    def _validate_final_response(self, response: dict[str, Any]) -> None:
        if response["agent"] != "CEO" or (response["decision"] != "finalize" and response["route_to"] != "FINAL"):
            return
        if response.get("final_plan"):
            response["content"] = self._format_final_plan(response["final_plan"])
            return
        missing = self._missing_final_sections(response["content"])
        if missing:
            raise OrchestrationError(f"Final CEO content is missing required sections: {missing}")

    def _normalize_final_plan(self, final_plan: Any) -> dict[str, str]:
        if not isinstance(final_plan, dict):
            raise OrchestrationError("final_plan must be an object.")
        normalized: dict[str, str] = {}
        missing = []
        for key, _heading in FINAL_PLAN_FIELDS:
            if key not in final_plan or final_plan[key] in (None, ""):
                missing.append(key)
            else:
                normalized[key] = self._stringify_field(final_plan[key]).strip()
        if missing:
            raise OrchestrationError(f"final_plan is missing required fields: {missing}")
        recommendation = normalized["final_recommendation"].upper()
        if recommendation not in VALID_FINAL_RECOMMENDATIONS:
            raise OrchestrationError("Final Recommendation must be GO, REVISE, or NO-GO.")
        normalized["final_recommendation"] = recommendation
        return normalized

    def _format_final_plan(self, final_plan: dict[str, str]) -> str:
        sections = []
        for key, heading in FINAL_PLAN_FIELDS:
            sections.append(f"{heading}\n{final_plan[key]}")
        return "\n\n".join(sections)

    def _sync_final_plan_with_revision_state(self, state: StartupState, response: dict[str, Any]) -> None:
        if response["agent"] != "CEO" or (response["decision"] != "finalize" and response["route_to"] != "FINAL"):
            return
        final_plan = response.get("final_plan")
        if not final_plan:
            return

        if state.revision_count == 0:
            final_plan["revisions_made"] = (
                "No formal revisions were required. The specialist agents contributed and reviewed "
                "the initial plans successfully."
            )
        else:
            final_plan["revisions_made"] = self._revision_summary_from_state(state)

        final_plan["final_recommendation"] = final_plan["final_recommendation"].upper()
        response["final_plan"] = final_plan
        response["content"] = self._format_final_plan(final_plan)

    def _revision_summary_from_state(self, state: StartupState) -> str:
        revision_events = [
            decision
            for decision in state.agent_decisions
            if decision["decision"] == "revise" and self._counts_as_revision_request(decision)
        ]
        if not revision_events:
            return (
                "A formal revision was recorded, but the previous agent decisions did not include "
                "enough detail to summarize it."
            )
        return "\n".join(
            f"{index}. {event['agent']} requested revision from {event['route_to']} because {event['reason']}"
            f"{f'. Feedback: {event['feedback']}' if event.get('feedback') else '.'}"
            for index, event in enumerate(revision_events, start=1)
        )

    def _missing_final_sections(self, content: str) -> list[str]:
        lines = [line.strip().rstrip(":") for line in content.splitlines()]
        return [heading for _key, heading in FINAL_PLAN_FIELDS if heading not in lines]

    def _safe_self_route_response(self, agent: str, response: dict[str, Any]) -> dict[str, Any]:
        fixed = dict(response)
        if agent == "CEO":
            fixed["decision"] = "finalize"
            fixed["route_to"] = "FINAL"
            fixed["reason"] = f"{fixed['reason']} Self-routing repeated, so CEO is finalizing safely."
        else:
            fixed["decision"] = "continue"
            fixed["route_to"] = "CEO"
            fixed["reason"] = f"{fixed['reason']} Self-routing repeated, so control is safely routed to CEO."
        return fixed

    def _counts_as_revision_request(self, response: dict[str, Any]) -> bool:
        return response["decision"] == "revise" and response["route_to"] != "FINAL"

    def _default_agent_instruction(self) -> str:
        return (
            "Use the shared state, critique previous work when needed, and choose the next route semantically. "
            "Return the required structured agent response. Do not route to yourself. "
            "Use decision='continue' when creating or extending a missing plan without materially changing an existing explicit assumption. "
            "Use decision='revise' when materially changing, rejecting, replacing, scaling down, or correcting an existing explicit assumption "
            "from the user's startup idea or shared plans because it is strategically, technically, financially, or commercially unrealistic. "
            "Do not double-count a prior revision: if another agent already made the same pivot and you are only implementing it, use decision='continue'. "
            "Before finalization, prefer collecting business, technology, financial, and marketing perspectives unless a safety limit forces final CEO synthesis. "
            f"When CEO finalizes, include final_plan with these fields: {', '.join(key for key, _heading in FINAL_PLAN_FIELDS)}. "
            "Final Recommendation must be exactly GO, REVISE, or NO-GO."
        )

    def _correction_instruction(self, agent: str, invalid_response: Any, error: str) -> str:
        return f"""Your previous response could not be accepted by the orchestrator.
Parser or validation error: {error}

Previous response:
{self._stringify_field(invalid_response)}

Return one valid structured response for the agent that was actually called: {agent}.
The response must contain agent, decision, route_to, reason, content, and feedback.
When CEO finalizes, also include final_plan with every required final business-plan field.
Do not route to yourself. Put plans or critiques inside the content string."""
