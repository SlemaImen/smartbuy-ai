"""Building blocks shared by the agents.

Both kinds are regular SmolAgents `ToolCallingAgent`s that the orchestrator calls by name:
- RuleAgent runs one deterministic tool. Its model is a PolicyModel, so it costs no LLM call.
- LLMAgent asks a language model for one validated answer, and has a deterministic fallback.
"""

import importlib.resources
import logging
import uuid
from typing import Any, Callable

import yaml
from pydantic import BaseModel, ValidationError
from smolagents import AgentError, ChatMessage, LogLevel, MessageRole, Model, TokenUsage, Tool, ToolCallingAgent
from smolagents.models import ChatMessageToolCall, ChatMessageToolCallFunction

from qavyn.application.dto.agent_result import AgentReport
from qavyn.application.dto.shopping_context import ShoppingContext
from qavyn.infrastructure.external.llm.llm_client import LLMUnavailable, get_model

logger = logging.getLogger(__name__)

MAX_LLM_ATTEMPTS = 2


class PolicyModel(Model):
    """A SmolAgents model whose next tool call is decided by Python code."""

    def __init__(self, decide: Callable[[], tuple[str, dict[str, Any]]]):
        super().__init__(model_id="policy")
        self.decide = decide

    def generate(self, messages, **kwargs) -> ChatMessage:
        name, arguments = self.decide()
        return ChatMessage(
            role=MessageRole.ASSISTANT,
            content="",
            tool_calls=[ChatMessageToolCall(
                id=f"call_{uuid.uuid4().hex[:8]}", type="function",
                function=ChatMessageToolCallFunction(name=name, arguments=arguments),
            )],
            token_usage=TokenUsage(0, 0),
        )


def prompt_templates(system_prompt: str) -> dict[str, Any]:
    """SmolAgents templates with our own short system prompt."""
    templates = yaml.safe_load(
        importlib.resources.files("smolagents.prompts").joinpath("toolcalling_agent.yaml").read_text("utf-8")
    )
    return {**templates, "system_prompt": system_prompt}


def tool_inputs(schema: type[BaseModel]) -> dict[str, dict[str, Any]]:
    """Describe a Pydantic model as SmolAgents tool inputs."""
    inputs = {}
    for name, field in schema.model_json_schema()["properties"].items():
        options = [o for o in field.pop("anyOf", []) if o != {"type": "null"}]
        spec = {**(options[0] if options else field), "description": field.get("description", name.replace("_", " "))}
        if options:
            spec["nullable"] = True
        spec.pop("title", None)
        spec.pop("default", None)
        inputs[name] = spec
    return inputs


class StructuredAnswer(Tool):
    """The final_answer of an LLMAgent: only a valid instance of `schema` ends the run."""

    name = "final_answer"
    output_type = "any"
    skip_forward_signature_validation = True

    def __init__(self, schema: type[BaseModel], accept: Callable[[Any], Any]):
        self.schema = schema
        self.accept = accept
        self.inputs = tool_inputs(schema)
        self.description = f"Give your answer. {(schema.__doc__ or '').strip()}"
        super().__init__()

    def forward(self, **values):
        # Models may omit an optional value or send an empty string instead of null.
        for name, field in self.schema.model_fields.items():
            if values.get(name) in (None, ""):
                values[name] = [] if list in (field.annotation, getattr(field.annotation, "__origin__", None)) else None
        try:
            answer = self.schema.model_validate(values)
        except ValidationError as exc:
            raise ValueError(f"Invalid answer: {exc.errors(include_url=False, include_input=False)}") from None
        return self.accept(answer)


class LLMAgent(ToolCallingAgent):
    """Asks a language model for one validated answer. `ask` returns None when it cannot."""

    def __init__(
        self, context: ShoppingContext, name: str, description: str, prompt: str,
        schema: type[BaseModel], accept: Callable[[Any], Any], model: Model,
    ):
        super().__init__(
            tools=[StructuredAnswer(schema, accept)], model=model, name=name, description=description,
            prompt_templates=prompt_templates(prompt), max_steps=MAX_LLM_ATTEMPTS, verbosity_level=LogLevel.OFF,
        )
        self.context = context

    def ask(self, task: str) -> Any | None:
        if self.context.llm_failure:
            return None
        try:
            return self.run(task)
        except AgentError as exc:
            cause = exc.__cause__
            if not isinstance(cause, LLMUnavailable):
                logger.exception("%s: unexpected model failure", self.name)
            self.context.llm_failure = cause.reason if isinstance(cause, LLMUnavailable) else "api_error"
            logger.info("%s: model unavailable (%s)", self.name, self.context.llm_failure)
            return None

    def provide_final_answer(self, task: str) -> ChatMessage:
        """Called after too many invalid answers. The fallback takes over: no extra model call."""
        logger.warning("%s: no valid answer after %d attempts", self.name, self.max_steps)
        return ChatMessage(role=MessageRole.ASSISTANT, content=None)


class RuleAgent(ToolCallingAgent):
    """Runs one deterministic tool, then reports. `instructions` document the agent: no model reads them."""

    def __init__(
        self, context: ShoppingContext, name: str, description: str, tool: Tool, instructions: str | None = None,
    ):
        self.context = context
        self.action = tool.name
        super().__init__(
            tools=[tool], model=PolicyModel(self._decide), name=name, description=description,
            instructions=instructions, max_steps=2, verbosity_level=LogLevel.OFF,
        )

    def _decide(self) -> tuple[str, dict[str, Any]]:
        if self.step_number == 1:
            return self.action, {}
        error = getattr(self.memory.steps[-1], "error", None)
        if error:
            logger.error("%s failed: %s", self.name, error.message)
            self.context.reports.append(
                AgentReport(agent=self.name, status="error", error_code="agent_error", summary=error.message)
            )
        return "final_answer", {"answer": self.context.last_report(self.name).model_dump_json()}


class HybridAgent(LLMAgent):
    """An LLMAgent the orchestrator can call: it always reports, with or without a model."""

    def __init__(self, *args, task: Callable[[], str], fallback: Callable[[], AgentReport],
                 prepare: Callable[[], None] | None = None, **kwargs):
        super().__init__(*args, **kwargs)
        self.build_task, self.fallback, self.prepare = task, fallback, prepare

    def __call__(self, task: str, **kwargs) -> str:
        if self.prepare:
            self.prepare()
        report = self.ask(self.build_task())
        if not isinstance(report, AgentReport):
            report = self.fallback()
            report.used_fallback = True
        self.context.reports.append(report)
        return report.model_dump_json()


def model_for(context: ShoppingContext, effort: str = "low") -> Model | None:
    """The configured language model, or None after recording why there is none."""
    if context.llm_failure:
        return None
    try:
        return get_model(effort)
    except LLMUnavailable as exc:
        context.llm_failure = exc.reason
        return None
