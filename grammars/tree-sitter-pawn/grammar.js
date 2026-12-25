/**
 * Tree-sitter grammar for Pawn (SA-MP / open.mp dialect).
 *
 * Purpose: accurate structure for highlighting, outline symbols and
 * indentation in Zed. Preprocessor lines are treated as raw text so macro
 * bodies and #if expressions can never break parsing of the code around them.
 *
 * Layout of this file:
 *   1. precedence table and helpers
 *   2. top level: directives, enums, functions, variables
 *   3. statements
 *   4. expressions
 *   5. literals and lexical rules
 *
 * After editing, run `npx tree-sitter generate` and commit src/ as well:
 * Zed compiles the generated parser from the repository, not from grammar.js.
 */

const PREC = {
  ternary: 1,
  assign: 2,
  logical_or: 3,
  logical_and: 4,
  bit_or: 5,
  bit_xor: 6,
  bit_and: 7,
  equality: 8,
  relational: 9,
  shift: 10,
  additive: 11,
  multiplicative: 12,
  unary: 13,
  postfix: 14,
  call: 15,
};

const commaSep1 = (rule) => seq(rule, repeat(seq(',', rule)));
const commaSep = (rule) => optional(commaSep1(rule));

module.exports = grammar({
  name: 'pawn',

  word: ($) => $.identifier,

  extras: ($) => [/\s/, $.comment],

  rules: {
    source_file: ($) => repeat($._top_level),

    _top_level: ($) =>
      choice(
        $.preproc_include,
        $.preproc_define,
        $.preproc_directive,
        $.enum_declaration,
        $.function_declaration,
        $.variable_declaration,
        ';',
      ),

    _statement: ($) =>
      choice(
        $.compound_statement,
        $.variable_declaration,
        $.expression_statement,
        $.if_statement,
        $.while_statement,
        $.do_while_statement,
        $.for_statement,
        $.switch_statement,
        $.return_statement,
        $.break_statement,
        $.continue_statement,
        $.goto_statement,
        $.label_statement,
        $.special_statement,
        $.preproc_define,
        $.preproc_directive,
        ';',
      ),

    // ── Preprocessor ──────────────────────────────────────────────────
    // #include takes a path. #define takes a name; the rest of the line is
    // kept as raw text. Other directives (#if, #pragma, #emit ...) keep
    // their arguments as raw text too.
    preproc_include: ($) =>
      seq(
        alias(token(prec(2, choice('#include', '#tryinclude'))), $.preproc_keyword),
        field('path', choice($.string_literal, $.system_lib_string)),
      ),

    system_lib_string: (_) => token(seq('<', /[^>\n]+/, '>')),

    preproc_define: ($) =>
      seq(
        alias(token(prec(2, '#define')), $.preproc_keyword),
        field('name', $.identifier),
        optional(alias(token.immediate(/([^\\\n]|\\(.|\r?\n))+/), $.preproc_arg)),
      ),

    preproc_directive: ($) =>
      seq(
        alias(token(/#[a-z]+/), $.preproc_keyword),
        optional(alias(token.immediate(/([^\\\n]|\\(.|\r?\n))+/), $.preproc_arg)),
      ),

    // ── Declarations ──────────────────────────────────────────────────
    _storage_class: (_) =>
      choice('new', 'static', 'stock', 'const', 'public', 'forward', 'native'),

    _storage_list: ($) => repeat1($._storage_class),

    variable_declaration: ($) => seq($._variable_declaration_head, ';'),

    _variable_declaration_head: ($) =>
      seq($._storage_list, commaSep1($.declarator)),

    declarator: ($) =>
      seq(
        optional(seq(field('tag', $.identifier), ':')),
        field('name', $.identifier),
        repeat($.array_dimension),
        optional(seq('=', field('value', choice($._expression, $.array_initializer)))),
      ),

    function_declaration: ($) =>
      seq(
        optional($._storage_list),
        optional(seq(field('return_tag', $.identifier), ':')),
        field('name', $.identifier),
        field('parameters', $.parameter_list),
        optional(seq('=', field('alias', $.identifier))),
        choice($.compound_statement, ';'),
      ),

    parameter_list: ($) => seq('(', commaSep($.parameter), ')'),

    parameter: ($) =>
      seq(
        repeat('const'),
        optional(seq(field('tag', $.identifier), ':')),
        optional('&'),
        choice(field('name', $.identifier), '...'),
        repeat($.array_dimension),
        optional(seq('=', field('default', $._expression))),
      ),

    array_dimension: ($) => seq('[', optional($._expression), ']'),

    array_initializer: ($) =>
      seq('{', commaSep(choice($._expression, $.array_initializer)), optional(','), '}'),

    enum_declaration: ($) =>
      seq(
        'enum',
        optional(field('name', $.identifier)),
        '{',
        commaSep($.enum_member),
        optional(','),
        '}',
      ),

    enum_member: ($) =>
      seq(
        optional(seq(field('tag', $.identifier), ':')),
        field('name', $.identifier),
        repeat($.array_dimension),
        optional(seq('=', field('value', $._expression))),
      ),

    // ── Statements ────────────────────────────────────────────────────
    compound_statement: ($) => seq('{', repeat($._statement), '}'),

    expression_statement: ($) => seq($._expression, ';'),

    if_statement: ($) =>
      prec.right(
        seq(
          'if', '(', field('condition', $._expression), ')',
          field('consequence', $._statement),
          optional(seq('else', field('alternative', $._statement))),
        ),
      ),

    while_statement: ($) =>
      seq('while', '(', field('condition', $._expression), ')', field('body', $._statement)),

    do_while_statement: ($) =>
      seq(
        'do', field('body', $._statement),
        'while', '(', field('condition', $._expression), ')', ';',
      ),

    for_statement: ($) =>
      seq(
        'for', '(',
        optional(choice($._variable_declaration_head, commaSep1($._expression))),
        ';',
        optional(field('condition', $._expression)),
        ';',
        commaSep($._expression),
        ')',
        field('body', $._statement),
      ),

    switch_statement: ($) =>
      seq(
        'switch', '(', field('value', $._expression), ')',
        '{',
        repeat(choice($.case_clause, $.default_clause)),
        '}',
      ),

    case_clause: ($) => seq('case', commaSep1($.case_range), ':', repeat($._statement)),

    case_range: ($) => seq($._expression, optional(seq('..', $._expression))),

    default_clause: ($) => seq('default', ':', repeat($._statement)),

    return_statement: ($) => seq('return', optional($._expression), ';'),

    break_statement: (_) => seq('break', ';'),

    continue_statement: (_) => seq('continue', ';'),

    goto_statement: ($) => seq('goto', field('label', $.identifier), ';'),

    label_statement: ($) => seq(field('label', $.identifier), ':', $._statement),

    // exit; sleep <n>; assert <expr>;
    special_statement: ($) =>
      seq(choice('exit', 'sleep', 'assert'), optional($._expression), ';'),

    // ── Expressions ───────────────────────────────────────────────────
    _expression: ($) =>
      choice(
        $.tag_cast_expression,
        $.assignment_expression,
        $.ternary_expression,
        $.binary_expression,
        $.unary_expression,
        $.postfix_expression,
        $.call_expression,
        $.subscript_expression,
        $._primary_expression,
      ),

    _primary_expression: ($) =>
      choice(
        // Higher than the tag-cast rule, so `c ? a : b` keeps its ternary meaning.
        prec(16, $.identifier),
        $.number_literal,
        $.string_literal,
        $.char_literal,
        $.parenthesized_expression,
        $.special_operator,
      ),

    parenthesized_expression: ($) => seq('(', $._expression, ')'),

    // Tag override: Float:0, Float:GetPlayerTotal(), bool:flag.
    tag_cast_expression: ($) =>
      prec(PREC.unary, seq(field('tag', $.identifier), ':', field('value', $._expression))),

    special_operator: ($) =>
      seq(
        choice('sizeof', 'tagof', 'defined'),
        choice(seq('(', $._expression, ')'), $.identifier),
      ),

    assignment_expression: ($) =>
      prec.right(
        PREC.assign,
        seq(
          field('left', $._expression),
          field('operator', choice('=', '+=', '-=', '*=', '/=', '%=', '&=', '|=', '^=', '<<=', '>>=')),
          field('right', $._expression),
        ),
      ),

    ternary_expression: ($) =>
      prec.right(
        PREC.ternary,
        seq(
          field('condition', $._expression), '?',
          field('consequence', $._expression), ':',
          field('alternative', $._expression),
        ),
      ),

    binary_expression: ($) => {
      const table = [
        [PREC.logical_or, '||'],
        [PREC.logical_and, '&&'],
        [PREC.bit_or, '|'],
        [PREC.bit_xor, '^'],
        [PREC.bit_and, '&'],
        [PREC.equality, choice('==', '!=')],
        [PREC.relational, choice('<', '<=', '>', '>=')],
        [PREC.shift, choice('<<', '>>')],
        [PREC.additive, choice('+', '-')],
        [PREC.multiplicative, choice('*', '/', '%')],
      ];
      return choice(
        ...table.map(([p, op]) =>
          prec.left(
            p,
            seq(field('left', $._expression), field('operator', op), field('right', $._expression)),
          ),
        ),
      );
    },

    unary_expression: ($) =>
      prec(
        PREC.unary,
        seq(
          field('operator', choice('!', '~', '-', '+', '++', '--')),
          field('argument', $._expression),
        ),
      ),

    postfix_expression: ($) =>
      prec.left(
        PREC.postfix,
        seq(field('argument', $._expression), field('operator', choice('++', '--'))),
      ),

    call_expression: ($) =>
      prec(PREC.call, seq(field('function', $.identifier), field('arguments', $.argument_list))),

    argument_list: ($) => seq('(', commaSep($._expression), ')'),

    subscript_expression: ($) =>
      prec.left(
        PREC.postfix,
        seq(field('argument', $._expression), '[', field('index', $._expression), ']'),
      ),

    // ── Literals and lexical rules ────────────────────────────────────
    identifier: (_) => /[A-Za-z_@][A-Za-z0-9_@]*/,

    number_literal: (_) =>
      token(
        choice(
          /0[xX][0-9a-fA-F_]+/,
          /0[bB][01_]+/,
          /\d[\d_]*\.\d+([eE][+-]?\d+)?/,
          /\d[\d_]*/,
        ),
      ),

    string_literal: ($) =>
      seq('"', repeat(choice($.escape_sequence, $._string_content)), '"'),

    _string_content: (_) => token.immediate(prec(1, /[^"\\\n]+/)),

    escape_sequence: (_) => token.immediate(seq('\\', /./)),

    char_literal: (_) => token(seq("'", repeat(choice(/[^'\\\n]/, /\\./)), "'")),

    comment: (_) =>
      token(
        choice(
          seq('//', /[^\n]*/),
          seq('/*', /[^*]*\*+([^/*][^*]*\*+)*/, '/'),
        ),
      ),
  },
});
