import re

import pytest
from ents import SyntaxStats
from ents.constants import SYNTAX_STATS_DESC

from ents_mcp.analysis import Analysis, clean
from ents_mcp.groups.syntax import SYNTAX_NOTES, SYNTAX_REASONS, syntax_group


def test_syntax_group(seeds):
    stats, warnings = syntax_group(Analysis(seeds))
    assert set(SYNTAX_NOTES) | set(SYNTAX_REASONS) <= set(SYNTAX_STATS_DESC)
    assert {name: item["value"] for name, item in stats.items()} == {
        name: clean(value) for name, value in SyntaxStats(seeds).get_stats().items()
    }
    for name, item in stats.items():
        assert item["description"].startswith(SYNTAX_STATS_DESC[name])
        assert "{" not in item["description"]
    assert (
        stats["std_dependency_distance"]["description"]
        == SYNTAX_STATS_DESC["std_dependency_distance"]
    )
    name = "mean_gerund_clause_len"
    assert warnings == [f"Undefined on this text: {name} - {SYNTAX_REASONS[name]}"]


@pytest.mark.parametrize(
    ("text", "values"),
    [
        (
            "The review of the accounts of the agency was long.",
            {"max_of_chain_len": 2, "max_prep_chain_len": 2, "of_chains_per_sent": 1.0},
        ),
        ("The mine worker safety procedures changed.", {"max_noun_string_len": 4}),
        ("He got fired.", {"get_passives_per_sent": 1.0, "p_passive": 1.0}),
        ("She saw him leave.", {"infinitives_per_sent": 1.0, "to_infinitives_per_sent": 0.0}),
        ("She made a decision.", {"split_predicates_per_sent": 1.0}),
        ("I came, and he left.", {"t_units_per_sent": 2.0}),
        ("I came and left.", {"t_units_per_sent": 1.0}),
        ("He has to go.", {"clauses_per_sent": 1.0}),
        ("He wants to go.", {"clauses_per_sent": 2.0, "infinitive_clauses_per_sent": 1.0}),
    ],
)
def test_syntax_constructions(text, values):
    """The constructions count as the descriptions say"""
    stats, _ = syntax_group(Analysis(text))
    assert {name: stats[name]["value"] for name in values} == values


def test_syntax_phrasal_verbs():
    """The phrasal verbs come with the verbs found, a verb with a preposition is none"""
    text = "He gave up smoking and never gave up tea. She looked after the cat and picked it up."
    stats, _ = syntax_group(Analysis(text))
    item = stats["phrasal_verbs_per_sent"]
    assert item["count"] == 3
    assert item["found"] == {"give up": 2, "pick up": 1}
    assert "found" not in stats["p_passive"]


@pytest.mark.parametrize(
    ("text", "interpretation"),
    [
        ("The workers built the house.", "plain English"),
        ("The house was built by the workers.", "more than plain English advises"),
    ],
)
def test_syntax_norm(text, interpretation):
    """Only the share of the passive is read, by the norm of plain English"""
    stats, _ = syntax_group(Analysis(text))
    readings = {k: v["interpretation"] for k, v in stats.items() if "interpretation" in v}
    assert readings == {"p_passive": interpretation}


def test_syntax_undefined():
    """The undefined statistics are grouped by reason"""
    _, warnings = syntax_group(Analysis("The dog eats meat."))
    assert warnings == [
        f"Undefined on this text: {name} - {SYNTAX_REASONS[name]}"
        for name in (
            "mean_coordination_chain_len",
            "mean_participle_clause_len",
            "mean_gerund_clause_len",
            "p_agentless_passive",
        )
    ] + [
        "Undefined on this text: pos_edit_distance, syntax_similarity - the similarity is "
        "computed over pairs of adjacent sentences, and the text has one sentence"
    ]
    _, warnings = syntax_group(Analysis("She is a doctor."))
    assert (
        "Undefined on this text: p_passive, noun_verb_ratio - the text has no verbs but "
        "auxiliaries and the copula be" in warnings
    )
    _, warnings = syntax_group(Analysis("Rain."))
    assert warnings[0] == (
        "Undefined on this text: mean_dependency_distance, std_dependency_distance, "
        "max_dependency_distance, p_adjacent_dependencies - the sentences of the text have no "
        "links between words"
    )


def test_syntax_no_punctuation(seeds):
    """Without punctuation the whole text is one sentence, and the statistics by its length grow with it"""
    assert not any("100 words" in item for item in syntax_group(Analysis(seeds))[1])
    stats, warnings = syntax_group(Analysis(" ".join(re.findall(r"\w+", seeds))))
    assert warnings[0].startswith("The sentences have more than 100 words on average")
    names = {"mean_dependency_distance", "tree_depth", "mean_t_unit_len"}
    names |= {"words_before_root", "p_complex_sents", "syntax_similarity"}
    names |= {name for name in stats if name.endswith("_per_sent")}
    assert names < set(warnings[0].names) < set(stats)
    assert not {"p_passive", "noun_verb_ratio", "max_of_chain_len"} & set(warnings[0].names)
