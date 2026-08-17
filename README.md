# Virtual Startup Founding Team

Virtual Startup Founding Team is a university project that demonstrates AI agent orchestration. The user enters one startup idea, then four Gemini-powered agents collaborate as a founding team:

- CEO: strategy, coordination, and final business plan
- CTO: MVP architecture and technical feasibility
- CFO: financial feasibility and cost review
- CMO: target customers, positioning, acquisition, and pricing direction

The agents review each other's work, request revisions when needed, route work dynamically, and produce a final business plan with a `GO`, `REVISE`, or `NO-GO` recommendation.

## Architecture

```text
Frontend
-> Python web server
-> Orchestrator
-> CEO / CTO / CFO / CMO Markdown prompts
-> Gemini API
-> Shared state
-> Final business plan
```

Key files:

- `llm_client.py`: Gemini client, structured response schema, and deterministic demo client for tests
- `orchestrator.py`: agent execution, validation, dynamic routing, revision limits, and final plan formatting
- `state.py`: shared state passed to every agent
- `agents/`: Markdown prompts that define each agent's role and routing behavior
- `static/`: frontend dashboard
- `web_app.py`: local HTTP server and `/api/run` endpoint
- `tests/`: mocked unit tests that do not call Gemini

Dynamic routing is based on each validated agent response:

```json
{
  "agent": "CFO",
  "decision": "revise",
  "route_to": "CTO",
  "reason": "The architecture is too expensive for an MVP.",
  "content": "Financial critique...",
  "feedback": "Revise the technology plan with lower-cost tools."
}
```

Python validates `route_to` and moves control to that agent. It does not use a fixed CEO -> CTO -> CFO -> CMO pipeline.

## Setup

Create and activate a virtual environment:

```bash
py -m venv .venv
.venv\Scripts\activate
```

Install dependencies:

```bash
pip install -r requirements.txt
```

Copy `.env.example` to `.env` and add your Gemini API key:

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
LLM_PROVIDER=gemini
DEBUG=false
```

## Run

Terminal version:

```bash
py main.py
```

Frontend:

```bash
py web_app.py
```

Open:

```text
http://127.0.0.1:8000
```

## Tests

The tests use mocked LLM responses and do not require an API key.

```bash
py -m unittest discover -s tests -v
```

## Security

- Keep the real Gemini API key only in `.env`.
- `.env` is ignored by Git.
- Commit `.env.example`, not `.env`.
- Do not paste API keys into README files, tests, examples, or screenshots.

## Project Structure

```text
.
├── README.md
├── requirements.txt
├── .env.example
├── .gitignore
├── main.py
├── orchestrator.py
├── state.py
├── llm_client.py
├── web_app.py
├── agents/
│   ├── ceo.md
│   ├── cto.md
│   ├── cfo.md
│   └── cmo.md
├── static/
│   ├── index.html
│   ├── styles.css
│   └── app.js
├── tests/
│   └── test_orchestration.py
├── examples/
│   ├── example_1.md
│   ├── example_2.md
│   └── example_3.md
└── workflow/
    └── workflow.md
```
