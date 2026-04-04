; -- Osztályok --
(class_definition
  name: (identifier) @decl.class.name) @decl.class

; -- Függvények és Metódusok --
(function_definition
  name: (identifier) @decl.function.name) @decl.function

; -- Attribútumok (Példány- és osztályváltozók) --
(assignment
  left: (attribute
    attribute: (identifier) @decl.attribute.name) @decl.attribute)

; -- Importok --
(import_statement) @import.stmt
(import_from_statement) @import.from_stmt

; -- Hívások (Függvény és metódushívások) --
(call
  function: [
    (identifier) @call.target
    (attribute attribute: (identifier) @call.target)
  ]) @call.expr

; -- Dekorátorok hívásként --
(decorator
  [
    (identifier) @call.target
    (call function: (identifier) @call.target)
    (attribute attribute: (identifier) @call.target)
    (call function: (attribute attribute: (identifier) @call.target))
  ]) @call.decorator

; -- Hivatkozások (Attribútumok olvasása) --
(attribute
  object: (_) @ref.receiver
  attribute: (identifier) @ref.attribute) @ref.expr

; -- Globális (modul-szintű) változók --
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

; -- Sima azonosítók (hivatkozások feloldásához) --
(identifier) @ref.identifier