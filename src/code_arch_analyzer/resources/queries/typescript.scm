; -- Alap JS Osztályok, függvények, metódusok, attribútumok --
(class_declaration) @decl.class
(function_declaration) @decl.function
(method_definition) @decl.method
(public_field_definition name: (property_identifier) @decl.attribute)

; -- TypeScript specifikus deklarációk --
(abstract_class_declaration) @decl.abstractclass
(interface_declaration) @decl.interface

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

; -- Hivatkozások --
(member_expression 
  object: (this) 
  property: (property_identifier) @ref.attribute
)