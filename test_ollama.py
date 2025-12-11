"""
Test script to verify Ollama integration and measure inference time.
Tests the AI advisor with sample market data.

Prerequisites:
- Ollama installed and running: ollama serve
- Model pulled: ollama pull llama3.1:8b-instruct-q4_K_M

Usage:
    python test_ollama.py
"""
import time
import json
from datetime import datetime, timezone
from langchain_community.llms import Ollama
from langchain.prompts import PromptTemplate
from langchain.output_parsers import PydanticOutputParser
from pydantic import BaseModel, Field
from typing import List, Literal


# Copy of the MarketAdvice model from agent/src/models.py
SentimentType = Literal["BULLISH", "BEARISH", "NEUTRAL", "WARNING"]
ActionType = Literal["REDUCE_RISK", "INCREASE_RISK", "REBALANCE", "HOLD", "HEDGE", "TAKE_PROFIT"]


class MarketAdvice(BaseModel):
    """AI-generated market advice"""
    portfolio_id: str = Field(..., description="Portfolio identifier")
    timestamp: str = Field(..., description="ISO 8601 timestamp of analysis")
    analysis_period: str = Field(default="60s", description="Time window analyzed")
    headline: str = Field(..., description="Brief summary headline (max 100 chars)", max_length=100)
    sentiment: SentimentType = Field(..., description="Overall market sentiment assessment")
    confidence_score: float = Field(..., ge=0.0, le=1.0, description="Confidence in recommendation (0.0 to 1.0)")
    key_observations: List[str] = Field(..., description="List of 2-4 key market observations", min_length=1, max_length=5)
    recommended_action: ActionType = Field(..., description="Recommended action type")
    action_detail: str = Field(..., description="Specific actionable recommendation", max_length=300)


def create_prompt_template(output_parser: PydanticOutputParser) -> PromptTemplate:
    """Create the advisor prompt template."""
    template = """You are a Senior Risk Manager at a rates trading desk. You are conservative, laconic, and hate losing money. Only recommend intervention if risk limits are breached or the strategy is fundamentally broken.

You are analyzing a rates trading portfolio over the last {analysis_window}. Your job is to provide actionable risk management advice.

## Current Market State
Portfolio ID: {portfolio_id}
Current Time: {current_time}
Total P&L: ${total_pnl:,.0f}
Total DV01: ${total_dv01:,.0f}
Market Change: {market_bps_change:.2f} bps

## Recent Trends ({analysis_window})
P&L Trend: {pnl_trend}
P&L Range: ${pnl_min:,.0f} to ${pnl_max:,.0f}
P&L Velocity: ${pnl_velocity:,.0f}/sec
DV01 Change: {dv01_change_pct:+.1f}%

## Group Breakdown
{group_breakdown}

## Risk Context
- Screen positions are directional bets (high risk/reward)
- Allocs are client flow (partially hedged, can have bid/offer bounce)
- Fwd Fly are curve bets (sensitive to shape changes)
- Junk positions tend to bleed slowly ($5/tick)
- Large DV01 means high interest rate sensitivity

## Your Task
Analyze the data above and provide ONE clear recommendation. Be specific about which groups to adjust.

Remember:
- Only recommend action if there's a real problem (>$10k loss, extreme DV01, or structural issues)
- If the portfolio is stable and within risk limits, recommend HOLD
- Be brief and specific
- Focus on what matters most RIGHT NOW

{format_instructions}

Output your analysis as valid JSON:"""

    return PromptTemplate(
        template=template,
        input_variables=[
            "portfolio_id",
            "current_time",
            "total_pnl",
            "total_dv01",
            "market_bps_change",
            "analysis_window",
            "pnl_trend",
            "pnl_min",
            "pnl_max",
            "pnl_velocity",
            "dv01_change_pct",
            "group_breakdown",
        ],
        partial_variables={
            "format_instructions": output_parser.get_format_instructions()
        }
    )


def test_ollama_integration():
    """Test Ollama with sample market data."""

    print("=" * 80)
    print("Testing Ollama Integration")
    print("=" * 80)
    print()

    # Initialize Ollama
    print("1. Initializing Ollama...")
    model_name = "llama3.1:8b-instruct-q4_K_M"
    # model_name = "phi3.5:3.8b"
    ollama_base_url = "http://localhost:11434"

    llm = Ollama(
        model=model_name,
        base_url=ollama_base_url,
        temperature=0.3,
    )
    print(f"   ✓ Connected to {ollama_base_url}")
    print(f"   ✓ Model: {model_name}")
    print()

    # Setup output parser
    print("2. Setting up output parser...")
    output_parser = PydanticOutputParser(pydantic_object=MarketAdvice)
    prompt_template = create_prompt_template(output_parser)
    print("   ✓ Pydantic output parser configured")
    print()

    # Sample market data (showing significant losses)
    print("3. Preparing sample market data...")
    sample_data = {
        "portfolio_id": "DESK-001",
        "current_time": datetime.now(timezone.utc).isoformat(),
        "total_pnl": -45230.50,  # Significant loss
        "total_dv01": 125000,     # High DV01
        "market_bps_change": 3.5, # Market moved against us
        "analysis_window": "60s",
        "pnl_trend": "FALLING",
        "pnl_min": -48000,
        "pnl_max": -35000,
        "pnl_velocity": -220.5,   # Bleeding $220/sec
        "dv01_change_pct": 8.5,
        "group_breakdown": """  SCR-001 (Screen): NPV=$125,000, PnL=-$35,000, DV01=$75,000
  ALC-001 (Allocs): NPV=$45,230, PnL=-$5,230, DV01=$15,000
  FWD-001 (Fwd Fly): NPV=$2,500, PnL=-$1,200, DV01=$800
  BOX-001 (RX-UB Box): NPV=$1,800, PnL=-$500, DV01=$400
  3X6-001 (3x6s): NPV=$8,200, PnL=-$2,100, DV01=$5,000
  JNK-001 (Junk): NPV=$350, PnL=-$800, DV01=$300
  COV-001 (Cover Open): NPV=$6,500, PnL=-$400, DV01=$3,500"""
    }

    print("   Sample Input:")
    print(f"   - Portfolio: {sample_data['portfolio_id']}")
    print(f"   - Total PnL: ${sample_data['total_pnl']:,.2f} (LOSS)")
    print(f"   - Total DV01: ${sample_data['total_dv01']:,.0f}")
    print(f"   - Market Move: {sample_data['market_bps_change']:.2f} bps")
    print(f"   - PnL Trend: {sample_data['pnl_trend']}")
    print(f"   - Bleeding: ${sample_data['pnl_velocity']:,.2f}/sec")
    print()

    # Generate prompt
    print("4. Generating prompt...")
    prompt = prompt_template.format(**sample_data)
    print(f"   ✓ Prompt length: {len(prompt)} characters")
    print()

    # Run inference
    print("5. Running LLM inference...")
    print("   (This may take 5-10 seconds on M3...)")
    print()

    start_time = time.time()

    try:
        raw_output = llm.invoke(prompt)
        inference_time = time.time() - start_time

        print("   ✓ Inference completed")
        print(f"   ✓ Time: {inference_time:.2f} seconds")
        print()

        # Parse output
        print("6. Parsing output...")
        try:
            advice = output_parser.parse(raw_output)

            print("   ✓ Successfully parsed to MarketAdvice object")
            print()

            # Display results
            print("=" * 80)
            print("GENERATED ADVICE")
            print("=" * 80)
            print()
            print(f"Headline:       {advice.headline}")
            print(f"Sentiment:      {advice.sentiment}")
            print(f"Confidence:     {advice.confidence_score:.0%}")
            print(f"Action:         {advice.recommended_action}")
            print()
            print("Key Observations:")
            for i, obs in enumerate(advice.key_observations, 1):
                print(f"  {i}. {obs}")
            print()
            print("Recommended Action:")
            print(f"  {advice.action_detail}")
            print()

            # Validation checks
            print("=" * 80)
            print("VALIDATION CHECKS")
            print("=" * 80)
            print()

            checks = [
                ("Sentiment is valid enum", advice.sentiment in ["BULLISH", "BEARISH", "NEUTRAL", "WARNING"]),
                ("Action is valid enum", advice.recommended_action in ["REDUCE_RISK", "INCREASE_RISK", "REBALANCE", "HOLD", "HEDGE", "TAKE_PROFIT"]),
                ("Confidence in range [0,1]", 0.0 <= advice.confidence_score <= 1.0),
                ("Has observations (1-5)", 1 <= len(advice.key_observations) <= 5),
                ("Headline under 100 chars", len(advice.headline) <= 100),
                ("Action detail under 300 chars", len(advice.action_detail) <= 300),
                ("Portfolio ID matches", advice.portfolio_id == sample_data["portfolio_id"]),
            ]

            all_passed = True
            for check_name, passed in checks:
                status = "✓" if passed else "✗"
                print(f"  {status} {check_name}")
                if not passed:
                    all_passed = False

            print()

            if all_passed:
                print("🎉 All validation checks passed!")
            else:
                print("⚠️  Some validation checks failed")

            print()

            # Performance summary
            print("=" * 80)
            print("PERFORMANCE SUMMARY")
            print("=" * 80)
            print()
            print(f"Inference Time:    {inference_time:.2f}s")
            print(f"Tokens (approx):   ~{len(raw_output.split())} words")
            print(f"Speed:             ~{len(raw_output.split())/inference_time:.1f} words/sec")
            print()

            if inference_time < 5:
                print("✓ Excellent performance (under 5s)")
            elif inference_time < 10:
                print("✓ Good performance (5-10s)")
            else:
                print("⚠️  Slow performance (over 10s) - consider using a smaller model")

            print()

            # JSON output
            print("=" * 80)
            print("JSON OUTPUT (for Redis)")
            print("=" * 80)
            print()
            print(json.dumps(advice.model_dump(), indent=2))
            print()

        except Exception as e:
            print(f"   ✗ Failed to parse output: {e}")
            print()
            print("Raw output:")
            print(raw_output)
            print()
            return False

    except Exception as e:
        print(f"   ✗ Inference failed: {e}")
        print()
        return False

    return True


if __name__ == "__main__":
    print()

    # Check if required packages are installed
    try:
        import langchain
        import langchain_community
        from pydantic import BaseModel
    except ImportError as e:
        print("Error: Missing required packages")
        print()
        print("Please install:")
        print("  pip install langchain langchain-community pydantic")
        print()
        exit(1)

    # Run test
    success = test_ollama_integration()

    print()
    print("=" * 80)

    if success:
        print("✓ Ollama integration test PASSED")
        print()
        print("Next steps:")
        print("  1. Start the full stack: docker-compose up --build")
        print("  2. Open http://localhost:4200")
        print("  3. Watch the AI advisor panel for recommendations")
    else:
        print("✗ Ollama integration test FAILED")
        print()
        print("Troubleshooting:")
        print("  1. Ensure Ollama is running: ollama serve")
        print("  2. Ensure model is pulled: ollama pull llama3.1:8b-instruct-q4_K_M")
        print("  3. Check Ollama logs for errors")

    print("=" * 80)
    print()
