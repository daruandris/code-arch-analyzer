; -- Osztályok, Interfészek, Enumok és Recordok --
(class_declaration) @decl.class
(interface_declaration) @decl.interface
(annotation_type_declaration) @decl.interface
(enum_declaration) @decl.class
(record_declaration) @decl.class

; -- Anonim osztályok --
(object_creation_expression (class_body)) @decl.anon_class

; -- Metódusok és Konstruktorok --
(method_declaration) @decl.method
(constructor_declaration) @decl.constructor
(compact_constructor_declaration) @decl.constructor
(lambda_expression) @decl.lambda
(static_initializer) @decl.clinit

; -- Attribútumok --
(field_declaration
  declarator: (variable_declarator
    name: (identifier) @decl.attribute))

; -- Importok és Package --
(package_declaration) @decl.package
(import_declaration) @import.stmt

; -- Hívások --
(method_invocation name: (identifier) @call.target) @call.expr
(object_creation_expression type: (_) @call.target) @call.new

; -- Hivatkozások (Attribútumok) --
(field_access field: (identifier) @ref.attribute) @ref.expr
(identifier) @ref.bare