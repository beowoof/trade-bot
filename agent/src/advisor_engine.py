"""
AI Advisor Engine using LangChain + Ollama.
Handles prompt engineering and structured output generation.
"""
import logging
from typing import Optional
from datetime import datetime, timezone
from langchain_community.llms import Ollama
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import PydanticOutputParser

from .models import MarketAdvice, MarketSnapshot, HistoryBuffer

logger = logging.getLogger(__name__)


class AdvisorEngine:
    """
    LangChain-based advisor that generates structured trading recommendations.
    """

    def __init__(
        self,
        model_name: str = "llama3.1:8b-instruct-q4_K_M",
        ollama_base_url: str = "http://localhost:11434"
    ):
        """
        Initialize the advisor engine.

        Args:
            model_name: Ollama model identifier
            ollama_base_url: Ollama server URL
        """
        self.model_name = model_name
        self.llm = Ollama(
            model=model_name,
            base_url=ollama_base_url,
            temperature=0.3,  # Lower temperature for more stable, conservative advice
        )

        # Setup output parser for structured JSON
        self.output_parser = PydanticOutputParser(pydantic_object=MarketAdvice)

        # Create prompt template
        self.prompt_template = self._create_prompt_template()

        logger.info(f"Initialized AdvisorEngine with model: {model_name}")

    def _create_prompt_template(self) -> PromptTemplate:
        """
        Create the prompt template with persona and instructions.
        """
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
                "format_instructions": self.output_parser.get_format_instructions()
            }
        )

    def generate_advice(
        self,
        snapshot: MarketSnapshot,
        history: HistoryBuffer
    ) -> Optional[MarketAdvice]:
        """
        Generate trading advice based on current market state and history.

        Args:
            snapshot: Latest market snapshot
            history: Rolling history buffer

        Returns:
            MarketAdvice object or None if generation fails
        """
        try:
            # Calculate trend data
            pnl_min, pnl_max = history.get_pnl_range()
            pnl_trend = history.get_pnl_trend()

            # Format group breakdown
            group_breakdown = self._format_group_breakdown(snapshot.groups)

            # Build prompt inputs
            prompt_inputs = {
                "portfolio_id": snapshot.portfolio_id,
                "current_time": datetime.now(timezone.utc).isoformat(),
                "total_pnl": snapshot.total_pnl,
                "total_dv01": snapshot.total_dv01,
                "market_bps_change": snapshot.market_bps_change,
                "analysis_window": f"{history.max_size * 2}s",
                "pnl_trend": pnl_trend,
                "pnl_min": pnl_min,
                "pnl_max": pnl_max,
                "pnl_velocity": snapshot.pnl_velocity,
                "dv01_change_pct": snapshot.dv01_change_pct,
                "group_breakdown": group_breakdown,
            }

            # Generate prompt
            prompt = self.prompt_template.format(**prompt_inputs)

            logger.debug(f"Generating advice for {snapshot.portfolio_id}")

            # Call LLM
            raw_output = self.llm.invoke(prompt)

            logger.debug(f"Raw LLM output: {raw_output}")

            # Parse output
            advice = self.output_parser.parse(raw_output)

            logger.info(
                f"Generated advice: {advice.headline} "
                f"[{advice.sentiment}, confidence={advice.confidence_score:.2f}]"
            )

            return advice

        except Exception as e:
            logger.error(f"Failed to generate advice: {e}", exc_info=True)
            return None

    def _format_group_breakdown(self, groups: dict) -> str:
        """Format group metrics for prompt."""
        lines = []
        for group_id, metrics in groups.items():
            npv = metrics.get("npv", 0)
            day_pnl = metrics.get("day_pnl", 0)
            dv01 = metrics.get("dv01", 0)

            # Determine group category from ID
            category = "Unknown"
            if "SCR" in group_id:
                category = "Screen"
            elif "ALC" in group_id:
                category = "Allocs"
            elif "FWD" in group_id:
                category = "Fwd Fly"
            elif "BOX" in group_id:
                category = "RX-UB Box"
            elif "3X6" in group_id:
                category = "3x6s"
            elif "JNK" in group_id:
                category = "Junk"
            elif "COV" in group_id:
                category = "Cover Open"

            lines.append(
                f"  {group_id} ({category}): "
                f"NPV=${npv:,.0f}, PnL=${day_pnl:+,.0f}, DV01=${dv01:,.0f}"
            )

        return "\n".join(lines)
