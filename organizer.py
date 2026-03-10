import shutil
import subprocess
from pathlib import Path

import ui
from ai import categorize_files, MODEL_ID

BATCH_SIZE = 50

EXTENSION_MAP = {
    '.pdf': 'documents',
    '.doc': 'documents', '.docx': 'documents', '.txt': 'documents', '.rtf': 'documents',
    '.xls': 'spreadsheets', '.xlsx': 'spreadsheets', '.csv': 'spreadsheets',
    '.ppt': 'presentations', '.pptx': 'presentations',
    '.jpg': 'images', '.jpeg': 'images', '.png': 'images', '.gif': 'images',
    '.webp': 'images', '.heic': 'images', '.svg': 'images', '.bmp': 'images',
    '.mp4': 'videos', '.mov': 'videos', '.avi': 'videos', '.mkv': 'videos', '.m4v': 'videos',
    '.mp3': 'music', '.flac': 'music', '.wav': 'music', '.aac': 'music', '.m4a': 'music',
    '.zip': 'archives', '.tar': 'archives', '.gz': 'archives', '.rar': 'archives', '.7z': 'archives',
    '.py': 'code', '.js': 'code', '.ts': 'code', '.html': 'code', '.css': 'code',
    '.sh': 'code', '.json': 'code', '.yaml': 'code', '.yml': 'code',
    '.epub': 'ebooks', '.mobi': 'ebooks',
}


def ext_fallback(files: list[dict]) -> dict:
    return {f['name']: EXTENSION_MAP.get(f['extension'], 'misc') for f in files}


def organize_folder(
    files: list[dict],
    folder: str,
    dry_run: bool,
    region: str,
    model: str = MODEL_ID,
    cached_suggestions: dict = None,
) -> tuple[int, int, list[str]]:
    folder_path = Path(folder).expanduser().resolve()

    if cached_suggestions is not None:
        all_suggestions = cached_suggestions
    else:
        all_suggestions = {}
        batches = [files[i:i + BATCH_SIZE] for i in range(0, len(files), BATCH_SIZE)]
        with ui.show_progress(len(batches)) as progress:
            task = progress.add_task("Categorizing with AI...", total=len(batches))
            for batch in batches:
                try:
                    all_suggestions.update(categorize_files(batch, region=region, model=model))
                except Exception as e:
                    ui.console.print(f"[red]Batch failed ({e}), using extension fallback[/red]")
                    all_suggestions.update(ext_fallback(batch))
                progress.advance(task)

    # Group files by destination category
    by_dest: dict[str, list[dict]] = {}
    for f in files:
        dest = all_suggestions.get(f['name'], 'misc')
        by_dest.setdefault(dest, []).append(f)

    ui.show_organize_results(by_dest, dry_run, folder=folder)

    moved = 0
    skipped = 0
    categories_used = list(by_dest.keys())
    moves: list[tuple[str, str]] = []  # (src, dst)

    if dry_run:
        skipped = len(files)
        return moved, skipped, categories_used, moves

    for dest, dest_files in by_dest.items():
        dest_dir = folder_path / dest
        dest_dir.mkdir(exist_ok=True)
        for f in dest_files:
            src = Path(f['path'])
            dst = dest_dir / f['name']
            if dst.exists():
                skipped += 1
                continue
            try:
                shutil.move(str(src), str(dst))
                moves.append((str(dst), str(src)))  # dst→src for undo
                moved += 1
            except Exception as e:
                ui.console.print(f"[red]Could not move {f['name']}: {e}[/red]")
                skipped += 1

    return moved, skipped, categories_used, moves


def cleanup_empty_folders(folder: str) -> int:
    folder_path = Path(folder).expanduser().resolve()
    removed = 0
    for path in sorted(folder_path.iterdir(), reverse=True):
        if path.is_dir() and not any(path.iterdir()):
            try:
                path.rmdir()
                removed += 1
            except Exception:
                pass
    return removed


def trash_file(filepath: str) -> bool:
    try:
        subprocess.run(
            ['osascript', '-e', f'tell app "Finder" to delete POSIX file "{filepath}"'],
            check=True, capture_output=True,
        )
        return True
    except Exception:
        return False
