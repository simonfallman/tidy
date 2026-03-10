import os
from pathlib import Path
from datetime import datetime


def get_files(folder: str, depth: int = 1) -> list[dict]:
    folder_path = Path(folder).expanduser().resolve()
    files = []

    for root, dirs, filenames in os.walk(folder_path):
        current_depth = len(Path(root).relative_to(folder_path).parts)
        if current_depth >= depth:
            dirs.clear()

        for filename in filenames:
            if filename.startswith('.'):
                continue
            filepath = Path(root) / filename
            try:
                stat = filepath.stat()
                files.append({
                    'name': filename,
                    'path': str(filepath),
                    'extension': filepath.suffix.lower(),
                    'size_kb': round(stat.st_size / 1024, 1),
                    'modified': datetime.fromtimestamp(stat.st_mtime).strftime('%Y-%m-%d'),
                })
            except (OSError, PermissionError):
                continue

    return files
