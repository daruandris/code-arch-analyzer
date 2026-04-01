import os
import fnmatch


class FileSystem:
    def scan_directory(
        self, path: str, include: list | None = None, exclude: list | None = None
    ):
        include = [i.strip() for i in (include or []) if i.strip()]
        exclude = [e.strip() for e in (exclude or []) if e.strip()]

        for dir_path, dirs, file_names in os.walk(path):
            dirs[:] = [
                d for d in dirs if not any(fnmatch.fnmatch(d, ex) for ex in exclude)
            ]

            for filename in file_names:
                file_path = os.path.join(dir_path, filename)
                rel_path = os.path.relpath(file_path, path)
                path_parts = rel_path.split(os.sep)

                is_excluded = any(
                    fnmatch.fnmatch(filename, ex)
                    or fnmatch.fnmatch(rel_path, ex)
                    or any(fnmatch.fnmatch(part, ex) for part in path_parts[:-1])
                    for ex in exclude
                )
                if is_excluded:
                    continue

                if include:
                    is_included = False
                    for inc in include:
                        if (
                            fnmatch.fnmatch(filename, inc)
                            or fnmatch.fnmatch(rel_path, inc)
                            or any(
                                fnmatch.fnmatch(part, inc) for part in path_parts[:-1]
                            )
                        ):
                            is_included = True
                            break

                    if not is_included:
                        continue

                yield file_path

    def read_file(self, path: str) -> str:
        try:
            with open(path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        except Exception as e:
            print(f"Hiba a fájl olvasásakor: {e}")
            raise ValueError(f"Nem sikerült a {path} fájlt beolvasni: {e}") from e

    def is_file(self, path: str) -> bool:
        return os.path.isfile(path)

    def is_dir(self, path: str) -> bool:
        return os.path.isdir(path)

    def join_path(self, *paths) -> str:
        return os.path.join(*paths)

    def normpath(self, path: str) -> str:
        return os.path.normpath(path)

    def relpath(self, path: str, start: str | None = None) -> str:
        return os.path.relpath(path, start)

    def dirname(self, path: str) -> str:
        return os.path.dirname(path)

    def get_extension(self, path: str) -> str:
        return os.path.splitext(path)[1].lower()

    def basename(self, path: str) -> str:
        return os.path.basename(path)
