from code_arch_analyzer.model.parsers.base_parser import BaseParser


class JAVAParser(BaseParser):
    def __init__(self):
        super().__init__()

    def _identify_node(self, node):
        pass

    def _collect_nodes(self, cursor):
        pass

    def _collect_edges(self):
        pass

    def analyze_file(self, file_path, module_name):
        return {"nodes": [], "edges": []}
