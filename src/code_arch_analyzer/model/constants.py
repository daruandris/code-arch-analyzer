from typing import Set

# --- Nyelvek és kiterjesztések ---
LANGUAGE_EXTENSIONS = {
    "javascript": [".js", ".jsx", ".mjs", ".cjs"],
    "typescript": [".ts", ".tsx", ".mts", ".cts"],
    "cpp": [".c", ".cpp", ".cc", ".cxx", ".h", ".hpp", ".hh", ".hxx"],
    "python": [".py", ".pyi", ".pyw"],
    "java": [".java"],
    "csharp": [".cs"],
}

SUPPORTED_EXTENSIONS = [
    ext for extensions in LANGUAGE_EXTENSIONS.values() for ext in extensions
]

# --- Gráf típusok ---
VALID_NODE_TYPES: Set[str] = {
    "module",
    "extmodule",
    "class",
    "abstractclass",
    "extclass",
    "interface",
    "function",
    "method",
    "attribute",
    "import",
    "unknown",
}

VALID_EDGE_TYPES: Set[str] = {
    "contains",
    "imports",
    "implements",
    "inherits",
    "calls",
    "references",
    "internal_api_call",
    "interop_call",
    "process_spawn",
    "message_exchange",
}

WEIGHTED_EDGE_TYPES = {
    "calls",
    "references",
    "internal_api_call",
    "interop_call",
    "message_exchange",
}

STRUCTURAL_NODE_TYPES = {"module", "class", "abstractclass", "interface"}

# --- ez milyen kategória ---
DEFAULT_EXCLUDES = [
    # === Verziókezelők és OS mappák ===
    ".git",
    ".svn",
    ".hg",
    ".DS_Store",
    "__MACOSX",
    # === IDE-k és kódzerkesztők ===
    ".idea",
    ".vscode",
    ".vs",
    ".settings",
    ".eclipse",
    ".project",
    ".classpath",
    "DerivedData",
    # === Python specifikus ===
    "__pycache__",
    "venv",
    "env",
    ".env",
    ".venv",
    "build",
    "dist",
    "eggs",
    ".eggs",
    "site-packages",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    ".tox",
    "test_*.py",
    "*_test.py",
    "conftest.py",
    "setup.py",
    # === JavaScript / TypeScript specifikus ===
    "node_modules",
    "bower_components",
    "coverage",
    ".next",
    ".nuxt",
    ".vuepress",
    ".cache",
    # "dist",
    # "build",
    "out",
    "*.min.js",
    "*.bundle.js",
    "*.test.js",
    "*.spec.js",
    "*.test.ts",
    "*.spec.ts",
    "*.d.ts",
    "jest.config.*",
    "webpack.config.*",
    "vite.config.*",
    "rollup.config.*",
    "tailwind.config.*",
    "eslint.config.*",
    "prettier.config.*",
    "karma.config.*",
    # === Java specifikus ===
    "target",
    # "build",
    # "out",
    "bin",
    ".gradle",
    ".mvn",
    "*Test.java",
    "*Tests.java",
    "*TestCase.java",
    # === C# / .NET specifikus ===
    # "bin",
    "obj",
    "TestResults",
    "packages",
    ".nuget",
    "*Test.cs",
    "*Tests.cs",
    "*.Designer.cs",
    "*.g.cs",
    "*.g.i.cs",
    "AssemblyAttributes.cs",
    # === C / C++ specifikus ===
    # "build",
    # "out",
    # "bin",
    "Release",
    "Debug",
    "CMakeFiles",
    "cmake-build-debug",
    "cmake-build-release",
    "test_*.cpp",
    "test_*.c",
    "*_test.cpp",
    "*_test.c",
    "moc_*.cpp",
    "qrc_*.cpp",
    "ui_*.h",
    # === Tesztek és Dokumentáció (Általános mappák) ===
    "test",
    "tests",
    "testing",
    "spec",
    "specs",
    "__tests__",
    "__mocks__",
    "e2e",
    "cypress",
    "docs",
    "doc",
    "javadoc",
    "site",
    # === Általános Temp és Log mappák ===
    "tmp",
    "temp",
    "logs",
    "log",
    "cache",
    # ".cache",
    # === További ===
    "examples",
    "example",
]
