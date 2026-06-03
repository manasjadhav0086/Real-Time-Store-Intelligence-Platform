from app.visitor_resolve import entry_group_info, resolve_visitor_id


def test_resolve_from_visitor_id():
    e = {"event_type": "ENTRY", "visitor_id": "ID_60001", "metadata": {}}
    assert resolve_visitor_id(e) == "ID_60001"


def test_resolve_from_metadata_id_token():
    e = {"event_type": "ENTRY", "visitor_id": None, "metadata": {"id_token": "ID_60002"}}
    assert resolve_visitor_id(e) == "ID_60002"


def test_resolve_from_track_id():
    e = {"event_type": "ZONE_ENTER", "metadata": {"track_id": 101}}
    assert resolve_visitor_id(e) == "TRK_101"


def test_resolve_entry_fallback():
    e = {"event_type": "ENTRY", "event_id": "abc123", "metadata": {}}
    assert resolve_visitor_id(e) == "ENTRY_abc123"


def test_entry_group_info_defaults():
    assert entry_group_info({"group_id": "G_10"}) == ("group", 2)
    assert entry_group_info({}) == ("solo", 1)
