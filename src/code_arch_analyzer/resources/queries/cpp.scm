; -- Class --
(class_specifier body: (_)) @decl.class
(struct_specifier body: (_)) @decl.class

; -- Methods --
(field_declaration
  declarator: (function_declarator)) @decl.method

(field_declaration_list
  (function_definition) @decl.method)

(function_definition
  declarator: (function_declarator
    declarator: (qualified_identifier))) @decl.method

; -- Functions --
(function_definition
  declarator: (function_declarator
    declarator: (identifier))) @decl.function

; -- Attributes --
(field_declaration
  declarator: (field_identifier)) @decl.attribute

; -- Includes --
(preproc_include) @import.stmt

; -- Calls --
(call_expression
  function: [
    (identifier) @call.target
    (field_expression field: (field_identifier) @call.target)
    (qualified_identifier) @call.target
  ]) @call.expr

; -- References --
(field_expression
  argument: (this)
  field: (field_identifier) @ref.attribute)

(field_expression
  argument: (_) @ref.receiver
  field: (field_identifier) @ref.attribute) @ref.expr

(field_initializer
  (field_identifier) @ref.attribute) @ref.init

; -- Global variables --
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

; -- Basic identifierr for resolving references --
(identifier) @ref.identifier