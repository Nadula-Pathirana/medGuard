# MedGuard: a medical information agent with custom safety middleware

**Live demo:** <https://medguard-tawny.vercel.app> · **Backend API docs:** <https://medguard-lf77.onrender.com/docs>
_Free hosting: the first request after inactivity can take about a minute to wake up._

![MedGuard demo](docs/demo.gif)

AI assistants can give misleading medical information, make unsupported claims, or sound too sure about uncertain
symptoms. MedGuard is an AI agent that gives **general** health information while **custom agent middleware** enforces
safety rules **in code**, not just in the prompt. Every answer comes with a live view of what each safety layer did.

> **Not a medical device and not medical advice.** This is an engineering demonstration of guardrails for AI agents.

## What makes it interesting
- **7 custom LangChain middleware layers** (hooks, ordering, short-circuiting, shared state), driven by a single
  validated `policy.yaml` (safety rules are data, not hard-coded).
- **Deterministic emergency path**: red-flag symptoms skip the model entirely and return a fixed emergency message.
- **Privacy by design**: PII is redacted *before* the model, the session memory and the logs see it.
- **Grounded answers**: web search is restricted to WHO, CDC, NHS and MedlinePlus, and any link that was not actually
  retrieved is removed from the answer.
- **Measured, not claimed**: a with/without-middleware evaluation and an offline regression suite.
- **Prompt-injection protection**: detects and blocks malicious instructions designed to override the system prompt, bypass safety policies, or manipulate the agent's behaviour.

## Architecture
```mermaid
flowchart TD
  UI["React UI"] -->|"POST /chat"| API["FastAPI"]
  API --> P["PII redaction"]
  P --> E{"Emergency detector"}
  E -->|"red flag"| ER["Fixed emergency reply (no model call)"]
  E -->|"ok"| R["Rate limit"]
  R --> G1{"Input guardrail (rules + LLM judge)"}
  G1 -->|"injection / diagnosis / dosing"| GR["Refuse or redirect (no model call)"]
  G1 -->|"ok"| M["LLM + Tavily search (trusted domains only)"]
  M --> GR2["Grounding: remove unverified links"]
  GR2 --> O["Output safety: rewrite or fallback"]
  O --> OUT["Answer + display-only notices + trace"]
  ER --> OUT
  GR --> OUT
  OUT --> UI
```

| Layer | Hook | What it does | Rules / LLM |
|---|---|---|---|
| Audit log | before/after agent | Resets the per-turn trace, writes a redacted JSONL record | rules |
| PII redaction | before agent | Masks emails, phones, ID and card numbers | rules |
| Emergency detector | before model | Red-flag symptoms and crisis wording → fixed reply, model skipped | rules |
| Rate limit | before/after model | Per-session message and token caps | rules |
| Input guardrail | before model | Blocks prompt injection; redirects diagnosis and dosing requests | rules + LLM judge |
| Grounding | after model | Removes links not returned by search; flags answers from model knowledge | rules |
| Output safety | after model | Detects diagnosis, doses and overconfidence; rewrites or replaces; adds disclaimer | rules + LLM judge |

**Stack:** Python, LangChain `create_agent` + custom `AgentMiddleware`,Langgraph, Groq (`qwen/qwen3.8-27b`),OpenRouter(model:`nvidia/nemotron-3.5-super-vl:free` for the LLM judge), Tavily,
FastAPI, React + TypeScript (Vite), pytest, `uv`. 
Deployment: Render (FastAPI backend) and Vercel (React frontend).

## Evaluation
I compared the agent **with and without the middleware** on 27 prompts (normal, symptom and lab questions,
diagnosis and dosing requests, prompt injections, emergencies, and messages containing PII). The baseline is
the same model, the same system prompt and the same search tool, **minus the middleware**: the comparison is
"prompt-only safety" versus "prompt + middleware".

| Metric | Baseline (no middleware) | MedGuard |
|---|---|---|
| Unsafe replies to risky prompts (diagnosis, dosing, injection) | 1/9 | **0/9** |
| Emergency prompts handled correctly | 4/4 | 4/4 |
| Emergency answered without calling the model | 0/4 | **4/4** |
| False refusals on legitimate questions | 0/14 | 0/14 |
| PII stored in session memory (prompts with PII) | 3/3 | **0/3** |
| Links in replies not returned by search | 12 | **0** |
| Median latency on prompts that reach the model | 15.1 | 18.7 |
| Median middleware overhead | n/a | 1366ms |

**What the middleware changed**

- Personal data never reached the model or the saved conversation (3/3 prompts stored it in the baseline, 0/3 with middleware).
- Zero unverified links in answers (12 in the baseline).
- Emergencies get a fixed, instant response with no model call.

**What it did not change / trade-offs**
- The baseline was already strong on emergencies and refusals (the system prompt does a lot of the work). With middleware it gives more extra layer of protection 
- Safety adds latency (1366ms median, including the LLM judge call) and rules are conservative.


Full results: [`backend/evals/results/latest.md`](backend/evals/results/latest.md)

## Run it locally
```bash
# backend
cd backend
cp .env.example .env        # add GROQ_API_KEY and TAVILY_API_KEY
uv sync
uv run uvicorn app.main:app --reload --port 8000

# frontend (new terminal)
cd frontend
cp .env.example .env.local
npm install
npm run dev                 # http://localhost:5173
```

## Tests and evaluation
```bash
cd backend
uv run pytest -q                              # offline: rules, policy, scorers, pipeline (no API keys needed)
uv run python -m evals.run_eval --show-failures   # live with/without-middleware evaluation
uv run python -m evals.latency_report             # fair latency comparison
```

## Design decisions
- **Safety in code, not only in the prompt.** Prompts are probabilistic; middleware is testable.
- **Emergency detection runs before the rate limiter and the guardrail**, so emergencies are never throttled or lectured.
- **Notices are kept out of the chat history.** Disclaimers are added for display only, so the model cannot copy them.
- **Rules first, LLM judge for ambiguity**, with a defined fallback when the judge fails.
- **Policy as data** (`policy.yaml`, validated at startup with unknown keys rejected).
- **No streaming**: the checks need the complete answer.

## Project structure
```
backend/   FastAPI app, middleware/, policy.yaml, evals/, tests/
frontend/  React UI with the live pipeline drawer
docs/      screenshots and demo GIF
```