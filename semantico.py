from typing import Dict, List, Optional, Tuple
from sintactico import ASTNode

class Symbol:
    def __init__(self, name: str, category: str, sym_type: str, scope: str, line: int,
                 return_type: Optional[str] = None, param_types: Optional[List[str]] = None):
        self.name = name
        self.category = category        # 'variable', 'parametro', 'funcion'
        self.type = sym_type
        self.scope = scope
        self.line = line
        self.return_type = return_type
        self.param_types = param_types if param_types is not None else []


class SemanticError:
    def __init__(self, message: str, line: int, column: int):
        self.message = message
        self.line = line
        self.column = column

    def __str__(self):
        return f"[ERROR SEMÁNTICO] {self.message} en Posición: [Línea {self.line}, Col {self.column}]"


class SymbolTable:
    def __init__(self):
        self.scopes: List[Dict[str, Symbol]] = [{}]
        self.scope_names: List[str] = ["global"]
        self.all_symbols: List[Symbol] = []

    @property
    def current_scope_name(self) -> str:
        return " > ".join(self.scope_names)

    def enter_scope(self, name: str):
        self.scopes.append({})
        self.scope_names.append(name)

    def exit_scope(self):
        if len(self.scopes) > 1:
            self.scopes.pop()
            self.scope_names.pop()

    def declare(self, symbol: Symbol) -> Optional[Symbol]:
        current = self.scopes[-1]
        if symbol.name in current:
            return current[symbol.name]
        current[symbol.name] = symbol
        self.all_symbols.append(symbol)
        return None

    def lookup(self, name: str) -> Optional[Symbol]:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return None

    def format_table(self) -> str:
        headers = ("Nombre", "Categoría", "Tipo", "Ámbito", "Línea")
        rows = []
        for s in self.all_symbols:
            if s.category == "funcion":
                tipo_str = f"{s.return_type}({', '.join(s.param_types)})"
            else:
                tipo_str = s.type
            rows.append((s.name, s.category, tipo_str, s.scope, str(s.line)))

        widths = [len(h) for h in headers]
        for r in rows:
            for i, val in enumerate(r):
                widths[i] = max(widths[i], len(val))

        sep = "-+-".join("-" * w for w in widths)
        lines = [
            " | ".join(h.ljust(widths[i]) for i, h in enumerate(headers)),
            sep
        ]
        for r in rows:
            lines.append(" | ".join(r[i].ljust(widths[i]) for i in range(len(headers))))
        return "\n".join(lines)


class SemanticAnalyzer:
    def __init__(self):
        self.symbol_table = SymbolTable()
        self.errors: List[SemanticError] = []
        self.current_function: Optional[Symbol] = None

    def error(self, message: str, line: int, column: int):
        self.errors.append(SemanticError(message, line, column))

    def is_assignable(self, target_type: str, expr_type: str) -> bool:
        if target_type == 'error' or expr_type == 'error':
            return True
        if target_type == expr_type:
            return True
        if target_type == 'float' and expr_type == 'int':
            return True
        return False

    def analyze(self, ast: ASTNode) -> Tuple[SymbolTable, List[SemanticError]]:
        self.visit(ast)
        return self.symbol_table, self.errors

    def visit(self, node: Optional[ASTNode]) -> str:
        if node is None:
            return 'void'
        method_name = f"visit_{node.kind}"
        visitor = getattr(self, method_name, self.generic_visit)
        res_type = visitor(node)
        node.type = res_type
        return res_type

    def generic_visit(self, node: ASTNode) -> str:
        for child in node.children:
            self.visit(child)
        return 'void'

    def visit_Programa(self, node: ASTNode) -> str:
        for child in node.children:
            self.visit(child)
        return 'void'

    def visit_Funcion(self, node: ASTNode) -> str:
        func_name = node.value
        ret_type = node.children[0].value
        params_node = node.children[1]
        body_node = node.children[2]

        param_types = [p.children[0].value for p in params_node.children]
        func_sym = Symbol(
            name=func_name,
            category="funcion",
            sym_type=ret_type,
            scope="global",
            line=node.line,
            return_type=ret_type,
            param_types=param_types
        )

        existing = self.symbol_table.declare(func_sym)
        if existing is not None:
            self.error(f"Función '{func_name}' ya declarada en este ámbito (Línea {existing.line})",
                       node.line, node.column)

        prev_func = self.current_function
        self.current_function = func_sym
        self.symbol_table.enter_scope(func_name)

        for p_node in params_node.children:
            p_name = p_node.value
            p_type = p_node.children[0].value
            if p_type == 'void':
                self.error(f"El parámetro '{p_name}' no puede ser de tipo 'void'", p_node.line, p_node.column)
            p_sym = Symbol(p_name, "parametro", p_type, self.symbol_table.current_scope_name, p_node.line)
            dup = self.symbol_table.declare(p_sym)
            if dup is not None:
                self.error(f"Parámetro '{p_name}' ya declarado en este ámbito (Línea {dup.line})",
                           p_node.line, p_node.column)

        for stmt in body_node.children:
            self.visit(stmt)

        self.symbol_table.exit_scope()
        self.current_function = prev_func
        return ret_type

    def visit_Declaracion(self, node: ASTNode) -> str:
        var_type = node.value
        for var_node in node.children:
            var_name = var_node.value
            if var_type == 'void':
                self.error(f"La variable '{var_name}' no puede declararse como 'void'",
                           var_node.line, var_node.column)

            sym = Symbol(var_name, "variable", var_type, self.symbol_table.current_scope_name, var_node.line)
            existing = self.symbol_table.declare(sym)
            if existing is not None:
                self.error(f"Variable '{var_name}' ya declarada en este ámbito (Línea {existing.line})",
                           var_node.line, var_node.column)

            if var_node.children:
                init_expr = var_node.children[0]
                expr_type = self.visit(init_expr)
                if not self.is_assignable(var_type, expr_type):
                    self.error(
                        f"Tipos incompatibles: no se puede inicializar '{var_name}' de tipo '{var_type}' con '{expr_type}'",
                        var_node.line, var_node.column
                    )
        return var_type

    def visit_Bloque(self, node: ASTNode) -> str:
        self.symbol_table.enter_scope(f"bloque L{node.line}")
        for child in node.children:
            self.visit(child)
        self.symbol_table.exit_scope()
        return 'void'

    def visit_If(self, node: ASTNode) -> str:
        cond_node = node.children[0]
        cond_type = self.visit(cond_node)
        if cond_type not in ('int', 'float', 'error'):
            self.error(f"La condición del 'if' debe ser numérica, se encontró '{cond_type}'",
                       cond_node.line, cond_node.column)
        self.visit(node.children[1])
        if len(node.children) > 2:
            self.visit(node.children[2])
        return 'void'

    def visit_While(self, node: ASTNode) -> str:
        cond_node = node.children[0]
        cond_type = self.visit(cond_node)
        if cond_type not in ('int', 'float', 'error'):
            self.error(f"La condición del 'while' debe ser numérica, se encontró '{cond_type}'",
                       cond_node.line, cond_node.column)
        self.visit(node.children[1])
        return 'void'

    def visit_For(self, node: ASTNode) -> str:
        self.symbol_table.enter_scope(f"for L{node.line}")
        init_node, cond_node, step_node, body_node = node.children
        self.visit(init_node)
        if cond_node.kind != "SentenciaVacia":
            cond_type = self.visit(cond_node)
            if cond_type not in ('int', 'float', 'error'):
                self.error(f"La condición del 'for' debe ser numérica, se encontró '{cond_type}'",
                           cond_node.line, cond_node.column)
        self.visit(step_node)
        self.visit(body_node)
        self.symbol_table.exit_scope()
        return 'void'

    def visit_Return(self, node: ASTNode) -> str:
        if self.current_function is None:
            self.error("Sentencia 'return' fuera de una función", node.line, node.column)
            return 'error'

        expected_ret = self.current_function.return_type
        func_name = self.current_function.name

        if expected_ret == 'void':
            if node.children:
                self.visit(node.children[0])
                self.error(f"La función '{func_name}' es de tipo 'void' y no puede retornar un valor",
                           node.line, node.column)
        else:
            if not node.children:
                self.error(f"La función '{func_name}' debe retornar un valor de tipo '{expected_ret}'",
                           node.line, node.column)
            else:
                expr_type = self.visit(node.children[0])
                if not self.is_assignable(expected_ret, expr_type):
                    self.error(
                        f"Tipo de retorno incompatible: '{func_name}' espera '{expected_ret}' pero se retorna '{expr_type}'",
                        node.line, node.column
                    )
        return expected_ret

    def visit_SentenciaExpresion(self, node: ASTNode) -> str:
        if node.children:
            return self.visit(node.children[0])
        return 'void'

    def visit_Asignacion(self, node: ASTNode) -> str:
        var_name = node.value
        sym = self.symbol_table.lookup(var_name)
        expr_type = self.visit(node.children[0])

        if sym is None:
            self.error(f"Variable '{var_name}' no declarada", node.line, node.column)
            return 'error'
        if sym.category == 'funcion':
            self.error(f"No se puede asignar un valor a la función '{var_name}'", node.line, node.column)
            return 'error'

        if not self.is_assignable(sym.type, expr_type):
            self.error(
                f"Tipos incompatibles: no se puede asignar '{expr_type}' a '{var_name}' de tipo '{sym.type}'",
                node.line, node.column
            )
            return 'error'
        return sym.type

    def visit_OpBinaria(self, node: ASTNode) -> str:
        op = node.value
        left_type = self.visit(node.children[0])
        right_type = self.visit(node.children[1])

        if left_type == 'error' or right_type == 'error':
            return 'error'

        if left_type == 'void' or right_type == 'void':
            return 'error'

        if op in ('+', '-', '*', '/'):
            if op == '+' and left_type == 'string' and right_type == 'string':
                return 'string'
            if left_type in ('int', 'float') and right_type in ('int', 'float'):
                return 'float' if ('float' in (left_type, right_type)) else 'int'
            self.error(f"Operador '{op}' no aplicable entre '{left_type}' y '{right_type}'",
                       node.line, node.column)
            return 'error'

        if op in ('==', '!='):
            if left_type == 'string' and right_type == 'string':
                return 'int'
            if left_type in ('int', 'float') and right_type in ('int', 'float'):
                return 'int'
            self.error(f"Operador '{op}' no aplicable entre '{left_type}' y '{right_type}'",
                       node.line, node.column)
            return 'error'

        if op in ('<', '>', '<=', '>='):
            if left_type in ('int', 'float') and right_type in ('int', 'float'):
                return 'int'
            self.error(f"Operador '{op}' no aplicable entre '{left_type}' y '{right_type}'",
                       node.line, node.column)
            return 'error'

        return 'error'

    def visit_OpUnaria(self, node: ASTNode) -> str:
        operand_type = self.visit(node.children[0])
        if operand_type in ('error', 'void'):
            return 'error'
        if operand_type in ('int', 'float'):
            return operand_type
        self.error(f"Operador unario '-' no aplicable a tipo '{operand_type}'", node.line, node.column)
        return 'error'

    def visit_Llamada(self, node: ASTNode) -> str:
        func_name = node.value
        arg_types = [self.visit(arg) for arg in node.children]

        if func_name == 'imprimir':
            return 'void'

        sym = self.symbol_table.lookup(func_name)
        if sym is None:
            self.error(f"Función '{func_name}' no declarada", node.line, node.column)
            return 'error'
        if sym.category != 'funcion':
            self.error(f"'{func_name}' no es una función", node.line, node.column)
            return 'error'

        expected_count = len(sym.param_types)
        actual_count = len(arg_types)
        if expected_count != actual_count:
            self.error(
                f"La función '{func_name}' espera {expected_count} argumento(s) pero recibió {actual_count}",
                node.line, node.column
            )
            return sym.return_type

        for i, (exp_t, act_t) in enumerate(zip(sym.param_types, arg_types)):
            if not self.is_assignable(exp_t, act_t):
                self.error(
                    f"Argumento {i + 1} de '{func_name}' incompatible: se esperaba '{exp_t}' pero se recibió '{act_t}'",
                    node.children[i].line, node.children[i].column
                )

        return sym.return_type

    def visit_Identificador(self, node: ASTNode) -> str:
        name = node.value
        sym = self.symbol_table.lookup(name)
        if sym is None:
            self.error(f"Variable '{name}' no declarada", node.line, node.column)
            return 'error'
        if sym.category == 'funcion':
            self.error(f"La función '{name}' no puede usarse como una variable", node.line, node.column)
            return 'error'
        return sym.type

    def visit_Entero(self, node: ASTNode) -> str:
        return 'int'

    def visit_Flotante(self, node: ASTNode) -> str:
        return 'float'

    def visit_Cadena(self, node: ASTNode) -> str:
        return 'string'
