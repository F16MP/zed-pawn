; Base highlight rules for Pawn.
;
; scripts/build_highlights.py appends the generated game-API rules
; (libraries/*.json) after this file to produce languages/pawn/highlights.scm.
; Zed applies the last matching pattern, so later rules override earlier ones.

; ── Generic fallbacks ────────────────────────────────────────────────
(identifier) @variable

((identifier) @constant
  (#match? @constant "^[A-Z][A-Z0-9_]+$"))

; ── Comments and literals ────────────────────────────────────────────
(comment) @comment
(string_literal) @string
(char_literal) @string
(escape_sequence) @string.escape
(number_literal) @number
(system_lib_string) @string.special

; ── Preprocessor ─────────────────────────────────────────────────────
(preproc_keyword) @preproc
(preproc_define name: (identifier) @constant)

; ── Keywords ─────────────────────────────────────────────────────────
[
  "new" "static" "stock" "const" "public" "forward" "native" "enum"
] @keyword

[
  "if" "else" "switch" "case" "default"
  "for" "while" "do"
  "return" "break" "continue" "goto"
  "exit" "sleep" "assert"
] @keyword

["sizeof" "tagof" "defined"] @keyword

; ── Operators and punctuation ───────────────────────────────────────
[
  "=" "+=" "-=" "*=" "/=" "%=" "&=" "|=" "^=" "<<=" ">>="
  "+" "-" "*" "/" "%" "++" "--"
  "==" "!=" "<" "<=" ">" ">="
  "&&" "||" "!" "~" "&" "|" "^" "<<" ">>" "?" ".." "..."
] @operator

["(" ")" "[" "]" "{" "}"] @punctuation.bracket
[";" "," ":"] @punctuation.delimiter

; ── Declarations ─────────────────────────────────────────────────────
(function_declaration name: (identifier) @function)
(function_declaration return_tag: (identifier) @type)
(parameter name: (identifier) @variable.parameter)
(parameter tag: (identifier) @type)
(declarator tag: (identifier) @type)
(declarator name: (identifier) @variable)
(enum_declaration name: (identifier) @type)
(enum_member tag: (identifier) @type)
(enum_member name: (identifier) @constant)
(label_statement label: (identifier) @label)
(goto_statement label: (identifier) @label)

; ── Calls ────────────────────────────────────────────────────────────
(call_expression function: (identifier) @function.call)

; ── Tag overrides inside expressions: Float:0, bool:flag ─────────────
(tag_cast_expression tag: (identifier) @type)
