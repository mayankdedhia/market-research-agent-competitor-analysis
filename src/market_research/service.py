"""Single-user review service shared by Streamlit and notebooks."""

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from queue import Empty, SimpleQueue
from threading import Event
from time import sleep
from time import time as now
from typing import TypedDict
from uuid import uuid4

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from langsmith import tracing_context

from .asana import SCOPE, SNAPSHOT, rank_asana
from .collection import collect, findings
from .discovery_sample import replay
from .evidence import confidence
from .intake import PlanDraft, RunSpec
from .reports import ACTIONS, RIVALS, Draft, render

LEASE_SECONDS = 30
ACTIVE_LIMIT = 600


@dataclass(frozen=True)
class Lease:
    key: str
    token: str
    until: float
    completed: int


class JobSaver(SqliteSaver):
    """Commit local graph transitions and job status in the same transaction."""

    def cursor(self, transaction=True):
        return super().cursor(transaction=False)


class State(TypedDict):
    draft: dict
    decision: str
    profiles: dict


def review_node(state: State):
    draft = Draft(**state["draft"])
    response = interrupt({"draft": state["draft"], "digest": draft.digest})
    if response["digest"] != draft.digest:
        raise ValueError("Review the latest version.")
    if response["decision"] == "revise":
        if profiles := state.get("profiles"):
            draft = findings(
                draft.run_id, profiles, draft.version + 1, response["action"]
            )
            return {"draft": draft.model_dump(), "decision": "revise"}
        draft = render(
            draft.run_id,
            draft.audience,
            draft.version + 1,
            response["action"],
            response.get("domains", draft.domains),
        )
    return {"draft": draft.model_dump(), "decision": response["decision"]}


def config(run_id):
    return {"configurable": {"thread_id": run_id}}


class Research:
    def __init__(self, directory, *, slots=3):
        if slots < 1:
            raise ValueError("At least one worker slot is required.")
        self.slots = slots
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path / "research.sqlite", check_same_thread=False)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS runs(id TEXT PRIMARY KEY, expires REAL);
        CREATE TABLE IF NOT EXISTS plans(id TEXT PRIMARY KEY, scope TEXT);
        CREATE TABLE IF NOT EXISTS reports(id TEXT PRIMARY KEY, digest TEXT, body BLOB);
        CREATE TABLE IF NOT EXISTS jobs(
            id TEXT PRIMARY KEY, status TEXT, created REAL, expires REAL, queued REAL,
            token TEXT, lease_until REAL, started REAL, active REAL DEFAULT 0,
            completed INTEGER DEFAULT 0, response TEXT
        );
        CREATE TABLE IF NOT EXISTS competitors(
            id TEXT, domain TEXT, stage TEXT, profile TEXT,
            PRIMARY KEY(id,domain)
        );
        BEGIN IMMEDIATE;
        INSERT OR IGNORE INTO jobs(id,status,created,expires,completed)
            SELECT id,'review',expires-86400,expires,3 FROM runs ORDER BY rowid;
        DELETE FROM runs;
        COMMIT;
        """)
        self.saver = JobSaver(self.db)
        self.saver.setup()
        graph = StateGraph(State)
        graph.add_node("review", review_node)
        graph.add_edge(START, "review")
        graph.add_conditional_edges(
            "review", lambda s: "review" if s["decision"] == "revise" else END
        )
        self.graph = graph.compile(checkpointer=self.saver)
        self.cleanup()

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.db.close()

    @contextmanager
    def _write(self):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            yield

    def _remove(self, key, status):
        self.saver.delete_thread(key)
        if status != "approved":
            self.db.execute("DELETE FROM competitors WHERE id=?", (key,))
            self.db.execute("DELETE FROM plans WHERE id=?", (key,))
        self.db.execute(
            """UPDATE jobs SET status=?, response=NULL,token=NULL,
            active=active+coalesce(?-started,0),lease_until=NULL,started=NULL WHERE id=?""",
            (status, now(), key),
        )

    def cleanup(self):
        stamp = now()
        if not self.db.execute(
            "SELECT 1 FROM jobs WHERE expires<=? OR lease_until<=? LIMIT 1",
            (stamp, stamp),
        ).fetchone():
            return
        with self._write():
            for (key,) in self.db.execute(
                "SELECT id FROM jobs WHERE expires<=?", (stamp,)
            ).fetchall():
                self._remove(key, "expired")
                self.db.execute("DELETE FROM jobs WHERE id=?", (key,))
            self.db.execute(
                """UPDATE jobs SET
                status=CASE WHEN active+lease_until-started>=? THEN 'failed' ELSE 'queued' END,
                active=active+(lease_until-started), token=NULL, started=NULL,lease_until=NULL
                WHERE status='running' AND lease_until<=?""",
                (ACTIVE_LIMIT, stamp),
            )

    def jobs(self):
        self.cleanup()
        rows = self.db.execute(
            """SELECT id,status,created,expires,
            coalesce((SELECT sum(profile IS NOT NULL) FROM competitors
                      WHERE competitors.id=jobs.id), completed) AS completed,
            active+coalesce(?-started,0) AS seconds, queued
            FROM jobs WHERE status NOT IN ('approved','rejected')
            ORDER BY queued,rowid""",
            (now(),),
        )
        rows.row_factory = sqlite3.Row
        return rows.fetchall()

    def pending(self):
        self.cleanup()
        return [
            r[0]
            for r in self.db.execute(
                "SELECT id FROM jobs WHERE status='review' ORDER BY rowid DESC"
            )
        ]

    def saved(self):
        return [
            r[0] for r in self.db.execute("SELECT id FROM reports ORDER BY rowid DESC")
        ]

    def scope(self, key):
        self.cleanup()
        row = self.db.execute("SELECT scope FROM plans WHERE id=?", (key,)).fetchone()
        return RunSpec.model_validate_json(row[0]) if row else None

    def enqueue(self, plan: PlanDraft, confirmation: str) -> str:
        spec = plan.confirm(confirmation)
        with self._write():
            if self.db.execute(
                "SELECT 1 FROM reports WHERE id=?", (confirmation,)
            ).fetchone():
                return confirmation
            stamp = now()
            added = self.db.execute(
                """INSERT OR IGNORE INTO jobs(id,status,created,expires,queued)
                VALUES (?,'queued',?,?,?)""",
                (confirmation, stamp, stamp + 86400, stamp),
            )
            if added.rowcount:
                self.db.execute(
                    "INSERT INTO plans VALUES (?,?)",
                    (confirmation, spec.model_dump_json()),
                )
        return confirmation

    def confirm_shortlist(self, domains):
        selected = rank_asana(SNAPSHOT).choose(domains)
        key = uuid4().hex
        with self._write():
            stamp = now()
            self.db.execute(
                "INSERT INTO jobs(id,status,created,expires,queued) VALUES (?,'queued',?,?,?)",
                (key, stamp, stamp + 86400, stamp),
            )
            self.db.execute(
                "INSERT INTO plans VALUES (?,?)",
                (
                    key,
                    SCOPE.model_copy(update={"spending_cap": 0.06}).model_dump_json(),
                ),
            )
            self.db.executemany(
                "INSERT INTO competitors VALUES (?,?,'queued',NULL)",
                [(key, domain) for domain in selected],
            )
        return key

    def progress(self, key):
        return dict(
            self.db.execute(
                "SELECT domain,stage FROM competitors WHERE id=? ORDER BY rowid", (key,)
            )
        )

    def profiles(self, key):
        return {
            domain: json.loads(raw) if raw else None
            for domain, raw in self.db.execute(
                "SELECT domain,profile FROM competitors WHERE id=? ORDER BY rowid",
                (key,),
            )
        }

    def _collect(self, lease, profiles):
        # Only the lease owner touches SQLite. Network threads post stage changes.
        pending = [domain for domain, p in profiles.items() if p is None]
        if not pending:
            return True
        # Reserve each branch before dispatch. An expired lease may have made
        # paid calls, so a replacement worker must not replay that branch.
        with self._write():
            if not self._owned(lease):
                return False
            stages = self.progress(lease.key)
            self.db.execute(
                "UPDATE competitors SET stage='starting' WHERE id=? AND profile IS NULL",
                (lease.key,),
            )
        events = SimpleQueue()
        stop = Event()

        def agent(domain):
            def update(stage):
                if stop.is_set():
                    raise InterruptedError
                events.put((domain, stage, None))

            try:
                profile = collect(domain, update)
                stage = (
                    "complete"
                    if len(profile["evidence"]) == 4 and not profile["issues"]
                    else "needs review"
                )
                events.put((domain, stage, profile))
            except Exception as exc:  # noqa: BLE001 - propagate worker failures to the lease owner
                events.put((domain, "failed", exc))

        remaining = len(pending)
        pool = ThreadPoolExecutor(max_workers=3)
        try:
            for domain in pending:
                if stages[domain] == "queued":
                    pool.submit(agent, domain)
                else:
                    events.put(
                        (
                            domain,
                            "needs review",
                            {
                                "observed": None,
                                "evidence": {},
                                "issues": [
                                    "Collection interrupted. Confirm a new shortlist to repeat paid research."
                                ],
                            },
                        )
                    )
            failure = None
            while remaining:
                try:
                    event = events.get(timeout=1)
                except Empty:
                    event = None
                if not self._owned(lease):
                    return False
                with self._write():
                    if not self._owned(lease):
                        return False
                    self.db.execute(
                        """UPDATE jobs SET lease_until=min(?+?, started+?-active)
                        WHERE id=?""",
                        (now(), LEASE_SECONDS, ACTIVE_LIMIT, lease.key),
                    )
                    if not event:
                        continue
                    domain, stage, result = event
                    if result is not None:
                        remaining -= 1
                    if isinstance(result, dict) and "confidence" not in result:
                        result["confidence"] = confidence(result)
                    if isinstance(result, Exception):
                        failure = result
                        result = None
                    self.db.execute(
                        "UPDATE competitors SET stage=?,profile=? WHERE id=? AND domain=?",
                        (
                            stage,
                            json.dumps(result) if result else None,
                            lease.key,
                            domain,
                        ),
                    )
                    if result:
                        self.db.execute(
                            "UPDATE jobs SET completed=(SELECT count(profile) FROM competitors WHERE competitors.id=jobs.id) WHERE id=?",
                            (lease.key,),
                        )
            if failure:
                raise failure
            return True
        finally:
            stop.set()
            pool.shutdown(wait=False, cancel_futures=True)

    def claim(self):
        self.cleanup()
        if not self.db.execute(
            "SELECT 1 FROM jobs WHERE status='queued' LIMIT 1"
        ).fetchone():
            return None
        with self._write():
            stamp = now()
            row = self.db.execute(
                """SELECT id,completed,active FROM jobs
                WHERE status='queued' AND expires>? AND
                (SELECT count(*) FROM jobs WHERE status='running')<?
                ORDER BY queued,rowid LIMIT 1""",
                (stamp, self.slots),
            ).fetchone()
            if not row:
                return None
            key, completed, active = row
            lease = Lease(
                key,
                uuid4().hex,
                stamp + min(LEASE_SECONDS, ACTIVE_LIMIT - active),
                completed,
            )
            self.db.execute(
                """UPDATE jobs SET status='running',token=?,started=?,lease_until=?
                WHERE id=?""",
                (lease.token, stamp, lease.until, key),
            )
            return lease

    def retry(self, key):
        with self._write():
            result = self.db.execute(
                """UPDATE jobs SET status='queued',queued=?
                WHERE id=? AND status='failed' AND expires>? AND active<?""",
                (now(), key, now(), ACTIVE_LIMIT),
            )
            if not result.rowcount:
                raise ValueError("This request is closed or out of research time.")

    def cancel(self, key):
        with self._write():
            if not self.db.execute(
                """SELECT 1 FROM jobs WHERE id=? AND status IN
                ('queued','running','review','failed') AND expires>?""",
                (key, now()),
            ).fetchone():
                raise ValueError("This request is already closed.")
            self._remove(key, "cancelled")

    def _owned(self, lease):
        stamp = now()
        return self.db.execute(
            """SELECT response FROM jobs WHERE id=? AND token=?
            AND status='running' AND expires>? AND lease_until>?""",
            (lease.key, lease.token, stamp, stamp),
        ).fetchone()

    def execute(self, lease):
        """Collect evidence or validate local records outside the checkpoint transaction."""
        try:
            if not self._owned(lease):
                return False
            profiles = self.profiles(lease.key)
            if profiles and not self._collect(lease, profiles):
                return False
            for index, rival in enumerate(() if profiles else RIVALS):
                if index < lease.completed:
                    continue
                if not self._owned(lease):
                    return False
                if not all(rival):
                    raise ValueError("Incomplete fixture.")
                with self._write():
                    if not self._owned(lease):
                        return False
                    self.db.execute(
                        "UPDATE jobs SET completed=? WHERE id=?", (index + 1, lease.key)
                    )
            with self._write():
                row = self._owned(lease)
                if not row:
                    return False
                response = json.loads(row[0]) if row[0] else None
                with tracing_context(enabled=False):
                    self._transition(lease.key, response)
                if not self._owned(lease):
                    raise TimeoutError("Lease expired during checkpoint.")
                if response and response["decision"] != "revise":
                    status = (
                        "approved" if response["decision"] == "approve" else "rejected"
                    )
                    self._remove(lease.key, status)
                    if status == "approved":
                        self.db.execute(
                            "UPDATE jobs SET expires=NULL WHERE id=?", (lease.key,)
                        )
                    return True
                self.db.execute(
                    """UPDATE jobs SET status='review',response=NULL,
                    active=active+(?-started),token=NULL,started=NULL,lease_until=NULL
                    WHERE id=?""",
                    (now(), lease.key),
                )
                return True
        except Exception:
            with self._write():
                if self._owned(lease):
                    self.db.execute(
                        """UPDATE jobs SET status='failed',active=active+(?-started),
                        token=NULL,started=NULL,lease_until=NULL WHERE id=?""",
                        (now(), lease.key),
                    )
            raise

    def _transition(self, key, response):
        if response is None:
            if profiles := self.profiles(key):
                draft = findings(key, profiles)
                self.graph.invoke(
                    {"draft": draft.model_dump(), "profiles": profiles, "decision": ""},
                    config(key),
                )
                return
            raw = self.db.execute(
                "SELECT scope FROM plans WHERE id=?", (key,)
            ).fetchone()[0]
            audience = RunSpec.model_validate_json(raw).audience
            draft = render(key, audience, 1, ACTIONS[audience])
            self.graph.invoke(
                {"draft": draft.model_dump(), "decision": ""}, config(key)
            )
            return
        self.graph.invoke(Command(resume=response), config(key))
        state = self.graph.get_state(config(key)).values
        decision = response["decision"]
        if state["decision"] != decision:
            raise ValueError("The decision changed. Reload the review.")
        if decision == "approve":
            draft = Draft(**state["draft"])
            if draft.digest != response["digest"] or draft.run_id != key:
                raise ValueError("The report has changed.")
            self.db.execute(
                "INSERT INTO reports VALUES (?,?,?)",
                (key, draft.digest, draft.markdown.encode()),
            )

    def _draft(self, key):
        return Draft(**self.graph.get_state(config(key)).values["draft"])

    def review(self, key):
        if key not in self.pending():
            raise ValueError("This review is closed or expired.")
        return self._draft(key)

    def respond(self, draft, decision, action="", *, domains=None):
        key = draft.run_id
        if decision not in ("revise", "approve", "reject"):
            raise ValueError("Invalid decision.")
        if decision == "revise" and (not action.strip() or len(action) > 400):
            raise ValueError("Enter a recommendation of 1 to 400 characters.")
        if domains is not None and decision != "revise":
            raise ValueError("Apply shortlist changes before approval.")
        if domains is not None and self.progress(key):
            raise ValueError("Confirm a new shortlist to change competitors.")
        selected = draft.domains if domains is None else replay().choose(domains)
        response = json.dumps(
            {
                "decision": decision,
                "action": action.strip(),
                "digest": draft.digest,
                "domains": selected,
            }
        )
        with self._write():
            if (
                decision == "approve"
                and key in self.saved()
                and self.download(key) == draft.markdown.encode()
            ):
                return
            row = self.db.execute(
                "SELECT status,response FROM jobs WHERE id=? AND expires>?",
                (key, now()),
            ).fetchone()
            if row and row[1] == response and row[0] in ("queued", "running"):
                return
            if not row or row[0] != "review" or self._draft(key) != draft:
                raise ValueError("Review the latest version.")
            self.db.execute(
                "UPDATE jobs SET status='queued',queued=?,response=? WHERE id=?",
                (now(), response, key),
            )

    # Synchronous entry points for isolated experiments and notebook 07.
    def _drain(self, key):
        while True:
            row = self.db.execute(
                "SELECT status FROM jobs WHERE id=?", (key,)
            ).fetchone()
            if not row or row[0] not in ("queued", "running"):
                return
            if lease := self.claim():
                self.execute(lease)
            else:
                sleep(0.02)

    def start(self, audience, *, consent):
        if consent is not True or audience not in ACTIONS:
            raise ValueError("Choose an audience and confirm the plan.")
        plan = PlanDraft.propose("Canvasport", audience=audience)
        return self.review(self.submit(plan, plan.confirmation))

    def submit(self, plan, confirmation):
        key = self.enqueue(plan, confirmation)
        self._drain(key)
        return key

    def decide(self, draft, decision, action=""):
        self.respond(draft, decision, action)
        self._drain(draft.run_id)
        return self.review(draft.run_id) if decision == "revise" else draft

    def download(self, key):
        row = self.db.execute("SELECT body FROM reports WHERE id=?", (key,)).fetchone()
        if not row:
            raise ValueError("No approved brief found.")
        return row[0]
