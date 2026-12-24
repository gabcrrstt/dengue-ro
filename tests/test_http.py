import requests

from dengue_ro.http import PoliteClient, user_agent


class FakeResp:
    def __init__(self, status):
        self.status_code = status

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


def test_user_agent_names_repo():
    assert "github.com/gabcrrstt/dengue-ro" in user_agent()


def test_retries_on_5xx_then_succeeds(monkeypatch):
    monkeypatch.setattr("dengue_ro.http.time.sleep", lambda s: None)
    client = PoliteClient(delay=0, retries=2)
    answers = iter([FakeResp(503), FakeResp(200)])
    monkeypatch.setattr(client.session, "get", lambda *a, **k: next(answers))
    assert client.get("http://x").status_code == 200


def test_does_not_retry_on_404(monkeypatch):
    monkeypatch.setattr("dengue_ro.http.time.sleep", lambda s: None)
    client = PoliteClient(delay=0, retries=2)
    calls = []
    monkeypatch.setattr(client.session, "get", lambda *a, **k: calls.append(1) or FakeResp(404))
    try:
        client.get("http://x")
    except requests.HTTPError:
        pass
    assert len(calls) == 1
