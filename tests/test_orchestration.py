import json
import os
import unittest
from pathlib import Path

from llm_client import DemoLLMClient, GeminiClient, LLMClient, build_llm_client
from orchestrator import OrchestrationError, StartupOrchestrator
from web_app import resolve_static_path, run_startup_idea


class QueueLLMClient(LLMClient):
    def __init__(self, responses):
        self.responses = list(responses)

    def complete(self, system_prompt: str, user_prompt: str):
        if not self.responses:
            raise AssertionError("No mocked responses left")
        response = self.responses.pop(0)
        if callable(response):
            return response(system_prompt, user_prompt)
        return response


def make_orchestrator(responses):
    root = Path(__file__).resolve().parents[1]
    return StartupOrchestrator(QueueLLMClient(responses), root / "agents")


def make_final_plan(recommendation="GO"):
    return {
        "startup_name": "FitHub",
        "problem": "Students need affordable fitness options.",
        "solution": "A simple gym membership plan.",
        "value_proposition": "Affordable and convenient fitness access.",
        "target_customers": "University students.",
        "mvp_features": "Membership signup, class schedule, and basic tracking.",
        "technology_architecture": "Simple web app and lightweight database.",
        "business_model": "Monthly subscriptions.",
        "marketing_strategy": "Campus partnerships and social media.",
        "financial_considerations": "Keep launch costs low and validate demand.",
        "key_risks": "Customer churn and equipment costs.",
        "important_agent_critiques": "CFO requested cost control.",
        "revisions_made": "Reduced initial scope.",
        "unresolved_issues": "Supplier pricing needs validation.",
        "final_recommendation": recommendation,
    }


class OrchestrationTests(unittest.TestCase):
    def test_revision_loop_updates_state_and_feedback(self):
        orchestrator = make_orchestrator(
            [
                {
                    "agent": "CEO",
                    "decision": "continue",
                    "route_to": "CTO",
                    "reason": "Strategy needs a technical plan.",
                    "content": "Business strategy for an AI internship platform.",
                    "feedback": "Create a simple MVP.",
                },
                {
                    "agent": "CTO",
                    "decision": "continue",
                    "route_to": "CFO",
                    "reason": "Technical plan needs financial review.",
                    "content": "Technology plan using several managed services.",
                    "feedback": "Review MVP cost.",
                },
                {
                    "agent": "CFO",
                    "decision": "revise",
                    "route_to": "CTO",
                    "reason": "The plan is too expensive for a first MVP.",
                    "content": "Financial critique for the technical plan.",
                    "feedback": "Use cheaper tools and reduce paid services.",
                },
                {
                    "agent": "CTO",
                    "decision": "continue",
                    "route_to": "CFO",
                    "reason": "Revised technical plan is ready.",
                    "content": "Revised low-cost technology plan.",
                    "feedback": "Review revised cost assumptions.",
                },
                {
                    "agent": "CFO",
                    "decision": "approve",
                    "route_to": "CMO",
                    "reason": "Costs are realistic.",
                    "content": "Financial plan with free tiers and cost controls.",
                    "feedback": "Validate market positioning.",
                },
                {
                    "agent": "CMO",
                    "decision": "approve",
                    "route_to": "CEO",
                    "reason": "Market positioning is clear.",
                    "content": "Marketing plan for university students.",
                    "feedback": "Prepare final plan.",
                },
                {
                    "agent": "CEO",
                    "decision": "finalize",
                    "route_to": "FINAL",
                    "reason": "Team plans are acceptable.",
                    "content": "Final Recommendation: GO",
                    "feedback": "",
                    "final_plan": make_final_plan("GO"),
                },
            ]
        )

        state = orchestrator.run("Create an AI platform that helps university students find internships.")

        self.assertEqual(state.status, "final")
        self.assertEqual(state.revision_count, 1)
        self.assertEqual(state.technology_plan, "Revised low-cost technology plan.")
        self.assertIn("Final Recommendation\nGO", state.final_business_plan)
        self.assertTrue(any(item["from"] == "CFO" and item["to"] == "CTO" for item in state.feedback_history))
        self.assertTrue(any(route["from"] == "CFO" and route["to"] == "CTO" for route in state.routing_history))
        self.assertIn("CFO requested revision from CTO", state.final_plan["revisions_made"])
        self.assertIn("Use cheaper tools", state.final_plan["revisions_made"])

    def test_zero_revision_collaboration_does_not_increment_revision_count(self):
        orchestrator = make_orchestrator(
            [
                {
                    "agent": "CEO",
                    "decision": "continue",
                    "route_to": "CMO",
                    "reason": "Strategy needs market review.",
                    "content": "Business strategy for a restaurant concept.",
                    "feedback": "Validate target customers and positioning.",
                },
                {
                    "agent": "CMO",
                    "decision": "continue",
                    "route_to": "CFO",
                    "reason": "Marketing assumptions need financial review.",
                    "content": "Marketing plan for local food lovers.",
                    "feedback": "Review launch budget realism.",
                },
                {
                    "agent": "CFO",
                    "decision": "continue",
                    "route_to": "CTO",
                    "reason": "Finance needs an initial technology plan before approval.",
                    "content": "Financial assumptions for a lean restaurant launch.",
                    "feedback": "Create a basic reservation and ordering MVP plan.",
                },
                {
                    "agent": "CTO",
                    "decision": "continue",
                    "route_to": "CFO",
                    "reason": "Initial technical plan is ready for cost review.",
                    "content": "Technology plan using off-the-shelf restaurant tools.",
                    "feedback": "Review software and equipment costs.",
                },
                {
                    "agent": "CFO",
                    "decision": "approve",
                    "route_to": "CEO",
                    "reason": "The initial plan is financially acceptable.",
                    "content": "Financial plan with controlled startup costs.",
                    "feedback": "Prepare final plan.",
                },
                {
                    "agent": "CEO",
                    "decision": "finalize",
                    "route_to": "FINAL",
                    "reason": "The team collaborated without requiring formal revisions.",
                    "content": "Final Recommendation: GO",
                    "feedback": "",
                    "final_plan": make_final_plan("GO"),
                },
            ]
        )

        state = orchestrator.run("Create a restaurant business plan.")

        self.assertEqual(state.status, "final")
        self.assertEqual(state.revision_count, 0)
        self.assertTrue(any(route["from"] == "CFO" and route["to"] == "CTO" for route in state.routing_history))
        self.assertIn("No formal revisions were required", state.final_plan["revisions_made"])
        self.assertNotIn("Reduced initial scope", state.final_plan["revisions_made"])

    def test_explicit_unrealistic_startup_assumption_counts_as_one_revision(self):
        final_plan = make_final_plan("GO")
        final_plan["revisions_made"] = (
            "The five-branch launch, custom mobile app, custom delivery platform, and heavy paid "
            "advertising were reduced into one ultra-lean cloud kitchen revision."
        )
        orchestrator = make_orchestrator(
            [
                {
                    "agent": "CEO",
                    "decision": "revise",
                    "route_to": "CTO",
                    "reason": "The original five-branch/custom-platform strategy is impossible within a $3,000 budget.",
                    "content": (
                        "Revised strategy: launch one cloud kitchen, use third-party delivery aggregators, "
                        "replace the custom mobile app with a lightweight PWA, and use organic marketing."
                    ),
                    "feedback": "Evaluate the revised ultra-lean technical approach.",
                },
                {
                    "agent": "CTO",
                    "decision": "continue",
                    "route_to": "CFO",
                    "reason": "CTO is implementing the CEO's already revised lean approach.",
                    "content": "Technology plan: lightweight PWA plus existing delivery aggregators.",
                    "feedback": "Review the lean technical cost assumptions.",
                },
                {
                    "agent": "CFO",
                    "decision": "continue",
                    "route_to": "CMO",
                    "reason": "CFO is adding financial analysis without changing another assumption.",
                    "content": "Financial plan: keep spending inside the $3,000 budget.",
                    "feedback": "Create organic acquisition tactics that fit the budget.",
                },
                {
                    "agent": "CMO",
                    "decision": "continue",
                    "route_to": "CEO",
                    "reason": "CMO is implementing the already revised organic marketing direction.",
                    "content": "Marketing plan: organic local outreach and low-cost partnerships.",
                    "feedback": "Prepare the final plan.",
                },
                {
                    "agent": "CEO",
                    "decision": "finalize",
                    "route_to": "FINAL",
                    "reason": "The revised lean plan has enough specialist input.",
                    "content": "Final Recommendation: GO",
                    "feedback": "",
                    "final_plan": final_plan,
                },
            ]
        )

        state = orchestrator.run(
            "Create a restaurant startup with only a $3,000 total budget, build a custom mobile app "
            "and delivery platform from scratch, open 5 branches immediately, charge very low prices, "
            "and spend heavily on advertising."
        )

        self.assertEqual(state.status, "final")
        self.assertEqual(state.revision_count, 1)
        self.assertTrue(any(route["from"] == "CEO" and route["to"] == "CTO" for route in state.routing_history))
        self.assertEqual(state.agent_decisions[0]["decision"], "revise")
        self.assertIn("CEO requested revision from CTO", state.final_plan["revisions_made"])
        self.assertIn("$3,000 budget", state.final_plan["revisions_made"])

    def test_invalid_route_is_rejected(self):
        orchestrator = make_orchestrator([])
        raw = json.dumps(
            {
                "agent": "CEO",
                "decision": "continue",
                "route_to": "LEGAL",
                "reason": "Need legal review.",
                "content": "Strategy.",
                "feedback": "Review legal risks.",
            }
        )

        with self.assertRaisesRegex(OrchestrationError, "Invalid route_to"):
            orchestrator.parse_agent_response(raw)

    def test_structured_content_is_formatted_for_display(self):
        orchestrator = make_orchestrator([])
        raw = json.dumps(
            {
                "agent": "CEO",
                "decision": "finalize",
                "route_to": "FINAL",
                "reason": "Ready.",
                "content": {"startup_name": "FitHub", "final_recommendation": "GO"},
                "feedback": "",
            }
        )

        parsed = orchestrator.parse_agent_response(raw)

        self.assertIn('"startup_name": "FitHub"', parsed["content"])
        self.assertIsInstance(parsed["content"], str)

    def test_final_plan_contains_all_required_sections(self):
        orchestrator = make_orchestrator(
            [
                {
                    "agent": "CEO",
                    "decision": "finalize",
                    "route_to": "FINAL",
                    "reason": "Ready for final plan.",
                    "content": "Draft final plan.",
                    "feedback": "",
                    "final_plan": make_final_plan("GO"),
                }
            ]
        )

        state = orchestrator.run("Create a gym business plan.")
        required_headings = [
            "Startup Name",
            "Problem",
            "Solution",
            "Value Proposition",
            "Target Customers",
            "MVP Features",
            "Technology Architecture",
            "Business Model",
            "Marketing Strategy",
            "Financial Considerations",
            "Key Risks",
            "Important Agent Critiques",
            "Revisions Made",
            "Unresolved Issues",
            "Final Recommendation",
        ]

        lines = [line.strip() for line in state.final_business_plan.splitlines()]
        for heading in required_headings:
            self.assertIn(heading, lines)
        self.assertEqual(state.final_plan["final_recommendation"], "GO")

    def test_final_recommendation_rejects_ok_prefix(self):
        orchestrator = make_orchestrator([])
        response = {
            "agent": "CEO",
            "decision": "finalize",
            "route_to": "FINAL",
            "reason": "Ready.",
            "content": "Draft final plan.",
            "feedback": "",
            "final_plan": make_final_plan("OK GO"),
        }

        with self.assertRaisesRegex(OrchestrationError, "Final Recommendation must be GO, REVISE, or NO-GO"):
            orchestrator.parse_agent_response(response)

    def test_final_business_plan_renders_exact_recommendation_values(self):
        for recommendation in ["GO", "REVISE", "NO-GO"]:
            with self.subTest(recommendation=recommendation):
                orchestrator = make_orchestrator(
                    [
                        {
                            "agent": "CEO",
                            "decision": "finalize",
                            "route_to": "FINAL",
                            "reason": "Ready.",
                            "content": "Draft final plan.",
                            "feedback": "",
                            "final_plan": make_final_plan(recommendation),
                        }
                    ]
                )

                state = orchestrator.run("Create a gym business plan.")
                lines = [line.strip() for line in state.final_business_plan.splitlines()]
                index = lines.index("Final Recommendation")

                self.assertEqual(state.final_plan["final_recommendation"], recommendation)
                self.assertEqual(lines[index + 1], recommendation)
                self.assertNotIn(f"OK {recommendation}", state.final_business_plan)

    def test_frontend_final_recommendation_card_uses_label_only(self):
        script = (Path(__file__).resolve().parents[1] / "static" / "app.js").read_text(encoding="utf-8")

        self.assertIn("<strong>${escapeHtml(recommendation.label)}</strong>", script)
        self.assertNotIn("recommendation.symbol", script)

    def test_max_revision_limit_forces_final_ceo_plan(self):
        def final_response(system_prompt, user_prompt):
            self.assertIn("max revisions reached", user_prompt.lower())
            return json.dumps(
                {
                    "agent": "CEO",
                    "decision": "finalize",
                    "route_to": "FINAL",
                    "reason": "Max revisions reached.",
                    "content": "Final Recommendation: REVISE\nUnresolved Issues: Pricing is still uncertain.",
                    "feedback": "",
                    "final_plan": make_final_plan("REVISE"),
                }
            )

        orchestrator = make_orchestrator(
            [
                {
                    "agent": "CEO",
                    "decision": "continue",
                    "route_to": "CTO",
                    "reason": "Need MVP plan.",
                    "content": "Restaurant ordering SaaS strategy.",
                    "feedback": "Create MVP plan.",
                },
                {
                    "agent": "CTO",
                    "decision": "continue",
                    "route_to": "CFO",
                    "reason": "Need cost review.",
                    "content": "Restaurant ordering SaaS technical plan.",
                    "feedback": "Review cost.",
                },
                {
                    "agent": "CFO",
                    "decision": "revise",
                    "route_to": "CTO",
                    "reason": "Cost assumptions need revision.",
                    "content": "Financial critique.",
                    "feedback": "Reduce scope.",
                },
                final_response,
            ]
        )

        state = orchestrator.run("Build a low-cost restaurant ordering SaaS.", max_revisions=1)

        self.assertEqual(state.status, "final")
        self.assertEqual(state.revision_count, 1)
        self.assertIn("Unresolved Issues", state.final_business_plan)

    def test_cmo_to_ceo_business_strategy_loop(self):
        orchestrator = make_orchestrator(
            [
                {
                    "agent": "CEO",
                    "decision": "continue",
                    "route_to": "CMO",
                    "reason": "Need market review.",
                    "content": "Cybersecurity training platform strategy.",
                    "feedback": "Check target audience.",
                },
                {
                    "agent": "CMO",
                    "decision": "revise",
                    "route_to": "CEO",
                    "reason": "The buyer is unclear.",
                    "content": "Marketing critique.",
                    "feedback": "Clarify whether HR, IT, or founders are the first buyer.",
                },
                {
                    "agent": "CEO",
                    "decision": "finalize",
                    "route_to": "FINAL",
                    "reason": "Revised enough for a class demo.",
                    "content": "Final Recommendation: GO",
                    "feedback": "",
                    "final_plan": make_final_plan("GO"),
                },
            ]
        )

        state = orchestrator.run("Create a cybersecurity training platform for non-technical employees.")

        self.assertEqual(state.revision_count, 1)
        self.assertTrue(any(route["from"] == "CMO" and route["to"] == "CEO" for route in state.routing_history))
        self.assertTrue(any("buyer is unclear" in item["reason"] for item in state.feedback_history))

    def test_frontend_api_runner_returns_events_and_final_state(self):
        original_provider = os.environ.get("LLM_PROVIDER")
        os.environ["LLM_PROVIDER"] = "demo"

        try:
            result = run_startup_idea("Create an AI platform that helps university students find internships.")
        finally:
            if original_provider is None:
                os.environ.pop("LLM_PROVIDER", None)
            else:
                os.environ["LLM_PROVIDER"] = original_provider

        self.assertIn("state", result)
        self.assertIn("events", result)
        self.assertEqual(result["state"]["status"], "final")
        self.assertIn("Final Recommendation", result["state"]["final_business_plan"])
        self.assertTrue(any(event["type"] == "agent_response" for event in result["events"]))

    def test_static_path_rejects_directory_traversal(self):
        self.assertIsNone(resolve_static_path("static/../.env"))
        self.assertIsNone(resolve_static_path("static"))
        self.assertEqual(resolve_static_path("static/app.js").name, "app.js")

    def test_demo_provider_selects_demo_client(self):
        original_provider = os.environ.get("LLM_PROVIDER")
        os.environ["LLM_PROVIDER"] = "demo"

        try:
            self.assertIsInstance(build_llm_client(), DemoLLMClient)
        finally:
            if original_provider is None:
                os.environ.pop("LLM_PROVIDER", None)
            else:
                os.environ["LLM_PROVIDER"] = original_provider

    def test_gemini_provider_selects_gemini_client(self):
        original_provider = os.environ.get("LLM_PROVIDER")
        original_key = os.environ.get("GEMINI_API_KEY")
        os.environ["LLM_PROVIDER"] = "gemini"
        os.environ["GEMINI_API_KEY"] = "test-gemini-key"

        try:
            self.assertIsInstance(build_llm_client(), GeminiClient)
        finally:
            if original_provider is None:
                os.environ.pop("LLM_PROVIDER", None)
            else:
                os.environ["LLM_PROVIDER"] = original_provider

            if original_key is None:
                os.environ.pop("GEMINI_API_KEY", None)
            else:
                os.environ["GEMINI_API_KEY"] = original_key

    def test_malformed_response_is_retried_once(self):
        orchestrator = make_orchestrator(
            [
                {"problem": "Wrong response shape."},
                {
                    "agent": "CEO",
                    "decision": "continue",
                    "route_to": "CTO",
                    "reason": "Corrected response.",
                    "content": "Strategy.",
                    "feedback": "",
                },
            ]
        )

        response = orchestrator.call_agent("CEO", __import__("state").StartupState("Build a marketplace."))

        self.assertEqual(response["reason"], "Corrected response.")

    def test_max_agent_turns_forces_final(self):
        orchestrator = make_orchestrator(
            [
                {
                    "agent": "CEO",
                    "decision": "continue",
                    "route_to": "CTO",
                    "reason": "Need technical input.",
                    "content": "Strategy.",
                    "feedback": "",
                },
                {
                    "agent": "CEO",
                    "decision": "finalize",
                    "route_to": "FINAL",
                    "reason": "Maximum turns reached.",
                    "content": "Final Recommendation: REVISE",
                    "feedback": "",
                    "final_plan": make_final_plan("REVISE"),
                },
            ]
        )

        state = orchestrator.run("Build a marketplace.", max_agent_turns=1)

        self.assertEqual(state.status, "final")
        self.assertIn("Final Recommendation\nREVISE", state.final_business_plan)
        self.assertEqual(state.agent_turn_count, 2)

    def test_agent_identity_mismatch_is_rejected(self):
        orchestrator = make_orchestrator(
            [
                {
                    "agent": "CFO",
                    "decision": "continue",
                    "route_to": "CEO",
                    "reason": "Wrong identity.",
                    "content": "Not CTO.",
                    "feedback": "",
                },
                {
                    "agent": "CFO",
                    "decision": "continue",
                    "route_to": "CEO",
                    "reason": "Still wrong identity.",
                    "content": "Not CTO.",
                    "feedback": "",
                },
            ]
        )

        with self.assertRaisesRegex(OrchestrationError, "Agent identity mismatch"):
            orchestrator.call_agent("CTO", __import__("state").StartupState("Build a marketplace."))


if __name__ == "__main__":
    unittest.main()
