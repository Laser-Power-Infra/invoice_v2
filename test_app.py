"""Server rules with no network: reviewer edits, and a bill is sent to the ERP worker only once.  uv run --with pytest pytest"""
import json
import app


def test_edits():
    r = {"bill": {"items": [{"amount": 1.0}]}}
    assert app.apply_edits(r, {"bill.grand_total": "1,20,000.50", "bill.items.1.cn_no": "C2"}) is None
    assert r["bill"]["grand_total"] == 120000.5 and r["bill"]["items"][1] == {"cn_no": "C2"}  # index len adds a row
    assert app.apply_edits(r, {"bill.items.0.amount": ""}) is None and r["bill"]["items"][0]["amount"] is None
    for bad in ("12k", "44000 + 100", "Rs. 500"):  # num() would save None or 100 or 500 here
        assert "is not a number" in app.apply_edits(r, {"bill.grand_total": bad}), bad
    assert r["bill"]["grand_total"] == 120000.5
    assert "cannot be edited" in app.apply_edits(r, {"bill.missing": "x"})
    assert "does not exist" in app.apply_edits(r, {"bill.items.5.amount": "1"})


def test_sent_once(tmp_path, monkeypatch):
    sent = []
    monkeypatch.setattr(app, "LOGS", tmp_path)
    monkeypatch.setattr(app, "persist", lambda *a, **k: None)
    monkeypatch.setattr(app.erp_task, "build", lambda r: ({"id": "T01:B1", "lines": [], "total_net_payable": 0.0}, []))
    monkeypatch.setattr(app.erp_task, "publish", sent.append)
    for stem in ("first", "again"):  # the same bill uploaded twice
        (tmp_path / f"{stem}.json").write_text(json.dumps({"saved_as": stem}), encoding="utf-8")
    assert app.send("first")["id"] == "T01:B1"
    assert app.send("first").status_code == 409  # same upload
    assert app.send("again").status_code == 409  # same bill from another upload
    assert len(sent) == 1
