from code_arch_analyzer.model.parsers.js_parser import JSParser
from code_arch_analyzer.model.parsers.ts_parser import TSParser
from code_arch_analyzer.model.parsers.cpp_parser import CPPParser
from code_arch_analyzer.model.parsers.py_parser import PYParser
from code_arch_analyzer.model.parsers.java_parser import JAVAParser
from code_arch_analyzer.model.parsers.cs_parser import CSParser
from code_arch_analyzer.model.constants import LANGUAGE_EXTENSIONS


class ParserFactory:
    def __init__(self, file_system):
        instances = {
            "javascript": JSParser(file_system),
            "typescript": TSParser(file_system),
            "cpp": CPPParser(file_system),
            "python": PYParser(file_system),
            "java": JAVAParser(file_system),
            "csharp": CSParser(file_system),
        }

        self._parsers = {
            ext: instances[lang]
            for lang, exts in LANGUAGE_EXTENSIONS.items()
            if lang in instances
            for ext in exts
        }

    def get_parser(self, extension: str):
        return self._parsers.get(extension.lower())

    def get_unique_parsers(self):
        return list(set(self._parsers.values()))
