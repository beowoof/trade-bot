# Speed Optimization Guide

Your test showed **18.71 seconds** inference time, which is too slow. Here are solutions ordered by ease of implementation:

## Quick Wins (Immediate)

### Option 1: Switch to Phi-3.5 (Recommended)

**Fastest solution** - Just change the model, no code changes needed.

```bash
# Pull the model
ollama pull phi3.5:3.8b

# Update docker-compose.yml line 81:
- OLLAMA_MODEL=phi3.5:3.8b
```

**Expected time:** 3-5 seconds (3-4x faster)
**Trade-off:** Slightly less sophisticated but still good for financial reasoning

### Option 2: Use Llama 3.2

Newer model with better optimizations:

```bash
ollama pull llama3.2:3b
```

**Expected time:** 5-8 seconds
**Trade-off:** Good balance of speed and capability

### Option 3: Use Qwen 2.5 (Excellent for Finance)

Alibaba's model, specifically good at structured output:

```bash
ollama pull qwen2.5:3b
```

**Expected time:** 4-6 seconds
**Trade-off:** Excellent JSON adherence, good financial knowledge

## Medium Effort

### Option 4: Increase Analysis Interval

Make the advisor run less frequently:

```yaml
# docker-compose.yml line 81
- ANALYSIS_INTERVAL=20  # Instead of 10
```

Users won't mind waiting 20 seconds between updates if each one is thoughtful.

### Option 5: Reduce Prompt Length

The current prompt is 3676 characters. Cut it to ~1500:

Replace `agent/src/advisor_engine.py` `_create_prompt_template()` with:

```python
def _create_prompt_template(self) -> PromptTemplate:
    """Shortened prompt for faster inference."""
    template = """Risk Manager Analysis

Portfolio: {portfolio_id}
P&L: ${total_pnl:,.0f} ({pnl_trend})
DV01: ${total_dv01:,.0f} (change: {dv01_change_pct:+.1f}%)
Market: {market_bps_change:.2f} bps
Bleeding: ${pnl_velocity:,.0f}/sec

{group_breakdown}

Recommend action if losses >$10k or extreme risk. Otherwise HOLD.

{format_instructions}

JSON:"""

    return PromptTemplate(
        template=template,
        input_variables=[
            "portfolio_id", "total_pnl", "total_dv01", "market_bps_change",
            "pnl_trend", "pnl_velocity", "dv01_change_pct", "group_breakdown"
        ],
        partial_variables={
            "format_instructions": self.output_parser.get_format_instructions()
        }
    )
```

**Expected improvement:** 20-30% faster

## Advanced Options

### Option 6: Use Quantized Models

Already using q4_K_M (4-bit quantization). Could try:

```bash
# Even more aggressive quantization
ollama pull llama3.1:8b-instruct-q3_K_M  # 3-bit
```

**Expected improvement:** 10-15% faster
**Trade-off:** Slightly lower quality

### Option 7: GPU Optimization

Ensure Ollama is using Metal properly:

```bash
# Check Ollama settings
ollama show llama3.1:8b-instruct-q4_K_M

# Verify GPU usage during inference
sudo powermetrics --samplers gpu_power -i 1000 -n 1
```

### Option 8: Streaming Output (Advanced)

Instead of waiting for full completion, stream tokens and parse when complete:

```python
# In advisor_engine.py
from langchain.callbacks.streaming_stdout import StreamingStdOutCallbackHandler

self.llm = Ollama(
    model=model_name,
    base_url=ollama_base_url,
    temperature=0.3,
    callbacks=[StreamingStdOutCallbackHandler()]  # Stream output
)
```

This won't make it faster but provides visual feedback.

## Recommended Immediate Action

**Do this right now:**

```bash
# 1. Pull Phi-3.5
ollama pull phi3.5:3.8b

# 2. Update docker-compose.yml
# Change line 81 from:
- OLLAMA_MODEL=llama3.1:8b-instruct-q4_K_M
# To:
- OLLAMA_MODEL=phi3.5:3.8b

# 3. Optionally increase interval (line 81)
- ANALYSIS_INTERVAL=15  # Or 20

# 4. Restart
docker-compose down
docker-compose up --build
```

**Expected result:**
- Inference: 3-5 seconds (down from 18.71s)
- Analysis every 15s instead of 10s
- Still good quality recommendations

## Model Comparison

| Model | Size | Speed | Quality | Finance | Best For |
|-------|------|-------|---------|---------|----------|
| llama3.1:8b-q4 | 4.7GB | 18s ⚠️ | ★★★★★ | ★★★★★ | Accuracy |
| phi3.5:3.8b | 2.2GB | 4s ✓ | ★★★★☆ | ★★★★☆ | **Speed/Quality** |
| llama3.2:3b | 2GB | 6s ✓ | ★★★★☆ | ★★★★☆ | Balance |
| qwen2.5:3b | 2GB | 5s ✓ | ★★★★☆ | ★★★★★ | Structured output |
| gemma2:2b | 1.6GB | 3s ✓ | ★★★☆☆ | ★★★☆☆ | Max speed |
| llama3.2:1b | 1.3GB | 2s ✓ | ★★★☆☆ | ★★★☆☆ | Ultra fast |

**Winner for this use case:** `phi3.5:3.8b` or `qwen2.5:3b`

## Testing

After making changes, test again:

```bash
# Update test script to use new model
# Edit test_ollama.py line 115:
model_name = "phi3.5:3.8b"  # Or whatever you chose

# Run test
python test_ollama.py
```

Target: **Under 8 seconds** for good UX, **under 5 seconds** for excellent UX.
