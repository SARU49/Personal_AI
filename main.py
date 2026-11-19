"""TARA terminal chat, memory maintenance, and hardware check."""

from __future__ import annotations

import argparse
import logging
import sqlite3
import sys
from pathlib import Path
from typing import Any

import yaml

from core.brain import Brain, BrainError
from core.tools import ToolService, default_registry
from core.memory import Memory
from core.hardware import GIB, detect_hardware, recommend_model

LOGGER = logging.getLogger(__name__)
CONFIG_PATH = Path(__file__).resolve().parent / "config.yaml"


class UniqueKeyLoader(yaml.SafeLoader):
    """Load safe YAML values while rejecting ambiguous mapping keys."""

    def flatten_mapping(self, node: yaml.MappingNode) -> None:
        """Check merge keys before PyYAML removes them, including nested merges."""
        if sum(key.tag == "tag:yaml.org,2002:merge" for key, _ in node.value) > 1:
            raise yaml.constructor.ConstructorError(
                "while reading configuration", node.start_mark,
                "duplicate mapping key: <<", node.start_mark,
            )
        super().flatten_mapping(node)

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        """Reject duplicate keys in every mapping, including nested settings."""
        self.flatten_mapping(node)
        keys = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            try:
                if key in keys:
                    raise yaml.constructor.ConstructorError(
                        "while reading configuration", node.start_mark,
                        f"duplicate mapping key: {key!r}", key_node.start_mark,
                    )
                keys.add(key)
            except TypeError as exc:
                raise yaml.constructor.ConstructorError(
                    "while reading configuration", node.start_mark,
                    "mapping key must be hashable", key_node.start_mark,
                ) from exc
        return super().construct_mapping(node, deep=deep)


def load_config(path: Path = CONFIG_PATH) -> dict:
    """Read safe, unambiguous YAML configuration."""
    with path.open(encoding="utf-8") as config_file:
        try:
            config = yaml.load(config_file, Loader=UniqueKeyLoader)
        except (IndexError, ValueError, TypeError, OverflowError, KeyError, AttributeError) as exc:
            raise ValueError("invalid YAML scalar in configuration") from exc
    if not isinstance(config, dict):
        raise ValueError("config.yaml must contain a mapping")
    return config


def configured_model(path: Path = CONFIG_PATH) -> str:
    """Read and validate the configured Ollama model name."""
    config = load_config(path)
    if not isinstance(config.get("model"), dict):
        raise ValueError("config.yaml must contain a model mapping with a name")
    model = config["model"].get("name")
    if not isinstance(model, str) or not model.strip():
        raise ValueError("model.name in config.yaml must be a nonempty string")
    return model.strip()


def chat_settings(config: dict) -> tuple[str, Path, int, int, int]:
    """Validate optional chat settings; resolve relative paths against the project."""
    chat = config.get("chat", {})
    if not isinstance(chat, dict):
        raise ValueError("chat must be a mapping")
    title = chat.get("user_title", "Boss")
    path = chat.get("memory_path", "data/memory.db")
    if not isinstance(title, str) or not title.strip():
        raise ValueError("chat.user_title must be a nonempty string")
    if not isinstance(path, str) or not path.strip():
        raise ValueError("chat.memory_path must be a nonempty path")
    values = []
    for name, default, maximum in (("history_messages", 20, 200), ("memory_facts", 100, 1000), ("timeout_seconds", 120, 3600)):
        value = chat.get(name, default)
        if type(value) is not int or not 1 <= value <= maximum:
            raise ValueError(f"chat.{name} must be an integer between 1 and {maximum}")
        values.append(value)
    if values[0] % 2:
        raise ValueError("chat.history_messages must be even to preserve complete turns")
    return title.strip(), CONFIG_PATH.parent / Path(path), *values


def tool_settings(config: dict) -> Path:
    """Validate the local append-only audit destination."""
    settings = config.get("tools", {})
    if not isinstance(settings, dict):
        raise ValueError("tools must be a mapping")
    path = settings.get("audit_path", "data/audit.jsonl")
    if not isinstance(path, str) or not path.strip():
        raise ValueError("tools.audit_path must be a nonempty path")
    return CONFIG_PATH.parent / path


def confirm_tool(prompt: str) -> bool:
    """Only an explicit terminal yes grants one action; no persistent approvals."""
    try:
        return input("\n" + prompt).strip().lower() in {"y", "yes"}
    except (EOFError, KeyboardInterrupt):
        return False


def run_chat(brain: Brain) -> None:
    """Read terminal messages until the user exits."""
    print("TARA local chat. Type /quit to exit; memory is stored locally.")
    while True:
        try:
            user = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            return
        if user.lower() in ("/quit", "/exit"):
            print("Goodbye.")
            return
        if not user:
            continue
        print("TARA: ", end="", flush=True)
        try:
            latency = brain.respond(user, lambda token: print(token, end="", flush=True))
            print(f"\n[First token: {latency:.3f} s]")
            try:
                brain.extract_facts(user)
            except BrainError as exc:
                print(f"Memory extraction failed; conversation was saved: {exc}", file=sys.stderr)
            except KeyboardInterrupt:
                print("\nMemory extraction interrupted; conversation was saved.")
        except BrainError as exc:
            print(f"\nChat failed: {exc}", file=sys.stderr)
        except KeyboardInterrupt:
            print("\nInterrupted. The incomplete turn was not saved.")


def main() -> int:
    """Run chat, export/backup memory, or print hardware information."""
    parser = argparse.ArgumentParser(description="TARA local assistant")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--check", action="store_true", help="print hardware and model information")
    actions.add_argument("--export-memory", type=Path, metavar="FILE", help="export memory to a new JSON file")
    actions.add_argument("--backup-memory", type=Path, metavar="FILE", help="back up memory to a new SQLite file")
    actions.add_argument("--voice", action="store_true", help="local wake-gated voice session")
    actions.add_argument("--voice-audition", type=Path, metavar="NEW_DIRECTORY", help="generate voice comparison WAVs")
    actions.add_argument("--backup-tasks", type=Path, metavar="FILE", help="back up task database")
    args = parser.parse_args()
    if args.check:
        return hardware_check()
    try:
        config = load_config()
        if args.voice_audition:
            from voice.settings import VoiceSettings
            from voice.audition import audition
            audition(VoiceSettings.load(config, CONFIG_PATH.parent), args.voice_audition)
            print(f"Audition saved to {args.voice_audition}")
            return 0
        from core.scheduler import TaskStore, TaskScheduler
        from tools.reminders import register_tasks, task_settings
        task_path, poll_seconds = task_settings(config, CONFIG_PATH.parent)
        if args.backup_tasks:
            if not task_path.exists():
                raise ValueError('Task database does not exist')
            TaskStore(task_path).backup(args.backup_tasks)
            print(f'Tasks backed up to {args.backup_tasks}')
            return 0
        model = configured_model()
        title, path, history_limit, fact_limit, timeout = chat_settings(config)
        destination = args.export_memory or args.backup_memory
        if destination and not path.exists():
            raise ValueError(f"Memory database does not exist: {path}")
        memory = Memory(path)
        try:
            if args.export_memory:
                memory.export(args.export_memory)
                print(f"Memory exported to {args.export_memory}")
            elif args.backup_memory:
                memory.backup(args.backup_memory)
                print(f"Memory backed up to {args.backup_memory}")
            else:
                tools = ToolService(default_registry(), tool_settings(config), confirm_tool)
                store = TaskStore(task_path)
                register_tasks(tools.registry, store)
                scheduler = TaskScheduler(store, tools._audit, lambda text: print(f'\nTARA: {text}', flush=True), poll_seconds)
                brain = Brain(model, title, memory, history_limit, fact_limit, timeout, tools)
                if args.voice:
                    from voice.settings import VoiceSettings
                    from voice.session import run_voice
                    try:
                        run_voice(brain, VoiceSettings.load(config, CONFIG_PATH.parent), scheduler)
                    except Exception as exc:
                        raise RuntimeError(f"Voice unavailable: {exc}. Use main.py for text mode; see VOICE.md") from exc
                else:
                    scheduler.start()
                    try:
                        run_chat(brain)
                    finally:
                        scheduler.stop()
        finally:
            memory.close()
    except (OSError, ValueError, RuntimeError, ImportError, sqlite3.Error, yaml.YAMLError) as exc:
        LOGGER.error("TARA failed: %s", exc)
        return 1
    return 0


def hardware_check() -> int:
    """Print detected hardware and the configured and suggested models."""
    try:
        model = configured_model()
        hardware = detect_hardware()
    except (OSError, ValueError, yaml.YAMLError) as exc:
        LOGGER.error("Hardware check failed: %s", exc)
        return 1

    print(f"System: {hardware.system}")
    print(f"CPU: {hardware.cpu}")
    print(f"RAM: {hardware.ram_bytes / GIB:.1f} GiB total")
    if hardware.gpus:
        print(f"GPU status: {hardware.gpu_status}")
        for gpu in hardware.gpus:
            print(f"NVIDIA GPU: {gpu.name} ({gpu.memory_mib / 1024:.1f} GiB total VRAM)")
    else:
        print(f"GPU: {hardware.gpu_status}")
    print(f"Recommended starting model: {recommend_model(hardware)}")
    print(f"Configured model: {model}")
    print("Recommendation is an estimate; available memory and context size affect fit.")
    print("See README.md for the Ollama download and test prompt.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
