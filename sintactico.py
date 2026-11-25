from typing import List, Optional, Tuple
from lexer import Token


class ParseError:
    def __init__(self, message: str, line: int, column: int):
        self.message = message
        self.line = line
        self.column = column

    def __str__(self):
        return f"[ERROR SINTÁCTICO] {self.message} en Posición: [Línea {self.line}, Col {self.column}]"


class ASTNode:
    def __init__(self, kind: str, value: Optional[str] = None, line: int = 0, column: int = 0,
                 children: Optional[List['ASTNode']] = None):
        self.kind = kind
        self.value = value
        self.line = line
        self.column = column
        self.children: List['ASTNode'] = children if children is not None else []
        self.type: Optional[str] = None  # Decorado por el Analizador Semántico

    def add_child(self, node: Optional['ASTNode']):
        if node is not None:
            self.children.append(node)

    def format_tree(self, prefix: str = "", is_last: bool = True, is_root: bool = True, show_types: bool = False) -> str:
        label = self.kind
        if self.value is not None:
            label += f": {self.value}"
        if show_types and self.type:
            label += f" [{self.type}]"

        if is_root:
            result = label + "\n"
            child_prefix = ""
        else:
            connector = "└── " if is_last else "├── "
            result = prefix + connector + label + "\n"
            child_prefix = prefix + ("    " if is_last else "│   ")

        for i, child in enumerate(self.children):
            last = (i == len(self.children) - 1)
            result += child.format_tree(child_prefix, last, is_root=False, show_types=show_types)
        return result


class Parser:
    TYPE_TOKENS = {'PR_INT', 'PR_FLOAT', 'PR_STRING', 'PR_VOID'}
    SYNC_TOKENS = {'DELIM_SEMICOLON', 'DELIM_RBRACE', 'PR_INT', 'PR_FLOAT', 'PR_STRING',
                   'PR_VOID', 'PR_IF', 'PR_WHILE', 'PR_FOR', 'PR_RETURN'}

    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos = 0
        self.errors: List[ParseError] = []

    def current(self) -> Optional[Token]:
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return None

    def peek(self, offset: int = 1) -> Optional[Token]:
        idx = self.pos + offset
        if idx < len(self.tokens):
            return self.tokens[idx]
        return None

    def check(self, *types: str) -> bool:
        tok = self.current()
        return tok is not None and tok.type in types

    def advance(self) -> Optional[Token]:
        tok = self.current()
        if tok is not None:
            self.pos += 1
        return tok

    def expect(self, token_type: str, expected_desc: str) -> Optional[Token]:
        tok = self.current()
        if tok is not None and tok.type == token_type:
            return self.advance()
        if tok is not None:
            self.errors.append(ParseError(
                f"Se esperaba {expected_desc} pero se encontró '{tok.value}'",
                tok.line, tok.column
            ))
        else:
            last_line = self.tokens[-1].line if self.tokens else 1
            last_col = self.tokens[-1].column if self.tokens else 1
            self.errors.append(ParseError(
                f"Se esperaba {expected_desc} pero se encontró fin de archivo",
                last_line, last_col
            ))
        return None

    def synchronize(self):
        while self.current() is not None:
            tok = self.current()
            if tok.type == 'DELIM_SEMICOLON':
                self.advance()
                return
            if tok.type in self.SYNC_TOKENS:
                return
            self.advance()

    def parse(self) -> Tuple[ASTNode, List[ParseError]]:
        program = ASTNode("Programa", line=1, column=1)
        while self.current() is not None:
            tok = self.current()
            if tok.type == 'PR_ELSE':
                self.errors.append(ParseError("'else' sin 'if' correspondiente", tok.line, tok.column))
                self.advance()
                if self.current() is not None:
                    self.parse_statement()
                continue

            item = self.parse_top_level()
            if item is not None:
                program.add_child(item)
        return program, self.errors

    def parse_top_level(self) -> Optional[ASTNode]:
        if self.check(*self.TYPE_TOKENS):
            p1 = self.peek(1)
            p2 = self.peek(2)
            if p1 and p1.type == 'ID' and p2 and p2.type == 'DELIM_LPAREN':
                return self.parse_function()
            return self.parse_var_declaration()
        return self.parse_statement()

    def parse_function(self) -> ASTNode:
        type_tok = self.advance()
        name_tok = self.expect('ID', "un identificador de función")
        func_name = name_tok.value if name_tok else "<error>"
        node = ASTNode("Funcion", value=func_name, line=type_tok.line, column=type_tok.column)
        node.add_child(ASTNode("TipoRetorno", value=type_tok.value, line=type_tok.line, column=type_tok.column))

        params_node = ASTNode("Parametros", line=type_tok.line, column=type_tok.column)
        self.expect('DELIM_LPAREN', "'('")
        if not self.check('DELIM_RPAREN') and self.current() is not None:
            while True:
                if self.check(*self.TYPE_TOKENS):
                    p_type = self.advance()
                    p_name = self.expect('ID', "nombre de parámetro")
                    p_node = ASTNode("Parametro", value=p_name.value if p_name else "<error>",
                                     line=p_type.line, column=p_type.column)
                    p_node.add_child(ASTNode("Tipo", value=p_type.value, line=p_type.line, column=p_type.column))
                    params_node.add_child(p_node)
                else:
                    tok = self.current()
                    self.errors.append(ParseError(
                        f"Se esperaba tipo de parámetro pero se encontró '{tok.value}'", tok.line, tok.column
                    ))
                    break

                if self.check('DELIM_COMMA'):
                    self.advance()
                else:
                    break
        self.expect('DELIM_RPAREN', "')'")
        node.add_child(params_node)

        body = self.parse_block()
        node.add_child(body)
        return node

    def parse_var_declaration(self, consume_semicolon: bool = True) -> ASTNode:
        type_tok = self.advance()
        decl_node = ASTNode("Declaracion", value=type_tok.value, line=type_tok.line, column=type_tok.column)

        while True:
            id_tok = self.expect('ID', "un identificador")
            if id_tok is None:
                self.synchronize()
                return decl_node

            var_node = ASTNode("Variable", value=id_tok.value, line=id_tok.line, column=id_tok.column)
            if self.check('OP_ASSIGN'):
                self.advance()
                expr = self.parse_expression()
                var_node.add_child(expr)
            decl_node.add_child(var_node)

            if self.check('DELIM_COMMA'):
                self.advance()
            else:
                break

        if consume_semicolon:
            if self.expect('DELIM_SEMICOLON', "';'") is None:
                self.synchronize()
        return decl_node

    def parse_block(self) -> ASTNode:
        lbrace = self.expect('DELIM_LBRACE', "'{'")
        line = lbrace.line if lbrace else (self.current().line if self.current() else 1)
        col = lbrace.column if lbrace else (self.current().column if self.current() else 1)
        block_node = ASTNode("Bloque", line=line, column=col)

        if lbrace is None:
            self.synchronize()
            return block_node

        while self.current() is not None and not self.check('DELIM_RBRACE'):
            tok = self.current()
            if tok.type == 'PR_ELSE':
                self.errors.append(ParseError("'else' sin 'if' correspondiente", tok.line, tok.column))
                self.advance()
                if self.current() is not None and not self.check('DELIM_RBRACE'):
                    self.parse_statement()
                continue

            stmt = self.parse_statement()
            if stmt is not None:
                block_node.add_child(stmt)

        self.expect('DELIM_RBRACE', "'}'")
        return block_node

    def parse_statement(self) -> Optional[ASTNode]:
        tok = self.current()
        if tok is None:
            return None

        if tok.type in self.TYPE_TOKENS:
            return self.parse_var_declaration()

        if tok.type == 'PR_IF':
            return self.parse_if()

        if tok.type == 'PR_WHILE':
            return self.parse_while()

        if tok.type == 'PR_FOR':
            return self.parse_for()

        if tok.type == 'PR_RETURN':
            return self.parse_return()

        if tok.type == 'DELIM_LBRACE':
            return self.parse_block()

        if tok.type == 'DELIM_SEMICOLON':
            self.advance()
            return ASTNode("SentenciaVacia", line=tok.line, column=tok.column)

        expr = self.parse_expression()
        stmt_node = ASTNode("SentenciaExpresion", line=tok.line, column=tok.column, children=[expr])
        if self.expect('DELIM_SEMICOLON', "';'") is None:
            self.synchronize()
        return stmt_node

    def parse_if(self) -> ASTNode:
        if_tok = self.advance()
        node = ASTNode("If", line=if_tok.line, column=if_tok.column)
        self.expect('DELIM_LPAREN', "'('")
        cond = self.parse_expression()
        self.expect('DELIM_RPAREN', "')'")
        node.add_child(cond)

        then_stmt = self.parse_statement()
        node.add_child(then_stmt)

        if self.check('PR_ELSE'):
            self.advance()
            else_stmt = self.parse_statement()
            node.add_child(else_stmt)
        return node

    def parse_while(self) -> ASTNode:
        while_tok = self.advance()
        node = ASTNode("While", line=while_tok.line, column=while_tok.column)
        self.expect('DELIM_LPAREN', "'('")
        cond = self.parse_expression()
        self.expect('DELIM_RPAREN', "')'")
        node.add_child(cond)
        body = self.parse_statement()
        node.add_child(body)
        return node

    def parse_for(self) -> ASTNode:
        for_tok = self.advance()
        node = ASTNode("For", line=for_tok.line, column=for_tok.column)
        self.expect('DELIM_LPAREN', "'('")

        # 1. Inicialización
        if self.check('DELIM_SEMICOLON'):
            self.advance()
            node.add_child(ASTNode("SentenciaVacia", line=for_tok.line, column=for_tok.column))
        elif self.check(*self.TYPE_TOKENS):
            init_decl = self.parse_var_declaration(consume_semicolon=False)
            self.expect('DELIM_SEMICOLON', "';'")
            node.add_child(init_decl)
        elif self.current() is not None and not self.check('DELIM_RPAREN', 'DELIM_RBRACE'):
            init_expr = self.parse_expression()
            self.expect('DELIM_SEMICOLON', "';'")
            node.add_child(init_expr)
        else:
            node.add_child(ASTNode("SentenciaVacia", line=for_tok.line, column=for_tok.column))

        # 2. Condición
        if self.check('DELIM_SEMICOLON'):
            self.advance()
            node.add_child(ASTNode("SentenciaVacia", line=for_tok.line, column=for_tok.column))
        elif self.current() is not None and not self.check('DELIM_RPAREN', 'DELIM_RBRACE'):
            cond_expr = self.parse_expression()
            self.expect('DELIM_SEMICOLON', "';'")
            node.add_child(cond_expr)
        else:
            node.add_child(ASTNode("SentenciaVacia", line=for_tok.line, column=for_tok.column))

        # 3. Paso
        if self.check('DELIM_RPAREN'):
            node.add_child(ASTNode("SentenciaVacia", line=for_tok.line, column=for_tok.column))
        elif self.current() is not None and not self.check('DELIM_RBRACE', 'DELIM_SEMICOLON'):
            step_expr = self.parse_expression()
            node.add_child(step_expr)
        else:
            node.add_child(ASTNode("SentenciaVacia", line=for_tok.line, column=for_tok.column))

        self.expect('DELIM_RPAREN', "')'")
        body = self.parse_statement()
        if body is None:
            body = ASTNode("SentenciaVacia", line=for_tok.line, column=for_tok.column)
        node.add_child(body)
        return node

    def parse_return(self) -> ASTNode:
        ret_tok = self.advance()
        node = ASTNode("Return", line=ret_tok.line, column=ret_tok.column)
        if not self.check('DELIM_SEMICOLON') and self.current() is not None:
            expr = self.parse_expression()
            node.add_child(expr)
        if self.expect('DELIM_SEMICOLON', "';'") is None:
            self.synchronize()
        return node

    # --- EXPRESIONES (PRECEDENCIA Y ASOCIATIVIDAD) ---

    def parse_expression(self) -> ASTNode:
        return self.parse_assignment()

    def parse_assignment(self) -> ASTNode:
        left = self.parse_equality()
        if self.check('OP_ASSIGN'):
            op_tok = self.advance()
            right = self.parse_assignment()
            if left.kind == "Identificador":
                return ASTNode("Asignacion", value=left.value, line=left.line, column=left.column, children=[right])
            else:
                self.errors.append(ParseError("Objetivo inválido en la asignación", op_tok.line, op_tok.column))
                return ASTNode("AsignacionInvalida", line=op_tok.line, column=op_tok.column, children=[left, right])
        return left

    def parse_equality(self) -> ASTNode:
        node = self.parse_relational()
        while self.current() is not None and self.current().type == 'OP_REL' and self.current().value in ('==', '!='):
            op_tok = self.advance()
            right = self.parse_relational()
            node = ASTNode("OpBinaria", value=op_tok.value, line=op_tok.line, column=op_tok.column, children=[node, right])
        return node

    def parse_relational(self) -> ASTNode:
        node = self.parse_additive()
        while self.current() is not None and (
            self.current().type in ('OP_LT', 'OP_GT') or
            (self.current().type == 'OP_REL' and self.current().value in ('<=', '>='))
        ):
            op_tok = self.advance()
            right = self.parse_additive()
            node = ASTNode("OpBinaria", value=op_tok.value, line=op_tok.line, column=op_tok.column, children=[node, right])
        return node

    def parse_additive(self) -> ASTNode:
        node = self.parse_multiplicative()
        while self.check('OP_PLUS', 'OP_MINUS'):
            op_tok = self.advance()
            right = self.parse_multiplicative()
            node = ASTNode("OpBinaria", value=op_tok.value, line=op_tok.line, column=op_tok.column, children=[node, right])
        return node

    def parse_multiplicative(self) -> ASTNode:
        node = self.parse_unary()
        while self.check('OP_MULT', 'OP_DIV'):
            op_tok = self.advance()
            right = self.parse_unary()
            node = ASTNode("OpBinaria", value=op_tok.value, line=op_tok.line, column=op_tok.column, children=[node, right])
        return node

    def parse_unary(self) -> ASTNode:
        if self.check('OP_MINUS'):
            op_tok = self.advance()
            operand = self.parse_unary()
            return ASTNode("OpUnaria", value="-", line=op_tok.line, column=op_tok.column, children=[operand])
        return self.parse_primary()

    def parse_primary(self) -> ASTNode:
        tok = self.current()
        if tok is None:
            last_line = self.tokens[-1].line if self.tokens else 1
            last_col = self.tokens[-1].column if self.tokens else 1
            self.errors.append(ParseError("Se esperaba una expresión pero se encontró fin de archivo", last_line, last_col))
            return ASTNode("ErrorExpresion", line=last_line, column=last_col)

        if tok.type == 'INT_LITERAL':
            self.advance()
            return ASTNode("Entero", value=tok.value, line=tok.line, column=tok.column)

        if tok.type == 'FLOAT_LITERAL':
            self.advance()
            return ASTNode("Flotante", value=tok.value, line=tok.line, column=tok.column)

        if tok.type == 'STRING_LITERAL':
            self.advance()
            return ASTNode("Cadena", value=tok.value, line=tok.line, column=tok.column)

        if tok.type == 'ID':
            id_tok = self.advance()
            if self.check('DELIM_LPAREN'):
                self.advance()
                call_node = ASTNode("Llamada", value=id_tok.value, line=id_tok.line, column=id_tok.column)
                if not self.check('DELIM_RPAREN') and self.current() is not None:
                    while True:
                        arg = self.parse_expression()
                        call_node.add_child(arg)
                        if self.check('DELIM_COMMA'):
                            self.advance()
                        else:
                            break
                self.expect('DELIM_RPAREN', "')'")
                return call_node
            return ASTNode("Identificador", value=id_tok.value, line=id_tok.line, column=id_tok.column)

        if tok.type == 'DELIM_LPAREN':
            self.advance()
            expr = self.parse_expression()
            self.expect('DELIM_RPAREN', "')'")
            return expr

        self.errors.append(ParseError(
            f"Se esperaba una expresión pero se encontró '{tok.value}'", tok.line, tok.column
        ))
        self.advance()
        return ASTNode("ErrorExpresion", line=tok.line, column=tok.column)
