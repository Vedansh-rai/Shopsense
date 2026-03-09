"""
BaseAgent — Abstract foundation for all ShopSense agents.

WHY an abstract base class?
  Every agent in the pipeline shares the same lifecycle:
    1. Validate preconditions (can I run given current state?)
    2. Execute core logic
    3. Record timing + errors into shared state
    4. Return partial state update

  By encoding this in a base class, we guarantee:
  - Consistent structured logging across all agents
  - Automatic timing instrumentation (feeds Grafana dashboards)
  - Fault isolation: exceptions are caught, wrapped in AgentError,
    and appended to state — never raised to crash the pipeline
  - A single place to add cross-cutting concerns (tracing, cost tracking)

DESIGN NOTE:
  Agents are stateless. All state lives in the SharedState dict.
  This makes agents swappable, testable in isolation, and safe to retry.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from datetime import datetime
from typing import Any

from loguru import logger

from backend.ai.workflows.state import AgentError, SharedState


class BaseAgent(ABC):
    """Abstract base class that all ShopSense agents must inherit.
    
    Subclasses implement `_execute()` with their core logic.
    The `run()` method wraps execution with timing, logging, and error handling.
    
    Attributes:
        name: Human-readable agent name, used in logs and error reporting.
        max_retries: How many times to retry `_execute()` on failure.
        retry_delay: Seconds to wait between retries (linear backoff).
    """

    def __init__(
        self,
        name: str,
        max_retries: int = 2,
        retry_delay: float = 1.0,
    ) -> None:
        self.name = name
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        # Bind agent name to all log messages from this instance
        self._log = logger.bind(agent=name)

    async def run(self, state: SharedState) -> dict[str, Any]:
        """Execute the agent with full lifecycle management.
        
        This is the method LangGraph calls as the node function.
        It wraps _execute() with:
          - Pre-execution validation
          - Retry logic with exponential backoff
          - Timing instrumentation
          - Structured error collection (never raises)
        
        Returns:
            A partial state dict that LangGraph merges into SharedState.
            On failure, returns an error entry + metadata update.
        """
        self._log.info("Starting execution")
        start_time = time.monotonic()

        # Check if this agent should run given current state
        if not self._should_run(state):
            self._log.info("Skipping — preconditions not met")
            return {
                "metadata": {
                    f"{self.name}_skipped": True,
                    f"{self.name}_time_ms": 0.0,
                },
            }

        last_error: Exception | None = None
        for attempt in range(1, self.max_retries + 1):
            try:
                self._log.info(
                    "Attempt {attempt}/{max}",
                    attempt=attempt,
                    max=self.max_retries,
                )
                result = await self._execute(state)
                elapsed_ms = (time.monotonic() - start_time) * 1000

                # Inject timing metadata into the result
                result.setdefault("metadata", {})
                result["metadata"][f"{self.name}_time_ms"] = round(elapsed_ms, 2)
                result["metadata"].setdefault("agents_run", [])
                # We track which agents ran so the formatter can report it
                if self.name not in result["metadata"].get("agents_run", []):
                    result["metadata"]["agents_run"] = [self.name]

                self._log.info(
                    "Completed in {elapsed_ms:.1f}ms",
                    elapsed_ms=elapsed_ms,
                )
                return result

            except Exception as exc:
                last_error = exc
                self._log.warning(
                    "Attempt {attempt} failed: {error}",
                    attempt=attempt,
                    error=str(exc),
                )
                if attempt < self.max_retries:
                    # Linear backoff — simple and predictable for debugging
                    import asyncio
                    await asyncio.sleep(self.retry_delay * attempt)

        # All retries exhausted — record error but DON'T raise
        elapsed_ms = (time.monotonic() - start_time) * 1000
        error = AgentError(
            agent_name=self.name,
            error_type=type(last_error).__name__,
            message=str(last_error),
            timestamp=datetime.utcnow(),
            is_retriable=True,
        )
        self._log.error(
            "All {max} attempts failed: {error}",
            max=self.max_retries,
            error=str(last_error),
        )

        return {
            "errors": [error.model_dump()],
            "metadata": {
                f"{self.name}_time_ms": round(elapsed_ms, 2),
                f"{self.name}_failed": True,
                "agents_failed": [self.name],
            },
        }

    def _should_run(self, state: SharedState) -> bool:
        """Override to add precondition checks.
        
        Example: ImageAgent should skip if input_type is "text".
        Default: always run.
        """
        return True

    @abstractmethod
    async def _execute(self, state: SharedState) -> dict[str, Any]:
        """Core agent logic. Subclasses MUST implement this.
        
        Args:
            state: Current pipeline state (read-only by convention).
        
        Returns:
            A partial state dict with only the fields this agent modifies.
            LangGraph's reducers will merge this into the full state.
        
        Raises:
            Any exception — will be caught by run() and converted to AgentError.
        """
        ...

    def _get_state_value(self, state: SharedState, key: str, default: Any = None) -> Any:
        """Safely extract a value from state with a default.
        
        WHY not just state.get()?
          TypedDict.get() exists at runtime but doesn't type-check well.
          This helper adds logging when a key is missing, which helps
          debug agent ordering issues in the graph.
        """
        value = state.get(key, default)  # type: ignore[arg-type]
        if value is None and default is not None:
            self._log.debug(
                "State key '{key}' is None, using default",
                key=key,
            )
        return value if value is not None else default
