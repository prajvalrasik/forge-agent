from __future__ import annotations

import json
import os
from datetime import datetime
from pathlib import Path

import anthropic
from anthropic.types import ToolParam
from dotenv import load_dotenv
from termcolor import colored

from tools import (
    list_files_definition,
    read_file_definition,
    replace_in_file_definition,
    search_documentation_definition,
    write_file_definition,
)

load_dotenv()

APP_NAME = "Forge Agent"
DEFAULT_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-3-5-haiku-latest")
SESSION_DIR = Path("sessions")
SYSTEM_PROMPT = """You are Forge, a local coding assistant that works inside a single project workspace.

Your job is to inspect the repository, make targeted changes, and explain your work clearly.

Rules:
- Operate only on files inside the current workspace.
- Prefer reading files before editing them.
- Use list_files to discover structure when the user request is broad.
- Use write_file for new files or full rewrites.
- Use replace_in_file for precise edits to existing files.
- Use search_documentation when project docs are relevant.
- If a requested path or feature is unclear, inspect the repo instead of inventing details.
- Keep answers concise and technical.
"""
BANNER = """
========================
 Forge Agent
 Local Coding Assistant
========================
""".strip()


class ForgeAgent:
    def __init__(self) -> None:
        if not os.getenv("ANTHROPIC_API_KEY"):
            raise RuntimeError(
                "ANTHROPIC_API_KEY is not set. Add it to your environment or .env file."
            )

        self.client = anthropic.Anthropic()
        self.model = DEFAULT_MODEL
        self.session_started_at = datetime.now()
        self.transcript: list[tuple[str, str]] = []
        self.tools = [
            list_files_definition,
            read_file_definition,
            replace_in_file_definition,
            write_file_definition,
            search_documentation_definition,
        ]

    def get_message(self) -> tuple[str, bool]:
        try:
            user_input = input()
            if user_input.strip().lower() in {"exit", "quit"}:
                return "", False
            return user_input, True
        except (EOFError, KeyboardInterrupt):
            return "", False

    def run(self) -> None:
        conversation: list[dict[str, object]] = []
        print(colored(BANNER, "cyan"))
        print(f"Model: {self.model}")
        print("Type your request and press Enter. Use 'quit' or Ctrl+D to exit.")
        print("Built-in commands: /help, /clear, /save\n")

        read_user_input = True
        while True:
            if read_user_input:
                print(colored("You:", "blue"), end=" ")
                user_input, ok = self.get_message()
                if not ok:
                    print("\nSession closed.")
                    break
                if not user_input.strip():
                    continue
                if self.handle_local_command(user_input, conversation):
                    read_user_input = True
                    continue

                self.transcript.append(("user", user_input))
                conversation.append(
                    {
                        "role": "user",
                        "content": [{"type": "text", "text": user_input}],
                    }
                )

            message = self.run_inference(conversation)
            conversation.append({"role": "assistant", "content": message.content})

            tool_results: list[dict[str, object]] = []
            for content in message.content:
                if content.type == "text":
                    print(colored("Agent:", "yellow"), content.text)
                    self.transcript.append(("assistant", content.text))
                elif content.type == "tool_use":
                    result = self.execute_tool(
                        content.id,
                        content.name,
                        json.dumps(content.input),
                    )
                    tool_results.append(result)

            if not tool_results:
                read_user_input = True
                continue

            read_user_input = False
            conversation.append({"role": "user", "content": tool_results})

    def execute_tool(
        self, tool_id: str, tool_name: str, input_data: str
    ) -> dict[str, object]:
        for tool in self.tools:
            if tool.name != tool_name:
                continue

            print(colored("Tool:", "green"), f"{tool_name}({input_data})")
            result, error = tool.function(input_data)
            return {
                "type": "tool_result",
                "tool_use_id": tool_id,
                "content": error or result,
                "is_error": bool(error),
            }

        return {
            "type": "tool_result",
            "tool_use_id": tool_id,
            "content": f"Unknown tool: {tool_name}",
            "is_error": True,
        }

    def run_inference(self, conversation: list[dict[str, object]]):
        tools: list[ToolParam] = [
            {
                "name": tool.name,
                "description": tool.description,
                "input_schema": tool.input_schema,
            }
            for tool in self.tools
        ]

        return self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=SYSTEM_PROMPT,
            messages=conversation,
            tools=tools,
        )

    def handle_local_command(
        self, user_input: str, conversation: list[dict[str, object]]
    ) -> bool:
        command = user_input.strip().lower()
        if command == "/help":
            print("Local commands:")
            print("  /help  Show available local commands")
            print("  /clear Reset the current chat history")
            print("  /save  Write the current transcript to sessions/")
            return True

        if command == "/clear":
            conversation.clear()
            self.transcript.clear()
            print("Conversation cleared.")
            return True

        if command == "/save":
            path = self.save_transcript()
            print(f"Saved session to {path}")
            return True

        return False

    def save_transcript(self) -> str:
        SESSION_DIR.mkdir(exist_ok=True)
        timestamp = self.session_started_at.strftime("%Y%m%d-%H%M%S")
        path = SESSION_DIR / f"session-{timestamp}.md"
        lines = [
            "# Forge Agent Session",
            "",
            f"- Model: {self.model}",
            f"- Started: {self.session_started_at.isoformat(timespec='seconds')}",
            "",
        ]

        for role, content in self.transcript:
            lines.append(f"## {role.title()}")
            lines.append("")
            lines.append(content.rstrip())
            lines.append("")

        path.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")
        return str(path)


def main() -> None:
    agent = ForgeAgent()
    agent.run()


if __name__ == "__main__":
    main()
