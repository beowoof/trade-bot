# Specification: Local AI Rates Advisor

## 1\. Architectural Pattern: "The Shadow Advisor"

The Agent does not sit *between* the simulator and the user. It sits *beside* them.

  * **The Flow:**
    1.  **Simulator** publishes market data to Redis (`portfolio.DESK-001`).
    2.  **Advisor Service** subscribes to `portfolio.DESK-001`.
    3.  **Advisor Service** accumulates data, runs inference (taking \~5s), and publishes JSON to a *new* Redis topic: `advice.DESK-001`.
    4.  **UI (BFF)** subscribes to `advice.DESK-001` and forwards it to the frontend.

This solves your concurrency problem. The Agent can take as long as it wants; it never blocks the real-time data stream.

## 2\. Technical Stack

  * **Service Runtime:** Python 3.11+ / FastAPI (for lifecycle management).
  * **LLM Engine:** **Ollama** (running locally on Metal/M3).
  * **Orchestration:** **LangChain** (specifically `ChatOllama` for structured output).
  * **Model Selection:**
      * **Primary Choice:** `llama3.1:8b-instruct-q4_K_M`
      * *Rationale:* The 8B parameter size is the "sweet spot" for M3 silicon. It fits entirely in GPU memory (\~6GB VRAM), runs at decent token speed, and has enough reasoning capability to understand "DV01" and "Steepeners" without hallucinating wildly.
      * *Alternative:* `phi3.5:3.8b` (If Llama is too slow, but likely less financially literate).

## 3\. Functional Logic

### A. The "Throttled Observer" Loop

The Agent cannot process every 2-second tick. It needs a **Decoupled State** mechanism.

1.  **The Listener Thread:**

      * Constantly consumes Redis `portfolio.*` messages.
      * Updates a local `latest_market_snapshot` object in memory.
      * Appends the tick to a `short_term_history` buffer (last 30 ticks / 60 seconds).
      * *Crucial:* This thread does **zero** AI processing. It just keeps the "Context" fresh.

2.  **The Brain Loop (The "Tick Skipper"):**

      * Running on a separate `asyncio` task loop (e.g., every 10 seconds).
      * **Step 1 (Check):** Is the previous analysis still valid? (e.g., Has PnL changed by \>5%? Has the Curve twisted?).
      * **Step 2 (Snapshot):** Grab the *current* `latest_market_snapshot` and the `short_term_history`.
      * **Step 3 (Inference):** Send prompt to Ollama.
      * **Step 4 (Publish):** Push result to Redis `advice.DESK-001`.

### B. Prompt Engineering Strategy

We must prevent "jittery" advice. The prompt must encourage stability.

  * **Context Window:** Do not just send the current numbers. Send the **Trend**.
      * *Input:* "Current PnL: -$5k. 1-min High: +$2k. 1-min Low: -$6k. Net DV01: +$50k."
  * **Persona:** "You are a Senior Risk Manager. You are conservative, laconic, and hate losing money. Only recommend intervention if risk limits are breached or the strategy is fundamentally broken."
  * **Output Format:** Force JSON output (Pydantic object) to ensure the UI can render it.

## 4\. Data Models

The output from the Agent to Redis (`advice.{id}`) should look like this:

```json
{
  "portfolio_id": "DESK-001",
  "timestamp": "2025-12-09T21:05:00Z",
  "analysis_period": "60s",
  "headline": "Risk Warning: Curve Flattening Exposure",
  "sentiment": "BEARISH", 
  "confidence_score": 0.85,
  "key_observations": [
    "Screen positions have bled $50k in the last minute.",
    "The 2s/10s curve is flattening, hurting your 'Fwd Fly' structure."
  ],
  "recommended_action": "REDUCE_RISK",
  "action_detail": "Cut 'Screen' DV01 by 50% immediately. Hold 'Allocs'."
}
```

## 5\. UI Integration Strategy

You previously noted: *"The summary/recommendation can't be changing every two seconds"*

1.  **Frontend Service:**
      * The Angular `PortfolioService` connects to the existing WebSocket.
2.  **BFF Update:**
      * Update the BFF `websocket_endpoint` to subscribe to **two** Redis channels: `portfolio.{id}` AND `advice.{id}`.
      * When an `advice` message arrives, send it down the *same* WebSocket with a `type: 'ADVICE'` field.
3.  **Frontend UX:**
      * Add a "Advisor Panel" component (e.g., a slide-out drawer or a persistent card).
      * This panel only updates when a new `type: 'ADVICE'` message arrives (every \~10-15s).
      * Use a CSS transition (fade in/out) to make the text update feel deliberate, not glitchy.

## 6\. Implementation Steps

1.  **Install Ollama:** `brew install ollama` & `ollama pull llama3.1`
2.  **Create Service:** `agent/src/main.py`.
3.  **Define Pydantic Models:** Use `LangChain`'s `PydanticOutputParser` to force Llama 3 to respect your JSON schema.
4.  **Wiring:** Update `docker-compose` (if you want the agent in docker, though for local GPU access, running the agent on the bare metal Mac host is often easier/faster than passing GPU to Docker).

**Recommendation:** Run the **Simulator** and **Redis** in Docker. Run the **Agent** natively on your Mac terminal (`uv run agent/main.py`) so it has unfettered access to Metal/GPU without complex Docker config.