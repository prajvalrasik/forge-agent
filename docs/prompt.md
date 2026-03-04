# Prompt Strategy

Forge Agent uses a compact system prompt instead of a large instruction dump.

## Goals

- Keep the model grounded in the current repository
- Encourage inspection before editing
- Prefer precise file operations over broad rewrites
- Keep responses concise and technical

## Tool-Use Principles

- `list_files` is the discovery tool for broad tasks
- `read_file` is the inspection tool before edits
- `write_file` is used for new files or full rewrites
- `replace_in_file` is used for targeted edits with an expected match count
- `search_documentation` is used when project docs can reduce hallucination

## Safety Rules

- All file operations are resolved relative to the workspace root
- Paths outside the repo are rejected
- Exact-match edits fail fast when the number of occurrences is wrong

## Why This Matters

The project is intentionally small, so the quality of the prompt and tool contracts has an outsized impact on reliability. The prompt should guide the model toward repository inspection, scoped changes, and truthful answers rather than broad speculation.
