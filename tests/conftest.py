from __future__ import annotations
import sys
from pathlib import Path
import pytest
from tree_sitter import Language, Parser
import tree_sitter_javascript as tsjavascript
import tree_sitter_typescript as tstypescript
import tree_sitter_python as tspython
import tree_sitter_java as tsjava
import tree_sitter_cpp as tscpp
import tree_sitter_c_sharp as tscs
from code_arch_analyzer.model.analyzer_service import AnalyzerService
from code_arch_analyzer.persistence.file_system import FileSystem
from code_arch_analyzer.model.parsers.js_parser import JSParser
from code_arch_analyzer.model.parsers.ts_parser import TSParser
from code_arch_analyzer.model.parsers.cpp_parser import CPPParser
from code_arch_analyzer.model.parsers.java_parser import JAVAParser
from code_arch_analyzer.model.parsers.py_parser import PYParser
from code_arch_analyzer.model.parsers.cs_parser import CSParser


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session", autouse=True)
def runtime_environment(repo_root: Path):
    src_path = repo_root / "src"
    if str(src_path) not in sys.path:
        sys.path.insert(0, str(src_path))
    return src_path


@pytest.fixture(scope="session")
def analyzer_cls():
    return AnalyzerService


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
def raw_js_parser():
    return Parser(Language(tsjavascript.language()))


@pytest.fixture
def raw_ts_parser():
    return Parser(Language(tstypescript.language_typescript()))


@pytest.fixture
def raw_py_parser():
    return Parser(Language(tspython.language()))


@pytest.fixture
def raw_java_parser():
    return Parser(Language(tsjava.language()))


@pytest.fixture
def raw_cpp_parser():
    return Parser(Language(tscpp.language()))


@pytest.fixture
def raw_cs_parser():
    return Parser(Language(tscs.language()))


@pytest.fixture(scope="session")
def fixtures_root() -> Path:
    return Path(__file__).resolve().parent / "test_data" / "parsers"


@pytest.fixture(scope="session")
def read_fixture_file(fixtures_root: Path):
    def _read(*parts: str) -> str:
        file_path = fixtures_root.joinpath(*parts)
        return file_path.read_text(encoding="utf-8")

    return _read


@pytest.fixture(scope="session")
def get_fixture_dir(fixtures_root: Path):
    def _dir(*parts: str) -> Path:
        return fixtures_root.joinpath(*parts)

    return _dir
