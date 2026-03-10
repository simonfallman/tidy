from contextlib import contextmanager

import pyfiglet
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, BarColumn, TextColumn, TimeElapsedColumn
from rich.tree import Tree
from rich import box

console = Console()


def show_header():
    logo = pyfiglet.figlet_format("tidy", font="slant")
    console.print(f"[bold cyan]{logo}[/bold cyan]")
    console.print("[dim]your smart file butler[/dim]\n")


def show_help():
    table = Table(box=box.SIMPLE, show_header=False, padding=(0, 2))
    table.add_column(style="cyan")
    table.add_column(style="dim")
    table.add_row("/dry-run", "preview what would be organized")
    table.add_row("/run", "organize files for real")
    table.add_row("/undo", "reverse the last /run")
    table.add_row("/scan", "rescan the folder")
    table.add_row("/stats", "view run history")
    table.add_row("/exit  /quit", "quit tidy")
    table.add_row("[dim]or just chat[/dim]", "[dim]ask tidy anything about your files[/dim]")
    console.print(table)


def show_scan_results(files: list[dict]):
    by_ext: dict[str, list[dict]] = {}
    for f in files:
        ext = f['extension'] or '(no ext)'
        by_ext.setdefault(ext, []).append(f)

    table = Table(title=f"Found {len(files)} file(s)", box=box.ROUNDED, border_style="cyan")
    table.add_column("Extension", style="cyan")
    table.add_column("Count", justify="right")
    table.add_column("Sample files", style="dim")

    for ext, ext_files in sorted(by_ext.items(), key=lambda x: -len(x[1])):
        sample = ", ".join(f['name'] for f in ext_files[:3])
        if len(ext_files) > 3:
            sample += f" +{len(ext_files) - 3} more"
        table.add_row(ext, str(len(ext_files)), sample)

    console.print(table)


@contextmanager
def show_progress(total: int):
    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("[cyan]{task.completed}/{task.total} batches[/cyan]"),
        TimeElapsedColumn(),
        console=console,
    ) as progress:
        yield progress


def show_organize_results(by_dest: dict, dry_run: bool, folder: str = ""):
    if dry_run:
        console.print(Panel("[yellow]DRY RUN — no files will be moved[/yellow]", border_style="yellow"))
        root_label = f"[bold yellow]{folder or 'folder'}[/bold yellow]"
        tree = Tree(root_label)
        for dest in sorted(by_dest):
            branch = tree.add(f"[cyan]{dest}/[/cyan]")
            for f in by_dest[dest]:
                branch.add(f"[dim]{f['name']}[/dim]")
        console.print(tree)
    else:
        for dest, files in sorted(by_dest.items()):
            file_list = "\n".join(f"  {f['name']}" for f in files)
            console.print(Panel(
                file_list,
                title=f"[cyan]{dest}[/cyan]  ({len(files)} file(s))",
                border_style="green",
            ))


def show_summary(moved: int, skipped: int, dry_run: bool, removed_folders: int = 0):
    if dry_run:
        msg = f"[yellow]Dry run complete — {skipped} file(s) would be moved[/yellow]"
        border = "yellow"
    else:
        parts = [f"moved {moved} file(s)", f"skipped {skipped}"]
        if removed_folders:
            parts.append(f"removed {removed_folders} empty folder(s)")
        msg = f"[green]Done — {', '.join(parts)}[/green]"
        border = "green"
    console.print(Panel(msg, border_style=border))


def show_stats(rows: list):
    if not rows:
        console.print("[dim]No run history found.[/dim]")
        return

    import json as _json

    table = Table(title="Run history", box=box.ROUNDED, border_style="cyan")
    table.add_column("Date", style="dim")
    table.add_column("Folder")
    table.add_column("Moved", justify="right", style="green")
    table.add_column("Skipped", justify="right", style="yellow")
    table.add_column("Categories")
    table.add_column("Dry run", justify="center")

    for row in rows:
        cats = ", ".join(_json.loads(row[5])) if row[5] else ""
        table.add_row(
            str(row[1])[:16],
            row[2],
            str(row[3]),
            str(row[4]),
            cats,
            "[yellow]yes[/yellow]" if row[7] else "no",
        )

    console.print(table)
