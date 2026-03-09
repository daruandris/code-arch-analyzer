import os

EXCLUDED_DIRECTORIES = {"node_modules", "venv", ".git", "__pycache__"}


class FileSystem:
    def scan_directory(self, path: str):
        for dir_path, dirs, file_names in os.walk(path):
            dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRECTORIES]
            for filename in file_names:
                yield os.path.join(dir_path, filename)

    def read_file(self, path: str) -> str:
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        except Exception as e:
            print(f"Hiba a fájl olvasásakor: {e}")
            return ""
