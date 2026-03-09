"""
ShopSense LangGraph Workflow — The orchestration backbone.

This module defines the StateGraph that wires all agents together.
LangGraph gives us:
  - Typed state passing between nodes
  - Conditional routing (image vs text paths)
  - Automatic state merging via reducers
  - Built-in support for streaming and checkpointing

GRAPH TOPOLOGY:
  InputAgent → (conditional) → ImageAgent or SearchAgent
                                     ↓
                                SearchAgent (if coming from ImageAgent)
                                     ↓
                                PriceAgent
                                     ↓
                                ReviewAgent
                                     ↓
                            RecommendationAgent
                                     ↓
                            ResponseFormatterAgent

WHY conditional edges?
  Text inputs don't need image processing. Skipping the ImageAgent
  saves ~2s of CLIP inference + a GPT-4V call (~$0.01/request).
  At 1000 req/day, that's $10/day saved on text-only queries.
"""

from __future__ import annotations

from typing import Any, Literal

from langgraph.graph import END, StateGraph

from backend.ai.agents.formatter_agent import FormatterAgent
from backend.ai.agents.image_agent import ImageAgent
from backend.ai.agents.input_agent import InputAgent
from backend.ai.agents.price_agent import PriceAgent
from backend.ai.agents.recommendation_agent import RecommendationAgent
from backend.ai.agents.review_agent import ReviewAgent
from backend.ai.agents.search_agent import SearchAgent
from backend.ai.workflows.state import SharedState


# ---------------------------------------------------------------------------
# Agent Singletons
# ---------------------------------------------------------------------------
# Agents are stateless, so we instantiate once and reuse across requests.
# This avoids re-initializing loguru bindings and config on every call.

_input_agent = InputAgent()
_image_agent = ImageAgent()
_search_agent = SearchAgent()
_price_agent = PriceAgent()
_review_agent = ReviewAgent()
_recommendation_agent = RecommendationAgent()
_formatter_agent = FormatterAgent()


# ---------------------------------------------------------------------------
# Node Functions
# ---------------------------------------------------------------------------
# Each function signature matches LangGraph's expected (state) -> partial_state
# pattern. We delegate to agent.run() which handles lifecycle management.


async def input_node(state: SharedState) -> dict[str, Any]:
    """Normalize raw user input into a unified format."""
    return await _input_agent.run(state)


async def image_node(state: SharedState) -> dict[str, Any]:
    """Extract semantic meaning from product images via CLIP + GPT-4V."""
    return await _image_agent.run(state)


async def search_node(state: SharedState) -> dict[str, Any]:
    """Find matching product listings across e-commerce platforms."""
    return await _search_agent.run(state)


async def price_node(state: SharedState) -> dict[str, Any]:
    """Normalize prices, remove outliers, compute trends."""
    return await _price_agent.run(state)


async def review_node(state: SharedState) -> dict[str, Any]:
    """Fetch reviews and extract structured insights via LLM."""
    return await _review_agent.run(state)


async def recommendation_node(state: SharedState) -> dict[str, Any]:
    """Score the product and generate buy/skip/wait recommendation."""
    return await _recommendation_agent.run(state)


async def formatter_node(state: SharedState) -> dict[str, Any]:
    """Assemble final API response with all agent outputs + metadata."""
    return await _formatter_agent.run(state)


# ---------------------------------------------------------------------------
# Routing Logic
# ---------------------------------------------------------------------------


def route_after_input(state: SharedState) -> Literal["image_agent", "search_agent"]:
    """Decide whether to run image processing based on input type.
    
    WHY not always run both?
      Cost + latency. CLIP inference takes ~1s on CPU, and GPT-4V
      costs ~$0.01 per image. For text queries, we skip directly
      to search, saving both time and money.
    """
    input_type = state.get("input_type", "text")
    if input_type == "image":
        return "image_agent"
    # For both "text" and "url" inputs, we go straight to search.
    # URL inputs have their product name extracted by InputAgent,
    # so they don't need image processing.
    return "search_agent"


# ---------------------------------------------------------------------------
# Graph Construction
# ---------------------------------------------------------------------------


def build_shopsense_graph() -> StateGraph:
    """Construct and compile the ShopSense agent workflow graph.
    
    Returns a compiled StateGraph ready for invocation via:
        graph = build_shopsense_graph()
        result = await graph.ainvoke(initial_state)
    
    The graph enforces the following invariants:
      1. InputAgent always runs first (normalizes input)
      2. ImageAgent only runs for image inputs (cost optimization)
      3. Agents run sequentially (each depends on previous output)
      4. FormatterAgent always runs last (assembles response)
      5. Errors are collected, never raised (graceful degradation)
    """
    # Create the graph with our SharedState schema
    graph = StateGraph(SharedState)

    # --- Add nodes ---
    graph.add_node("input_agent", input_node)
    graph.add_node("image_agent", image_node)
    graph.add_node("search_agent", search_node)
    graph.add_node("price_agent", price_node)
    graph.add_node("review_agent", review_node)
    graph.add_node("recommendation_agent", recommendation_node)
    graph.add_node("formatter_agent", formatter_node)

    # --- Set entry point ---
    graph.set_entry_point("input_agent")

    # --- Add edges ---
    # Conditional: image input → ImageAgent, else → SearchAgent
    graph.add_conditional_edges(
        "input_agent",
        route_after_input,
        {
            "image_agent": "image_agent",
            "search_agent": "search_agent",
        },
    )

    # ImageAgent always feeds into SearchAgent
    # (it generates search_queries from the image analysis)
    graph.add_edge("image_agent", "search_agent")

    # Linear pipeline from search onward
    graph.add_edge("search_agent", "price_agent")
    graph.add_edge("price_agent", "review_agent")
    graph.add_edge("review_agent", "recommendation_agent")
    graph.add_edge("recommendation_agent", "formatter_agent")

    # FormatterAgent is the terminal node
    graph.add_edge("formatter_agent", END)

    return graph.compile()


# ---------------------------------------------------------------------------
# Module-level compiled graph (import and use directly)
# ---------------------------------------------------------------------------

shopsense_graph = build_shopsense_graph()
