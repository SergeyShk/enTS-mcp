from anyts.constants import BURSTINESS_MIN_FREQ
from ents import DiversityStats

from ents_mcp.analysis import UNDEFINED_PREFIX, Analysis, clean
from ents_mcp.groups.diversity import DIVERSITY_STATS, diversity_group, length_warnings


def test_diversity_group(seeds):
    stats, warnings = diversity_group(Analysis(seeds))
    ds = DiversityStats(seeds)
    assert list(stats) == list(DIVERSITY_STATS)
    assert set(DIVERSITY_STATS) == set(DiversityStats.stats_desc)
    assert {name: item["value"] for name, item in stats.items()} == {
        name: clean(value) for name, value in ds.get_stats().items()
    }
    assert stats["mattr"]["description"].startswith("Mean TTR in a moving window of 50 words")
    assert "falls to 0.72 (MTLD)" in stats["mtld"]["description"]
    assert "random sample of 42 words" in stats["hdd"]["description"]
    assert all("{" not in item["description"] for item in stats.values())
    assert warnings == []


def test_diversity_short_text():
    """On a short text the measures that need repetitions are None and named in the warnings"""
    stats, warnings = diversity_group(Analysis("The dog eats meat, and the cat eats fish."))
    assert stats["hdd"]["value"] is None
    short, undefined, burstiness = warnings
    assert short.startswith("Words in the text: 9, fewer than 50")
    assert undefined.startswith(
        f"{UNDEFINED_PREFIX}sttr, mamtld, mtldw, hdd, dugast_k, orlov_z - "
    )
    assert burstiness == (
        f"{UNDEFINED_PREFIX}burstiness - the text has no words met {BURSTINESS_MIN_FREQ} or "
        "more times"
    )


def test_length_warnings():
    assert length_warnings(49)[0].startswith("Words in the text: 49, fewer than 50:")
    assert length_warnings(50)[0].startswith("Words in the text: 50, fewer than 200.")
    assert length_warnings(200) == []
