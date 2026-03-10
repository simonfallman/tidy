#!/usr/bin/env python3
import fnmatch
import json
import os
from pathlib import Path

import ui
from scanner import get_files
from ai import categorize_files, chat_session, MODEL_ID
from organizer import organize_folder, ext_fallback, BATCH_SIZE, cleanup_empty_folders, trash_file
from history import log_run, get_stats
from notify import send_notification

DEFAULT_REGION = 'us-east-1'
DEFAULT_MODEL = MODEL_ID
CONFIG_PATH = Path(__file__).parent / 'tidy_config.json'


class Session:
    def __init__(self):
        self.folder = os.getcwd()
        self.files: list[dict] = []
        self.ignored: set[str] = set()
        self.ignored_patterns: list[str] = []
        self.category_overrides: dict[str, str] = {}
        self.suggestions: dict[str, str] = {}
        self.messages: list[dict] = []
        self.undo_stack: list[tuple[str, str]] = []  # (src, dst) of last /run
        self.region = DEFAULT_REGION
        self.model = DEFAULT_MODEL
        self._load_config()

    def _load_config(self):
        if CONFIG_PATH.exists():
            try:
                config = json.loads(CONFIG_PATH.read_text())
                self.region = config.get('aws_region', DEFAULT_REGION)
                self.model = config.get('model', DEFAULT_MODEL)
            except Exception:
                pass

    def active_files(self) -> list[dict]:
        result = []
        for f in self.files:
            if f['name'] in self.ignored:
                continue
            if any(fnmatch.fnmatch(f['name'], p) for p in self.ignored_patterns):
                continue
            result.append(f)
        return result

    def scan(self) -> list[dict]:
        self.files = get_files(self.folder, depth=1)
        self.suggestions = {}
        return self.active_files()

    def get_suggestions(self) -> dict:
        active = self.active_files()
        if not active:
            return {}

        if not self.suggestions:
            batches = [active[i:i + BATCH_SIZE] for i in range(0, len(active), BATCH_SIZE)]
            with ui.show_progress(len(batches)) as progress:
                task = progress.add_task("Thinking...", total=len(batches))
                for batch in batches:
                    try:
                        self.suggestions.update(categorize_files(batch, region=self.region, model=self.model))
                    except Exception as e:
                        ui.console.print(f"[red]Batch failed ({e}), using extension fallback[/red]")
                        self.suggestions.update(ext_fallback(batch))
                    progress.advance(task)

        return {**self.suggestions, **self.category_overrides}

    def apply_actions(self, actions: dict) -> list[str]:
        changed = []
        for pattern in actions.get('ignore_patterns', []):
            self.ignored_patterns.append(pattern)
            self.suggestions = {}
            changed.append(f"ignoring [yellow]{pattern}[/yellow]")
        for filename in actions.get('ignore_files', []):
            self.ignored.add(filename)
            self.suggestions = {}
            changed.append(f"ignoring [yellow]{filename}[/yellow]")
        for filename, category in actions.get('overrides', {}).items():
            self.category_overrides[filename] = category
            changed.append(f"[cyan]{filename}[/cyan] → [green]{category}[/green]")
        for filename in actions.get('delete_files', []):
            match = next((f for f in self.files if f['name'] == filename), None)
            if match:
                if trash_file(match['path']):
                    self.files = [f for f in self.files if f['name'] != filename]
                    self.suggestions.pop(filename, None)
                    changed.append(f"[red]trashed[/red] {filename}")
                else:
                    changed.append(f"[red]could not trash {filename}[/red]")
        return changed


def run_repl():
    print('\033[2J\033[3J\033[H', end='', flush=True)
    ui.show_header()

    session = Session()
    ui.console.print(f"[dim]Scanning[/dim] {session.folder}\n")
    files = session.scan()

    if not files:
        ui.console.print("[dim]No files found in this folder.[/dim]")
        return

    ui.show_scan_results(files)
    ui.console.print()
    ui.show_help()

    while True:
        try:
            raw = input("tidy> ").strip()
        except (KeyboardInterrupt, EOFError):
            ui.console.print("\n[dim]bye[/dim]")
            break

        if not raw:
            continue

        cmd = raw.lower()

        if cmd in ('/exit', '/quit', 'exit', 'quit'):
            ui.console.print("[dim]bye[/dim]")
            break

        elif cmd == '/scan':
            files = session.scan()
            ui.show_scan_results(files)

        elif cmd == '/dry-run':
            active = session.active_files()
            if not active:
                ui.console.print("[dim]No files to organize.[/dim]")
                continue
            suggestions = session.get_suggestions()
            by_dest: dict[str, list] = {}
            for f in active:
                by_dest.setdefault(suggestions.get(f['name'], 'misc'), []).append(f)
            ui.show_organize_results(by_dest, dry_run=True, folder=session.folder)
            total = sum(len(v) for v in by_dest.values())
            ui.console.print(f"[yellow]{total} file(s) would move into {len(by_dest)} folder(s)[/yellow]\n")

        elif cmd == '/run':
            active = session.active_files()
            if not active:
                ui.console.print("[dim]No files to organize.[/dim]")
                continue
            suggestions = session.get_suggestions()
            moved, skipped, categories, moves = organize_folder(
                active, session.folder,
                dry_run=False,
                region=session.region,
                model=session.model,
                cached_suggestions=suggestions,
            )
            session.undo_stack = moves
            removed = cleanup_empty_folders(session.folder)
            ui.show_summary(moved, skipped, dry_run=False, removed_folders=removed)
            log_run(session.folder, moved, skipped, categories, len(active) * 20, False)
            if moved > 0:
                send_notification("tidy", f"Moved {moved} files into {len(categories)} folders")

        elif cmd == '/undo':
            if not session.undo_stack:
                ui.console.print("[dim]Nothing to undo.[/dim]")
                continue
            undone = 0
            for dst, src in session.undo_stack:
                try:
                    import shutil
                    shutil.move(dst, src)
                    undone += 1
                except Exception as e:
                    ui.console.print(f"[red]Could not restore {dst}: {e}[/red]")
            cleanup_empty_folders(session.folder)
            session.undo_stack = []
            session.scan()
            ui.console.print(f"[green]Undone — restored {undone} file(s)[/green]\n")

        elif cmd == '/stats':
            rows = get_stats()
            ui.show_stats(rows)

        elif cmd == '/help':
            ui.show_help()

        else:
            # Natural language → AI chat
            active = session.active_files()
            reply, actions = chat_session(
                user_message=raw,
                files=active,
                ignored_patterns=session.ignored_patterns,
                overrides=session.category_overrides,
                history=session.messages,
                region=session.region,
                model=session.model,
            )
            session.messages.append({"role": "user", "content": raw})
            session.messages.append({"role": "assistant", "content": reply})

            ui.console.print(f"\n[cyan]tidy:[/cyan] {reply}\n")

            if actions:
                changed = session.apply_actions(actions)
                for c in changed:
                    ui.console.print(f"  [dim]→[/dim] {c}")


if __name__ == '__main__':
    run_repl()
