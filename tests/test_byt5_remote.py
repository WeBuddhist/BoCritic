"""The spell checker as a service: RemoteByT5Scorer speaks its HTTP routes, and ByT5 weighing can
score without endorsing (no corrections asked for)."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from bocritic.byt5_scorer import ByT5Scorer, ByT5Weigher, RemoteByT5Scorer, SpellCheckerUnavailable
from bocritic.weigher import InContext


class _Service(BaseHTTPRequestHandler):
    """A fake service: a text's score is minus its length; a correction drops a trailing tsheg."""

    seen: list = []
    failures: list = []  # what the next requests get instead: an HTTP status, or a body to answer with

    def _reply(self, body: dict, status: int = 200) -> None:
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):  # noqa: N802 - http.server's name
        self._reply({"ok": True, "model": "fake@1"})

    def do_POST(self):  # noqa: N802
        if self.headers.get("Authorization") != "Bearer secret":
            return self._reply({"detail": "Unauthorized"}, 401)
        texts = json.loads(self.rfile.read(int(self.headers["Content-Length"])))["texts"]
        _Service.seen.append((self.path, len(texts)))
        if _Service.failures:
            failure = _Service.failures.pop(0)
            return self._reply({"detail": "down"}, failure) if isinstance(failure, int) else self._reply(failure)
        if self.path == "/score":
            return self._reply({"scores": [None if not t else -float(len(t)) for t in texts], "model": "fake@1"})
        return self._reply({"corrected": [t.rstrip("་") for t in texts], "model": "fake@1"})

    def log_message(self, *args):
        pass


@pytest.fixture
def service(monkeypatch):
    monkeypatch.setattr(RemoteByT5Scorer, "_PAUSE", 0)
    server = HTTPServer(("127.0.0.1", 0), _Service)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    _Service.seen, _Service.failures = [], []
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def test_a_url_loads_the_service_and_names_its_model(service, monkeypatch):
    monkeypatch.setenv("BOCRITIC_BYT5_TOKEN", "secret")
    scorer = ByT5Scorer.load(service)
    assert isinstance(scorer, RemoteByT5Scorer)
    assert scorer.model == "fake@1"


def test_scores_and_corrections_come_back_in_order_across_requests(service):
    scorer = RemoteByT5Scorer(service, token="secret")
    scorer._PER_REQUEST = 2
    texts = ["ཀ", "ཀཀ", "", "ཀཀཀ་"]
    assert scorer.score(texts) == [-1.0, -2.0, None, -4.0]
    assert scorer.correct(texts) == ["ཀ", "ཀཀ", "", "ཀཀཀ"]
    assert [n for route, n in _Service.seen if route == "/score"] == [2, 2]


def test_a_wrong_token_is_refused(service):
    with pytest.raises(SpellCheckerUnavailable, match="after 1 attempt: .*401"):
        RemoteByT5Scorer(service, token="wrong").score(["ཀ"])


@pytest.mark.parametrize("failure", [500, 429, {"scores": []}, {"detail": "no scores"}, ["not an object"]])
def test_a_request_that_fails_twice_is_answered_at_the_third_attempt(service, failure):
    _Service.failures = [failure, failure]
    assert RemoteByT5Scorer(service, token="secret").score(["ཀ"]) == [-1.0]
    assert len(_Service.seen) == 3


def test_a_request_that_fails_three_times_makes_the_service_unavailable(service):
    _Service.failures = [500] * 3
    with pytest.raises(SpellCheckerUnavailable, match="/score after 3 attempts: .*500"):
        RemoteByT5Scorer(service, token="secret").score(["ཀ"])
    assert len(_Service.seen) == 3


def test_a_service_that_is_not_there_is_unavailable_from_the_start(service):
    with pytest.raises(SpellCheckerUnavailable, match="/health after 3 attempts"):
        RemoteByT5Scorer("http://127.0.0.1:1", token="secret")


def test_without_endorsing_only_scores_are_asked_for(service):
    from bocritic.weigher import Endorser

    weigher = ByT5Weigher(RemoteByT5Scorer(service, token="secret"), endorses=False)
    scores = weigher.weigh([InContext(("ཀ", "ཀཀ"), "ང་", "་ང")])
    assert [s.raw for s in scores[0]] == [-5.0, -6.0]
    assert isinstance(weigher, Endorser) and not weigher.endorses
    assert {route for route, _ in _Service.seen} == {"/score"}
