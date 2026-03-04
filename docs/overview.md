# Project Overview

Forge Agent is a terminal-based coding assistant built around a straightforward loop:

1. Accept a user request
2. Send the conversation and tool schemas to Anthropic
3. Execute tool calls locally
4. Feed tool results back into the model
5. Continue until the model stops asking for tools

## Design Priorities

- Keep the codebase small enough to understand quickly
- Make the tool layer explicit instead of hidden behind framework magic
- Preserve a clear boundary between model reasoning and local execution
- Keep retrieval optional rather than making the whole project depend on infrastructure

## Current Capabilities

- Repository inspection
- Workspace-scoped file reads and writes
- Exact-match text replacement for controlled edits
- Recursive file listing
- Documentation search over Markdown sources

## Non-Goals

- Browser automation
- Shell execution by the model
- Multi-repo orchestration
- Background autonomous agents

This is a local developer tool, not a general automation platform.
