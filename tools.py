from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field

from rag import WeaviateRag, search_markdown_docs

WORKSPACE_ROOT = Path(__file__).resolve().parent
IGNORED_DIRS = {".git", "__pycache__", ".pytest_cache", ".mypy_cache", ".venv", "venv"}
IGNORED_FILES = {".DS_Store"}
DEFAULT_READ_LIMIT = 4000


class ToolDefinition:
    def __init__(self, name, description, input_schema, function):
        self.name = name
        self.description = description
        self.input_schema = input_schema
        self.function = function

    def __str__(self) -> str:
        return self.name


def resolve_workspace_path(path: str) -> Path:
    candidate = Path(path)
    resolved = (WORKSPACE_ROOT / candidate).resolve() if not candidate.is_absolute() else candidate.resolve()

    try:
        resolved.relative_to(WORKSPACE_ROOT)
    except ValueError as exc:
        raise ValueError("Path must stay inside the workspace.") from exc

    return resolved


def format_workspace_path(path: Path) -> str:
    return str(path.relative_to(WORKSPACE_ROOT)).replace("\\", "/")


def read_file(input_data: str):
    input_dict = json.loads(input_data)
    path = resolve_workspace_path(input_dict["path"])
    max_chars = input_dict.get("max_chars", DEFAULT_READ_LIMIT)

    try:
        content = path.read_text(encoding="utf-8")
        if len(content) > max_chars:
            truncated = content[:max_chars]
            message = (
                f"{truncated}\n\n"
                f"[truncated: showing first {max_chars} of {len(content)} characters]"
            )
            return message, None
        return content, None
    except Exception as exc:
        return "", str(exc)


def list_files(input_data: str):
    input_dict = json.loads(input_data) if input_data else {}
    base_path = resolve_workspace_path(input_dict.get("path", "."))
    max_depth = input_dict.get("max_depth", 4)

    try:
        results: list[str] = []
        for root, dirnames, filenames in os.walk(base_path):
            current_path = Path(root)
            relative_dir = current_path.relative_to(base_path)
            depth = len(relative_dir.parts)

            dirnames[:] = sorted(
                dirname
                for dirname in dirnames
                if dirname not in IGNORED_DIRS and not dirname.startswith(".")
            )
            filenames = sorted(
                filename
                for filename in filenames
                if filename not in IGNORED_FILES and not filename.startswith(".")
            )

            if depth > max_depth:
                dirnames[:] = []
                continue

            if relative_dir != Path("."):
                results.append(f"{relative_dir.as_posix()}/")

            for filename in filenames:
                relative_file = relative_dir / filename if relative_dir != Path(".") else Path(filename)
                results.append(relative_file.as_posix())

        return json.dumps(results, indent=2), None
    except Exception as exc:
        return "", str(exc)


def write_file(input_data: str):
    input_dict = json.loads(input_data)
    path = resolve_workspace_path(input_dict["path"])
    content = input_dict["content"]
    overwrite = input_dict.get("overwrite", True)

    try:
        if path.exists() and not overwrite:
            return "", f"{format_workspace_path(path)} already exists."

        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return f"Wrote {format_workspace_path(path)}", None
    except Exception as exc:
        return "", str(exc)


def replace_in_file(input_data: str):
    input_dict = json.loads(input_data)
    path = resolve_workspace_path(input_dict["path"])
    old_text = input_dict["old_text"]
    new_text = input_dict["new_text"]
    expected_replacements = input_dict.get("expected_replacements", 1)

    if old_text == new_text:
        return "", "old_text and new_text must be different."

    try:
        content = path.read_text(encoding="utf-8")
        occurrences = content.count(old_text)
        if occurrences != expected_replacements:
            return (
                "",
                f"Expected {expected_replacements} replacement(s), found {occurrences}.",
            )

        updated_content = content.replace(old_text, new_text)
        path.write_text(updated_content, encoding="utf-8")
        return f"Updated {format_workspace_path(path)}", None
    except Exception as exc:
        return "", str(exc)


def search_documentation(input_data: str):
    input_dict = json.loads(input_data)
    query = input_dict["query"]
    top_k = input_dict.get("top_k", 3)

    try:
        with WeaviateRag() as rag:
            results = rag.search(query, top_k)
            if results:
                return format_search_results(results, mode="weaviate"), None
    except Exception:
        pass

    results = search_markdown_docs(query, top_k=top_k)
    if not results:
        return "No relevant documentation found.", None

    return format_search_results(results, mode="local"), None


def format_search_results(results: list[dict[str, object]], mode: str) -> str:
    formatted = []
    for index, result in enumerate(results, start=1):
        formatted.append(
            f"Result {index} [{mode}] - {result['filename']}, chunk {result['chunk_id']}\n"
            f"{result['content']}"
        )
    return "\n-----\n".join(formatted)


class ReadFileInput(BaseModel):
    path: str = Field(description="Relative path to a file in the workspace.")
    max_chars: int = Field(
        default=DEFAULT_READ_LIMIT,
        description="Maximum number of characters to return before truncating.",
    )


class ListFilesInput(BaseModel):
    path: str = Field(
        default=".",
        description="Relative directory path to inspect.",
    )
    max_depth: int = Field(
        default=4,
        description="Maximum recursive depth when listing files.",
    )


class WriteFileInput(BaseModel):
    path: str = Field(description="Relative path to the file to create or overwrite.")
    content: str = Field(description="Full file content to write.")
    overwrite: bool = Field(
        default=True,
        description="Whether an existing file may be overwritten.",
    )


class ReplaceInFileInput(BaseModel):
    path: str = Field(description="Relative path to the file to edit.")
    old_text: str = Field(
        description="Exact text to replace. Must match the current file content."
    )
    new_text: str = Field(description="Replacement text.")
    expected_replacements: int = Field(
        default=1,
        description="How many matches should exist before applying the edit.",
    )


class SearchDocumentationInput(BaseModel):
    query: str = Field(description="Natural-language search query for the docs folder.")
    top_k: Optional[int] = Field(
        default=3,
        description="Maximum number of matching documentation chunks to return.",
    )


read_file_definition = ToolDefinition(
    name="read_file",
    description="Read a file from the current workspace.",
    input_schema=ReadFileInput.model_json_schema(),
    function=read_file,
)

list_files_definition = ToolDefinition(
    name="list_files",
    description="Recursively list files and directories inside the current workspace.",
    input_schema=ListFilesInput.model_json_schema(),
    function=list_files,
)

write_file_definition = ToolDefinition(
    name="write_file",
    description="Create a new file or overwrite an existing file inside the workspace.",
    input_schema=WriteFileInput.model_json_schema(),
    function=write_file,
)

replace_in_file_definition = ToolDefinition(
    name="replace_in_file",
    description="Replace exact text in an existing file inside the workspace.",
    input_schema=ReplaceInFileInput.model_json_schema(),
    function=replace_in_file,
)

search_documentation_definition = ToolDefinition(
    name="search_documentation",
    description="Search the Markdown knowledge base in docs/ using vector search or a local fallback.",
    input_schema=SearchDocumentationInput.model_json_schema(),
    function=search_documentation,
)
