; Automatic indentation: indent the contents of these nodes and
; outdent on the closing token.
[
  (compound_statement)
  (switch_statement)
  (case_clause)
  (default_clause)
  (enum_declaration)
  (array_initializer)
  (argument_list)
  (parameter_list)
] @indent

[
  "}"
  ")"
  "]"
] @end
