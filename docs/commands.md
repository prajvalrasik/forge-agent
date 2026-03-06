# Local Commands

Forge Agent supports a few built-in commands that run locally instead of going to the model.

## Commands

- `/help` shows the available local commands
- `/clear` resets the in-memory conversation and transcript
- `/save` writes the current session transcript to `sessions/`

## Why They Exist

These commands make the CLI more usable without increasing model complexity. They also make demo sessions easier to keep, review, and include in future documentation.
