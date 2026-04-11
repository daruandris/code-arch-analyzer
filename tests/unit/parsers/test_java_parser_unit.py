def test_java_package_module_and_unresolved_overload(java_parser, read_fixture_file):
    result = java_parser.analyze_file(
        "com/cc/MainApp.java",
        read_fixture_file("legacy_equivalent", "java", "com", "cc", "MainApp.java"),
    )
    nodes, edges = result["nodes"], result["edges"]
    assert next((n for n in nodes if n.get("id") == "module_com.cc"), None) is not None
    assert (
        next(
            (
                n
                for n in nodes
                if n.get("name") == "Config" and n.get("type") == "class"
            ),
            None,
        )
        is not None
    )
    assert (
        next(
            (
                n
                for n in nodes
                if n.get("name") == "Status" and n.get("type") == "class"
            ),
            None,
        )
        is None
    )
    assert any(
        e[2] == "calls" and "UNRESOLVED_THIS:process" in e[1]
        for e in edges
        if not isinstance(e, dict)
    ) or any(
        e.get("label") == "calls" and "UNRESOLVED_THIS:process" in str(e.get("target"))
        for e in edges
        if isinstance(e, dict)
    )
