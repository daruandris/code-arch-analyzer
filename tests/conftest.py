import pytest
from tree_sitter import Language, Parser
import tree_sitter_typescript as tstypescript

from code_arch_analyzer.model.parsers.js_parser import JSParser
from code_arch_analyzer.model.parsers.ts_parser import TSParser


@pytest.fixture
def js_parser():
    return JSParser()


@pytest.fixture
def ts_parser():
    return TSParser()


@pytest.fixture
def raw_ts_parser():
    language = Language(tstypescript.language_typescript())
    parser = Parser(language)
    return parser
