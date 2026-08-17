from dataclasses import dataclass, field
from typing import Any


VALID_AGENTS = {"CEO", "CTO", "CFO", "CMO"}
VALID_ROUTES = VALID_AGENTS | {"FINAL"}
VALID_DECISIONS = {"approve", "revise", "continue", "finalize"}


@dataclass
class StartupState:
    startup_idea: str
    business_strategy: str = ""
    technology_plan: str = ""
    marketing_plan: str = ""
    financial_plan: str = ""
    feedback_history: list[dict[str, str]] = field(default_factory=list)
    routing_history: list[dict[str, str]] = field(default_factory=list)
    agent_decisions: list[dict[str, Any]] = field(default_factory=list)
    current_agent: str = "CEO"
    revision_count: int = 0
    max_revisions: int = 3
    agent_turn_count: int = 0
    max_agent_turns: int = 15
    status: str = "running"
    final_business_plan: str = ""
    final_plan: dict[str, Any] | None = None

    def to_context(self) -> dict[str, Any]:
        return {
            "startup_idea": self.startup_idea,
            "business_strategy": self.business_strategy,
            "technology_plan": self.technology_plan,
            "marketing_plan": self.marketing_plan,
            "financial_plan": self.financial_plan,
            "feedback_history": self.feedback_history,
            "routing_history": self.routing_history,
            "agent_decisions": self.agent_decisions,
            "current_agent": self.current_agent,
            "revision_count": self.revision_count,
            "max_revisions": self.max_revisions,
            "agent_turn_count": self.agent_turn_count,
            "max_agent_turns": self.max_agent_turns,
            "status": self.status,
            "final_business_plan": self.final_business_plan,
            "final_plan": self.final_plan,
        }
