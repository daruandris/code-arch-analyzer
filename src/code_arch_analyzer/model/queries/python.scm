; -- Osztályok --
(class_definition
  name: (identifier) @decl.class.name) @decl.class

; -- Metódusok (osztályon belül) --
(class_definition
  body: (block
    (function_definition
      name: (identifier) @decl.method.name) @decl.method))

; -- Globális függvények (modul szinten) --
; (Ezt a Python kódban a parserben is szűrjük majd, hogy ne osztályban legyen)
(function_definition
  name: (identifier) @decl.function.name) @decl.function

; -- Attribútumok (Példány- és osztályváltozók) --
; Kifejezett értékadás: self.x = 1 vagy obj.y = 2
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