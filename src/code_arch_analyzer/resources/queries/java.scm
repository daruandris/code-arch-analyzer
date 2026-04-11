; -- Class --
(class_declaration) @decl.class
(interface_declaration) @decl.interface
(annotation_type_declaration) @decl.interface
(record_declaration) @decl.class
(object_creation_expression (class_body)) @decl.anon_class

; -- Method--
(method_declaration) @decl.method
(constructor_declaration) @decl.constructor
(compact_constructor_declaration) @decl.constructor
(lambda_expression) @decl.lambda
(static_initializer) @decl.clinit

; -- Attribute --
(field_declaration
  declarator: (variable_declarator
    name: (identifier) @decl.attribute))

; -- Import and package --
(package_declaration) @decl.package
(import_declaration) @import.stmt

; -- Calls --
(method_invocation name: (identifier) @call.target) @call.expr
(object_creation_expression type: (_) @call.target) @call.new

; -- References --
(field_access field: (identifier) @ref.attribute) @ref.expr
(identifier) @ref.bare
