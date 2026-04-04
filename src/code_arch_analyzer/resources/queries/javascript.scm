; -- Osztályok, függvények, metódusok --
(class_declaration) @decl.class
(function_declaration) @decl.function
(method_definition) @decl.method

; -- Változóhoz rendelt függvény/osztály --
(variable_declarator 
  value: [(arrow_function) (function_expression)]) @decl.var_func
(variable_declarator 
  value: (class)) @decl.var_class

; -- Attribútumok (Osztály változók) --
(field_definition property: (property_identifier) @decl.attribute)


; Változó inicializálása a konstruktorban (pl. this.valami = ...)
(expression_statement
  (assignment_expression
    left: (member_expression
      object: (this)
      property: (property_identifier) @decl.attribute)
  )
)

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

; -- Példányosítás (new hívások) --
(new_expression
  constructor: [
    (identifier) @call.target
    (member_expression property: (property_identifier) @call.target)
  ]
) @call.new

; -- Hivatkozások (Attribútum használata) --
(member_expression 
  object: (this) 
  property: (property_identifier) @ref.attribute
)

; -- Modul szintű (globális) változók (let, const, var) --
(program
  (lexical_declaration
    (variable_declarator
      name: (identifier) @decl.global_attr
      value: (_)? @val)
  )
)

(program
  (variable_declaration
    (variable_declarator
      name: (identifier) @decl.global_attr
      value: (_)? @val)
  )
)

; -- Exportált modul szintű változók --
(export_statement
  declaration: (lexical_declaration
    (variable_declarator
      name: (identifier) @decl.global_attr
      value: (_)? @val)
  )
)

(export_statement
  declaration: (variable_declaration
    (variable_declarator
      name: (identifier) @decl.global_attr
      value: (_)? @val)
  )
)

; -- Sima azonosító hivatkozások (globális változók kereséséhez) --
(identifier) @ref.identifier