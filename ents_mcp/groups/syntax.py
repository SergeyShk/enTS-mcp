import re
from collections import Counter
from typing import Any

from ..analysis import (
    Analysis,
    GroupResult,
    reason_warnings,
    sentence_warnings,
    stat,
)

# The statistics that grow with the length of a sentence
SENTENCE_STATS = re.compile(
    r"\w+_per_sent|(?:mean|std|max)_dependency_distance|\w*t_units?\w*|tree_depth"
    r"|words_before_root|p_complex_sents|syntax_similarity"
)

L2SCA_CLAUSES = "clauses without the predicates sharing a subject and the infinitive clauses"
# Notes to the descriptions of enTS where the name alone does not say how to read a statistic
SYNTAX_NOTES = {
    "mean_dependency_distance": "distance in words between a word and its head; the greater, "
    "the heavier the load on the memory of the reader",
    "max_dependency_distance": "longest dependency of a sentence, mean over the sentences",
    "p_adjacent_dependencies": "share of the dependencies between neighbouring words, from 0 to 1",
    "tree_depth": "longest path from the head of a sentence to a word, in relations, mean "
    "over the sentences",
    "leaves_per_sent": "a leaf is a word without dependents",
    "nodes_per_leaf": "words per leaf; the greater, the longer the branches of the tree, the "
    "smaller, the bushier it is",
    "words_before_root": "the root is the main predicate, in a sentence with a copula its "
    "nominal part (is a doctor)",
    "verb_valency": "mean number of the dependents of a finite verb, its auxiliaries left out",
    "mean_coordination_chain_len": "a chain is words linked by coordination (apples, pears "
    "and plums - 3)",
    "mean_clause_len": "a clause is a part of a sentence with its own predicate: the main one, "
    "a subordinate, a coordinated one, an infinitive clause (wants to go, came to help); one "
    "predicate with an infinitive (has to go, is going to go, seems to go) is one clause; "
    "participial and gerund clauses are counted apart",
    "subordinate_clauses_per_sent": "finite subordinate clauses: complement, adverbial, "
    "relative, subject ones, direct speech with a verb of speaking included; the infinitive "
    "clauses are counted apart",
    "p_complex_sents": "from 0 to 1",
    "infinitive_clauses_per_sent": "an infinitive with a clause of its own (wants to go, made "
    "him laugh, it is hard to say); counted among the clauses, not among the subordinate ones",
    "t_units_per_sent": "T/S of L2SCA; a T-unit is a main clause with the clauses that depend "
    "on it: I came, and he left holds two, I came and left one",
    "mean_t_unit_len": "MLT of L2SCA",
    "clauses_per_t_unit": f"C/T of L2SCA; {L2SCA_CLAUSES}",
    "p_complex_t_units": "CT/T of L2SCA, from 0 to 1",
    "verb_phrases_per_t_unit": "VP/T of L2SCA; a verb phrase is a predicate, and a participle "
    "that modifies a noun (the house built by the workers) is none",
    "coordinate_phrases_per_clause": "CP/C of L2SCA; a coordinate phrase is coordinated "
    "members (the man and the woman) or predicates sharing a subject (came and left); "
    f"{L2SCA_CLAUSES}",
    "complex_nominals_per_clause": "CN/C of L2SCA; a complex nominal is a noun with an "
    "adjective, a complement, an apposition, a possessive, a relative or participial clause, "
    f"or a nominal clause; {L2SCA_CLAUSES}",
    "modifiers_per_noun": "determiners, adjectives, numerals, complements and clauses of a "
    "noun: the new house of my father gives house three; a noun before a noun is none",
    "prep_chains_per_sent": "a chain is two or more nested complements with a preposition, "
    "each hanging on the previous one",
    "max_prep_chain_len": "in complements: on the mat of the house of the mayor - 3; 0 without "
    "chains",
    "of_chains_per_sent": "a chain is two or more nested complements with of, a mark of the "
    "nominal style; counted among the prepositional chains too",
    "max_of_chain_len": "in complements: the review of the accounts of the agency - 2; 0 "
    "without chains",
    "noun_strings_per_sent": "a noun string is a common noun with two or more nouns before it "
    "(mine worker safety procedures), which the guides to plain language advise to take apart",
    "max_noun_string_len": "in nouns: the mine worker safety procedures - 4; 0 without strings",
    "participle_clauses_per_sent": "a participle with words of its own, neither a part of a "
    "finite predicate nor an attribute before its noun: the house built by the workers, a man "
    "reading a book",
    "gerund_clauses_per_sent": "a gerund with words of its own: reading books is fun, thanks "
    "for being patient; keep reading books is one predicate",
    "p_passive": "a verb with the be or the get of the passive (was built, got fired) among the "
    "verb forms, from 0 to 1; read by the advice of the Plain English Campaign, 80 to 90% of "
    "the verbs in the active: up to 0.2 is plain English; a norm of texts that inform, not of "
    "fiction and verse",
    "p_agentless_passive": "among the passive forms, without the agent with by, from 0 to 1",
    "get_passives_per_sent": "got fired; the informal register",
    "infinitives_per_sent": "wants to go, let him go; the verb after a modal or do (will go, "
    "doesn't know) is a part of a finite predicate",
    "to_infinitives_per_sent": "wants to go, but not let him go",
    "phrasal_verbs_per_sent": "a verb with a particle (gave up, picked it up), a verb with "
    "a preposition (looked after) is none; count - the number of occurrences, found - the "
    "verbs found with their frequencies (up to {top} most frequent)",
    "negations_per_sent": "not and its contracted form, no, never, nobody, nothing, none, "
    "nowhere, neither",
    "split_predicates_per_sent": "a light verb with a noun instead of a verb: make a decision, "
    "carry out a review, take place, take into account",
    "p_preverbal_subjects": "the head is the predicate, the subject a noun, not a pronoun; "
    "near 1 in English, the subjects after their head are mostly those of there is; from 0 to 1",
    "p_preverbal_objects": "the head is the predicate, the direct object a noun, not a "
    "pronoun; near 0 in English; from 0 to 1",
    "pos_edit_distance": "the fewest insertions, deletions and substitutions that turn the "
    "parts of speech of a sentence into those of the next one, over the length of the longer "
    "one, from 0 to 1; the smaller, the more alike the sentences",
    "syntax_similarity": "share of the shared dependency triples (the parts of speech of a "
    "word and its head and the relation) of adjacent sentences, from 0 to 1; grows with the "
    "length of the sentences",
    "noun_verb_ratio": "the greater, the more nominal the style",
}
TOP_FOUND = 20
NO_LINKS_REASON = "the sentences of the text have no links between words"
NO_VERBS_REASON = "the text has no verbs but auxiliaries and the copula be"
NO_CLAUSES_REASON = "the text has no clauses"
NO_T_UNITS_REASON = "the text has no T-units"
ONE_SENT_REASON = (
    "the similarity is computed over pairs of adjacent sentences, and the text has one sentence"
)
SYNTAX_REASONS = {
    "mean_dependency_distance": NO_LINKS_REASON,
    "std_dependency_distance": NO_LINKS_REASON,
    "max_dependency_distance": NO_LINKS_REASON,
    "p_adjacent_dependencies": NO_LINKS_REASON,
    "words_before_root": "the roots of the sentences of the text are not words",
    "verb_valency": "the text has no finite verbs but auxiliaries and the copula be",
    "mean_coordination_chain_len": "the text has no coordination chains",
    "mean_clause_len": NO_CLAUSES_REASON,
    "mean_t_unit_len": NO_T_UNITS_REASON,
    "clauses_per_t_unit": NO_T_UNITS_REASON,
    "p_complex_t_units": NO_T_UNITS_REASON,
    "verb_phrases_per_t_unit": NO_T_UNITS_REASON,
    "coordinate_phrases_per_clause": NO_CLAUSES_REASON,
    "complex_nominals_per_clause": NO_CLAUSES_REASON,
    "modifiers_per_noun": "the text has no nouns",
    "mean_participle_clause_len": "the text has no participial clauses",
    "mean_gerund_clause_len": "the text has no gerund clauses",
    "p_passive": NO_VERBS_REASON,
    "p_agentless_passive": "the text has no passive forms",
    "p_preverbal_subjects": "the text has no nominal subjects",
    "p_preverbal_objects": "the text has no nominal direct objects",
    "pos_edit_distance": ONE_SENT_REASON,
    "syntax_similarity": ONE_SENT_REASON,
    "noun_verb_ratio": NO_VERBS_REASON,
}


def syntax_group(analysis: Analysis) -> GroupResult:
    """
    Syntactic statistics of a text by the dependency tree of enSyntax

    Description:
        The statistics of SyntaxStats of enTS on the parsed text: the tokens and
        sentences of anySeg - the same as in the other groups, the morphology
        of enMorph, the dependencies of enSyntax. The lengths of the
        dependencies, the shape of the tree, the clauses and the units of
        L2SCA, the coordination and prepositional chains, the chains of of, the
        noun strings, the participial and gerund clauses, the passive, the
        infinitives, the phrasal verbs with the verbs found, the split
        predicates, the word order, the similarity of adjacent sentences. The
        share of the passive is read by the norm of plain English (describe).
        The statistics undefined on the text (the mean length of a clause
        without such clauses, the share of the passive without verbs) are None
        with the reason

    Arguments:
        analysis (Analysis): Text and settings

    Returns:
        tuple[dict[str, Any], list[str]]: Name of an enTS statistic - its value,
            interpretation and description; warnings

    Raises:
        SourceError: If the text has no words

    Example:
        >>> stats, warnings = syntax_group(Analysis("The house was built by the workers."))
        >>> stats["p_passive"]["value"], stats["p_agentless_passive"]["value"]
        (1.0, 0.0)
    """
    from ents import SyntaxStats

    syntax = SyntaxStats(analysis.document)
    phrasal = Counter(syntax.phrasal_verbs)
    details = {
        "phrasal_verbs_per_sent": {
            "count": phrasal.total(),
            "found": dict(phrasal.most_common(TOP_FOUND)),
        }
    }
    stats: dict[str, Any] = {}
    for name, value in syntax.get_stats().items():
        note = SYNTAX_NOTES.get(name, "").format(top=TOP_FOUND)
        stats[name] = stat(
            value,
            ": ".join(filter(None, (syntax.stats_desc[name], note))),
            interpretation=syntax.describe(name),
            details=details.get(name),
        )
    names = filter(SENTENCE_STATS.fullmatch, stats)
    warnings = sentence_warnings(syntax.n_words / syntax.n_sents, names)
    return stats, warnings + reason_warnings(stats, SYNTAX_REASONS)
