"""Single-user offline review service shared by Streamlit and notebooks."""

import sqlite3
from pathlib import Path
from threading import Lock
from time import time as now
from typing import TypedDict
from uuid import uuid4

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from langsmith import tracing_context

from .intake import PlanDraft, RunSpec
from .reports import ACTIONS, Draft, render

_start_lock = Lock()


class State(TypedDict):
    draft: dict
    decision: str


def review_node(state: State):
    draft = Draft(**state["draft"])
    response = interrupt({"draft": state["draft"], "digest": draft.digest})
    if response["digest"] != draft.digest:
        raise ValueError("Review the latest version.")
    if response["decision"] == "revise":
        draft = render(
            draft.run_id, draft.audience, draft.version + 1, response["action"]
        )
    return {"draft": draft.model_dump(), "decision": response["decision"]}


def config(run_id):
    return {"configurable": {"thread_id": run_id}}


class Research:
    def __init__(self, directory):
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path / "research.sqlite", check_same_thread=False)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, expires REAL);
        CREATE TABLE IF NOT EXISTS plans(id TEXT PRIMARY KEY, scope TEXT);
        CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY, digest TEXT, body BLOB);
        """)
        self.saver = SqliteSaver(self.db)
        graph = StateGraph(State)
        graph.add_node("review", review_node)
        graph.add_edge(START, "review")
        graph.add_conditional_edges(
            "review", lambda s: "review" if s["decision"] == "revise" else END
        )
        self.graph = graph.compile(checkpointer=self.saver)
        self._expire()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.db.close()

    def _remove(self, key):
        self.saver.delete_thread(key)
        with self.db:
            self.db.execute(
                "DELETE FROM plans WHERE id=? AND id NOT IN (SELECT id FROM reports)",
                (key,),
            )
            self.db.execute("DELETE FROM runs WHERE id=?", (key,))

    def _expire(self):
        for (key,) in self.db.execute(
            "SELECT id FROM runs WHERE expires<=?", (now(),)
        ).fetchall():
            self._remove(key)

    def pending(self):
        self._expire()
        return [
            r[0] for r in self.db.execute("SELECT id FROM runs ORDER BY rowid DESC")
        ]

    def saved(self):
        return [
            r[0] for r in self.db.execute("SELECT id FROM reports ORDER BY rowid DESC")
        ]

    def start(self, audience, *, consent):
        if consent is not True or audience not in ACTIONS:
            raise ValueError("Choose an audience and confirm the plan.")
        return self._start(uuid4().hex, audience)

    def submit(self, plan: PlanDraft, confirmation: str) -> str:
        spec = plan.confirm(confirmation)
        # Streamlit sessions may submit concurrently in the local process.
        with _start_lock:
            if self.scope(confirmation) is None:
                self._start(confirmation, spec.audience, spec)
        return confirmation

    def scope(self, key):
        self._expire()
        row = self.db.execute("SELECT scope FROM plans WHERE id=?", (key,)).fetchone()
        return RunSpec.model_validate_json(row[0]) if row else None

    def _start(self, key, audience, spec=None):
        draft = render(key, audience, 1, ACTIONS[audience])
        with tracing_context(enabled=False):
            self.graph.invoke(
                {"draft": draft.model_dump(), "decision": ""}, config(key)
            )
        with self.db:
            if spec:
                self.db.execute(
                    "INSERT INTO plans VALUES (?,?)", (key, spec.model_dump_json())
                )
            self.db.execute("INSERT INTO runs VALUES (?,?)", (key, now() + 86400))
        return draft

    def review(self, key):
        if key not in self.pending():
            raise ValueError("This review is closed or expired.")
        return Draft(**self.graph.get_state(config(key)).values["draft"])

    def decide(self, draft, decision, action=""):
        key = draft.run_id
        if (
            decision == "approve"
            and key in self.saved()
            and self.download(key) == draft.markdown.encode()
        ):
            return draft
        if decision not in ("revise", "approve", "reject") or self.review(key) != draft:
            raise ValueError("Review the latest version.")
        if decision == "revise" and (not action.strip() or len(action) > 400):
            raise ValueError("Enter a recommendation of 1 to 400 characters.")
        response = {
            "decision": decision,
            "digest": draft.digest,
            "action": action.strip(),
        }
        snapshot = self.graph.get_state(config(key))
        if snapshot.next:
            with tracing_context(enabled=False):
                self.graph.invoke(Command(resume=response), config(key))
        state = self.graph.get_state(config(key)).values
        if state["decision"] != decision:
            raise ValueError("The decision changed. Reload the review.")
        if decision == "revise":
            return self.review(key)
        if decision == "approve":
            if Draft(**state["draft"]) != draft:
                raise ValueError("The report has changed.")
            with self.db:
                self.db.execute(
                    "INSERT OR IGNORE INTO reports VALUES (?,?,?)",
                    (key, draft.digest, draft.markdown.encode()),
                )
        self._remove(key)
        return draft

    def download(self, key):
        row = self.db.execute("SELECT body FROM reports WHERE id=?", (key,)).fetchone()
        if not row:
            raise ValueError("No approved brief found.")
        return row[0]
