from code_arch_analyzer.model.parsers.js_parser import JSParser
from code_arch_analyzer.model.parsers.ts_parser import TSParser
from code_arch_analyzer.model.parsers.tsx_parser import TSXParser
from code_arch_analyzer.model.parsers.cpp_parser import CPPParser

# from code_arch_analyzer.model.parsers.py_parser import PYParser


class ParserFactory:
    def __init__(self):
        self._parsers = {
            ".js": JSParser(),
            ".jsx": JSParser(),
            ".ts": TSParser(),
            ".tsx": TSXParser(),
            ".cpp": CPPParser(),
            ".hpp": CPPParser(),
            ".c": CPPParser(),
            ".h": CPPParser(),
            # ".py": PYParser(),
            # ...
        }

    def get_parser(self, extension: str):
        return self._parsers.get(extension.lower())
    
    def get_unique_parsers(self):
        return list(set(self._parsers.values()))
