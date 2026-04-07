; -- Classes and functions --
(class_definition name: (identifier) @decl.class.name) @decl.class
(function_definition name: (identifier) @decl.function.name) @decl.function

; -- Attributes --
(assignment
  left: (attribute attribute: (identifier) @decl.attribute.name)) @decl.attribute

(assignment
  left: (identifier) @decl.global_attr.name) @decl.global_attr

; -- Imports --
(import_statement) @import.stmt
(import_from_statement) @import.from_stmt

; -- Calls and decorators --
(call function: (_) @call.target) @call.expr
(decorator) @call.decorator

; -- References --
(attribute object: (_) attribute: (identifier) @ref.expr)
(identifier) @ref.identifier
