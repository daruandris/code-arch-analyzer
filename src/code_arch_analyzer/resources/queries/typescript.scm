; -- Classes, interfaces, functions --
(class_declaration) @decl.class
(abstract_class_declaration) @decl.abstractclass
(interface_declaration) @decl.interface
(function_declaration) @decl.function
(method_definition) @decl.method
(method_signature) @decl.method
(abstract_method_signature) @decl.method

; -- Assigned functions / classes --
(variable_declarator
  value: [(arrow_function) (function_expression)]) @decl.var_func
(variable_declarator
  value: (class)) @decl.var_class

; -- Attributes --
(public_field_definition name: (property_identifier) @decl.attribute)
(property_signature name: (property_identifier) @decl.attribute)
(required_parameter (accessibility_modifier) (identifier) @decl.attribute)
(variable_declarator name: (identifier) @decl.global_attr)

(expression_statement
  (assignment_expression
    left: (member_expression
      object: (this)
      property: (property_identifier) @decl.attribute)))

; -- Imports --
(import_statement) @import.stmt

; -- Calls --
(call_expression
  function: (identifier) @call.target) @call.expr
(call_expression
  function: (member_expression
    object: (_) @call.receiver
    property: (property_identifier) @call.target)) @call.expr
(new_expression
  constructor: [(identifier) @call.target (member_expression property: (property_identifier) @call.target)]) @call.new

; -- References --
(member_expression
  object: (this)
  property: (property_identifier) @ref.attribute)
(identifier) @ref.identifier
