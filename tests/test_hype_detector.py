from kryl.hype_detector import score_hype
from kryl.models import RawItem


def test_hype_language_scores_higher_than_evidence_language():
    hype = RawItem(title="Terrifying AI tool is a game changer", url="https://example.com/a", content="single source claim", platform="x")
    evidence = RawItem(title="Model release includes benchmark results", url="https://example.com/b", content="paper and dataset measured", platform="web")

    assert score_hype(hype, corroboration_count=1) > score_hype(evidence, corroboration_count=3)

