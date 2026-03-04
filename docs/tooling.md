# Tooling Notes

## Tool Surface

The agent exposes five tools to the model:

- `list_files`
- `read_file`
- `write_file`
- `replace_in_file`
- `search_documentation`

## Why These Tools

The toolset is intentionally narrow. A small number of predictable tools is easier to reason about than a large bag of partially overlapping capabilities.

## Editing Model

Two editing modes are supported:

- Full writes for new files or full rewrites
- Exact-match replacements for smaller, safer changes

Exact-match replacement avoids many silent failures because the tool can reject ambiguous edits instead of mutating the wrong section.

## Retrieval Model

`search_documentation` first attempts vector search through Weaviate. If that path is unavailable, it falls back to chunked Markdown search based on token overlap and simple phrase boosts. That fallback is weaker than embeddings, but it removes the hard dependency on infrastructure for day-to-day use.
