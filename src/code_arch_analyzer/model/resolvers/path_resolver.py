class PathResolver:
    def __init__(self, supported_extensions: list, file_system):
        self.supported_extensions = supported_extensions
        self._file_system = file_system
        self._resolution_cache = {}

    def resolve(
        self, current_dir: str, import_source: str, project_root_path: str
    ) -> str | None:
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
            abs_fallback = self._file_system.normpath(
                self._file_system.join_path(current_dir, import_source)
            )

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

    def _generate_base_paths(
        self, current_dir: str, import_source: str, proj_root_norm: str
    ) -> list[str]:
        fs = self._file_system

        # Java,Python . to /
        source_slash = (
            import_source.replace(".", "/")
            if not import_source.startswith(".")
            else import_source
        )

        base_paths = [
            fs.normpath(fs.join_path(current_dir, import_source)),
            fs.normpath(fs.join_path(proj_root_norm, import_source)),
            fs.normpath(fs.join_path(proj_root_norm, "src", import_source)),
        ]

        if source_slash != import_source:
            base_paths.extend(
                [
                    fs.normpath(fs.join_path(current_dir, source_slash)),
                    fs.normpath(fs.join_path(proj_root_norm, source_slash)),
                    fs.normpath(fs.join_path(proj_root_norm, "src", source_slash)),
                ]
            )

        # Handle complex module paths by progressively truncating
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

    def _find_existing_file(self, base_paths: list[str]) -> str | None:
        for base_path in base_paths:
            if self._file_system.is_file(base_path):
                return base_path

            # if ends with js, try it with ts too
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
        for ext in self.supported_extensions:
            candidate_init = self._file_system.join_path(base_path, f"__init__{ext}")
            if self._file_system.is_file(candidate_init):
                return candidate_init

            candidate_index = self._file_system.join_path(base_path, f"index{ext}")
            if self._file_system.is_file(candidate_index):
                return candidate_index

        return None
