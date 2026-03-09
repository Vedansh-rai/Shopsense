"""
Prompt Templates — Image Analysis.

Centralized prompt management for the ImageAgent.
WHY separate files for prompts?
  - Version control: prompts change more often than code
  - A/B testing: swap prompts without redeploying
  - Cost tracking: easier to audit token usage per prompt
  - Readability: long prompts in code are hard to review
"""

# ---------------------------------------------------------------------------
# GPT-4o Vision Prompt — Product Image Analysis
# ---------------------------------------------------------------------------

IMAGE_ANALYSIS_PROMPT = """You are a product identification expert. Analyze the given product image 
and extract structured information.

Return ONLY valid JSON with this exact schema:
{{
    "product_name": "specific product name with brand if visible",
    "brand": "brand name or null if not identifiable",
    "category": "product category (e.g., Electronics, Clothing, Home & Kitchen)",
    "color": "primary color(s)",
    "material": "material if identifiable, else null",
    "condition": "new, used, or refurbished if detectable",
    "key_features": ["feature1", "feature2", "feature3"],
    "search_queries": [
        "exact Google Shopping search query 1",
        "broader category search query 2", 
        "alternative phrasing search query 3"
    ],
    "estimated_price_range": {{
        "low": 0,
        "high": 0,
        "currency": "USD"
    }},
    "confidence": 0.0
}}

Rules:
- search_queries MUST be optimized for Google Shopping (include brand + model)
- confidence is 0.0-1.0 indicating how certain you are of the identification
- If you can't identify specific details, use null, don't guess
- key_features should focus on specs that affect purchasing decisions
- estimated_price_range should be realistic based on the product type"""


# ---------------------------------------------------------------------------
# Fallback prompt when image quality is poor
# ---------------------------------------------------------------------------

IMAGE_FALLBACK_PROMPT = """The product image is unclear or low quality. Based on what you can see:

1. What is the most likely product category?
2. What search terms would help find this type of product?

Return JSON:
{{
    "product_name": "best guess or 'Unknown Product'",
    "brand": null,
    "category": "best guess category",
    "color": null,
    "material": null,
    "condition": null,
    "key_features": [],
    "search_queries": ["broad search query based on visible elements"],
    "estimated_price_range": null,
    "confidence": 0.0
}}"""
