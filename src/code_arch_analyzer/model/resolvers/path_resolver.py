class PathResolver:
    # ==========================================
    # INIT
    # ==========================================
    def __init__(self, supported_extensions: list, file_system):
        self.supported_extensions = supported_extensions
        self._file_system = file_system
        self._resolution_cache = {}

    # ==========================================
    # MAIN RESOLUTION
    # ==========================================
    def resolve(
        self, current_dir: str, import_source: str, project_root_path: str
    ) -> str | None:
        """
        Attempts to resolve an import string to a relative path within the project root.
        """
        cache_key = (current_dir, import_source)
        if cache_key in self._resolution_cache:
            return self._resolution_cache[cache_key]

        proj_root_norm = self._file_system.normpath(project_root_path)

        base_paths_to_check = self._generate_base_paths(
            current_dir, import_source, proj_root_norm
        )

        full_path = self._find_existing_file(base_paths_to_check)

        result = None
        if full_path:
            full_path_norm = self._file_system.normpath(full_path)
            if full_path_norm.startswith(proj_root_norm):
                rel_path = self._file_system.relpath(full_path_norm, proj_root_norm)
                result = rel_path.replace("\\", "/")
        elif import_source.startswith("."):
            # ÚJ: Lexikális normalizálás relatív importokra, ha a fájl nincs beolvasva
            abs_fallback = self._file_system.normpath(
                self._file_system.join_path(current_dir, import_source)
            )

            # ESM/TypeScript .js import hack levágása a normalizáláshoz
            if abs_fallback.endswith(".js"):
                abs_fallback = abs_fallback[:-3]

            if abs_fallback.startswith(proj_root_norm):
                result = self._file_system.relpath(
                    abs_fallback, proj_root_norm
                ).replace("\\", "/")
            else:
                result = abs_fallback.replace("\\", "/")

        self._resolution_cache[cache_key] = result
        return result

    # ==========================================
    # PATH GENERATION
    # ==========================================
    def _generate_base_paths(
        self, current_dir: str, import_source: str, proj_root_norm: str
    ) -> list[str]:
        """
        Generates a prioritized list of potential absolute paths to check.
        It accounts for relative imports, root imports, and 'src' folder conventions.
        """
        fs = self._file_system
        base_paths = [
            fs.normpath(fs.join_path(current_dir, import_source)),
            fs.normpath(fs.join_path(proj_root_norm, import_source)),
            fs.normpath(fs.join_path(proj_root_norm, "src", import_source)),
        ]

        # Handle complex module paths (e.g., nested packages) by progressively truncating
        parts = import_source.replace("\\", "/").split("/")
        for i in range(1, len(parts)):
            truncated_source = "/".join(parts[i:])
            base_paths.append(
                fs.normpath(fs.join_path(proj_root_norm, truncated_source))
            )
            base_paths.append(
                fs.normpath(fs.join_path(proj_root_norm, "src", truncated_source))
            )

        return base_paths

    # ==========================================
    # FILE SYSTEM CHECKS
    # ==========================================
    def _find_existing_file(self, base_paths: list[str]) -> str | None:
        """
        Iterates through the generated base paths and attempts to find an exact file,
        a file with a supported extension, or a directory acting as a module.
        """
        for base_path in base_paths:
            if self._file_system.is_file(base_path):
                return base_path

            # ÚJ: ESM workaround - ha .js-re végződik, vegyük le, és próbáljuk a TS kiterjesztésekkel!
            clean_base_path = base_path
            if base_path.endswith(".js"):
                clean_base_path = base_path[:-3]

            for ext in self.supported_extensions:
                candidate = clean_base_path + ext
                if self._file_system.is_file(candidate):
                    return candidate

            if self._file_system.is_dir(base_path):
                dir_match = self._check_directory_for_module(base_path)
                if dir_match:
                    return dir_match

        return None

    def _check_directory_for_module(self, base_path: str) -> str | None:
        """Checks if a directory contains module entry points like __init__ or index."""
        for ext in self.supported_extensions:
            candidate_init = self._file_system.join_path(base_path, f"__init__{ext}")
            if self._file_system.is_file(candidate_init):
                return candidate_init

            candidate_index = self._file_system.join_path(base_path, f"index{ext}")
            if self._file_system.is_file(candidate_index):
                return candidate_index

        return None
