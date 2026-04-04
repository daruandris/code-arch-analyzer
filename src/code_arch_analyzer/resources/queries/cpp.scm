; -- Osztályok és struktúrák --
(class_specifier body: (_)) @decl.class
(struct_specifier body: (_)) @decl.class

; -- Metódus DEKLARÁCIÓK (osztályon belül) --
(field_declaration
  declarator: (function_declarator)) @decl.method

; -- Metódus DEFINÍCIÓK (osztályon belüli inlinek) --
(field_declaration_list
  (function_definition) @decl.method)

; -- Metódus és Konstruktor DEFINÍCIÓK (osztályon kívül) --
(function_definition
  declarator: (function_declarator
    declarator: (qualified_identifier))) @decl.method

; -- Globális függvények --
(function_definition
  declarator: (function_declarator
    declarator: (identifier))) @decl.function

; -- Attribútumok --
(field_declaration
  declarator: (field_identifier)) @decl.attribute

; -- Include-ok --
(preproc_include) @import.stmt

; -- Hívások --
(call_expression
  function: [
    (identifier) @call.target
    (field_expression field: (field_identifier) @call.target)
    (qualified_identifier) @call.target
  ]) @call.expr

; -- Hivatkozások --
(field_expression
  argument: (this)
  field: (field_identifier) @ref.attribute)

(field_expression
  argument: (_) @ref.receiver
  field: (field_identifier) @ref.attribute) @ref.expr

(field_initializer
  (field_identifier) @ref.attribute) @ref.init

; -- Globális és Névtér szintű változók --
(translation_unit
  (declaration
    declarator: [
      (identifier) @decl.global_attr
      (init_declarator declarator: (identifier) @decl.global_attr)
    ]
  )
)

(namespace_definition
  body: (declaration_list
    (declaration
      declarator: [
        (identifier) @decl.global_attr
        (init_declarator declarator: (identifier) @decl.global_attr)
      ]
    )
  )
)

; -- Sima azonosítók (hivatkozások feloldásához) --
(identifier) @ref.identifier