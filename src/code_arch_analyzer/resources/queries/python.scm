; -- Class --
(class_definition
  name: (identifier) @decl.class.name) @decl.class

; -- Methods and functions --
(function_definition
  name: (identifier) @decl.function.name) @decl.function

; -- Attribute --
(assignment
  left: (attribute
    attribute: (identifier) @decl.attribute.name) @decl.attribute)

; -- Import --
(import_statement) @import.stmt
(import_from_statement) @import.from_stmt

; -- Calls --
(call
  function: [
    (identifier) @call.target
    (attribute attribute: (identifier) @call.target)
  ]) @call.expr

(decorator
  [
    (identifier) @call.target
    (call function: (identifier) @call.target)
    (attribute attribute: (identifier) @call.target)
    (call function: (attribute attribute: (identifier) @call.target))
  ]) @call.decorator

; -- References --
(attribute
  object: (_) @ref.receiver
  attribute: (identifier) @ref.attribute) @ref.expr

; -- Global variables --
(module
  (expression_statement
    (assignment
      left: [
        (identifier) @decl.global_attr.name
        (type (identifier) @decl.global_attr.name)
      ]
      right: (_) @val
      (#not-type? @val "lambda")
    ) @decl.global_attr
  )
)

; -- basic identifiers for resolving references --
(identifier) @ref.identifier