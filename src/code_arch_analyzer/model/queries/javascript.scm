; -- Osztályok, függvények, metódusok --
(class_declaration) @decl.class
(function_declaration) @decl.function
(method_definition) @decl.method

; -- Változóhoz rendelt függvény/osztály (pl. const arrowFunc = () => {}) --
(variable_declarator 
  value: [(arrow_function) (function_expression)]) @decl.var_func
(variable_declarator 
  value: (class)) @decl.var_class

; -- ES6 Importok --
(import_statement) @import.stmt

; -- CommonJS Require importok --
(variable_declarator
  value: (call_expression function: (identifier) @req_f (#eq? @req_f "require"))
) @import.require_var

(variable_declarator
  value: (member_expression object: (call_expression function: (identifier) @req_f (#eq? @req_f "require")))
) @import.require_var

(expression_statement
  (assignment_expression
    right: (call_expression function: (identifier) @req_f (#eq? @req_f "require"))
  )
) @import.require_assign

(expression_statement
  (assignment_expression
    right: (member_expression object: (call_expression function: (identifier) @req_f (#eq? @req_f "require")))
  )
) @import.require_assign

; -- Hívások --
(call_expression
  function: [
    (identifier) @call.target
    (member_expression
      object: (_) @call.receiver
      property: (property_identifier) @call.target)
  ]
) @call.expr