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
