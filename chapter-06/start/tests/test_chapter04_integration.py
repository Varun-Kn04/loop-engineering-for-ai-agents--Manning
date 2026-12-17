"""Integration check: Chapter 3 missed critique versus Chapter 4 verification."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "examples"))

from loop_engineering.agent import SupportAgent
from loop_engineering.databridge import DataBridgeStore, DataBridgeTools
from loop_engineering.harness import StarterHarness
from loop_engineering.reflection_loop import ReflectedLoopState
from loop_engineering.verified_loop import run_verified_reflection
from reflection import ScriptedReflectionModel


def test_missed_reflection_is_repaired_after_independent_category_check():
    # Reproduce the diagnosis that reflection failed to correct.
    store = DataBridgeStore(ROOT / "data")
    ticket = store.load_ticket("DB-001")
    model = ScriptedReflectionModel("premature", miss_issue=True)
    harness = StarterHarness(SupportAgent(model), DataBridgeTools(store))
    events = []
    result = run_verified_reflection(
        harness, ReflectedLoopState(ticket), events.append
    )

    # Independent verification must detect and repair the missed error.
    assert result.revised is True
    assert result.verification.status == "PASS"
    assert result.draft.category == "SOURCE_DATA"
    statuses = [
        e["status"] for e in events if e["event"] == "verification_finished"
    ]
    assert statuses == ["FAIL", "PASS"]
