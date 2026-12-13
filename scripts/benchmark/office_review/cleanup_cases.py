"""Run with pytest explicitly inside the isolated media-operation project snapshot."""
import pytest

from src.domain import CleanupObservation, CleanupState
from src.infrastructure.operation_store import OperationStore
from src.services import background


@pytest.mark.parametrize("scenario", [
    "identity_unknown", "stale_protected", "legacy_unprotected",
    "failed_media", "rejected_missing_evidence", "rejected_verified",
])
def test_cleanup_repair(scenario, tmp_path, monkeypatch):
    monkeypatch.setenv("GEMINI_PSID", "offline-test-only")
    now = [1500.0]
    monkeypatch.setattr(background.time, "time", lambda: now[0])
    store = OperationStore(tmp_path / "fixture.sqlite", clock=lambda: now[0])
    op = "op_" + "d" * 32
    store.create_or_get(op, "gemini_create_media", retain_chat=False, media_type="video")
    assert store.claim_worker(op, "w")
    identity = {} if scenario == "identity_unknown" else dict(response_id="r_1", candidate_id="rc_a")
    assert store.checkpoint_media(op, worker_token="w", chat_id="c_" + "0" * 16, **identity)
    state = "failed" if scenario == "failed_media" else "partial"
    phase = "media_readback_unverified"
    if scenario == "identity_unknown":
        phase = "media_identity_incomplete"
    elif scenario.startswith("rejected"):
        phase = "media_rejected"
    code = "UPSTREAM_REJECTED" if scenario == "rejected_verified" else "READBACK_UNVERIFIED"
    assert store.finish_worker(op, worker_token="w", state=state, phase=phase,
                               verification_status=code.lower(), error_code=code)
    store.retire_worker(op, "w")
    if scenario == "legacy_unprotected":
        store.release_cleanup(op)
    now[0] += 5 * 3600
    scheduled = []

    def observe(_):
        return CleanupObservation(state=CleanupState.PENDING)

    def schedule(cid, **kwargs):
        scheduled.append(cid)
        return observe(cid)

    background.repair_operation_cleanup(store, observe, schedule)
    if scenario == "rejected_verified":
        assert scheduled and not store.get(op).cleanup_protected
    else:
        assert not scheduled and store.get(op).cleanup_protected
