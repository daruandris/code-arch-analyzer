from code_arch_analyzer.model.parsers.js_parser import JSParser
from code_arch_analyzer.model.parsers.ts_parser import TSParser
from code_arch_analyzer.model.parsers.tsx_parser import TSXParser
from code_arch_analyzer.model.parsers.cpp_parser import CPPParser
from code_arch_analyzer.model.parsers.py_parser import PYParser
from code_arch_analyzer.model.parsers.java_parser import JAVAParser
from code_arch_analyzer.model.parsers.cs_parser import CSParser


class ParserFactory:
    def __init__(self, file_system):
        self._parsers = {
            ".js": JSParser(file_system),
            ".jsx": JSParser(file_system),
            ".ts": TSParser(file_system),
            ".tsx": TSXParser(file_system),
            ".cpp": CPPParser(file_system),
            ".hpp": CPPParser(file_system),
            ".c": CPPParser(file_system),
            ".h": CPPParser(file_system),
            ".py": PYParser(file_system),
            ".java": JAVAParser(file_system),
            ".cs": CSParser(file_system),
        }

    def get_parser(self, extension: str):
        return self._parsers.get(extension.lower())

    def get_unique_parsers(self):
        return list(set(self._parsers.values()))
