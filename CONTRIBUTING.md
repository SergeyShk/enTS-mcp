# Contributing

Bug reports, ideas and pull requests are welcome.

## Reporting a bug or proposing an idea

Open an [issue](https://github.com/SergeyShk/enTS-mcp/issues/new/choose) using a template. A bug report needs the tool and its arguments with the text that reproduces it, the expected and actual response, and the versions of enTS-mcp, the MCP client, Python and the OS. A proposal needs what the agent should compute or learn about a text and why the current tools are not enough.

The server computes the statistics with the [enTS](https://github.com/SergeyShk/enTS) library: wrong statistic values and new metrics are discussed in its repository.

## Development environment

The project uses [uv](https://docs.astral.sh/uv/) for dependencies and [ruff](https://docs.astral.sh/ruff/) for linting and formatting. Python 3.11 or newer is required.

```bash
git clone https://github.com/SergeyShk/enTS-mcp.git
cd enTS-mcp

make deps                   # create the environment and install all dependencies
uv run pre-commit install   # hooks: linters on commit, tests on push
```

The full list of commands is in `make help`.

## Checks

Before submitting a pull request, these must pass:

```bash
make lint        # ruff check --fix, ruff format, mypy
make test-cov    # pytest: tests and docstring examples (doctest) with a coverage threshold
make docs-build  # mkdocs build --strict, if the documentation changed
```

CI runs the same on Python 3.11-3.15 (Linux) and on Windows and macOS for one Python version.

## What a pull request is expected to contain

- **One topic per pull request.** Unrelated changes go separately.
- **Tests.** New code is covered by tests in `tests/` (mirroring the package), coverage stays at 100%.
- **Documentation.** A change of the tools comes with a change of their pages in `docs/`. Examples in docstrings and documentation show the actual output.
- **Compatibility.** Changes to the tools - names, parameters, response format - come with an explanation in the pull request description: it goes into the release notes.
- **Style.** Code is formatted with ruff (`make format`), types are checked with mypy, docstrings are in the project format (`Description`, `Arguments`, `Returns`, `Raises`, `Example`). Comments do not repeat what the code already says.
- **Commits.** Messages in English, imperative mood: "Add ...", "Fix ...", "Remove ...".

The pull request description answers two questions: what was done and why. If it closes an issue, mention its number.

## Repository layout

- `ents_mcp/` - the server package.
- `tests/` - tests mirroring the package.
- `docs/` - MkDocs (Material) documentation, `mkdocs.yml` - its navigation.
- `.github/workflows/` - CI (`ci.yml`), publishing (`publish.yml`), documentation (`docs.yml`).

The version lives only in `pyproject.toml`; releases are made through GitHub Releases, changes are described in the release notes, there is no separate CHANGELOG file.
