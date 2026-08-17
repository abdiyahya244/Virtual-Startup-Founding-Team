from llm_client import build_llm_client
from orchestrator import StartupOrchestrator


def main() -> None:
    print("Virtual Startup Founding Team")
    print("Enter one startup idea and the agents will collaborate on it.\n")
    startup_idea = input("Enter your startup idea:\n> ").strip()

    if not startup_idea:
        print("Please run again with a startup idea.")
        return

    orchestrator = StartupOrchestrator(build_llm_client())
    final_state = orchestrator.run(startup_idea, max_revisions=5, max_agent_turns=15)

    print("\n========== FINAL BUSINESS PLAN ==========\n")
    print(final_state.final_business_plan)
    print("\n========== ROUTING HISTORY ==========")
    for route in final_state.routing_history:
        print(
            f"Turn {route.get('turn', '?')}: {route['from']} -> {route['to']} "
            f"({route.get('decision', 'unknown')}) - {route.get('reason', '')}"
        )
    print(f"\nRevisions used: {final_state.revision_count}/{final_state.max_revisions}")
    print(f"Agent turns used: {final_state.agent_turn_count}/{final_state.max_agent_turns}")


if __name__ == "__main__":
    main()
