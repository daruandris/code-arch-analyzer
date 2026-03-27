import os
import pytest
from tree_sitter import Language, Parser
import tree_sitter_typescript as tstypescript

from code_arch_analyzer.persistence.file_system import FileSystem

from code_arch_analyzer.model.parsers.js_parser import JSParser
from code_arch_analyzer.model.parsers.ts_parser import TSParser
from code_arch_analyzer.model.parsers.tsx_parser import TSXParser
from code_arch_analyzer.model.parsers.cpp_parser import CPPParser
from code_arch_analyzer.model.parsers.java_parser import JAVAParser
from code_arch_analyzer.model.parsers.py_parser import PYParser
from code_arch_analyzer.model.parsers.cs_parser import CSParser


@pytest.fixture(scope="session")
def file_system():
    return FileSystem()


@pytest.fixture
def js_parser(file_system):
    return JSParser(file_system)


@pytest.fixture
def ts_parser(file_system):
    return TSParser(file_system)


@pytest.fixture
def tsx_parser(file_system):
    return TSXParser(file_system)


@pytest.fixture
def cpp_parser(file_system):
    return CPPParser(file_system)


@pytest.fixture
def c_parser(file_system):
    return CPPParser(file_system)


@pytest.fixture
def java_parser(file_system):
    return JAVAParser(file_system)


@pytest.fixture
def py_parser(file_system):
    return PYParser(file_system)


@pytest.fixture
def cs_parser(file_system):
    return CSParser(file_system)


@pytest.fixture
def raw_ts_parser():
    language = Language(tstypescript.language_typescript())
    parser = Parser(language)
    return parser


@pytest.fixture
def read_test_file():
    def _read(lang_dir: str, *paths: str) -> str:
        base_dir = os.path.dirname(__file__)
        file_path = os.path.join(base_dir, "test_data", lang_dir, *paths)
        with open(file_path, "r", encoding="utf-8") as f:
            return f.read()

    return _read


@pytest.fixture
def get_test_data_dir():
    def _get_dir(lang_dir: str) -> str:
        base_dir = os.path.dirname(__file__)
        return os.path.join(base_dir, "test_data", lang_dir)

    return _get_dir
