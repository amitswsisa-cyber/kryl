from kryl.memory import MemoryStore
from kryl.models import RawItem


def test_memory_suppresses_duplicate_raw_items(tmp_path):
    memory = MemoryStore(str(tmp_path / "memory.sqlite"))
    item = RawItem(title="New benchmark released", url="https://example.com", content="details", platform="web")

    assert len(memory.add_raw_items([item])) == 1
    assert len(memory.add_raw_items([item])) == 0

