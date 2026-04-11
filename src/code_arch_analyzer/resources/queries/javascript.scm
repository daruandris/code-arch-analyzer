; -- Classes, functions, methods --
(class_declaration) @decl.class
(function_declaration) @decl.function
(method_definition) @decl.method

; -- Assigned functions / classes --
(variable_declarator
  value: [(arrow_function) (function_expression)]) @decl.var_func
(variable_declarator
  value: (class)) @decl.var_class

; -- Class attributes --
(field_definition property: (property_identifier) @decl.attribute)

; Constructor-created attributes
(expression_statement
  (assignment_expression
    left: (member_expression
      object: (this)
      property: (property_identifier) @decl.attribute)))

; -- Module level variables --
(variable_declarator
  name: (identifier) @decl.global_attr)

; -- Imports --
(import_statement) @import.stmt
(variable_declarator
  value: (call_expression function: (identifier) @req_f (#eq? @req_f "require"))) @import.require_var
(variable_declarator
  value: (member_expression object: (call_expression function: (identifier) @req_f (#eq? @req_f "require")))) @import.require_member
(expression_statement
  (assignment_expression
    right: (call_expression function: (identifier) @req_f (#eq? @req_f "require")))) @import.require_assign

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
