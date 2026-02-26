(call_expression
  function: [
    (identifier) @call.target
    
    (member_expression
      object: (_) @call.receiver
      property: (property_identifier) @call.target)
  ]
) @call.expr