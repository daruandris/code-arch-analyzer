from .path_resolver import PathResolver
from .lookup_context import GraphLookupContext
from code_arch_analyzer.model.constants import SUPPORTED_EXTENSIONS


class EdgeResolver:
    # ==========================================
    # INIT & MAIN PIPELINE
    # ==========================================

    def __init__(self, file_system):
        self._file_system = file_system
        self.supported_extensions = SUPPORTED_EXTENSIONS
        self._resolution_map = {}
        self._external_modules = {}
        self._external_items = {}
        self._path_resolver = PathResolver(self.supported_extensions, self._file_system)

    def resolve(
        self,
        pending_imports: list,
        export_registry: dict,
        graph_builder,
        project_root_path: str,
    ):
        """Main entry point for resolving all unresolved edges and imports."""
        for imp in pending_imports:
            target_rel_path = self._path_resolver.resolve(
                imp["dir_path"], imp["source"], project_root_path
            )
            if target_rel_path and target_rel_path in export_registry:
                self._handle_internal_import(
                    imp, target_rel_path, export_registry, graph_builder
                )
            else:
                self._handle_external_import(imp, graph_builder)

        self._resolve_dynamic_edges(graph_builder)

    # ==========================================
    # DYNAMIC EDGE RESOLUTION
    # ==========================================

    def _resolve_dynamic_edges(self, graph_builder):
        """
        Orchestrates the two-pass resolution of dynamic edges (inheritance, calls, references).
        """
        ctx = GraphLookupContext(graph_builder.iter_nodes(), graph_builder.iter_edges())
        import_node_ids = {
            n["id"] for n in graph_builder.iter_nodes() if n.get("type") == "import"
        }

        edges_to_delete = set()
        edges_to_add = set()

        self._process_inheritance_phase(
            graph_builder, ctx, import_node_ids, edges_to_delete
        )
        self._process_all_edges_phase(
            graph_builder, ctx, import_node_ids, edges_to_delete, edges_to_add
        )

        graph_builder.apply_edge_changes(list(edges_to_delete), list(edges_to_add))

    def _process_inheritance_phase(
        self, graph_builder, ctx, import_node_ids, edges_to_delete
    ):
        """Phase 1: Pre-resolves inheritance and interface implementations to update the lookup context."""
        for src, trg, label, _ in graph_builder.iter_edges():
            if label in ("implements", "inherits") and trg in import_node_ids:
                new_targets = self._find_real_heritage_sources(trg, src, ctx, label)
                if new_targets:
                    edges_to_delete.add((src, trg, label))
                    for new_trg in new_targets:
                        ctx.implements_map.setdefault(src, []).append(new_trg)

    def _process_all_edges_phase(
        self, graph_builder, ctx, import_node_ids, edges_to_delete, edges_to_add
    ):
        """Phase 2: Final resolution of all dynamic edges (calls, references, and remaining inheritances)."""
        for src, trg, label, weight in graph_builder.iter_edges():
            # A) Resolve inheritance/implements
            if label in ("implements", "inherits") and trg in import_node_ids:
                new_targets = self._find_real_heritage_sources(trg, src, ctx, label)
                if new_targets:
                    for new_trg in new_targets:
                        edges_to_add.add((src, new_trg, label, weight))
                continue

            # B) Resolve method/function calls
            elif label == "calls" and trg.startswith("UNRESOLVED_"):
                edges_to_delete.add((src, trg, label))
                resolved_target = self._resolve_call(trg, ctx, src)
                target = resolved_target if resolved_target else trg
                edges_to_add.add((src, target, "calls", weight))

            # C) Resolve attribute references
            elif label == "references" and trg.startswith("UNRESOLVED_ATTR"):
                edges_to_delete.add((src, trg, label))
                resolved_target = self._resolve_attr(trg, ctx, caller_id=src)
                target = resolved_target if resolved_target else trg
                edges_to_add.add((src, target, "references", weight))

            # D) Normal edges: Do nothing

    # ==========================================
    # CALL & REFERENCE RESOLUTION
    # ==========================================

    def _resolve_call(self, unresolved_target, ctx: GraphLookupContext, caller_id=None):
        parts = unresolved_target.split(":")
        call_type, target_name = parts[0], parts[1]
        receiver_id = parts[2] if len(parts) > 2 else None
        arg_count = int(parts[3]) if len(parts) > 3 and parts[3].isdigit() else None

        if call_type in ("UNRESOLVED_SUPER", "UNRESOLVED_THIS"):
            return self._resolve_self_or_super(receiver_id, target_name, arg_count, ctx)
        elif call_type == "UNRESOLVED_METHOD":
            return self._resolve_method_call(
                receiver_id, target_name, arg_count, ctx, caller_id
            )
        elif call_type == "UNRESOLVED_FUNC":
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
        """Resolves a method call by attempting multiple fallback strategies."""
        receiver_ids = self._get_receiver_candidates(receiver_name, caller_id, ctx)

        for receiver_id in receiver_ids:
            if not self._is_same_language(caller_id, receiver_id, ctx):
                continue

            resolved = self._resolve_by_receiver_type(
                receiver_id, receiver_name, target_name, arg_count, ctx
            )
            if resolved:
                return resolved

        # Fallback if resolving by receiver failed
        return self._resolve_method_fallback(
            receiver_name, target_name, arg_count, ctx, caller_id
        )

    def _get_receiver_candidates(
        self, receiver_name, caller_id, ctx: GraphLookupContext
    ) -> list:
        """Gathers potential receiver nodes based on imports, namespaces, or file extensions."""
        candidates = []

        # 1. Try to resolve receiver based on imports (handles aliases and modules)
        if caller_id and "@" in caller_id:
            module_id = caller_id.split("@")[0]
            for imp_node_id, resolved_names in self._resolution_map.items():
                if (
                    imp_node_id.startswith(f"{module_id}@")
                    and receiver_name in resolved_names
                ):
                    candidates.append(resolved_names[receiver_name])

        # 2. Check global namespace
        if not candidates:
            candidates = list(ctx.name_to_id.get(receiver_name, []))

        # 3. Fallback: Check with supported language extensions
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
        """Resolves the method based on the architectural type of the receiver (e.g., class vs module)."""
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
                if (
                    child
                    and child.get("name") == target_name
                    and child.get("type") in ("function", "method")
                ):
                    return child_id

        return None

    def _resolve_method_fallback(
        self, receiver_name, target_name, arg_count, ctx: GraphLookupContext, caller_id
    ):
        """Final fallback strategy if direct receiver analysis fails."""
        if target_name in ("<init>", "__init__", "constructor", "new", receiver_name):
            return None

        candidates = ctx.method_lookup.get(target_name, [])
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
            for c_id in valid_candidates:
                class_id = ctx.parent_map.get(c_id)
                if class_id and class_id in ctx.contains_map.get(caller_id, []):
                    return c_id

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

        for c_id in class_candidates:
            c_node = ctx.node_lookup.get(c_id, {})
            if c_node.get("type") in (
                "class",
                "abstractclass",
                "interface",
                "extclass",
            ) and self._is_same_language(caller_id, c_id, ctx):
                # If language matches, this is considered a class instantiation
                return c_id

        if caller_id and "@" in caller_id:
            module_id = caller_id.split("@")[0]
            for imp_node_id, resolved_names in self._resolution_map.items():
                if (
                    imp_node_id.startswith(f"{module_id}@")
                    and target_name in resolved_names
                ):
                    return resolved_names[target_name]

        for lookup in (ctx.func_lookup, ctx.method_lookup):
            candidates = lookup.get(target_name, [])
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
        parts = unresolved_target.split(":")
        target_name = parts[1]
        class_id = parts[2] if len(parts) > 2 and parts[2] != "None" else None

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

        return None

    # ==========================================
    # IMPORT HANDLING
    # ==========================================

    def _handle_internal_import(
        self, imp, target_rel_path, export_registry, graph_builder
    ):
        target_exports = export_registry[target_rel_path]
        linked_specific_item = False

        for name in imp.get("names", []):
            if name in target_exports:
                target_id = target_exports[name]
                graph_builder.add_edge(imp["source_module_id"], target_id, "imports")
                self._resolution_map.setdefault(imp["node_id"], {})[name] = target_id
                linked_specific_item = True

        if not linked_specific_item:
            graph_builder.add_edge(imp["source_module_id"], target_rel_path, "imports")
            mod_name = imp.get("name")
            if mod_name:
                self._resolution_map.setdefault(imp["node_id"], {})[mod_name] = (
                    target_rel_path
                )

    def _handle_external_import(self, imp, graph_builder):
        lib_name = imp["source"]
        mod_id = self._get_or_create_ext_module(lib_name, graph_builder)

        if imp.get("names"):
            for name in imp["names"]:
                item_id = self._get_or_create_ext_item(
                    lib_name, name, mod_id, graph_builder
                )
                graph_builder.add_edge(imp["source_module_id"], item_id, "imports")
                self._resolution_map.setdefault(imp["node_id"], {})[name] = item_id
        else:
            graph_builder.add_edge(imp["source_module_id"], mod_id, "imports")
            mod_name = imp.get("name")
            if mod_name:
                self._resolution_map.setdefault(imp["node_id"], {})[mod_name] = mod_id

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
            return None

        if arg_count is not None:
            for cand in candidates:
                if cand.get("param_count") == arg_count:
                    return cand["id"]
        return candidates[0]["id"]

    def _find_real_heritage_sources(
        self, import_source_id, child_id, ctx: GraphLookupContext, original_label
    ):
        child_node = ctx.node_lookup.get(child_id)
        if not child_node or "heritage" not in child_node:
            return []

        resolved = []
        if import_source_id in self._resolution_map:
            for rel_type, needed_name in child_node["heritage"]:
                if (
                    rel_type == original_label
                    and needed_name in self._resolution_map[import_source_id]
                ):
                    resolved.append(self._resolution_map[import_source_id][needed_name])
        return resolved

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
