# Installation

## Requirements

The server works over stdio: the client runs it as the `ents-mcp` command. The easiest way is to run it with `uvx` from [uv](https://docs.astral.sh/uv/getting-started/installation/): `uvx` downloads the package and a suitable Python itself. Without uv, the server is installed into an environment with Python 3.11 or newer:

```bash
pip install ents-mcp
```

Then the client configuration names `ents-mcp` instead of `uvx ents-mcp`. A command of a virtual environment is given by its full path, which `which ents-mcp` prints in the environment (`where ents-mcp` on Windows).

## Connecting to a client { #clients }

=== "Claude Code"

    ```bash
    claude mcp add ents -- uvx ents-mcp
    ```

    This connects the server to the current project; add `--scope user` to make it available in all projects. The `/mcp` command in a Claude Code session shows whether it is connected. If the first start, which downloads the package, took longer than the 30 seconds Claude Code waits, reconnect the server there.

=== "Claude Desktop"

    The easiest way is the bundle: download the file `ents-mcp-<version>.mcpb` from the [latest release](https://github.com/SergeyShk/enTS-mcp/releases/latest) and open it - Claude Desktop offers to install the server. Claude Desktop installs Python and the dependencies itself; the first start takes up to a minute. The largest length of a text is set in the settings of the bundle. The bundle does not download the [data](#data): the command `uvx ents-mcp download` does, it needs [uv](https://docs.astral.sh/uv/getting-started/installation/), and the bundle finds them in the same data directory.

    Or add the server to `claude_desktop_config.json` (Settings - Developer - Edit Config): on macOS it is in `~/Library/Application Support/Claude/`, on Windows in `%APPDATA%\Claude\`, on Linux in `~/.config/Claude/`.

    ```json
    {
      "mcpServers": {
        "ents": {
          "command": "uvx",
          "args": ["ents-mcp"]
        }
      }
    }
    ```

    Restart Claude Desktop after the change. If the server fails to start with an error about the `uvx` command, give the full path to it, which `which uvx` prints (`where uvx` on Windows).

=== "Cursor"

    Add the same `mcpServers` entry as for Claude Desktop to `~/.cursor/mcp.json` to make the server available in all projects, or to `.cursor/mcp.json` of a project.

=== "Other clients"

    Any MCP client that runs servers over stdio connects enTS-mcp with the `uvx ents-mcp` command.

After an installation or an update the first call of some tools, `keyness` and `compare_texts` above all, can take up to a minute; the later calls take seconds.

## Data

Most groups and tools work right away. The `lexical` group and `keyness` without a reference text need the frequency dictionary of Google Books Ngram, which the package does not contain: 0.9 MB to download, 3 MB on disk. One command downloads it:

```bash
uvx ents-mcp download
```

A repeated run does not download again what is in place; `--force` does. The text datasets for [`find_texts`](tools/find_texts.md) are downloaded by the same command by name, several separated by spaces: `uvx ents-mcp download english_literature one_stop_english`; their sizes are in the [table of datasets](tools/find_texts.md). What the [`lexical`](tools/analyze_text.md#lexical) group computes without the dictionary is described with the group. The [`ents://data`](resources.md#resources) and `ents://datasets` resources show what is downloaded.

The data are kept in the user data directory and survive server updates:

| System | Directory |
| :----- | :-------- |
| macOS | `~/Library/Application Support/ents-mcp` |
| Linux | `~/.local/share/ents-mcp` |
| Windows | `%LOCALAPPDATA%\ents-mcp` |

The `ENTS_DATA_DIR` variable sets another directory by an absolute path, for example the one where the enTS library has already downloaded its data. The command `download` needs the same variable: `ENTS_DATA_DIR=<directory> uvx ents-mcp download`, in PowerShell `$env:ENTS_DATA_DIR="<directory>"; uvx ents-mcp download`.

## Server over HTTP { #http }

By default the client starts the server itself and talks to it over stdio. To run the server separately - in a container, on another machine or for several clients - start it over Streamable HTTP:

```bash
uvx ents-mcp --transport http --host 127.0.0.1 --port 8000
```

A client connects at `http://127.0.0.1:8000/mcp`, in Claude Code like this:

```bash
claude mcp add --transport http ents http://127.0.0.1:8000/mcp
```

Calls over HTTP come from the network, so the server reads files by `path` only from the `ENTS_MCP_FILES_DIR` directory, and without it reads none: the text is passed in the `text` argument.

The server does not check who calls it: open it to other machines (`--host 0.0.0.0`) only in a network you trust or behind a proxy with authorization. A server on `127.0.0.1` rejects requests with foreign Host and Origin headers, so a page in a browser cannot reach it through DNS rebinding; the name under which a proxy passes requests to it is allowed by the variable `FASTMCP_HTTP_ALLOWED_HOSTS='["example.org"]'`.

## Docker image { #docker }

The image runs the server over HTTP on port 8000 with the frequency dictionary inside; `-p 127.0.0.1:8000:8000` opens it only on this machine:

```bash
docker run -p 127.0.0.1:8000:8000 ghcr.io/sergeyshk/ents-mcp
```

A directory with texts is mounted into the container and named in `ENTS_MCP_FILES_DIR`:

```bash
docker run -p 127.0.0.1:8000:8000 -v ~/texts:/texts:ro -e ENTS_MCP_FILES_DIR=/texts ghcr.io/sergeyshk/ents-mcp
```

The datasets for `find_texts` are downloaded on the machine and mounted as a directory:

```bash
ENTS_DATA_DIR=~/ents-data uvx ents-mcp download one_stop_english
docker run -p 127.0.0.1:8000:8000 -v ~/ents-data/texts:/opt/ents-mcp/data/texts:ro ghcr.io/sergeyshk/ents-mcp
```

The image accepts requests only to `localhost` and `127.0.0.1`; to reach it by the name or address of the machine, publish the port with `-p 8000:8000` - only in a network you trust or behind a proxy with authorization - and list them in JSON: `-e FASTMCP_HTTP_ALLOWED_HOSTS='["192.168.1.10"]'`. With a read-only file system (`--read-only`) the charts of `visualize` need a temporary directory: `--tmpfs /tmp`.

The code of the server is under the MIT license, while the image also contains the frequency dictionary (CC BY 3.0), the CMU Pronouncing Dictionary of enTS (BSD 2-Clause) and the dictionary and the model of [enMorph](https://github.com/SergeyShk/enMorph) and the model of [enSyntax](https://github.com/SergeyShk/enSyntax) (CC BY-SA 4.0).

## Settings

Settings are environment variables:

| Variable | Default | Description |
| :------- | :------ | :---------- |
| `ENTS_MCP_MAX_TEXT_LENGTH` | `500000` | Largest number of characters of a text or a corpus that a tool accepts |
| `ENTS_DATA_DIR` | user data directory | Directory of the dictionary and the datasets, an absolute path |
| `ENTS_MCP_FILES_DIR` | - | Directory from which the tools read files by `path`, an absolute path; not set - any file over stdio and none over [HTTP](#http) |

In Claude Code a variable is passed with `-e`:

```bash
claude mcp add ents -e ENTS_MCP_MAX_TEXT_LENGTH=1000000 -- uvx ents-mcp
```

In Claude Desktop and Cursor - with the `env` field of the server entry:

```json
{
  "mcpServers": {
    "ents": {
      "command": "uvx",
      "args": ["ents-mcp"],
      "env": {"ENTS_MCP_MAX_TEXT_LENGTH": "1000000"}
    }
  }
}
```

`uvx ents-mcp --version` prints the versions of the server and enTS.

## Plugin and skill { #skill }

The `ents` skill tells the agent which tool and which groups to call for a task and how to read the response, and holds the same reviews as the [prompts](resources.md#prompts) of the server. A prompt is called by the user, while the agent loads the skill by itself when a task concerns an English text.

In Claude Code the skill and the server are installed by the `ents` plugin:

```
/plugin marketplace add SergeyShk/enTS-mcp
/plugin install ents@ents-mcp
```

The plugin starts the server itself and needs only uv, so there is no need to connect the server with `claude mcp add`: otherwise the agent gets two copies of the tools. The version of the server in the plugin is pinned and is updated with the plugin by the command `claude plugin update ents@ents-mcp` in a terminal. The server of the plugin runs in Claude Code and in Cowork on the user's computer; in the claude.ai chat and Claude Desktop the plugin gives only the skill, and the server in Claude Desktop is connected [by the bundle or by hand](#clients).

The skill without the server is in the [`plugins/ents/skills/ents`](https://github.com/SergeyShk/enTS-mcp/tree/stable/plugins/ents/skills/ents) directory of the repository: it can be copied into the skills directory of another agent.
