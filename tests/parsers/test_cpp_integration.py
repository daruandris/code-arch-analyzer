from code_arch_analyzer.model.graph_builder import GraphBuilder
from code_arch_analyzer.model.resolvers.edge_resolver import EdgeResolver


def test_analyze_standard_cpp_foo_module(cpp_parser, read_test_file):
    hpp_code = read_test_file("cpp", "foo.hpp")
    res_hpp = cpp_parser.analyze_file("foo.hpp", hpp_code)
    nodes, edges = res_hpp["nodes"], res_hpp["edges"]

    base_dev = next(n for n in nodes if n["name"] == "Tech::BaseDevice")
    i_proc = next(n for n in nodes if n["name"] == "Tech::IProcessor")
    core_eng = next(n for n in nodes if n["name"] == "CoreEngine")

    assert (
        base_dev["type"] == "abstractclass"
    ), "A BaseDevice-nek abstractclass-nak kell lennie!"
    assert i_proc["type"] == "interface", "Az IProcessor-nak interface-nek kell lennie!"
    assert core_eng["type"] == "class"
    assert any(
        e[0] == core_eng["id"] and e[1] == i_proc["id"] and e[2] == "implements"
        for e in edges
    ), "Az IProcessor-t implementálni kell, nem örökölni!"

    cpp_code = read_test_file("cpp", "foo.cpp")
    res_cpp = cpp_parser.analyze_file("foo.cpp", cpp_code)
    c_nodes, c_edges = res_cpp["nodes"], res_cpp["edges"]

    process_id = next(
        n["id"] for n in c_nodes if "class_CoreEngine@method_process" in n["id"]
    )
    history_attr_id = "UNRESOLVED_ATTR:history:class_CoreEngine"

    ref_edge = next(
        (e for e in c_edges if e[0] == process_id and e[2] == "references"), None
    )
    assert ref_edge is not None
    assert (
        ref_edge[1] == history_attr_id
    ), "A history referenciának megoldatlan CoreEngine attribútumra kell mutatnia a nyers elemzés során!"


def test_analyze_advanced_cpp_features(cpp_parser, read_test_file):
    hpp_code = read_test_file("cpp", "advanced_features.hpp")
    res_hpp = cpp_parser.analyze_file("advanced_features.hpp", hpp_code)
    nodes, edges = res_hpp["nodes"], res_hpp["edges"]

    smart_cache = next(n for n in nodes if n["name"] == "Architecture::SmartCache")
    repo = next(n for n in nodes if n["name"] == "Architecture::Storage::Repository")

    inheritance_edges = [
        e
        for e in edges
        if e[0] == smart_cache["id"] and e[2] in ("inherits", "implements")
    ]
    assert len(inheritance_edges) >= 3, "A többszörös öröklődési élek hiányoznak!"

    assert any(e[1] == repo["id"] and e[2] == "inherits" for e in inheritance_edges)
    assert any("ILogger" in e[1] and e[2] == "implements" for e in inheritance_edges)
    assert any("IDeletable" in e[1] and e[2] == "implements" for e in inheritance_edges)

    cache_node = next(
        (n for n in nodes if n["name"] == "Architecture::SmartCache::CacheNode"), None
    )
    assert (
        cache_node is not None
    ), "A beágyazott CacheNode osztály FQN neve hibás, vagy hiányzik!"

    cpp_code = read_test_file("cpp", "advanced_features.cpp")
    res_cpp = cpp_parser.analyze_file("advanced_features.cpp", cpp_code)
    cpp_nodes = res_cpp["nodes"]

    save_methods = [
        n
        for n in cpp_nodes
        if n["id"].startswith("class_Architecture::SmartCache@method_save")
    ]

    assert len(save_methods) == 2, "Nem találta meg mindkét túlterhelt save metódust!"
    assert (
        save_methods[0]["id"] != save_methods[1]["id"]
    ), "A túlterhelt metódusok ID-ja nem lehet azonos!"


def test_cpp_post_process_no_unknown_nodes(cpp_parser, read_test_file):
    gb = GraphBuilder()
    resolver = EdgeResolver(cpp_parser._file_system)

    files = ["advanced_features.cpp", "advanced_features.hpp", "foo.cpp", "foo.hpp"]
    pending_imports = []
    export_registry = {}

    for file_name in files:
        code = read_test_file("cpp", file_name)
        result = cpp_parser.analyze_file(file_name, code)

        for n in result["nodes"]:
            gb.add_node(n["id"], n["type"], **n)
            if n.get("is_exported"):
                export_registry.setdefault(file_name, {})[n["name"]] = n["id"]
            if n["type"] == "import":
                pending_imports.append(
                    {
                        "node_id": n["id"],
                        "source_module_id": n.get("module_id", file_name),
                        "dir_path": ".",
                        "source": n.get("import_source"),
                        "names": n.get("imported_names", []),
                    }
                )

        for src, trg, label in result["edges"]:
            gb.add_edge(src, trg, label)

    resolver.resolve(pending_imports, export_registry, gb, ".")
    cpp_parser.post_process(gb)

    final_nodes = gb.get_nodes()
    unknown_nodes = [n for n in final_nodes if n["type"] == "unknown"]

    assert (
        len(unknown_nodes) == 0
    ), f"Nem maradhatnak 'unknown' csúcsok a post_process után! Találtak: {[n['id'] for n in unknown_nodes]}"
