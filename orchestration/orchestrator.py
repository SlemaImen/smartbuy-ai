"""Runs the workflow graph: starts a turn, waits for the person, resumes, and builds the response."""

import logging
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from typing import Any, Callable, Iterator

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

from agents.recommendation_agent import write_template
from config.translations import t
from models.agent_contracts import AgentEvent, OrchestrationPlan, Pause, ShoppingResponse
from models.shopping_context import ShoppingContext
from orchestration.graph import WorkflowState, build_graph, new_state
from tools.memory_store import MemoryStore

logger = logging.getLogger(__name__)


@dataclass
class Unfinished:
    """A turn saved before its end. `pause` is None when the app stopped while it was working."""

    thread: str
    context: ShoppingContext
    pause: Pause | None = None


class Orchestrator:
    """With a store, progress is saved after each step and the workflow may wait for an answer."""

    def __init__(
        self, store: MemoryStore | None = None, on_event: Callable[[AgentEvent], None] | None = None,
        save_progress: bool = True,
    ):
        self.store = store
        self.save_progress = save_progress
        self.on_event = on_event or (lambda event: None)

    def start(
        self, context: ShoppingContext, plan: OrchestrationPlan | None = None, thread: str | None = None
    ) -> tuple[ShoppingResponse, ShoppingContext]:
        """Run one turn. Never raises for an agent failure."""
        return self._run(new_state(context, plan), thread or uuid.uuid4().hex, context)

    def resume(
        self, unfinished: Unfinished, answer: dict[str, Any] | None = None
    ) -> tuple[ShoppingResponse, ShoppingContext]:
        """Continue a saved turn from where it stopped: with an answer if it was waiting for one."""
        return self._run(
            Command(resume=answer) if unfinished.pause else None, unfinished.thread, unfinished.context
        )

    # ── Saved progress ──────────────────────────────────────────────────

    @contextmanager
    def _checkpoints(self) -> Iterator[SqliteSaver | None]:
        if self.store is None or not self.save_progress:
            yield None
            return
        # Closed after each run: an open file could not be moved or deleted on Windows.
        with SqliteSaver.from_conn_string(str(self.store.checkpoint_path)) as saver:
            yield saver

    def unfinished(self, thread: str | None = None) -> Unfinished | None:
        """The given saved turn, or the most recent one."""
        if self.store is None or not self.store.checkpoint_path.exists():
            return None
        with self._checkpoints() as saver:
            if thread is None:
                latest = next(iter(saver.list(None, limit=1)), None)
                if latest is None:
                    return None
                thread = latest.config["configurable"]["thread_id"]
            snapshot = build_graph(self.store, saver).get_state({"configurable": {"thread_id": thread}})
        # Not `next`: it leaves out a step whose result is saved but not yet applied.
        if not snapshot.tasks or "context" not in snapshot.values:
            return None
        pause = next((i.value for task in snapshot.tasks for i in task.interrupts), None)
        return Unfinished(
            thread, ShoppingContext.model_validate(snapshot.values["context"]), pause and Pause.model_validate(pause)
        )

    def forget(self, thread: str) -> None:
        if self.store and self.store.checkpoint_path.exists():
            with self._checkpoints() as saver:
                saver.delete_thread(thread)

    # ── Execution ───────────────────────────────────────────────────────

    def _run(
        self, graph_input: Any, thread: str, context: ShoppingContext
    ) -> tuple[ShoppingResponse, ShoppingContext]:
        state: WorkflowState = {"context": context.dump(), "plan": None, "ran": [], "error": None}
        pause = None
        with self._checkpoints() as saver:
            graph = build_graph(self.store, saver)
            # "sync": a step is on disk before the next one starts, so a crash never loses a paid search.
            options = {"durability": "sync"} if saver else {}
            try:
                for mode, data in graph.stream(
                    graph_input, {"configurable": {"thread_id": thread}},
                    stream_mode=["custom", "values"], **options,
                ):
                    if mode == "custom":
                        self.on_event(data)
                    elif "__interrupt__" in data:
                        pause = Pause.model_validate(data["__interrupt__"][0].value)
                    else:
                        state = data
            except Exception as exc:
                logger.exception("Workflow failed: %s", type(exc).__name__)
                state = {**state, "error": "agent_error"}
            if saver and not pause:
                saver.delete_thread(thread)
        context = ShoppingContext.model_validate(state["context"])
        return self._response(state, context, pause), context

    @staticmethod
    def _response(state: WorkflowState, context: ShoppingContext, pause: Pause | None) -> ShoppingResponse:
        plan = OrchestrationPlan.model_validate(state.get("plan") or {"agents": []})
        error, text = state.get("error"), ""
        if pause:
            text = pause.text
        elif error:
            text = t(error if error == "details_unavailable" else f"chat_{error}", context.lang)
        elif plan.agents and context.conversational:
            if not context.advice:
                write_template(context)
            text = context.advice
        elif context.conversational:
            text = plan.answer or t("chat_done", context.lang)
        if text and not error:
            remarks = [t(r.key, context.lang, **r.values) for r in context.remarks]
            text = " ".join([*remarks, text])
        return ShoppingResponse(
            text=text, options=pause.options if pause else [], pause=pause, result=None if pause else context.result,
            comparison=context.compared, details_for=context.details_for,
            trust=context.trust, prices=context.prices, agents=state.get("ran", []),
            error_code=error, offline_reason=context.llm_failure, reports=context.reports,
        )
