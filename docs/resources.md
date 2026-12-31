# Resources and prompts

## Resources

Resources are reference data that a client can attach to a conversation. All of them are in Markdown and are built from the data of enTS when read.

| URI | Contents |
| :-- | :------- |
| `ents://scales/readability` | School stage and reader age of the United States for the grade formulas and the consensus grade, the bands of the Flesch reading ease with the grade the consensus takes from them, the bands of Dale-Chall, LIX and RIX, the norms of the school stages for fiction and informational texts |
| `ents://scales/style` | Norms of plain English: the mean sentence length and the share of the passive |
| `ents://data` | The data directory and whether the frequency dictionary is downloaded and not damaged |
| `ents://datasets` | The text datasets of enTS: what they contain, the [`find_texts`](tools/find_texts.md) filters and whether they are downloaded |

In Claude Code a resource is attached by a mention, for example `@ents:ents://scales/readability`.

## Prompts

Prompts are ready review scenarios: which tools to call, how to read the result and how to conclude.

| Prompt | Arguments | What it does |
| :----- | :-------- | :----------- |
| `readability_review` | `text` | What reader the text is written for and how to simplify it |
| `officialese_review` | `text` | Officialese in the text and plain English replacements |
| `verse_review` | `text` | Meter, rhyme, strophes, line endings and sound patterns of a poem |
| `compare_review` | `text_a`, `text_b` | How two texts differ by style and vocabulary |

The arguments are optional: without them a prompt takes the text from the earlier messages of the conversation. This is the way to go in Claude Code, which splits the arguments of a command on spaces, so a long text cannot be passed as an argument. Paste the text as a message or attach a file with `@`, then call the prompt:

```text
/mcp__ents__readability_review
```

For a comparison paste both texts, text A first.

A text in a file or in a dataset is named by an absolute path or a [link](tools/find_texts.md) `ents://datasets/...`. The model passes it to the tools in `path` and opens the file itself for the quotations:

```text
/mcp__ents__readability_review ~/letters/letter.txt
```

Claude Code cuts a path with spaces too: name such a file in a message.

Other clients show MCP prompts in their own way, often as a form with a field for every argument: there a whole text can be passed as an argument.
