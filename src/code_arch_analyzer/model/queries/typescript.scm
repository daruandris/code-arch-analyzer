; -- Alap JS Osztályok, függvények, metódusok --
(class_declaration) @decl.class
(function_declaration) @decl.function
(method_definition) @decl.method

; -- TypeScript specifikus deklarációk --
(abstract_class_declaration) @decl.abstract_class
(interface_declaration) @decl.interface
(type_alias_declaration) @decl.type_alias
(enum_declaration) @decl.enum

; -- Változóhoz rendelt függvény/osztály --
(variable_declarator 
  value: [(arrow_function) (function_expression)]) @decl.var_func
(variable_declarator 
  value: (class)) @decl.var_class

; -- ES6 Importok és Require --
(import_statement) @import.stmt

(variable_declarator
  value: (call_expression function: (identifier) @req_f (#eq? @req_f "require"))
) @import.require_var

; -- Hívások --
(call_expression
  function: [
    (identifier) @call.target
    (member_expression
      object: (_) @call.receiver
      property: (property_identifier) @call.target)
  ]
) @call.expr