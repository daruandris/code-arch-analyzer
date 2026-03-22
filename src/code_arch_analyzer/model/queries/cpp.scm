; -- Osztályok és struktúrák --
(class_specifier) @decl.class
(struct_specifier) @decl.class

; -- Metódus DEKLARÁCIÓK (osztályon belül, pl. foo.hpp) --
(field_declaration
  declarator: (function_declarator)) @decl.method

; -- Metódus DEFINÍCIÓK (osztályon belüli inline, pl. test.cpp Vehicle metódusok) --
(field_declaration_list
  (function_definition) @decl.method)

; -- Metódus és Konstruktor DEFINÍCIÓK (osztályon kívül, pl. foo.cpp) --
(function_definition
  declarator: (function_declarator
    declarator: (qualified_identifier))) @decl.method

; -- Globális függvények (Minden egyéb) --
(function_definition
  declarator: (function_declarator
    declarator: (identifier))) @decl.function

; -- Attribútumok --
(field_declaration
  declarator: (field_identifier)) @decl.attribute

; -- Include-ok --
(preproc_include) @import.stmt

; -- Hívások --
(call_expression
  function: [
    (identifier) @call.target
    (field_expression field: (field_identifier) @call.target)
    (qualified_identifier name: (identifier) @call.target)
  ]) @call.expr

; -- Hivatkozások (attribútumok elérése explicit this-> kulcsszóval) --
(field_expression
  argument: (this)
  field: (field_identifier) @ref.attribute)

; -- Globális változók és mezők detektálása --
(declaration 
  declarator: [
    (identifier) @decl.attribute
    (init_declarator declarator: (identifier) @decl.attribute)
  ]) @decl.stmt

; -- C-stílusú mezőhivatkozások (p->x vagy obj.x) --
(field_expression
  argument: (_) @ref.receiver
  field: (field_identifier) @ref.attribute) @ref.expr

; -- Minden egyéb azonosító (lehet globális változó hivatkozás) --
(identifier) @ref.potential