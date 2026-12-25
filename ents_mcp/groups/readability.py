from ..analysis import (
    NO_WORDS_WARNING,
    Analysis,
    GroupResult,
    StatsWarning,
    clean,
    reason_warnings,
    sentence_warnings,
    stat,
)

MIN_SENTS = 30
# The norms of the stages are taken from texts of 100 words and more
MIN_NORM_WORDS = 100
DEFAULT_NORMS_GENRE = "fiction"
NORMS_GENRES = {
    "fiction": "stories",
    "informational": "essays, speeches, documents and popular science",
}
CONSENSUS_BIAS = {
    "fiction": "above the grade of the readers in primary school and below it in high school",
    "informational": "above the grade of the readers",
}

READABILITY_STATS = {
    "consensus_grade": "Consensus grade: median of the grade formulas (Flesch-Kincaid, "
    "Coleman-Liau, ARI, SMOG, Gunning fog, Linsear Write) and the Flesch reading ease turned "
    "into a grade; years of schooling needed to understand the text. The stage is nominal: with "
    "the grade of the readers known, judge by the features level_*",
    "flesch_reading_ease": "Flesch reading ease: nominally 0 to 100, the higher the easier the "
    "text; read by the school levels of Flesch",
    "flesch_kincaid_grade": "Flesch-Kincaid grade: years of schooling by the sentence length in "
    "words and the word length in syllables",
    "coleman_liau_index": "Coleman-Liau index: years of schooling by the letters and the "
    "sentences per 100 words",
    "automated_readability_index": "Automated readability index (ARI): years of schooling by "
    "the word length in letters and the sentence length in words",
    "smog_index": "SMOG index: years of schooling by the words of {smog_syllables} or more "
    "syllables per sentence",
    "gunning_fog_index": "Gunning fog index: years of schooling by the sentence length and the "
    "share of words of {complex_syllables} or more syllables",
    "linsear_write": "Linsear Write: years of schooling by the easy words, of one or two "
    "syllables, and the hard ones per sentence",
    "dale_chall": "Dale-Chall score (1948) by the sentence length and the share of unfamiliar "
    "words (p_unfamiliar_3000); read as school grades by the correction table of the authors; "
    "made for texts of grade 4 and above",
    "spache": "Spache grade (1953) by the sentence length and the share of unfamiliar words "
    "(p_unfamiliar_769); made for texts of grades 1 to 3, above grade 4 Dale-Chall serves better",
    "p_unfamiliar_3000": "Share of words outside the Dale list of 3000 words that pupils of "
    "grade 4 know in reading",
    "p_unfamiliar_769": "Share of words outside the Dale list of 769 easy words",
    "forcast": "FORCAST grade, 5 to 20, by the monosyllabic words only; made for technical "
    "texts; the higher the harder the text",
    "powers_sumner_kearl": "Powers-Sumner-Kearl grade by the sentence length and the syllables "
    "per word; made for primary school texts; the higher the harder the text",
    "eflaw": "McAlpine EFLAW: words and words of one to three letters per sentence, for readers "
    "of English as a foreign language; 20 and below is very easy, 30 and above confusing",
    "strain_index": "Strain index: a tenth of the syllables of three sentences; the higher the "
    "harder the text",
    "elf": "Easy listening formula (ELF) for texts read aloud: syllables above one per word, per "
    "sentence; 12 and below is easy to listen to",
    "wheeler_smith": "Wheeler-Smith index: ten times the words of two or more syllables per "
    "sentence; made for primary school texts; the higher the harder the text",
    "lix": "LIX: mean sentence length plus the percentage of words of {lix_letters} or more "
    "letters; read by the scale of Björnsson",
    "rix": "RIX: words of {lix_letters} or more letters per sentence; read by the grades of "
    "Anderson",
    "reading_time": "Reading time in minutes at {speed} words per minute, the silent reading "
    "speed of adults in English",
}
NOT_FORMULAS = ("p_unfamiliar_3000", "p_unfamiliar_769", "reading_time")
SENTENCE_LEVELS = ("level_words_per_sent", "level_consensus_grade")
LEVEL_REASONS = {"level_mtld": "every word of the text occurs once"}


def readability_group(analysis: Analysis) -> GroupResult:
    """
    Readability metrics of a text with the school stage and the reader age of the United States

    Description:
        The metrics of ReadabilityStats of enTS; numbers are not counted as words,
        and a text of numbers only gives an empty group. The consensus grade comes
        first. The interpretation of a metric is given by enTS (describe): the
        grade formulas and the consensus grade - the school stage and the reader
        age, the reading ease, Dale-Chall, LIX and RIX - the band of their scales;
        the other metrics have no scale. The features with norms of the school
        stages follow (level_*, level_norms_stats). A text shorter than 30
        sentences gets a warning: the formulas are unstable on it

    Arguments:
        analysis (Analysis): Text and settings

    Returns:
        tuple[dict[str, Any], list[str]]: Name of the enTS metric - its value,
            interpretation and description; warnings

    Example:
        >>> stats, warnings = readability_group(Analysis("The cat sat on the mat."))
        >>> stats["consensus_grade"]["interpretation"]
        'elementary school, grades 1-5 (6-11 years)'
    """
    from ents import ReadabilityStats
    from ents.exceptions import SourceError

    try:
        rs = ReadabilityStats(analysis.text)
    except SourceError:
        return {}, [NO_WORDS_WARNING.format(group="readability")]
    values = rs.get_stats()
    params = {
        "smog_syllables": rs.smog_complex_syl_factor,
        "complex_syllables": rs.bs.complex_syl_factor,
        "lix_letters": rs.lix_long_word_letter_factor,
        "speed": rs.reading_speed,
    }
    stats = {
        name: stat(values[name], description.format(**params), interpretation=rs.describe(name))
        for name, description in READABILITY_STATS.items()
    }
    level_stats, warnings = level_norms_stats(
        analysis, values["consensus_grade"], n_words=rs.bs.n_words
    )
    formulas = [name for name in READABILITY_STATS if name not in NOT_FORMULAS]
    warnings += sentence_warnings(
        rs.bs.n_words / rs.bs.n_sents,
        [*(name for name in formulas if name != "forcast"), *SENTENCE_LEVELS],
    )
    if rs.bs.n_sents < MIN_SENTS:
        warnings.append(
            StatsWarning(
                f"Sentences in the text: {rs.bs.n_sents}, fewer than {MIN_SENTS}. The readability "
                "formulas rest on the mean sentence length, SMOG on a sample of 30 sentences: on "
                "a short text the values are unstable, the consensus grade included, it is a "
                "rough estimate",
                (*formulas, "level_consensus_grade"),
            )
        )
    return stats | level_stats, warnings


def level_norms_stats(analysis: Analysis, consensus_grade: float, *, n_words: int) -> GroupResult:
    """
    Features of a text read by the norms of a school stage

    Description:
        The features of level_features of enTS - the sentence and the word length,
        the share of the words of three or more syllables, MTLD and, with the
        grade of the reader, the consensus grade - against the quartiles of the
        texts of the genre norms_genre at the stage of the reader, without the
        grade of the reader at the stage of the consensus grade, with a warning
        that it may be another one. Without the genre the norms are those of
        fiction, with a warning. A stage without norms gives a warning and no
        features

    Arguments:
        analysis (Analysis): Text and settings
        consensus_grade (float): Consensus grade of the text
        n_words (int): Words of the text without the numbers

    Returns:
        tuple[dict[str, Any], list[str]]: level_ with the name of the enTS feature - its
            value, interpretation, stage, genre, norm (the quartiles) and description; warnings

    Example:
        >>> analysis = Analysis("The cat sat on the mat.")
        >>> stats, _ = level_norms_stats(analysis, 0.0, n_words=6)
        >>> stats["level_words_per_sent"]["interpretation"]
        'below the norm of the stage'
        >>> stats["level_words_per_sent"]["norm"]
        [8.5, 15.0]
    """
    from ents.constants import LEVEL_NORMS_DESC
    from ents.readability_stats import (
        describe_level_norm,
        grade_to_age,
        level_features,
        level_norms,
    )

    options = analysis.options
    genre = options.norms_genre or DEFAULT_NORMS_GENRE
    grade = consensus_grade if options.reader_grade is None else options.reader_grade
    stage = grade_to_age(grade)
    norms = level_norms(grade, genre=genre)
    names = [f"level_{name}" for name in LEVEL_NORMS_DESC]
    warnings: list[str] = []
    if norms is None:
        warnings.append(
            StatsWarning(
                f"enTS has no norms of the stage {stage} for the genre {genre} "
                f"({NORMS_GENRES[genre]}): the features level_* are not computed",
                names,
            )
        )
    if options.reader_grade is None:
        warnings.append(
            StatsWarning(
                f"The stage of the norms, {stage}, is that of the consensus grade, which for the "
                f"genre {genre} runs {CONSENSUS_BIAS[genre]}: the stage of the readers may be "
                "another one. Set reader_grade, the grade the text is for",
                names,
            )
        )
    # Above grade 12 no genre has norms
    if options.norms_genre is None and any(
        level_norms(grade, genre=item) for item in NORMS_GENRES
    ):
        warnings.append(
            StatsWarning(
                f"norms_genre is not set, and the genre of the norms is {genre} "
                f"({NORMS_GENRES[genre]}): for a text that informs and tells no "
                "story set informational",
                names,
            )
        )
    if norms is None:
        return {}, warnings
    stats = {}
    for name, value in level_features(analysis.text).items():
        # Without the grade of the reader the stage comes from the consensus grade itself
        if name == "consensus_grade" and options.reader_grade is None:
            continue
        value, (low, high) = clean(value), norms[name]
        stats[f"level_{name}"] = stat(
            value,
            f"{LEVEL_NORMS_DESC[name]} against norm, the quartiles of the texts of the school "
            "stage in stage, of the genre in genre; numbers are not counted as words",
            interpretation=None
            if value is None
            else describe_level_norm(name, value, grade, genre=genre),
            details={"stage": stage, "genre": genre, "norm": [low, high]},
        )
    warnings += reason_warnings(stats, LEVEL_REASONS)
    if n_words < MIN_NORM_WORDS:
        warnings.append(
            StatsWarning(
                f"Words in the text without numbers: {n_words}, fewer than {MIN_NORM_WORDS}. The "
                f"norms of the stages are taken from texts of {MIN_NORM_WORDS} words and more: the "
                "features level_*, MTLD above all, are not comparable with them",
                names,
            )
        )
    return stats, warnings
