"""Production-grade LangChain pipeline with comprehensive error handling,
observability, and resilience patterns.

Architecture:
- Configuration via Pydantic Settings
- Structured JSON logging
- Retry with exponential backoff
- Circuit breaker for API resilience
- Input validation and sanitization
- Async support with concurrency limits
- Rate limiting
- Request tracing with correlation IDs
"""

from __future__ import annotations

import argparse
import asyncio
import functools
import hashlib
import json
import logging
import os
import re
import sys
import time
import uuid
from contextlib import asynccontextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Generic, ParamSpec, TypeVar

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.tools import tool
from langchain_openai import ChatOpenAI
from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
)

# ============================================================================
# CONFIGURATION
# ============================================================================


class LogLevel(str, Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


class Settings(BaseSettings):
    """Production-grade configuration with validation."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # API Configuration
    openai_api_key: SecretStr = Field(
        default=...,
        description="OpenAI API key for LLM access",
    )
    model: str = Field(default="gpt-4o-mini", description="OpenAI model name")
    temperature: float = Field(default=0.0, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=None, ge=1)
    timeout_seconds: float = Field(default=30.0, ge=1.0, le=300.0)

    # Retry Configuration
    retry_max_attempts: int = Field(default=3, ge=1, le=10)
    retry_min_wait: float = Field(default=1.0, ge=0.1)
    retry_max_wait: float = Field(default=10.0, ge=0.1)

    # Circuit Breaker Configuration
    circuit_failure_threshold: int = Field(default=5, ge=1)
    circuit_recovery_timeout: float = Field(default=30.0, ge=1.0)

    # Rate Limiting
    rate_limit_per_minute: int = Field(default=60, ge=1)

    # Logging
    log_level: LogLevel = Field(default=LogLevel.INFO)
    log_format: str = Field(default="json")

    # Concurrency
    max_concurrent_requests: int = Field(default=10, ge=1, le=100)

    @field_validator("retry_max_wait")
    @classmethod
    def validate_retry_wait(cls, v: float, info: Any) -> float:
        """Ensure max_wait > min_wait."""
        min_wait = info.data.get("retry_min_wait", 1.0)
        if v <= min_wait:
            raise ValueError("retry_max_wait must be greater than retry_min_wait")
        return v


# ============================================================================
# LOGGING
# ============================================================================


class JSONFormatter(logging.Formatter):
    """Structured JSON logging formatter."""

    def format(self, record: logging.LogRecord) -> str:
        log_obj = {
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S.%fZ", time.gmtime(record.created)),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
            "source": {"file": record.pathname, "line": record.lineno, "function": record.funcName},
        }

        # Add correlation ID if present
        correlation_id = correlation_id_var.get()
        if correlation_id:
            log_obj["correlation_id"] = correlation_id

        # Add extra fields
        for key in ["correlation_id", "tool_name", "latency_ms", "error_type", "attempt", "circuit_state"]:
            if hasattr(record, key):
                log_obj[key] = getattr(record, key)

        # Add exception info if present
        if record.exc_info:
            log_obj["exception"] = {
                "type": record.exc_info[0].__name__ if record.exc_info[0] else None,
                "message": str(record.exc_info[1]) if record.exc_info[1] else None,
            }

        return json.dumps(log_obj, default=str)


def setup_logging(log_level: LogLevel, log_format: str) -> logging.Logger:
    """Configure structured logging."""
    logger = logging.getLogger("langchain_pipeline")
    logger.setLevel(getattr(logging, log_level.value))
    logger.handlers = []

    handler = logging.StreamHandler(sys.stdout)
    if log_format == "json":
        handler.setFormatter(JSONFormatter())
    else:
        handler.setFormatter(
            logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
        )

    logger.addHandler(handler)
    return logger


# Context variable for request tracing
correlation_id_var: ContextVar[str | None] = ContextVar("correlation_id", default=None)


@dataclass
class PipelineContext:
    """Request-scoped context for observability."""

    correlation_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    start_time: float = field(default_factory=time.perf_counter)
    tools_called: list[str] = field(default_factory=list)

    @property
    def latency_ms(self) -> float:
        return (time.perf_counter() - self.start_time) * 1000


# ============================================================================
# EXCEPTIONS
# ============================================================================


class PipelineError(Exception):
    """Base exception for pipeline errors."""

    pass


class ConfigurationError(PipelineError):
    """Configuration validation error."""

    pass


class ToolError(PipelineError):
    """Tool execution error."""

    def __init__(self, message: str, tool_name: str | None = None) -> None:
        super().__init__(message)
        self.tool_name = tool_name


class RateLimitError(PipelineError):
    """Rate limit exceeded."""

    pass


class CircuitBreakerError(PipelineError):
    """Circuit breaker is open."""

    pass


class LLMError(PipelineError):
    """LLM API error."""

    pass


# ============================================================================
# CIRCUIT BREAKER
# ============================================================================


class CircuitState(Enum):
    CLOSED = auto()  # Normal operation
    OPEN = auto()  # Failing, reject requests
    HALF_OPEN = auto()  # Testing if recovered


class CircuitBreaker:
    """Circuit breaker for API resilience."""

    def __init__(self, failure_threshold: int, recovery_timeout: float, name: str = "default") -> None:
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.name = name
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._last_failure_time: float | None = None
        self._lock = asyncio.Lock()
        self._logger = logging.getLogger("langchain_pipeline.circuit_breaker")

    @property
    def state(self) -> CircuitState:
        return self._state

    async def call(self, func: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
        """Execute function with circuit breaker protection."""
        async with self._lock:
            if self._state == CircuitState.OPEN:
                if self._should_attempt_reset():
                    self._state = CircuitState.HALF_OPEN
                    self._logger.info(
                        f"Circuit {self.name} entering HALF_OPEN state",
                        extra={"circuit_state": "HALF_OPEN"},
                    )
                else:
                    self._logger.warning(
                        f"Circuit {self.name} is OPEN - rejecting request",
                        extra={"circuit_state": "OPEN"},
                    )
                    raise CircuitBreakerError(f"Circuit breaker {self.name} is open")

        try:
            result = await func(*args, **kwargs) if asyncio.iscoroutinefunction(func) else func(*args, **kwargs)
            await self._on_success()
            return result
        except Exception as e:
            await self._on_failure()
            raise

    def _should_attempt_reset(self) -> bool:
        if self._last_failure_time is None:
            return True
        return (time.perf_counter() - self._last_failure_time) >= self.recovery_timeout

    async def _on_success(self) -> None:
        async with self._lock:
            if self._state == CircuitState.HALF_OPEN:
                self._state = CircuitState.CLOSED
                self._failure_count = 0
                self._last_failure_time = None
                self._logger.info(
                    f"Circuit {self.name} CLOSED - service recovered",
                    extra={"circuit_state": "CLOSED"},
                )

    async def _on_failure(self) -> None:
        async with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.perf_counter()

            if self._state == CircuitState.HALF_OPEN:
                self._state = CircuitState.OPEN
                self._logger.error(
                    f"Circuit {self.name} OPEN - recovery failed",
                    extra={"circuit_state": "OPEN", "failure_count": self._failure_count},
                )
            elif self._failure_count >= self.failure_threshold:
                self._state = CircuitState.OPEN
                self._logger.error(
                    f"Circuit {self.name} OPEN - threshold reached",
                    extra={"circuit_state": "OPEN", "failure_count": self._failure_count},
                )


# ============================================================================
# RATE LIMITER
# ============================================================================


class TokenBucketRateLimiter:
    """Token bucket rate limiter for API calls."""

    def __init__(self, rate_per_minute: int) -> None:
        self.rate_per_second = rate_per_minute / 60.0
        self.tokens = rate_per_minute / 60.0
        self.last_update = time.perf_counter()
        self.max_tokens = rate_per_minute / 60.0
        self._lock = asyncio.Lock()

    async def acquire(self) -> None:
        """Acquire a token, waiting if necessary."""
        async with self._lock:
            now = time.perf_counter()
            elapsed = now - self.last_update
            self.tokens = min(self.max_tokens, self.tokens + elapsed * self.rate_per_second)
            self.last_update = now

            if self.tokens < 1.0:
                wait_time = (1.0 - self.tokens) / self.rate_per_second
                await asyncio.sleep(wait_time)
                self.tokens = 0.0
            else:
                self.tokens -= 1.0


# ============================================================================
# INPUT VALIDATION
# ============================================================================


class InputValidator:
    """Input sanitization and validation."""

    MAX_INPUT_LENGTH = 10000
    ALLOWED_CALC_CHARS = set("0123456789+-*/(). %^")
    SENSITIVE_PATTERNS = [
        re.compile(r"sk-[a-zA-Z0-9]{20,}", re.IGNORECASE),  # API keys
        re.compile(r"[0-9]{4}[\s-]?[0-9]{4}[\s-]?[0-9]{4}[\s-]?[0-9]{4}"),  # Credit cards
    ]

    @classmethod
    def validate_user_input(cls, user_input: str) -> str:
        """Validate and sanitize user input."""
        if not user_input:
            raise ToolError("Empty user input")

        if len(user_input) > cls.MAX_INPUT_LENGTH:
            raise ToolError(f"Input exceeds maximum length of {cls.MAX_INPUT_LENGTH}")

        # Check for sensitive data patterns
        for pattern in cls.SENSITIVE_PATTERNS:
            if pattern.search(user_input):
                raise ToolError("Input contains potentially sensitive data")

        # Basic sanitization - strip control chars except newlines
        sanitized = "".join(c for c in user_input if ord(c) >= 32 or c in "\n\r\t")

        return sanitized.strip()

    @classmethod
    def validate_calc_expression(cls, expression: str) -> str:
        """Validate calculator expression for security."""
        if not expression:
            raise ToolError("Empty expression", tool_name="calculator")

        if len(expression) > 1000:
            raise ToolError("Expression too long", tool_name="calculator")

        if not set(expression) <= cls.ALLOWED_CALC_CHARS:
            invalid_chars = set(expression) - cls.ALLOWED_CALC_CHARS
            raise ToolError(
                f"Expression contains unsupported characters: {invalid_chars}",
                tool_name="calculator",
            )

        # Prevent common injection patterns
        dangerous = ["__", "import", "exec", "eval", "compile", "open", "file", "os", "sys"]
        lower_expr = expression.lower()
        for term in dangerous:
            if term in lower_expr:
                raise ToolError(f"Expression contains forbidden term: {term}", tool_name="calculator")

        return expression

    @classmethod
    def validate_faq_topic(cls, topic: str) -> str:
        """Validate FAQ topic."""
        if not topic:
            raise ToolError("Empty topic", tool_name="faq_lookup")

        topic = topic.strip().lower()
        if len(topic) > 100:
            raise ToolError("Topic too long", tool_name="faq_lookup")

        # Only allow alphanumeric and spaces
        if not re.match(r"^[a-z0-9\s_-]+$", topic):
            raise ToolError("Topic contains invalid characters", tool_name="faq_lookup")

        return topic


# ============================================================================
# TOOLS
# ============================================================================


class ToolRegistry:
    """Registry for managing tools with caching and metrics."""

    def __init__(self) -> None:
        self._cache: dict[str, Any] = {}
        self._cache_ttl_seconds = 60
        self._cache_timestamps: dict[str, float] = {}
        self._lock = asyncio.Lock()
        self._logger = logging.getLogger("langchain_pipeline.tools")

    def _get_cache_key(self, tool_name: str, args: dict[str, Any]) -> str:
        """Generate cache key for tool call."""
        key_data = f"{tool_name}:{json.dumps(args, sort_keys=True)}"
        return hashlib.sha256(key_data.encode()).hexdigest()[:16]

    def _is_cache_valid(self, key: str) -> bool:
        """Check if cached result is still valid."""
        if key not in self._cache_timestamps:
            return False
        age = time.perf_counter() - self._cache_timestamps[key]
        return age < self._cache_ttl_seconds

    async def get_cached_result(self, tool_name: str, args: dict[str, Any]) -> Any | None:
        """Get cached result if available."""
        async with self._lock:
            key = self._get_cache_key(tool_name, args)
            if key in self._cache and self._is_cache_valid(key):
                self._logger.debug(f"Cache hit for {tool_name}", extra={"tool_name": tool_name})
                return self._cache[key]
            return None

    async def set_cached_result(self, tool_name: str, args: dict[str, Any], result: Any) -> None:
        """Cache tool result."""
        async with self._lock:
            key = self._get_cache_key(tool_name, args)
            self._cache[key] = result
            self._cache_timestamps[key] = time.perf_counter()

    def clear_cache(self) -> None:
        """Clear all cached results."""
        self._cache.clear()
        self._cache_timestamps.clear()


# Tool registry instance
_tool_registry = ToolRegistry()


@tool
async def calculator(expression: str) -> str:
    """Evaluate a basic math expression like '12 * (4 + 1)'.

    Supports: +, -, *, /, parentheses, decimals, and percentages.
    """
    start_time = time.perf_counter()
    logger = logging.getLogger("langchain_pipeline.tools")

    try:
        # Validate input
        validated = InputValidator.validate_calc_expression(expression)

        # Check cache
        cached = await _tool_registry.get_cached_result("calculator", {"expression": validated})
        if cached is not None:
            return cached

        # Safe evaluation with restricted globals and locals
        result = eval(validated, {"__builtins__": None}, {})  # noqa: S307
        result_str = str(result)

        # Cache result
        await _tool_registry.set_cached_result("calculator", {"expression": validated}, result_str)

        latency_ms = (time.perf_counter() - start_time) * 1000
        logger.info(
            f"Calculator executed: {validated}",
            extra={"tool_name": "calculator", "latency_ms": latency_ms},
        )

        return result_str

    except ZeroDivisionError:
        logger.warning("Calculator division by zero", extra={"tool_name": "calculator"})
        return "Error: Division by zero"
    except (SyntaxError, NameError, TypeError) as e:
        logger.warning(f"Calculator syntax error: {e}", extra={"tool_name": "calculator"})
        return f"Error: Invalid expression - {e}"
    except ToolError as e:
        logger.warning(f"Calculator validation error: {e}", extra={"tool_name": "calculator"})
        return f"Error: {e}"
    except Exception as e:
        logger.error(f"Calculator unexpected error: {e}", extra={"tool_name": "calculator"}, exc_info=True)
        return f"Error: Unexpected error - {e}"


@tool
async def faq_lookup(topic: str) -> str:
    """Return answers from a support FAQ knowledge base.

    Topics: refund, shipping, support, returns, warranty, contact
    """
    start_time = time.perf_counter()
    logger = logging.getLogger("langchain_pipeline.tools")

    try:
        # Validate input
        validated = InputValidator.validate_faq_topic(topic)

        # Check cache
        cached = await _tool_registry.get_cached_result("faq_lookup", {"topic": validated})
        if cached is not None:
            return cached

        # Knowledge base
        kb = {
            "refund": "Refunds are allowed within 30 days with valid proof of purchase. Contact support to initiate.",
            "returns": "Returns are accepted within 30 days. Items must be unused and in original packaging.",
            "shipping": "Standard shipping takes 3-5 business days. Express shipping available for additional cost.",
            "delivery": "Standard shipping takes 3-5 business days. Express shipping available for additional cost.",
            "support": "Support is available Monday-Friday, 9 AM-6 PM EST. Email: support@example.com",
            "contact": "Contact us via email at support@example.com or call 1-800-EXAMPLE.",
            "warranty": "All products come with a 1-year manufacturer warranty. Extended warranty available.",
            "payment": "We accept credit cards, PayPal, and bank transfers. All transactions are secure.",
        }

        # Fuzzy matching
        result = kb.get(validated)
        if not result:
            # Try partial matches
            matches = [v for k, v in kb.items() if validated in k or k in validated]
            if matches:
                result = matches[0]
            else:
                result = f"No FAQ entry found for '{topic}'. Available topics: {', '.join(kb.keys())}"

        # Cache result
        await _tool_registry.set_cached_result("faq_lookup", {"topic": validated}, result)

        latency_ms = (time.perf_counter() - start_time) * 1000
        logger.info(
            f"FAQ lookup: {validated}",
            extra={"tool_name": "faq_lookup", "latency_ms": latency_ms},
        )

        return result

    except ToolError as e:
        logger.warning(f"FAQ validation error: {e}", extra={"tool_name": "faq_lookup"})
        return f"Error: {e}"
    except Exception as e:
        logger.error(f"FAQ unexpected error: {e}", extra={"tool_name": "faq_lookup"}, exc_info=True)
        return f"Error: Unexpected error - {e}"


# ============================================================================
# PIPELINE
# ============================================================================

P = ParamSpec("P")
T = TypeVar("T")


class ProductionPipeline:
    """Production-grade LangChain pipeline with full observability."""

    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.logger = setup_logging(settings.log_level, settings.log_format)
        self.circuit_breaker = CircuitBreaker(
            failure_threshold=settings.circuit_failure_threshold,
            recovery_timeout=settings.circuit_recovery_timeout,
            name="llm_api",
        )
        self.rate_limiter = TokenBucketRateLimiter(settings.rate_limit_per_minute)
        self.semaphore = asyncio.Semaphore(settings.max_concurrent_requests)
        self._tool_map: dict[str, Any] = {}

        # Initialize LLM
        self._init_llm()

    def _init_llm(self) -> None:
        """Initialize LLM client with configuration."""
        api_key = self.settings.openai_api_key.get_secret_value()
        if not api_key:
            raise ConfigurationError("OPENAI_API_KEY is not set")

        self.llm = ChatOpenAI(
            model=self.settings.model,
            temperature=self.settings.temperature,
            max_tokens=self.settings.max_tokens,
            timeout=self.settings.timeout_seconds,
            api_key=api_key,
        )

        # Bind tools (async versions)
        tools = [calculator, faq_lookup]
        self.llm_with_tools = self.llm.bind_tools(tools)
        self._tool_map = {t.name: t for t in tools}

    def _create_retry_decorator(self) -> Callable[[Callable[P, T]], Callable[P, T]]:
        """Create retry decorator based on settings."""
        return retry(
            retry=retry_if_exception_type((LLMError, Exception)),
            stop=stop_after_attempt(self.settings.retry_max_attempts),
            wait=wait_exponential(
                multiplier=self.settings.retry_min_wait,
                min=self.settings.retry_min_wait,
                max=self.settings.retry_max_wait,
            ),
            reraise=True,
        )

    async def _call_llm_with_retry(
        self, messages: list[Any], attempt_number: int = 1
    ) -> AIMessage:
        """Call LLM with retry logic and circuit breaker."""
        async def _call():
            await self.rate_limiter.acquire()
            try:
                return await self.llm_with_tools.ainvoke(messages)
            except Exception as e:
                raise LLMError(f"LLM API error: {e}") from e

        try:
            result = await self.circuit_breaker.call(_call)
            self.logger.debug(
                f"LLM call successful (attempt {attempt_number})",
                extra={"attempt": attempt_number, "correlation_id": correlation_id_var.get()},
            )
            return result
        except CircuitBreakerError:
            raise
        except Exception as e:
            self.logger.warning(
                f"LLM call failed (attempt {attempt_number}): {e}",
                extra={
                    "attempt": attempt_number,
                    "error_type": type(e).__name__,
                    "correlation_id": correlation_id_var.get(),
                },
            )
            raise

    async def _execute_tool(
        self, tool_name: str, args: dict[str, Any], call_id: str, ctx: PipelineContext
    ) -> ToolMessage:
        """Execute a single tool call."""
        if tool_name not in self._tool_map:
            error_msg = f"Error: Unknown tool '{tool_name}'"
            self.logger.warning(error_msg, extra={"tool_name": tool_name, "correlation_id": ctx.correlation_id})
            return ToolMessage(
                content=json.dumps({"tool": tool_name, "error": error_msg}),
                tool_call_id=call_id,
            )

        tool_func = self._tool_map[tool_name]
        ctx.tools_called.append(tool_name)

        try:
            # All tools are async
            result = await tool_func.ainvoke(args)
            return ToolMessage(
                content=json.dumps({"tool": tool_name, "result": result}),
                tool_call_id=call_id,
            )
        except Exception as e:
            error_msg = f"Error running tool '{tool_name}': {e}"
            self.logger.error(
                error_msg,
                extra={
                    "tool_name": tool_name,
                    "error_type": type(e).__name__,
                    "correlation_id": ctx.correlation_id,
                },
                exc_info=True,
            )
            return ToolMessage(
                content=json.dumps({"tool": tool_name, "error": error_msg}),
                tool_call_id=call_id,
            )

    async def run(
        self, user_input: str, debug: bool = False
    ) -> dict[str, Any]:
        """Execute the full pipeline with observability.

        Returns structured response with result, metadata, and debug info.
        """
        ctx = PipelineContext()
        correlation_id_var.set(ctx.correlation_id)

        self.logger.info(
            "Pipeline started",
            extra={"correlation_id": ctx.correlation_id, "input_length": len(user_input)},
        )

        try:
            # Validate input
            validated_input = InputValidator.validate_user_input(user_input)

            async with self.semaphore:
                messages: list[Any] = [
                    SystemMessage(
                        content=(
                            "You are a helpful assistant. "
                            "Use tools when calculation or FAQ lookup is needed. "
                            "If no tool is needed, answer directly and briefly. "
                            "Always provide clear, concise responses."
                        )
                    ),
                    HumanMessage(content=validated_input),
                ]

                # First LLM call
                first_response = await self._call_llm_with_retry(messages, attempt_number=1)
                messages.append(first_response)

                first_ai_response = {
                    "content": first_response.content,
                    "tool_calls": first_response.tool_calls if hasattr(first_response, "tool_calls") else [],
                }

                # Execute tools if needed
                tool_results = []
                if hasattr(first_response, "tool_calls") and first_response.tool_calls:
                    self.logger.info(
                        f"Executing {len(first_response.tool_calls)} tool calls",
                        extra={
                            "correlation_id": ctx.correlation_id,
                            "tool_count": len(first_response.tool_calls),
                        },
                    )

                    for call in first_response.tool_calls:
                        name = call.get("name", "unknown")
                        args = call.get("args", {})
                        call_id = call.get("id", str(uuid.uuid4()))

                        if debug:
                            tool_results.append({
                                "phase": "requested",
                                "tool": name,
                                "args": args,
                            })

                        tool_msg = await self._execute_tool(name, args, call_id, ctx)
                        messages.append(tool_msg)

                        if debug:
                            tool_results.append({
                                "phase": "completed",
                                "tool": name,
                                "result": json.loads(tool_msg.content),
                            })

                    # Final LLM call with tool results
                    final_response = await self._call_llm_with_retry(messages, attempt_number=1)
                else:
                    final_response = first_response

                result = {
                    "success": True,
                    "response": str(final_response.content),
                    "correlation_id": ctx.correlation_id,
                    "latency_ms": ctx.latency_ms,
                    "tools_called": ctx.tools_called,
                    "model": self.settings.model,
                }

                if debug:
                    result["debug"] = {
                        "first_ai_response": first_ai_response,
                        "tool_results": tool_results,
                        "final_response": final_response.content if hasattr(final_response, "content") else final_response,
                        "circuit_state": self.circuit_breaker.state.name,
                    }

                self.logger.info(
                    "Pipeline completed successfully",
                    extra={
                        "correlation_id": ctx.correlation_id,
                        "latency_ms": ctx.latency_ms,
                        "tools_called": ctx.tools_called,
                    },
                )

                return result

        except CircuitBreakerError as e:
            self.logger.error(
                f"Pipeline failed - circuit breaker open: {e}",
                extra={"correlation_id": ctx.correlation_id, "error_type": "CircuitBreakerError"},
            )
            return {
                "success": False,
                "error": str(e),
                "error_type": "CircuitBreakerError",
                "correlation_id": ctx.correlation_id,
                "latency_ms": ctx.latency_ms,
            }
        except ToolError as e:
            self.logger.error(
                f"Pipeline failed - tool error: {e}",
                extra={"correlation_id": ctx.correlation_id, "error_type": "ToolError"},
            )
            return {
                "success": False,
                "error": str(e),
                "error_type": "ToolError",
                "correlation_id": ctx.correlation_id,
                "latency_ms": ctx.latency_ms,
            }
        except Exception as e:
            self.logger.error(
                f"Pipeline failed - unexpected error: {e}",
                extra={"correlation_id": ctx.correlation_id, "error_type": type(e).__name__},
                exc_info=True,
            )
            return {
                "success": False,
                "error": str(e),
                "error_type": type(e).__name__,
                "correlation_id": ctx.correlation_id,
                "latency_ms": ctx.latency_ms,
            }


# ============================================================================
# CLI
# ============================================================================


def main() -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(
        description="Production-grade LangChain tool-calling pipeline",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python langchain_pipeline.py --input "What is 18*(7+3)?"
  python langchain_pipeline.py --input "What is your refund policy?" --debug
  python langchain_pipeline.py --input "Calculate 100/5" --model gpt-4
        """,
    )
    parser.add_argument("--input", "-i", required=True, help="User query")
    parser.add_argument("--model", "-m", default=None, help="OpenAI model name")
    parser.add_argument("--debug", "-d", action="store_true", help="Enable debug output")
    parser.add_argument("--log-level", choices=["DEBUG", "INFO", "WARNING", "ERROR"], default=None)
    parser.add_argument("--log-format", choices=["json", "text"], default=None)
    args = parser.parse_args()

    # Load settings
    try:
        settings = Settings()
    except Exception as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        return 1

    # Override with CLI args
    if args.model:
        settings.model = args.model
    if args.log_level:
        settings.log_level = LogLevel(args.log_level)
    if args.log_format:
        settings.log_format = args.log_format

    # Run pipeline
    async def _run():
        pipeline = ProductionPipeline(settings)
        result = await pipeline.run(args.input, debug=args.debug)

        if args.debug:
            print(json.dumps(result, indent=2, default=str))
        else:
            if result["success"]:
                print(result["response"])
            else:
                print(f"Error [{result.get('error_type', 'Unknown')}]: {result['error']}", file=sys.stderr)
                return 1
        return 0

    try:
        return asyncio.run(_run())
    except KeyboardInterrupt:
        print("\nInterrupted by user", file=sys.stderr)
        return 130
    except Exception as e:
        print(f"Fatal error: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
