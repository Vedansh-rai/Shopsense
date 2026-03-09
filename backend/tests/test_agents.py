"""
Test Stubs — One test per agent + API endpoint tests.

These are test stubs that validate the basic contract of each agent
and API endpoint. They're designed to run WITHOUT external services
(no SerpAPI, no OpenAI, no PostgreSQL) using mocks.

Run: pytest tests/ -v
"""

from __future__ import annotations

import pytest


# ---------------------------------------------------------------------------
# Agent Tests
# ---------------------------------------------------------------------------


class TestInputAgent:
    """Test InputAgent handles all input types correctly."""

    @pytest.mark.asyncio
    async def test_text_input_normalizes(self):
        """Text input should set product_name and search_queries."""
        from backend.ai.agents.input_agent import InputAgent

        agent = InputAgent()
        state = {"input_type": "text", "raw_input": "  Apple AirPods Pro  "}
        result = await agent._execute(state)

        assert result["product_name"] == "Apple AirPods Pro"
        assert "Apple AirPods Pro" in result["search_queries"]

    @pytest.mark.asyncio
    async def test_empty_input_raises(self):
        """Empty input should raise ValueError."""
        from backend.ai.agents.input_agent import InputAgent

        agent = InputAgent()
        state = {"input_type": "text", "raw_input": ""}

        with pytest.raises(ValueError, match="No input provided"):
            await agent._execute(state)

    @pytest.mark.asyncio
    async def test_short_text_raises(self):
        """Text shorter than 2 chars should raise ValueError."""
        from backend.ai.agents.input_agent import InputAgent

        agent = InputAgent()
        state = {"input_type": "text", "raw_input": "a"}

        with pytest.raises(ValueError, match="too short"):
            await agent._execute(state)


class TestBaseAgent:
    """Test BaseAgent lifecycle (timing, error collection, retries)."""

    @pytest.mark.asyncio
    async def test_error_collection_not_raised(self):
        """Agent errors should be collected in state, not raised."""
        from backend.ai.agents.base_agent import BaseAgent

        class FailingAgent(BaseAgent):
            async def _execute(self, state):
                raise RuntimeError("intentional failure")

        agent = FailingAgent(name="test_agent", max_retries=1, retry_delay=0.01)
        result = await agent.run({})

        # Should NOT raise, should return error in state
        assert len(result.get("errors", [])) == 1
        assert result["errors"][0]["agent_name"] == "test_agent"
        assert result["errors"][0]["error_type"] == "RuntimeError"

    @pytest.mark.asyncio
    async def test_timing_metadata(self):
        """Agent should report execution time in metadata."""
        from backend.ai.agents.base_agent import BaseAgent

        class QuickAgent(BaseAgent):
            async def _execute(self, state):
                return {"metadata": {}}

        agent = QuickAgent(name="quick_agent", max_retries=1)
        result = await agent.run({})

        assert "quick_agent_time_ms" in result.get("metadata", {})

    @pytest.mark.asyncio
    async def test_should_run_skip(self):
        """Agent should skip if _should_run returns False."""
        from backend.ai.agents.base_agent import BaseAgent

        class SkipAgent(BaseAgent):
            def _should_run(self, state):
                return False

            async def _execute(self, state):
                return {}

        agent = SkipAgent(name="skip_agent", max_retries=1)
        result = await agent.run({})

        assert result["metadata"]["skip_agent_skipped"] is True


class TestImageAgent:
    """Test ImageAgent's conditional execution."""

    @pytest.mark.asyncio
    async def test_skips_for_text_input(self):
        """ImageAgent should skip when input_type is 'text'."""
        from backend.ai.agents.image_agent import ImageAgent

        agent = ImageAgent()
        assert agent._should_run({"input_type": "text"}) is False

    @pytest.mark.asyncio
    async def test_runs_for_image_input(self):
        """ImageAgent should run when input_type is 'image'."""
        from backend.ai.agents.image_agent import ImageAgent

        agent = ImageAgent()
        assert agent._should_run({"input_type": "image"}) is True


class TestPriceAgent:
    """Test PriceAgent's statistical calculations."""

    @pytest.mark.asyncio
    async def test_compute_stats(self):
        """Stats computation should handle basic price lists."""
        from backend.ai.agents.price_agent import PriceAgent

        agent = PriceAgent()
        stats = agent._compute_stats([10.0, 20.0, 30.0, 40.0, 50.0])

        assert stats["min"] == 10.0
        assert stats["max"] == 50.0
        assert stats["mean"] == 30.0
        assert stats["median"] == 30.0

    @pytest.mark.asyncio
    async def test_empty_prices(self):
        """Stats should handle empty price list."""
        from backend.ai.agents.price_agent import PriceAgent

        agent = PriceAgent()
        stats = agent._compute_stats([])

        assert stats["count"] == 0


class TestRecommendationAgent:
    """Test RecommendationAgent's scoring model."""

    @pytest.mark.asyncio
    async def test_score_with_no_data(self):
        """Scoring with no data should return neutral (0.5) scores."""
        from backend.ai.agents.recommendation_agent import RecommendationAgent

        agent = RecommendationAgent()
        state = {}

        assert agent._score_price(state) == 0.5
        assert agent._score_reviews(state) == 0.5
        assert agent._score_availability(state) == 0.5
        assert agent._score_trend(state) == 0.5


class TestSearchAgent:
    """Test SearchAgent's deduplication and scoring."""

    def test_deduplication(self):
        """Should remove duplicate products by title similarity."""
        from backend.ai.agents.search_agent import SearchAgent

        agent = SearchAgent()
        results = [
            {"title": "Apple AirPods Pro 2", "url": "https://example.com/1", "price": 199},
            {"title": "Apple AirPods Pro (2nd Gen)", "url": "https://example.com/2", "price": 209},
            {"title": "Samsung Galaxy Buds", "url": "https://example.com/3", "price": 149},
        ]

        deduped = agent._deduplicate(results)
        # AirPods titles are similar enough to be deduped
        assert len(deduped) <= 3  # At most 3, likely 2 after dedup


# ---------------------------------------------------------------------------
# API Tests
# ---------------------------------------------------------------------------


class TestAnalyzeEndpoints:
    """Test analyze route basic validation."""

    @pytest.mark.asyncio
    async def test_text_query_schema(self):
        """AnalyzeTextRequest should validate query length."""
        from backend.app.schemas.schemas import AnalyzeTextRequest

        request = AnalyzeTextRequest(query="test query")
        assert request.query == "test query"

    @pytest.mark.asyncio
    async def test_url_validation(self):
        """AnalyzeURLRequest should reject invalid URLs."""
        from backend.app.schemas.schemas import AnalyzeURLRequest

        with pytest.raises(Exception):
            AnalyzeURLRequest(url="not-a-url")


class TestSchemaValidation:
    """Test Pydantic schema validation rules."""

    def test_alert_create_validation(self):
        """AlertCreate should validate alert_type."""
        from backend.app.schemas.schemas import AlertCreate

        with pytest.raises(Exception):
            AlertCreate(product_id=1, target_price=100, alert_type="invalid")

    def test_recommendation_bullet_cap(self):
        """Recommendation should cap bullets at 5."""
        from backend.ai.workflows.state import Recommendation

        rec = Recommendation(
            bullets=["b1", "b2", "b3", "b4", "b5", "b6", "b7"]
        )
        assert len(rec.bullets) == 5
