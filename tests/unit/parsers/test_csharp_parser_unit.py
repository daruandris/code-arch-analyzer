def test_csharp_namespace_resolution_and_empty_file_cleanup(
    cs_parser, read_fixture_file
):
    models_result = cs_parser.analyze_file(
        "Models.cs", read_fixture_file("legacy_equivalent", "csharp", "Models.cs")
    )
    assert (
        next(
            (
                n
                for n in models_result["nodes"]
                if n.get("id") == "module_MyCompany.Models"
            ),
            None,
        )
        is not None
    )

    empty_result = cs_parser.analyze_file(
        "Empty.cs", read_fixture_file("legacy_equivalent", "csharp", "Empty.cs")
    )
    if empty_result is not None:
        assert not [
            n
            for n in empty_result["nodes"]
            if n.get("type") == "module"
            and n.get("id") in ("module_root", "module_Global")
        ]
