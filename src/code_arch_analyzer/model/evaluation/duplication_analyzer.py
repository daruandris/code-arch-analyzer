import lizard
import io
import contextlib
import re
from code_arch_analyzer.persistence.file_system import FileSystem


class DuplicationAnalyzer:
    def __init__(self, file_system: FileSystem = None):
        self._file_system = file_system or FileSystem()

    def analyze(self, files: list[str]) -> dict | None:
        if not files:
            return None

        try:
            out = io.StringIO()
            args = ["lizard", "-Eduplicate", *files]

            try:
                with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
                    lizard.main(args)
            except SystemExit:
                pass

            stdout = out.getvalue()
            return self._parse_lizard_output(stdout)

        except Exception as e:
            print(f"[ERROR - Duplication] Váratlan hiba az elemzés közben: {e}")
            return None

    def _parse_lizard_output(self, stdout: str) -> dict:
        dup_percent = 0.0
        file_intervals = {}

        lines = stdout.split("\n")
        in_block = False

        for line in lines:
            line = line.strip()

            if line.startswith("Duplicate block:"):
                in_block = True
                continue
            if in_block and line.startswith("^^^^^^^^"):
                in_block = False
                continue

            if in_block:
                # Like C:\...\file.py:343 ~ 361
                m = re.match(r"^(.+):(\d+)\s*~\s*(\d+)$", line)
                if m:
                    file_path = m.group(1).strip()
                    start_l = int(m.group(2))
                    end_l = int(m.group(3))

                    if file_path not in file_intervals:
                        file_intervals[file_path] = []
                    file_intervals[file_path].append((start_l, end_l))

            if line.startswith("Total duplicate rate:"):
                m = re.search(r"([\d\.]+)%", line)
                if m:
                    dup_percent = float(m.group(1))

        dup_lines = 0
        blocks = []

        for file_path, intervals in file_intervals.items():
            if not intervals:
                continue

            intervals.sort(key=lambda x: x[0])

            current_start, current_end = intervals[0]

            for start, end in intervals[1:]:
                if start <= current_end:
                    current_end = max(current_end, end)
                else:
                    line_cnt = current_end - current_start + 1
                    dup_lines += line_cnt
                    blocks.append(
                        {
                            "file": self._file_system.basename(file_path),
                            "path": file_path,
                            "lines": line_cnt,
                        }
                    )
                    current_start, current_end = start, end

            line_cnt = current_end - current_start + 1
            dup_lines += line_cnt
            blocks.append(
                {
                    "file": self._file_system.basename(file_path),
                    "path": file_path,
                    "lines": line_cnt,
                }
            )

        blocks.sort(key=lambda x: x["lines"], reverse=True)

        return {
            "percentage": dup_percent,
            "duplicated_lines": dup_lines,
            "blocks": blocks,
        }
