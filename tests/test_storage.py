"""SQLite run log: save, history, approve, cache lookup."""

from app.storage import RunStore


def test_save_history_approve(tmp_path):
    store = RunStore(tmp_path / "runs.db")
    run_id = store.save("Test task", ["Researcher"], {"task": "Test task"})
    assert store.seen_before("Test task") is True
    assert store.history()[0]["id"] == run_id
    assert store.approve(run_id) is True
    assert store.history()[0]["status"] == "approved"
