from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

from kryl.classification import Classifier
from kryl.config import SettingsConfig
from kryl.models import RawItem


class FakeModels:
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = 0

    def generate_content(self, **_kwargs):
        self.calls += 1
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return SimpleNamespace(text=response)


class FakeClient:
    def __init__(self, responses):
        self.models = FakeModels(responses)


def _item(index: int) -> RawItem:
    return RawItem(
        title=f"AI agent tool released {index}",
        url=f"https://example.com/{index}",
        content="A concrete AI workflow and benchmark update.",
        platform="x",
        published_at=datetime.now(timezone.utc) - timedelta(hours=1),
        category="AI & Machine Learning",
        engagement=100 + index,
    )


def _json_result(count: int) -> str:
    return "[" + ",".join(
        [
            (
                '{"is_relevant":true,"relevance_score":0.82,"hype_score":0.22,'
                '"reader_takeaway":"A useful AI tool update landed.",'
                '"operator_action":"Test it against one internal workflow.",'
                '"trend_status":"building","hype_warning":"",'
                '"why_read":"Concrete launch with operator value.",'
                '"relevance_reason":"Specific AI workflow update."}'
            )
            for _ in range(count)
        ]
    ) + "]"


def _classifier(client: FakeClient, *, batch_size: int = 10, retries: int = 2) -> Classifier:
    settings = SettingsConfig(
        classifier_batch_size=batch_size,
        classifier_max_retries=retries,
        classifier_batch_pause_seconds=0,
    )
    return Classifier(settings=settings, client=client, sleep=lambda _seconds: None, jitter=lambda: 0.0)


def test_classifier_returns_one_result_per_item():
    items = [_item(1), _item(2), _item(3)]
    client = FakeClient([_json_result(3)])

    results = _classifier(client).classify(items)

    assert set(results) == {item.url for item in items}
    assert all(result.reader_takeaway for result in results.values())
    assert all(result.operator_action for result in results.values())


def test_classifier_retries_after_rate_limit():
    items = [_item(1), _item(2)]
    client = FakeClient([RuntimeError("429 RESOURCE_EXHAUSTED"), _json_result(2)])

    results = _classifier(client, retries=2).classify(items)

    assert len(results) == 2
    assert client.models.calls == 2
    assert not any(result.fallback_used for result in results.values())


def test_classifier_retries_partial_json_then_succeeds():
    items = [_item(1), _item(2)]
    client = FakeClient([_json_result(1), _json_result(2)])

    results = _classifier(client, retries=2).classify(items)

    assert len(results) == 2
    assert client.models.calls == 2
    assert not any(result.fallback_used for result in results.values())


def test_classifier_fallback_only_after_retry_exhaustion():
    item = _item(1)
    client = FakeClient([RuntimeError("429"), RuntimeError("429")])

    results = _classifier(client, retries=2).classify([item])

    assert len(results) == 1
    assert results[item.url].fallback_used
    assert client.models.calls == 2
