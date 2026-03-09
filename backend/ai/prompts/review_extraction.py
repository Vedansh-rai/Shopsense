"""
Prompt Templates — Review Extraction.

These prompts are carefully engineered for structured JSON output.
Token budget: each batch of 5 reviews ≈ 800 input tokens + 400 output tokens.
At $0.01/1K tokens (GPT-4), processing 20 reviews costs ~$0.05.
"""

REVIEW_EXTRACTION_PROMPT = """You are a product analyst specializing in consumer review analysis.

Given the following product reviews, extract structured insights.

REVIEWS:
{reviews_text}

Analyze these reviews and return ONLY valid JSON with this exact schema:
{{
    "pros": [
        {{"point": "specific positive aspect", "frequency_pct": 0}}
    ],
    "cons": [
        {{"point": "specific negative aspect", "frequency_pct": 0}}
    ],
    "overall_sentiment": 0.0,
    "verified_purchase_ratio": 0.0,
    "common_use_cases": ["use case 1", "use case 2"],
    "quality_score": 0.0
}}

Rules:
- frequency_pct = percentage of reviews mentioning this point (1-100)
- overall_sentiment = 0.0 (very negative) to 1.0 (very positive)
- verified_purchase_ratio = fraction of reviews from verified buyers (0.0-1.0)
- quality_score = 0.0 to 10.0, derived from review content (not just ratings)
- Deduplicate similar points (e.g., "battery life" and "long battery" = one point)
- Sort pros and cons by frequency_pct descending
- Maximum 5 pros and 5 cons per batch
- Be specific: "excellent noise cancellation" not just "good quality"
- No explanation text, return ONLY the JSON"""


REVIEW_MERGE_PROMPT = """You are combining multiple batches of product review analysis.

BATCH RESULTS:
{batch_results}

Merge these into a single analysis. Rules:
- Combine similar pros/cons across batches
- Recalculate frequency_pct based on total reviews across all batches
- Average the sentiment and quality scores
- Deduplicate common_use_cases
- Keep top 7 pros and top 7 cons maximum

Return ONLY valid JSON with the same schema as the individual batches."""
