from code_arch_analyzer.model.parsers.js_parser import JSParser
from code_arch_analyzer.model.parsers.ts_parser import TSParser
from code_arch_analyzer.model.parsers.cpp_parser import CPPParser
from code_arch_analyzer.model.parsers.py_parser import PYParser
from code_arch_analyzer.model.parsers.java_parser import JAVAParser
from code_arch_analyzer.model.parsers.cs_parser import CSParser


class ParserFactory:
    def __init__(self, file_system):
        js_parser = JSParser(file_system)
        ts_parser = TSParser(file_system)
        cpp_parser = CPPParser(file_system)
        py_parser = PYParser(file_system)
        java_parser = JAVAParser(file_system)
        cs_parser = CSParser(file_system)

        self._parsers = {
            # === JavaScript ===
            ".js": js_parser,
            ".jsx": js_parser,
            ".mjs": js_parser,
            ".cjs": js_parser,
            # === TypeScript ===
            ".ts": ts_parser,
            ".tsx": ts_parser,
            ".mts": ts_parser,
            ".cts": ts_parser,
            # === C / C++ ===
            ".c": cpp_parser,
            ".cpp": cpp_parser,
            ".cc": cpp_parser,
            ".cxx": cpp_parser,
            ".h": cpp_parser,
            ".hpp": cpp_parser,
            ".hh": cpp_parser,
            ".hxx": cpp_parser,
            # === Python ===
            ".py": py_parser,
            ".pyi": py_parser,
            ".pyw": py_parser,
            # === Java ===
            ".java": java_parser,
            # === C# ===
            ".cs": cs_parser,
        }

    def get_parser(self, extension: str):
        return self._parsers.get(extension.lower())

    def get_unique_parsers(self):
        return list(set(self._parsers.values()))
