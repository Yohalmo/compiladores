import re
from typing import List, Tuple, NamedTuple


class Token(NamedTuple):
    """Estructura para representar un Token detectado."""
    type: str
    value: str
    line: int
    column: int


class LexicalError(NamedTuple):
    """Estructura para representar un error léxico detectado."""
    message: str
    char: str
    line: int
    column: int


class Lexer:
    """
    Analizador Léxico (Scanner).
    Transforma una cadena de código fuente en una lista de Tokens y Errores Léxicos.
    """

    TOKEN_SPECIFICATION = [
        # --- ELEMENTOS A IGNORAR / ESPACIOS ---
        ('NEWLINE',             r'\n'),
        ('SKIP',                r'[ \t\r]+'),
        ('COMMENT_SINGLE',      r'//[^\n]*'),
        ('COMMENT_MULTI',       r'/\*[\s\S]*?\*/'),
        ('UNCLOSED_COMMENT',    r'/\*[\s\S]*'),

        # --- LITERALES ---
        ('FLOAT_LITERAL',       r'\d+\.\d+'),
        ('INT_LITERAL',         r'\d+'),
        ('STRING_LITERAL',      r'"([^"\\\n]|\\.)*"'),
        ('UNTERMINATED_STRING', r'"([^"\\\n]|\\.)*'),

        # --- IDENTIFICADORES Y PALABRAS RESERVADAS ---
        ('ID',                  r'[a-zA-Z_][a-zA-Z0-9_]*'),

        # --- OPERADORES RELACIONALES Y ARITMÉTICOS ---
        ('OP_REL',              r'==|!=|<=|>='),
        ('OP_LT',               r'<'),
        ('OP_GT',               r'>'),
        ('OP_ASSIGN',           r'='),
        ('OP_PLUS',             r'\+'),
        ('OP_MINUS',            r'-'),
        ('OP_MULT',             r'\*'),
        ('OP_DIV',              r'/'),

        # --- DELIMITADORES ---
        ('DELIM_LPAREN',        r'\('),
        ('DELIM_RPAREN',        r'\)'),
        ('DELIM_LBRACE',        r'\{'),
        ('DELIM_RBRACE',        r'\}'),
        ('DELIM_COMMA',         r','),
        ('DELIM_SEMICOLON',     r';'),

        # --- COMODÍN DE ERROR ---
        ('MISMATCH',            r'.'),
    ]

    KEYWORD_MAP = {
        'int':    'PR_INT',
        'float':  'PR_FLOAT',
        'string': 'PR_STRING',
        'void':   'PR_VOID',
        'if':     'PR_IF',
        'else':   'PR_ELSE',
        'while':  'PR_WHILE',
        'for':    'PR_FOR',
        'return': 'PR_RETURN',
    }

    def __init__(self, code: str):
        self.code = code
        tok_regex = '|'.join(f'(?P<{pair[0]}>{pair[1]})' for pair in self.TOKEN_SPECIFICATION)
        self.regex = re.compile(tok_regex)

    def tokenize(self) -> Tuple[List[Token], List[LexicalError]]:
        tokens: List[Token] = []
        errors: List[LexicalError] = []

        line_num = 1
        line_start = 0

        for mo in self.regex.finditer(self.code):
            kind = mo.lastgroup
            value = mo.group()
            position = mo.start()
            col_num = position - line_start + 1

            if kind == 'NEWLINE':
                line_start = mo.end()
                line_num += 1
                continue

            elif kind == 'SKIP' or kind == 'COMMENT_SINGLE':
                continue

            elif kind == 'COMMENT_MULTI':
                newlines = value.count('\n')
                if newlines > 0:
                    line_num += newlines
                    line_start = position + value.rfind('\n') + 1
                continue

            elif kind == 'UNCLOSED_COMMENT':
                errors.append(LexicalError("Comentario multilínea sin cerrar", "/*", line_num, col_num))
                newlines = value.count('\n')
                if newlines > 0:
                    line_num += newlines
                    line_start = position + value.rfind('\n') + 1
                continue

            elif kind == 'UNTERMINATED_STRING':
                errors.append(LexicalError("Cadena de texto sin cerrar", value, line_num, col_num))
                continue

            elif kind == 'ID':
                token_type = self.KEYWORD_MAP.get(value, 'ID')
                tokens.append(Token(token_type, value, line_num, col_num))

            elif kind == 'MISMATCH':
                errors.append(LexicalError("Carácter no reconocido", value, line_num, col_num))

            else:
                tokens.append(Token(kind, value, line_num, col_num))

        return tokens, errors
