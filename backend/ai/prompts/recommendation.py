"""
Prompt Templates — Recommendation Generation.

The recommendation prompt receives the full analysis context and produces
natural language reasoning for the buy/skip/wait verdict.

WHY GPT-4 for reasoning and not just the score?
  Users don't trust a number. They trust "This TV is $200 below its
  90-day average and 89% of reviews praise picture quality."
  The LLM turns data into trust.
"""

RECOMMENDATION_REASONING_PROMPT = """You are a consumer purchasing advisor. Based on the following product analysis data, write a concise recommendation.

PRODUCT: {product_name}
VERDICT: {verdict} (score: {score:.2f}/1.00)

PRICE DATA:
- Best price: ${best_price:.2f} on {best_platform}
- Average price: ${avg_price:.2f}
- Price range: ${min_price:.2f} - ${max_price:.2f}
- 90-day trend: {trend_direction} ({trend_pct:+.1f}%)

REVIEW DATA:
- Overall sentiment: {sentiment:.0%} positive
- Quality score: {quality_score:.1f}/10
- Reviews analyzed: {total_reviews}
- Top pro: {top_pro}
- Top con: {top_con}

Write exactly 3 bullet points explaining the {verdict} recommendation.
Rules:
- Each bullet must be under 20 words
- Reference specific numbers (prices, percentages, scores)
- Be direct and actionable, not salesy
- If WAIT: mention the price trend
- If BUY: highlight the value proposition
- If SKIP/CONSIDER: explain what's missing

Return ONLY a JSON array of 3 strings:
["bullet 1", "bullet 2", "bullet 3"]"""


RECOMMENDATION_INSUFFICIENT_DATA_PROMPT = """Limited data is available for this product analysis.

Available data:
{available_data}

Missing data:
{missing_data}

Write 2 bullet points:
1. What we know and can recommend based on available data
2. What the user should investigate further before purchasing

Return ONLY a JSON array of 2 strings:
["bullet 1", "bullet 2"]"""
