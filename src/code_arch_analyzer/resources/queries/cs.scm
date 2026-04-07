; -- Module --
(namespace_declaration name: [(identifier) (qualified_name)] @decl.package)
(file_scoped_namespace_declaration name: [(identifier) (qualified_name)] @decl.package)

; -- Class --
(class_declaration) @decl.class
(struct_declaration) @decl.class
(record_declaration) @decl.class
(interface_declaration) @decl.interface
(delegate_declaration) @decl.class

; -- Method / local function --
(method_declaration) @decl.method
(constructor_declaration) @decl.constructor
(local_function_statement) @decl.method

; -- Attribute --
(field_declaration) @decl.attribute
(property_declaration) @decl.attribute
(event_declaration) @decl.attribute
(event_field_declaration) @decl.attribute
(enum_member_declaration) @decl.attribute

; -- Import --
(using_directive) @import.stmt

; -- Calls --
(invocation_expression
  function: [
    (identifier) @call.target
    (member_access_expression name: (identifier) @call.target)
  ]) @call.expr

(object_creation_expression type: (_) @call.target) @call.new

; -- References --
(member_access_expression name: (identifier) @ref.attribute) @ref.expr
(identifier) @ref.bare
