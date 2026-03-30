class PathResolver:
    def __init__(self, supported_extensions, file_system):
        self.supported_extensions = supported_extensions
        self._file_system = file_system

    def resolve(
        self, current_dir: str, import_source: str, project_root_path: str
    ) -> str:
        proj_root_norm = self._file_system.normpath(project_root_path)
        base_paths_to_check = [
            self._file_system.normpath(
                self._file_system.join_path(current_dir, import_source)
            ),
            self._file_system.normpath(
                self._file_system.join_path(proj_root_norm, import_source)
            ),
            self._file_system.normpath(
                self._file_system.join_path(proj_root_norm, "src", import_source)
            ),
        ]

        parts = import_source.replace("\\", "/").split("/")
        for i in range(1, len(parts)):
            truncated_source = "/".join(parts[i:])
            base_paths_to_check.append(
                self._file_system.normpath(
                    self._file_system.join_path(proj_root_norm, truncated_source)
                )
            )
            base_paths_to_check.append(
                self._file_system.normpath(
                    self._file_system.join_path(proj_root_norm, "src", truncated_source)
                )
            )

        full_path = None
        for base_path in base_paths_to_check:
            if self._file_system.is_file(base_path):
                full_path = base_path
                break
            for ext in self.supported_extensions:
                candidate = base_path + ext
                if self._file_system.is_file(candidate):
                    full_path = candidate
                    break
            if full_path:
                break

            if self._file_system.is_dir(base_path):
                for ext in self.supported_extensions:
                    candidate_init = self._file_system.join_path(
                        base_path, f"__init__{ext}"
                    )
                    if self._file_system.is_file(candidate_init):
                        full_path = candidate_init
                        break
                    candidate_index = self._file_system.join_path(
                        base_path, f"index{ext}"
                    )
                    if self._file_system.is_file(candidate_index):
                        full_path = candidate_index
                        break
            if full_path:
                break

        if full_path:
            full_path_norm = self._file_system.normpath(full_path)
            if full_path_norm.startswith(proj_root_norm):
                rel_path = self._file_system.relpath(full_path_norm, proj_root_norm)
                return rel_path.replace("\\", "/")
        return None
