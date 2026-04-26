from .path_resolver import PathResolver
from .lookup_context import GraphLookupContext
from code_arch_analyzer.model.constants import SUPPORTED_EXTENSIONS


class EdgeResolver:
    """Resolve imports, heritage, calls, and references after parsing.

    Parsers intentionally emit unresolved placeholders whenever the target cannot
    be identified safely from the local AST alone. The resolver reconnects those
    placeholders once the whole project graph is available.
    """

    # ==========================================
    # INIT & MAIN PIPELINE
    # ==========================================
    def __init__(self, file_system):
        self._file_system = file_system
        self.supported_extensions = SUPPORTED_EXTENSIONS
        self._resolution_map = {}
        self._module_imports_map = {}
        self._external_modules = {}
        self._external_items = {}
        self._path_resolver = PathResolver(self.supported_extensions, self._file_system)

    def resolve(
        self,
        pending_imports: list,
        export_registry: dict,
        graph_builder,
        project_root_path: str,
        progress_callback=None
    ):
        """Resolve all imports first, then reconnect unresolved dynamic edges."""
        if progress_callback:
            progress_callback(40, "Resolving imports...")
            
        for imp in pending_imports:
            target_rel_path = self._path_resolver.resolve(
                imp["dir_path"], imp["source"], project_root_path
            )
            if target_rel_path and target_rel_path in export_registry:
                self._handle_internal_import(
                    imp, target_rel_path, export_registry, graph_builder
                )
            else:
                imp["normalized_source"] = (
                    target_rel_path if target_rel_path else imp["source"]
                )
                self._handle_external_import(imp, graph_builder)

        self._resolve_dynamic_edges(graph_builder, progress_callback)

    # ==========================================
    # DYNAMIC EDGE RESOLUTION
    # ==========================================
    def _resolve_dynamic_edges(self, graph_builder, progress_callback=None):
        """Reconnect unresolved inheritance, call, and reference edges.

        The resolver runs only after the whole static graph is available, so this is
        the last safe place to:
        1. normalize language-specific edge semantics,
        2. resolve import-backed heritage targets,
        3. reconnect unresolved calls and attribute references, and
        4. prevent illegal internal cross-language edges created by fallback lookup.

        Cross-language structural edges are forbidden for the static parsers. The only
        allowed language boundary crossings are imports to external nodes such as
        extmodule/extclass.
        """
        if progress_callback:
            progress_callback(45, "Resolving dynamic edges...")
        ctx = GraphLookupContext(graph_builder.iter_nodes(), graph_builder.iter_edges())
        import_node_ids = {
            n["id"] for n in graph_builder.iter_nodes() if n.get("type") == "import"
        }

        unresolved_calls = []
        unresolved_attrs = []
        inheritances = []

        # We collect mutations first and apply them in one batch at the end so the
        # resolver works against a stable snapshot of the graph.
        edges_to_delete = set()
        edges_to_add = set()

        for src, trg, label, weight in graph_builder.iter_edges():
            src_node = ctx.node_lookup.get(src, {})
            trg_node = ctx.node_lookup.get(trg, {})

            # Static parsing must never create internal cross-language edges.
            # External nodes are excluded because imports to extmodule/extclass are valid.
            if (
                label in ("imports", "implements", "inherits", "calls", "references")
                and src_node
                and trg_node
                and src_node.get("type") not in ("extmodule", "extclass")
                and trg_node.get("type") not in ("extmodule", "extclass")
                and not self._is_same_language(src, trg, ctx)
            ):
                edges_to_delete.add((src, trg, label))
                continue

            # Java interface -> interface relations must be modelled as "inherits",
            # not "implements". We normalize that here so downstream logic sees a
            # consistent representation even if the parser emitted "implements".
            if (
                label == "implements"
                and src_node.get("language") == "java"
                and src_node.get("type") == "interface"
                and trg_node.get("type") == "interface"
                and self._is_same_language(src, trg, ctx)
            ):
                edges_to_delete.add((src, trg, label))
                edges_to_add.add((src, trg, "inherits", weight))
                continue

            # Heritage edges that still point to import nodes need a second pass once
            # the import/export registry is fully available.
            if label in ("implements", "inherits") and trg in import_node_ids:
                inheritances.append((src, trg, label, weight))
                continue

            # Unresolved placeholders are intentionally emitted by parsers when local
            # AST information is insufficient. They are reconnected here.
            if label == "calls" and trg.startswith("UNRESOLVED_"):
                unresolved_calls.append((src, trg, label, weight))
                continue

            if label == "references" and trg.startswith("UNRESOLVED_ATTR"):
                unresolved_attrs.append((src, trg, label, weight))
                continue

        # Phase 1: resolve inheritance / implementation targets hidden behind import nodes.
        if progress_callback:
            progress_callback(50, "Resolving inheritance and implementations...")
        for src, trg, label, weight in inheritances:
            new_targets = self._find_real_heritage_sources(trg, src, ctx, label)
            if not new_targets:
                continue

            edges_to_delete.add((src, trg, label))
            for new_trg in new_targets:
                # Defensive safety net: even fallback heritage resolution must remain
                # language-local for internal nodes.
                new_trg_node = ctx.node_lookup.get(new_trg, {})
                if (
                    new_trg_node
                    and new_trg_node.get("type") not in ("extmodule", "extclass")
                    and not self._is_same_language(src, new_trg, ctx)
                ):
                    continue

                ctx.implements_map.setdefault(src, []).append(new_trg)
                edges_to_add.add((src, new_trg, label, weight))

        # Phase 2: resolve dynamic calls.
        if progress_callback:
            progress_callback(55, "Resolving method calls and functions...")
        for src, trg, label, weight in unresolved_calls:
            edges_to_delete.add((src, trg, label))
            resolved_target = self._resolve_call(trg, ctx, src)

            if (
                resolved_target
                and resolved_target in ctx.node_lookup
                and not self._is_same_language(src, resolved_target, ctx)
            ):
                # If the fallback logic found a cross-language internal target, reject it
                # and keep the unresolved placeholder instead of creating an illegal edge.
                resolved_target = None

            target = resolved_target if resolved_target else trg
            edges_to_add.add((src, target, "calls", weight))

        # Phase 3: resolve attribute references.
        if progress_callback:
            progress_callback(58, "Resolving attribute references...")
        for src, trg, label, weight in unresolved_attrs:
            edges_to_delete.add((src, trg, label))
            resolved_target = self._resolve_attr(trg, ctx, caller_id=src)

            if (
                resolved_target
                and resolved_target in ctx.node_lookup
                and not self._is_same_language(src, resolved_target, ctx)
            ):
                resolved_target = None

            target = resolved_target if resolved_target else trg
            edges_to_add.add((src, target, "references", weight))

        graph_builder.apply_edge_changes(list(edges_to_delete), list(edges_to_add))

    # ==========================================
    # CALL & REFERENCE RESOLUTION
    # ==========================================
    def _resolve_call(self, unresolved_target, ctx: GraphLookupContext, caller_id=None):
        call_type, remainder = unresolved_target.split(":", 1)

        target_name = remainder
        receiver_id = None
        arg_count = None

        if call_type in ("UNRESOLVED_THIS", "UNRESOLVED_SUPER", "UNRESOLVED_METHOD"):
            target_name, tail = remainder.split(":", 1)
            receiver_id, arg_str = tail.rsplit(":", 1)
            arg_count = int(arg_str) if arg_str.isdigit() else None
        elif call_type == "UNRESOLVED_FUNC":
            parts = remainder.rsplit(":", 2)
            # Different parsers encode unresolved free-function calls slightly
            # differently. Most use TARGET:UNKNOWN:ARGCOUNT, while Python
            # decorators currently emit TARGET:CALLER_ID without an argument
            # count. We support both wire formats here so the resolver stays
            # backward compatible and does not depend on parser-specific quirks.
            if len(parts) == 3:
                target_name, _unknown, arg_str = parts
                arg_count = int(arg_str) if arg_str.isdigit() else None
            elif len(parts) == 2:
                target_name, _caller_hint = parts
                arg_count = None
            else:
                target_name = remainder
                arg_count = None

        if call_type in ("UNRESOLVED_SUPER", "UNRESOLVED_THIS"):
            return self._resolve_self_or_super(receiver_id, target_name, arg_count, ctx)
        if call_type == "UNRESOLVED_METHOD":
            return self._resolve_method_call(
                receiver_id, target_name, arg_count, ctx, caller_id
            )
        if call_type == "UNRESOLVED_FUNC":
            return self._resolve_func_call(caller_id, target_name, arg_count, ctx)

        return None

    def _resolve_self_or_super(
        self, caller_id, target_name, arg_count, ctx: GraphLookupContext
    ):
        class_id = ctx.parent_map.get(caller_id)
        if not class_id:
            return None

        resolved = self._find_method_in_class(class_id, target_name, arg_count, ctx)
        if resolved:
            return resolved

        for parent_class_id in ctx.implements_map.get(class_id, []):
            resolved = self._find_method_in_class(
                parent_class_id, target_name, arg_count, ctx
            )
            if resolved:
                return resolved

        return None

    def _resolve_method_call(
        self,
        receiver_name,
        target_name,
        arg_count,
        ctx: GraphLookupContext,
        caller_id=None,
    ):
        """Resolve a receiver-based method call using imports, names, and type hints."""
        receiver_ids = self._get_receiver_candidates(receiver_name, caller_id, ctx)

        for receiver_id in receiver_ids:
            if not self._is_same_language(caller_id, receiver_id, ctx):
                continue

            resolved = self._resolve_by_receiver_type(
                receiver_id, receiver_name, target_name, arg_count, ctx
            )
            if resolved:
                return resolved

        return self._resolve_method_fallback(
            receiver_name, target_name, arg_count, ctx, caller_id
        )

    def _get_receiver_candidates(
        self, receiver_name, caller_id, ctx: GraphLookupContext
    ) -> list:
        candidates = []

        if caller_id and "@" in caller_id:
            module_id = caller_id.split("@")[0]
            mod_imports = self._module_imports_map.get(module_id, {})
            if receiver_name in mod_imports:
                candidates.append(mod_imports[receiver_name])

        if not candidates:
            candidates = list(ctx.name_to_id.get(receiver_name, []))

        if not candidates:
            short_name = self._get_short_name(receiver_name)
            if short_name != receiver_name:
                candidates = list(ctx.name_to_id.get(short_name, []))

        if not candidates:
            for ext in self.supported_extensions:
                cand_ids = ctx.name_to_id.get(f"{receiver_name}{ext}", [])
                if cand_ids:
                    candidates.extend(cand_ids)

        return candidates

    def _resolve_by_receiver_type(
        self,
        receiver_id,
        receiver_name,
        target_name,
        arg_count,
        ctx: GraphLookupContext,
    ):
        r_type = ctx.node_lookup.get(receiver_id, {}).get("type")

        if r_type in ("class", "abstractclass", "interface", "extclass"):
            resolved = self._find_method_in_class(
                receiver_id, target_name, arg_count, ctx
            )
            if resolved:
                return resolved

            for parent_class_id in ctx.implements_map.get(receiver_id, []):
                resolved = self._find_method_in_class(
                    parent_class_id, target_name, arg_count, ctx
                )
                if resolved:
                    return resolved

            if target_name in (
                "<init>",
                "__init__",
                "constructor",
                "new",
                receiver_name,
            ):
                return receiver_id

        elif r_type == "module":
            for child_id in ctx.contains_map.get(receiver_id, []):
                child = ctx.node_lookup.get(child_id)
                if not child or child.get("type") not in ("function", "method"):
                    continue

                child_name = child.get("name")
                if (
                    child_name == target_name
                    or self._get_short_name(child_name) == target_name
                ):
                    return child_id

        return None

    def _resolve_method_fallback(
        self, receiver_name, target_name, arg_count, ctx: GraphLookupContext, caller_id
    ):
        if target_name in ("<init>", "__init__", "constructor", "new", receiver_name):
            return None

        candidates = ctx.method_lookup.get(target_name, [])
        if not candidates:
            candidates = ctx.method_lookup.get(self._get_short_name(target_name), [])
        if not candidates:
            return None

        valid_candidates = [
            c for c in candidates if self._is_same_language(caller_id, c, ctx)
        ]

        if arg_count is not None:
            valid_candidates = [
                c
                for c in valid_candidates
                if ctx.node_lookup.get(c, {}).get("param_count") == arg_count
            ]

        if not valid_candidates:
            return None

        if caller_id:
            caller_class_id = ctx.parent_map.get(caller_id)
            if caller_class_id:
                for c_id in valid_candidates:
                    if ctx.parent_map.get(c_id) == caller_class_id:
                        return c_id

        return valid_candidates[0]

    def _resolve_func_call(
        self, caller_id, target_name, arg_count, ctx: GraphLookupContext
    ):
        class_candidates = ctx.name_to_id.get(target_name, [])
        if not class_candidates:
            class_candidates = ctx.name_to_id.get(self._get_short_name(target_name), [])

        for c_id in class_candidates:
            c_node = ctx.node_lookup.get(c_id, {})
            if c_node.get("type") in (
                "class",
                "abstractclass",
                "interface",
                "extclass",
            ) and self._is_same_language(caller_id, c_id, ctx):
                return c_id

        if caller_id and "@" in caller_id:
            module_id = caller_id.split("@")[0]
            mod_imports = self._module_imports_map.get(module_id, {})
            if target_name in mod_imports:
                return mod_imports[target_name]

        for lookup in (ctx.func_lookup, ctx.method_lookup):
            candidates = lookup.get(target_name, [])
            if not candidates:
                candidates = lookup.get(self._get_short_name(target_name), [])
            if candidates:
                valid_candidates = [
                    c for c in candidates if self._is_same_language(caller_id, c, ctx)
                ]
                if arg_count is not None:
                    for c_id in valid_candidates:
                        if (
                            ctx.node_lookup.get(c_id, {}).get("param_count")
                            == arg_count
                        ):
                            return c_id

                if valid_candidates:
                    return valid_candidates[0]

        return None

    def _resolve_attr(self, unresolved_target, ctx: GraphLookupContext, caller_id=None):
        _prefix, target_name, class_id = unresolved_target.split(":", 2)
        class_id = class_id if class_id != "None" else None

        if class_id and self._is_same_language(caller_id, class_id, ctx):
            resolved = ctx.class_attrs.get(class_id, {}).get(target_name)
            if resolved:
                return resolved

            for parent_class_id in ctx.implements_map.get(class_id, []):
                resolved = ctx.class_attrs.get(parent_class_id, {}).get(target_name)
                if resolved:
                    return resolved

        if target_name in ctx.attr_lookup:
            valid_candidates = [
                c
                for c in ctx.attr_lookup[target_name]
                if self._is_same_language(caller_id, c, ctx)
            ]
            if valid_candidates:
                return valid_candidates[0]

        short_name = self._get_short_name(target_name)
        if short_name in ctx.attr_lookup:
            valid_candidates = [
                c
                for c in ctx.attr_lookup[short_name]
                if self._is_same_language(caller_id, c, ctx)
            ]
            if valid_candidates:
                return valid_candidates[0]

        return None

    # ==========================================
    # IMPORT HANDLING
    # ==========================================
    def _handle_internal_import(
        self, imp, target_rel_path, export_registry, graph_builder
    ):
        target_exports = export_registry[target_rel_path]
        linked_specific_item = False
        source_module_id = imp["source_module_id"]

        for name in imp.get("names", []):
            if name in target_exports:
                target_id = target_exports[name]
                graph_builder.add_edge(source_module_id, target_id, "imports")
                self._resolution_map.setdefault(imp["node_id"], {})[name] = target_id
                self._module_imports_map.setdefault(source_module_id, {})[name] = (
                    target_id
                )
                linked_specific_item = True

        if not linked_specific_item:
            graph_builder.add_edge(source_module_id, target_rel_path, "imports")
            mod_name = imp.get("name")
            if mod_name:
                self._resolution_map.setdefault(imp["node_id"], {})[mod_name] = (
                    target_rel_path
                )
                self._module_imports_map.setdefault(source_module_id, {})[mod_name] = (
                    target_rel_path
                )

    def _handle_external_import(self, imp, graph_builder):
        lib_name = imp.get("normalized_source", imp["source"])
        mod_id = self._get_or_create_ext_module(lib_name, graph_builder)
        source_module_id = imp["source_module_id"]

        if imp.get("names"):
            for name in imp["names"]:
                item_id = self._get_or_create_ext_item(
                    lib_name, name, mod_id, graph_builder
                )
                graph_builder.add_edge(source_module_id, item_id, "imports")
                self._resolution_map.setdefault(imp["node_id"], {})[name] = item_id
                self._module_imports_map.setdefault(source_module_id, {})[name] = (
                    item_id
                )
        else:
            graph_builder.add_edge(source_module_id, mod_id, "imports")
            mod_name = imp.get("name")
            if mod_name:
                self._resolution_map.setdefault(imp["node_id"], {})[mod_name] = mod_id
                self._module_imports_map.setdefault(source_module_id, {})[mod_name] = (
                    mod_id
                )

    # ==========================================
    # EXTERNAL ITEMS & UTILITIES
    # ==========================================
    def _get_or_create_ext_module(self, lib_name, graph_builder):
        if lib_name in self._external_modules:
            return self._external_modules[lib_name]

        mod_id = f"ext_mod_{lib_name}"
        graph_builder.add_node(mod_id, "extmodule", name=lib_name, is_exported=False)
        self._external_modules[lib_name] = mod_id
        return mod_id

    def _get_or_create_ext_item(
        self, lib_name, item_name, parent_mod_id, graph_builder, node_type="extclass"
    ):
        key = (lib_name, item_name)
        if key in self._external_items:
            return self._external_items[key]

        item_id = f"ext_item_{lib_name}_{item_name}"
        graph_builder.add_node(item_id, node_type, name=item_name, is_exported=False)
        graph_builder.add_edge(parent_mod_id, item_id, "contains")
        self._external_items[key] = item_id
        return item_id

    def _find_method_in_class(
        self, class_id, method_name, arg_count, ctx: GraphLookupContext
    ):
        candidates = ctx.class_methods.get(class_id, {}).get(method_name, [])
        if not candidates:
            candidates = ctx.class_methods.get(class_id, {}).get(
                self._get_short_name(method_name), []
            )
        if not candidates:
            return None

        if arg_count is not None:
            for cand in candidates:
                if cand.get("param_count") == arg_count:
                    return cand["id"]
        return candidates[0]["id"]

    def _find_real_heritage_sources(
        self, import_source_id, child_id, ctx: GraphLookupContext, original_label
    ):
        """Resolve inheritance/implementation targets while preventing cross-language binds.

        Heritage lookup must stay language-local. If an import-based candidate points to
        a node from another language, we ignore it and continue searching for a same-language
        node with the requested heritage name.
        """
        child_node = ctx.node_lookup.get(child_id)
        if not child_node or "heritage" not in child_node:
            return []

        resolved: list[str] = []

        for rel_type, needed_name in child_node["heritage"]:
            if rel_type != original_label:
                continue

            # 1. Preferred path: reuse import resolution, but only if the target is
            # language-compatible with the child node.
            candidate_id = None
            if import_source_id in self._resolution_map:
                candidate_id = self._resolution_map[import_source_id].get(needed_name)

            if candidate_id and self._is_same_language(child_id, candidate_id, ctx):
                resolved.append(candidate_id)
                continue

            # 2. Fallback: search globally by full name and short name, but keep only
            # same-language structural nodes. This prevents accidental Java -> TS, etc.
            candidates = list(ctx.name_to_id.get(needed_name, []))

            short_name = self._get_short_name(needed_name)
            if short_name != needed_name:
                candidates.extend(ctx.name_to_id.get(short_name, []))

            for cand_id in candidates:
                cand_node = ctx.node_lookup.get(cand_id, {})
                if cand_node.get("type") not in (
                    "class",
                    "abstractclass",
                    "interface",
                    "extclass",
                ):
                    continue

                if not self._is_same_language(child_id, cand_id, ctx):
                    continue

                resolved.append(cand_id)
                break

        # preserve order, remove duplicates
        return list(dict.fromkeys(resolved))

    def _is_same_language(
        self, caller_id: str, target_id: str, ctx: GraphLookupContext
    ) -> bool:
        if not caller_id or not target_id:
            return True

        caller_node = ctx.node_lookup.get(caller_id)
        target_node = ctx.node_lookup.get(target_id)

        if not caller_node or not target_node:
            return True

        caller_lang = caller_node.get("language")
        target_lang = target_node.get("language")

        if (
            not caller_lang
            or not target_lang
            or caller_lang == "unknown"
            or target_lang == "unknown"
        ):
            return True

        return caller_lang == target_lang

    def _get_short_name(self, name: str) -> str:
        if not name:
            return name
        for sep in ("::", "."):
            if sep in name:
                return name.rsplit(sep, maxsplit=1)[-1]
        return name
