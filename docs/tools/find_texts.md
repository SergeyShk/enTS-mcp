# Dataset texts

``` {.python .signature}
find_texts(dataset, author=null, title=null, genre=null, country=null, year_from=null, year_to=null, tag=null, level=null, min_len=null, max_len=null, limit=20, offset=0)
```

A search for texts in the enTS datasets: a reference for [`keyness`](keyness.md) and [`compare_texts`](compare_texts.md) or a sample for [`analyze_text`](analyze_text.md) without searching the web. The texts themselves are not in the response: the tool returns [links](#links) to them, which any tool takes instead of a file path.

| Dataset | What it contains | Filters | On disk |
| :------ | :--------------- | :------ | :------ |
| `english_literature` | 200 works by 125 authors of England, Scotland, Ireland, the United States, Australia and Canada, from the 1590s to the 1920s: prose, poems, drama, nonfiction; the poems of an author are one text | `author`, `genre`, `country`, `year_from`, `year_to` | 94 MB |
| `eighteenth_century_poetry` | 3720 poems by 323 poets of the Eighteenth-Century Poetry Archive, with the meter, the rhyme scheme and the tags given by its editor | `author`, `tag` | 15 MB |
| `one_stop_english` | 186 newspaper articles, each rewritten for elementary, intermediate and advanced learners of English: 558 texts | `level` | 2 MB |

All of them have the filter `title` and the length filters `min_len` and `max_len`. A filter the dataset does not have gives an error listing the available ones. If nothing is found, `warnings` names the authors with the words of the query, the countries or the tags of the dataset. The descriptions of the datasets and their licenses are on the enTS pages [English literature](https://sergeyshk.github.io/enTS/datasets/englishliterature/), [Eighteenth-century poetry](https://sergeyshk.github.io/enTS/datasets/eighteenthcenturypoetry/) and [OneStopEnglish](https://sergeyshk.github.io/enTS/datasets/onestopenglish/).

The datasets are not part of the package or of the Docker image. How to download a dataset is described in [Data](../installation.md#data), how to mount it into the image in [Docker image](../installation.md#docker), and the [`ents://datasets`](../resources.md#resources) resource shows what is downloaded.

Errors - [those common to the tools](index.md#errors), a dataset not downloaded, a filter the dataset does not have and a wrong filter value: the earliest year later than the latest one or the smallest length greater than the largest one.

## Links

The links are passed to `path`, `reference_path`, `a_paths` and `b_paths` of the other tools:

| Link | Texts |
| :--- | :---- |
| `ents://datasets/<dataset>/<number>` | One text |
| `ents://datasets/<dataset>/<number>?part=<k>` | A part of a text longer than the server limit; `parts` in the response is the number of the parts |
| `ents://datasets/<dataset>?<filters>` | All the texts found, `query` in the response |
| `ents://datasets/<dataset>?<filters>&limit=<n>` | The first `n` texts found |

How the tools take the texts of a query link:

- [`analyze_text`](analyze_text.md) - as one text, and with `per_text` as a table of statistics for every text with a summary over the corpus;
- [`kwic`](kwic.md), [`collocations`](collocations.md), [`dispersion`](dispersion.md) and [`keyness`](keyness.md) tell the texts apart: a concordance line names its text, pairs and phrases do not run from one text into another, the texts are the parts of the dispersion;
- [`compare_texts`](compare_texts.md) - as separate texts of the corpus.

The length of the texts together, `query_chars` in the response, is limited by the server limit on a text `max_text_length`.

In prose, nonfiction and articles a paragraph is a line. In poems and drama a stanza and a speech are several lines: the paragraphs of the [`cohesion`](analyze_text.md#cohesion) group need `blank_lines=true` there, and `warnings` reminds of it.

## Parameters

| Parameter | Type | Default | Description |
| :-------- | :--- | :------ | :---------- |
| `dataset` | `string` | - | Dataset: `english_literature`, `eighteenth_century_poetry`, `one_stop_english` |
| `author` | `string` | `null` | Author, whole words of the name in any order, an initial standing for a word, regardless of case and accents |
| `title` | `string` | `null` | Title, a part of it regardless of case, accents and punctuation |
| `genre` | `string` | `null` | Genre of `english_literature`: `prose`, `poems`, `drama`, `publicism`; `publicism` is nonfiction: essays, treatises, autobiographies, biographies, travel |
| `country` | `string` | `null` | Country of the author in `english_literature`, a part of its name: England, United States, Ireland, Scotland, Australia, Canada |
| `year_from` | `integer` | `null` | Earliest year of the first publication in `english_literature` |
| `year_to` | `integer` | `null` | Latest year of the first publication in `english_literature` |
| `tag` | `string` | `null` | Tag of `eighteenth_century_poetry`: of the form (`sonnet`, `couplet`, `heroiccouplet`, `quatrain`, `blankverse`, `ballad`), the meter (`iamb`, `trochee`, `anapaest`, `tetrameter`, `pentameter`) or the genre (`ode`, `elegy`, `hymn`, `song`, `epistle`, `fable`, `satire`) |
| `level` | `string` | `null` | Level of the readers in `one_stop_english`: `elementary`, `intermediate`, `advanced` |
| `min_len` | `integer` | `null` | Smallest text length in characters |
| `max_len` | `integer` | `null` | Largest text length in characters |
| `limit` | `integer` | `20` | Number of texts in the response, up to 200 |
| `offset` | `integer` | `0` | How many texts found to skip: the next page of the response |

## Result

| Field | Type | Description |
| :---- | :--- | :---------- |
| `dataset` | `string` | Dataset |
| `n_found` | `integer` | How many texts were found |
| `query` | `string` | Link to all the texts found |
| `query_chars` | `integer` | Length of all the texts found together in characters |
| `max_text_length` | `integer` | The server limit on a text in characters (`ENTS_MCP_MAX_TEXT_LENGTH`) |
| `texts` | `array[object]` | `limit` texts after the first `offset`, fewer if they take over about 40,000 characters: the link `path`, the fields of the dataset record below, the length `n_chars` in characters and, for a text longer than the limit, the number of parts `parts` |
| `warnings` | `array[string]` | Hints if nothing is found, how many texts are left beyond the page, how to take the texts of a query longer than the limit, the stanzas and speeches of poems and drama |

| Dataset | Fields of a record |
| :------ | :----------------- |
| `english_literature` | `genre`, `author`, `title`, `year_from` and `year_to` - the years of the first publication, `country` |
| `eighteenth_century_poetry` | `author` with the years of life `birth` and `death`, `title`, `tags`, and by the lines of a stanza or one for all the lines the rhyme scheme `rhyme` and the meter `meter`: `-` - an unstressed syllable, `+` - a stressed one, `|` between feet |
| `one_stop_english` | `level`, `title` - the same for the three versions of an article |
