"""Provider file metrics are independent of Supabase / cameras."""

from app.provider_data import compute_provider_jsonl_summary, compute_provider_pos_summary


def test_provider_jsonl_reads_file():
    j = compute_provider_jsonl_summary("ST1008")
    assert j["camera_independent"] is True
    if j["linked"]:
        assert j["event_count"] == 13
        assert j["entry_count"] >= 3


def test_provider_pos_reads_csv():
    p = compute_provider_pos_summary("ST1008")
    assert p["camera_independent"] is True
    if p["linked"]:
        assert p["orders"] > 0
        assert p["revenue"] > 0
