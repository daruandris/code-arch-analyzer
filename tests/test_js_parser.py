import unittest
import os
import shutil
import tempfile
from src.code_arch_analyzer.analyzer.code_parser import CodeParser

FOO_JS_CONTENT = """
import { ExternalClass } from "./koala.js";

export class Foo {
  constructor() { this.name = "Foo"; }
  doSomething() { console.log("Foo.doSomething"); }
}

const legacyLib = require("old-school-lib");
export const barConstant = 42;
"""

TEST_JS_CONTENT = """
import { Foo, barConstant } from './foo.js';
import DefaultLib from 'some-external-lib';

class Vehicle extends Foo {
    constructor(wheels) {
        super();
        this.wheels = wheels;
    }

    startEngine() {
        function honk() { console.log("Beep"); }
        honk();
    }
}

class Garage {
    open() {
        const Tool = class { repair() {} };
        return new Tool();
    }
}

const arrowFunc = (a, b) => { return a + b; };
const expressionFunc = function(x) { return x * x; };
const maxSpeed = 200;

let myLib;
myLib = require("runtime-loaded-lib");
"""

class TestJSParserLogic(unittest.TestCase):
    def setUp(self):
        self.test_dir = tempfile.mkdtemp()
        with open(os.path.join(self.test_dir, "foo.js"), "w", encoding="utf-8") as f:
            f.write(FOO_JS_CONTENT)
            
        with open(os.path.join(self.test_dir, "test.js"), "w", encoding="utf-8") as f:
            f.write(TEST_JS_CONTENT)
        self.parser = CodeParser(self.test_dir)
        self.result = self.parser.analyze()
        self.nodes = {n['data']['id']: n['data'] for n in self.result['elements'] if 'source' not in n['data']}
        self.edges = [e['data'] for e in self.result['elements'] if 'source' in e['data']]

    def tearDown(self):
        shutil.rmtree(self.test_dir)

    def find_node_by_name(self, name):
        for nid, data in self.nodes.items():
            if data.get('label') == name:
                return data
        return None

    def find_edge(self, source_name, target_name, label):
        source = self.find_node_by_name(source_name)
        target = self.find_node_by_name(target_name)
        
        if not source or not target:
            return None

        for edge in self.edges:
            if edge['source'] == source['id'] and edge['target'] == target['id'] and edge['label'] == label:
                return edge
        return None

    # --- TESZTEK ---

    def test_basic_node_discovery(self):
        """Megtalálja-e az összes fontosabb JS konstrukciót?"""
        expected_nodes = [
            "Foo",
            "Vehicle",
            "Garage",
            "arrowFunc",
            "expressionFunc",
            "startEngine",
            "honk",
            "Tool"
        ]
        for name in expected_nodes:
            self.assertIsNotNone(self.find_node_by_name(name), f"Node '{name}' not found!")

    def test_containment_hierarchy(self):
        self.assertIsNotNone(self.find_edge("Vehicle", "startEngine", "CONTAINS"))
        self.assertIsNotNone(self.find_edge("startEngine", "honk", "CONTAINS"))
        tool_node = self.find_node_by_name("Tool")
        self.assertTrue(tool_node['id'].startswith("test.js"), "Tool ID should start with module name")

    def test_inheritance_and_rewiring(self):
        edge = self.find_edge("Foo", "Vehicle", "HERITAGE")
        self.assertIsNotNone(edge, "Heritage edge from Vehicle to Foo missing")
        source_id = edge['source']
        self.assertIn("foo.js", source_id, f"Heritage source should point to the definition in foo.js, but got: {source_id}")

    def test_imports_resolution(self):
        foo_node = self.find_node_by_name("Foo")
        found_import = False
        for edge in self.edges:
            if edge['target'] == foo_node['id'] and edge['label'] == "IMPORT":
                if "test.js" in edge['source']:
                    found_import = True
                    break
        
        self.assertTrue(found_import, "Import edge from test.js to Foo class missing")

    def test_external_dependencies(self):
        ext_lib_node = self.find_node_by_name("some-external-lib")
        self.assertIsNotNone(ext_lib_node, "External lib node missing")
        self.assertEqual(ext_lib_node['type'], "external_module")
        old_school_node = self.find_node_by_name("old-school-lib")
        self.assertIsNotNone(old_school_node, "Required external lib node missing")

    def test_parser_robustness(self):
        resolved_path = self.parser._resolve_file_path(self.test_dir, "./foo")
        self.assertEqual(resolved_path, "foo.js")

if __name__ == '__main__':
    unittest.main()