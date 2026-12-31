# Text statistics

``` {.python .signature}
analyze_text(text="", path=null, groups=["basic", "readability"], distributions=false, reader_grade=null, norms_genre=null, blank_lines=false, descriptions=true, per_text=[])
```

Measures a text with the statistics of enTS by groups: only the requested groups are computed, and each one becomes a key of the response. A statistic comes with its value, share or reading by a scale, if there is one, and with a description of what it computes. The `warnings` key tells when the values are unstable or meaningless for this text. Descriptions known from a previous call need not be requested again: `descriptions=false` gives a shorter response. For a [query link](find_texts.md) the groups are computed over all its texts together, and `per_text` gives the chosen statistics for every text as a table with a summary over the corpus.

Errors - [those common to the tools](index.md#errors) and:

- the text has no words for the `basic`, `diversity`, `morph`, `phon`, `cohesion`, `style` or `syntax` group; the `readability`, `lexical`, `verse` and `unadapted_readability` groups of such a text are empty, and a warning says why;
- an empty `groups` without `per_text`;
- `per_text` without a link to a dataset in `path`, a statistic of `per_text` that is not «group.key» or that no text has (the distributions of the `basic` group need `distributions=true`).

Shakespeare's Sonnet 18:

=== "Call"

    ``` json
    {
      "name": "analyze_text",
      "arguments": {
        "text": "Shall I compare thee to a summer's day?\nThou art more lovely and more temperate:\nRough winds do shake the darling buds of May,\nAnd summer's lease hath all too short a date;\nSometime too hot the eye of heaven shines,\nAnd often is his gold complexion dimm'd;\nAnd every fair from fair sometime declines,\nBy chance or nature's changing course untrimm'd;\nBut thy eternal summer shall not fade,\nNor lose possession of that fair thou ow'st;\nNor shall death brag thou wander'st in his shade,\nWhen in eternal lines to time thou grow'st:\nSo long as men can breathe or eyes can see,\nSo long lives this, and this gives life to thee.",
        "groups": ["verse"],
        "descriptions": false
      }
    }
    ```

=== "Result"

    ``` json
    {
      "verse": {
        "n_lines": {"value": 14},
        "n_stanzas": {"value": 1},
        "meter": {"value": "iambic"},
        "n_feet": {"value": 5},
        "p_deviations": {"value": 0.01429},
        "p_pyrrhics": {"value": 0.08571},
        "p_rhymed": {"value": 1.0},
        "p_masculine": {"value": 1.0},
        "p_feminine": {"value": 0.0},
        "p_dactylic": {"value": 0.0},
        "rhyme_schemes": {"value": {"ABABCDCDEFEFGG": 1}},
        "rhymes": {"value": {"perfect": 12, "imperfect": 2}},
        "strophes": {"value": {}},
        "form": {"value": "Shakespearean sonnet"}
      },
      "warnings": []
    }
    ```

## Parameters

| Parameter | Type | Default | Description |
| :-------- | :--- | :------ | :---------- |
| `text` | `string` | `""` | Text in English |
| `path` | `string` | `null` | Absolute path to a file with the text or a [link](find_texts.md) `ents://datasets/...` instead of `text` |
| `groups` | `array[string]` | `["basic", "readability"]` | [Groups](#groups) of statistics; each is a key of the response |
| `distributions` | `boolean` | `false` | Add the distributions of words by letters and syllables and of punctuation marks by type (the `basic` group) |
| `reader_grade` | `integer` | `null` | School grade of the readers, from 1 to 12, for the [norms of the stages](#norms) (the `readability` group); not given - the consensus grade of the text |
| `norms_genre` | `string` | `null` | Genre of the norms of the stages (the `readability` group): `fiction` - stories, `informational` - essays, speeches, documents and popular science; not given - fiction, with a warning |
| `blank_lines` | `boolean` | `false` | A paragraph is the part of the text between blank lines rather than a line (the `cohesion` group): for a text whose lines are wrapped inside its paragraphs |
| `descriptions` | `boolean` | `true` | Add descriptions to the statistics |
| `per_text` | `array[string]` | `[]` | Statistics «group.key» (`verse.meter`, `readability.consensus_grade`), up to 10, for every text of the link in `path`: the response is a table of texts instead of the groups |

## Groups

| Group | What it computes | Data |
| :---- | :--------------- | :--- |
| [`basic`](#basic) | Sentences, words, syllables, characters, long and complex words | - |
| [`readability`](#readability) | Consensus grade and readability formulas with the school stage and reader age, norms of the school stages | - |
| [`diversity`](#diversity) | Lexical diversity | - |
| [`morph`](#morph) | Parts of speech, grammatical features, modal verbs, participles, contracted forms | - |
| [`phon`](#phon) | Sound classes, consonant clusters, hiatuses, word junctions, alliteration and assonance | - |
| [`cohesion`](#cohesion) | Cohesion: overlaps between sentences and paragraphs, givenness, connectors | - |
| [`style`](#style) | Sentence length by the norm of plain English, markers of officialese, SEO metrics | - |
| [`lexical`](#lexical) | Word frequency, frequency bands, surprisal | frequency dictionary |
| [`verse`](#verse) | Meter, rhyme, line endings, strophes and the form of a poem | - |
| [`syntax`](#syntax) | Syntax by the dependency tree, the passive by the norm of plain English | - |
| [`unadapted_readability`](#unadapted_readability) | Readability formulas of other languages | - |

How to download the dictionary is described in [Data](../installation.md#data).

<div class="metric-card" markdown>

### Basic statistics { #basic }

`basic` · [BasicStats](https://sergeyshk.github.io/enTS/stats/basic_stats/)
{ .metric-meta }

Sentences, words, syllables, characters, letters, spaces and punctuation marks; unique, long (from 7 letters), complex (from 3 syllables), simple, monosyllabic and polysyllabic words; the entropy of word lengths in letters and syllables. A count of words or characters comes with its share of all words or characters (`share`). With `distributions=true` the group adds the distributions of words by letters and syllables and of punctuation marks by type.

</div>

<div class="metric-card" markdown>

### Readability { #readability }

`readability` · [ReadabilityStats](https://sergeyshk.github.io/enTS/stats/readability_stats/) · [`ents://scales/readability`](../resources.md#resources)
{ .metric-meta }

The consensus grade and the formulas of English, read by the school of the United States:

| Metrics | Reading |
| :------ | :------ |
| Consensus grade, Flesch-Kincaid, Coleman-Liau, ARI, SMOG, Gunning fog, Linsear Write | School stage and reader age |
| Flesch reading ease, Dale-Chall, LIX, RIX | Band of the scale of the formula |
| Spache, FORCAST, Powers-Sumner-Kearl, EFLAW, Strain, ELF, Wheeler-Smith, the shares of unfamiliar words by the lists of Dale, reading time | No scale, the description says how to read the value |

On a text shorter than 30 sentences the formulas are unstable, and the response warns about it.

#### Norms of the school stages { #norms }

The features `level_*` - sentence length, word length, the share of words of three or more syllables, MTLD and the consensus grade - are compared with the texts that pupils of a school stage read: `norm` holds the quartiles of those texts, `stage` and `genre` name the stage and the genre, and the reading says whether the feature is below, within or above the norm. The stage is that of `reader_grade`; without it the stage comes from the consensus grade of the text, which is not the grade of its readers, and `level_consensus_grade` is not given. Fiction has norms for grades 1-5 and 9-12, informational texts for grades 1-12; at the other stages, above grade 12 too, the features are not given, and a warning says so.

</div>

<div class="metric-card" markdown>

### Lexical diversity { #diversity }

`diversity` · [DiversityStats](https://sergeyshk.github.io/enTS/stats/diversity_stats/)
{ .metric-meta }

TTR and its corrections, MATTR, MSTTR, MTLD and its variants, HD-D, the indices of Simpson, Yule and Honoré, Orlov's Z, entropy, the laws of Zipf and Heaps, burstiness of frequent words - over word forms in lower case. On a text shorter than 50 words the measures are unstable, and on a text shorter than 200 words texts are better compared by MATTR, MTLD and HD-D: the response warns about it.

</div>

<div class="metric-card" markdown>

### Morphology { #morph }

`morph` · [MorphStats](https://sergeyshk.github.io/enTS/stats/morph_stats/)
{ .metric-meta }

Parts of speech and 15 grammatical features by enMorph in the context of the sentence and the shares of the forms that mark the register: moods, modal verbs, infinitives, gerunds, participles and passive participles, forms of be, contracted forms, adverbs in -ly. The value of a feature is the number of words with each of its values, labeled as in enTS, and `share` gives their shares of all words. The words of a contraction are counted apart.

</div>

<div class="metric-card" markdown>

### Phonostatistics { #phon }

`phon` · [PhonStats](https://sergeyshk.github.io/enTS/stats/phon_stats/)
{ .metric-meta }

Shares of vowels, sonorants, voiced and voiceless obstruents, the ratio of consonants to vowels, heavy consonant clusters, hiatuses inside words and at word junctions, junctions of many consonants, entropy of the consonant-vowel patterns of words, hardness, open syllables and syllable length, the indices of alliteration and assonance. Computed by the American pronunciation of the words.

</div>

<div class="metric-card" markdown>

### Cohesion { #cohesion }

`cohesion` · [CohesionStats](https://sergeyshk.github.io/enTS/stats/cohesion_stats/)
{ .metric-meta }

Cohesion after Coh-Metrix and TAACO: overlaps of nouns, arguments and content words between sentences - adjacent ones, all pairs and the next two - and between adjacent paragraphs, pronouns and demonstratives, givenness, repetition of tense and aspect, connectors per 1000 words by class (causal, adversative, concessive, temporal, additive, conditional, reformulative) and kind. A paragraph is a line of the text, with `blank_lines` the part of the text between blank lines. Connectors are split by their place: those that link a sentence to the previous ones open it («However», «As a result»), the others are inside the sentence, including the subordinators at its start («When he came»).

</div>

<div class="metric-card" markdown>

### Style { #style }

`style` · [StyleStats](https://sergeyshk.github.io/enTS/stats/style_stats/) · [`ents://scales/style`](../resources.md#resources)
{ .metric-meta }

The mean sentence length is read by the advice of the Plain English Campaign: up to 20 words is plain English. The norm is meant for texts that inform the reader, not for fiction and verse. The markers of officialese - verbal nouns, compound prepositions («in accordance with»), parenthetical expressions, clichés («in the event that», «utilize») - come with the number of occurrences `count` and the words and phrases found `found`; the suffixes of verbal nouns also catch rarer nouns that come from no verb («pigment»). To check a text for plain English, take this group together with [`syntax`](#syntax), which has the passive and the other syntactic markers.

The SEO metrics - classic and academic nausea, water content, spam score and naturalness by Zipf's law - have no norms for English: texts are compared with each other. They are meant for texts of a few hundred words, and on a text shorter than 200 or longer than 1000 words the response warns about it.

</div>

<div class="metric-card" markdown>

### Lexical sophistication { #lexical }

`lexical` · [LexicalStats](https://sergeyshk.github.io/enTS/stats/lexical_stats/) · frequency dictionary
{ .metric-meta }

Share of words found in the frequency dictionary of Google Books Ngram (American books of 1980-2019), mean frequency (ipm) and its logarithm over all words and over content words, range and dispersion over the years, surprisal and perplexity, shares of words from the 1000-10,000 most frequent lemmas, lexical density, the shares of proper nouns and abbreviations. Without the dictionary the group computes only the shares of frequency bands, the lexical density and the shares of proper nouns and abbreviations; the other metrics are `null`, and a warning names the command that downloads it.

</div>

<div class="metric-card" markdown>

### Verse { #verse }

`verse` · [VerseStats](https://sergeyshk.github.io/enTS/stats/verse_stats/)
{ .metric-meta }

Lines and stanzas, the meter and its feet, departures from the meter and strong places without a stress, the share of rhymed lines, the kinds of the rhymes (perfect or imperfect) and the rhyme schemes of the stanzas, masculine, feminine and dactylic endings, the strophes of the stanzas (quatrain, ballad stanza, heroic couplet) and the form of the poem (Shakespearean sonnet, blank verse, terza rima). A line of the text is a line of verse, a blank line separates stanzas; a title and the name of the author count as lines too, so leave them out. The rhyme is read by today's American pronunciation, and a rhyme of an old poet may be missed.

</div>

<div class="metric-card" markdown>

### Syntax { #syntax }

`syntax` · [SyntaxStats](https://sergeyshk.github.io/enTS/stats/syntax_stats/) · [`ents://scales/style`](../resources.md#resources)
{ .metric-meta }

Syntax by the dependency tree of enSyntax: dependency length, depth and shape of the tree, words before the root, verb valency, clauses, subordinate and infinitive clauses, the L2SCA indices (T-units, verb phrases, coordinate phrases, complex nominals), coordination chains, noun modifiers, prepositional chains and chains of of («the review of the accounts of the agency»), noun strings («mine worker safety procedures»), participial and gerund clauses, the passive with be and with get, infinitives, phrasal verbs, negations, split predicates («make a decision»), the order of subjects and objects, the similarity of adjacent sentences, the ratio of nouns to verbs.

The share of the passive is read by the advice of the Plain English Campaign: up to 0.2 of the verb forms is plain English. The phrasal verbs come with the number of occurrences `count` and the verbs found `found`.

</div>

<div class="metric-card" markdown>

### Formulas of other languages { #unadapted_readability }

`unadapted_readability` · [UnadaptedReadabilityStats](https://sergeyshk.github.io/enTS/stats/unadapted_readability_stats/)
{ .metric-meta }

Readability formulas of German and Italian with their original coefficients: four Wiener Sachtextformeln, Dickes-Steiwer, Fucks and Gulpease. The values compare English texts with each other and with other tools but give no English grade and have no scale. The description of every formula names its language and direction: the greater, the harder or the easier the text.

</div>

## Result

A key for each requested group and `warnings`. A statistic of a group is an object with the fields:

| Field | Type | Description |
| :---- | :--- | :---------- |
| `value` | `number` / `string` / `object` | Value; `null` - the statistic is undefined on this text |
| `share` | `number` / `object` | Share of all words or characters, if there is one |
| `interpretation` | `string` | Reading by a scale or a norm of enTS, if there is one: the school stage and age of the reader, the band of a scale, the place against a norm |
| `stage` | `string` | For the features `level_*`: the school stage whose norm is taken |
| `genre` | `string` | For the features `level_*`: the genre whose norm is taken |
| `norm` | `array[number]` | For the features `level_*`: the quartiles of the texts of the stage |
| `count` | `integer` | For the markers of officialese and the phrasal verbs: the number of occurrences |
| `found` | `object` | For the markers of officialese and the phrasal verbs: the words and phrases found with their frequencies, up to the 20 most frequent |
| `description` | `string` | What the statistic computes; absent with `descriptions=false` |

With `per_text` the response has the keys `per_text` and `warnings`. In `per_text`:

| Field | Type | Description |
| :---- | :--- | :---------- |
| `stats` | `array[string]` | The requested statistics |
| `rows` | `array[object]` | A row per text: the link `path`, the title `title` and the values by the keys «group.key», `null` where the group does not give the statistic; the rows are limited to about 40,000 characters, and a warning tells how many are shown |
| `summary` | `object` | A summary of every statistic over all the texts: `n` - how many texts have it, for numbers the mean `mean`, the smallest `min` and the largest `max`, for strings (the meter) the frequencies of the values `counts`, for dictionaries (parts of speech, rhyme schemes) the summed frequencies `totals`, up to the 20 most frequent |

A warning that several texts have comes once with the number of the texts, and the differing numbers in it as a range («Sentences in the text: 1-3, fewer than 30... (texts: 30)»).
