from typing import Dict, List, Optional, Tuple, NamedTuple
from sintactico import ASTNode

class Quadruple(NamedTuple):
    op: str
    arg1: str
    arg2: str
    result: str

class IntermediateCodeGenerator:
    DEFAULT_VALUES = {
        'int': '0',
        'float': '0.0',
        'string': '""',
    }

    def __init__(self):
        self.quads: List[Quadruple] = []
        self.temp_counter = 0
        self.label_counter = 0

        self.scopes: List[Dict[str, Tuple[str, str]]] = [{}]
        self.name_counts: Dict[str, int] = {}

        self.current_func: str = "__global__"
        self.func_return_types: Dict[str, str] = {}
        self.func_param_types: Dict[str, List[str]] = {}
        self.func_params: Dict[str, List[str]] = {}
        self.func_locals: Dict[str, List[str]] = {"__global__": []}
        self.var_types: Dict[str, Dict[str, str]] = {"__global__": {}}
        self.global_vars: Dict[str, str] = {}

    def new_temp(self, temp_type: str = 'int') -> str:
        self.temp_counter += 1
        t_name = f"t{self.temp_counter}"
        self.var_types[self.current_func][t_name] = temp_type
        if self.current_func != "__global__":
            self.func_locals[self.current_func].append(t_name)
        return t_name

    def new_label(self) -> str:
        self.label_counter += 1
        return f"L{self.label_counter}"

    def emit(self, op: str, arg1: str = "", arg2: str = "", result: str = ""):
        self.quads.append(Quadruple(op, arg1, arg2, result))

    def enter_scope(self):
        self.scopes.append({})

    def exit_scope(self):
        if len(self.scopes) > 1:
            self.scopes.pop()

    def register_variable(self, name: str, var_type: str, is_param: bool = False) -> str:
        if name not in self.name_counts:
            self.name_counts[name] = 0
            unique_name = name
        else:
            self.name_counts[name] += 1
            unique_name = f"{name}.{self.name_counts[name]}"

        self.scopes[-1][name] = (unique_name, var_type)
        self.var_types[self.current_func][unique_name] = var_type

        if self.current_func == "__global__":
            self.global_vars[unique_name] = var_type
        else:
            if is_param:
                self.func_params[self.current_func].append(unique_name)
            else:
                self.func_locals[self.current_func].append(unique_name)
        return unique_name

    def resolve_variable(self, name: str) -> Tuple[str, str]:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return name, 'int'

    def convert(self, operand: str, from_type: str, to_type: str) -> str:
        if from_type == 'int' and to_type == 'float':
            t = self.new_temp('float')
            self.emit('itof', operand, '', t)
            return t
        return operand

    def generate(self, ast: ASTNode) -> List[Quadruple]:
        global_decls: List[ASTNode] = []
        global_stmts: List[ASTNode] = []
        functions: List[ASTNode] = []

        for child in ast.children:
            if child.kind == "Funcion":
                func_name = child.value
                ret_type = child.children[0].value
                param_types = [p.children[0].value for p in child.children[1].children]
                self.func_return_types[func_name] = ret_type
                self.func_param_types[func_name] = param_types
                functions.append(child)
            elif child.kind == "Declaracion":
                global_decls.append(child)
            else:
                global_stmts.append(child)

        # 1. Código global
        self.current_func = "__global__"
        for decl in global_decls:
            self.gen_stmt(decl)
        for stmt in global_stmts:
            self.gen_stmt(stmt)

        # 2. Llamada inicial a main y halt
        if "main" in self.func_return_types:
            self.emit("call", "main", "0", "")
        self.emit("halt", "", "", "")

        # 3. Funciones declaradas
        for func in functions:
            self.gen_function(func)

        return self.quads

    def gen_function(self, node: ASTNode):
        func_name = node.value
        params_node = node.children[1]
        body_node = node.children[2]

        self.current_func = func_name
        self.func_params[func_name] = []
        self.func_locals[func_name] = []
        self.var_types[func_name] = {}

        self.enter_scope()
        param_names: List[str] = []
        for p in params_node.children:
            p_type = p.children[0].value
            u_name = self.register_variable(p.value, p_type, is_param=True)
            param_names.append(u_name)

        self.emit("func", func_name, ", ".join(param_names), "")

        for stmt in body_node.children:
            self.gen_stmt(stmt)

        self.emit("end_func", "", "", "")
        self.exit_scope()
        self.current_func = "__global__"

    def gen_stmt(self, node: Optional[ASTNode]):
        if node is None or node.kind == "SentenciaVacia":
            return

        kind = node.kind

        if kind == "Declaracion":
            var_type = node.value
            for var_node in node.children:
                u_name = self.register_variable(var_node.value, var_type, is_param=False)
                if var_node.children:
                    val, expr_type = self.gen_expr(var_node.children[0])
                    val = self.convert(val, expr_type, var_type)
                    self.emit("=", val, "", u_name)
                else:
                    default_val = self.DEFAULT_VALUES.get(var_type, "0")
                    self.emit("=", default_val, "", u_name)

        elif kind == "SentenciaExpresion":
            if node.children:
                self.gen_expr(node.children[0])

        elif kind == "Bloque":
            self.enter_scope()
            for stmt in node.children:
                self.gen_stmt(stmt)
            self.exit_scope()

        elif kind == "If":
            cond_val, _ = self.gen_expr(node.children[0])
            l_false = self.new_label()
            self.emit("if_false", cond_val, "", l_false)
            self.gen_stmt(node.children[1])
            if len(node.children) > 2:
                l_end = self.new_label()
                self.emit("goto", "", "", l_end)
                self.emit("label", "", "", l_false)
                self.gen_stmt(node.children[2])
                self.emit("label", "", "", l_end)
            else:
                self.emit("label", "", "", l_false)

        elif kind == "While":
            l_start = self.new_label()
            l_end = self.new_label()
            self.emit("label", "", "", l_start)
            cond_val, _ = self.gen_expr(node.children[0])
            self.emit("if_false", cond_val, "", l_end)
            self.gen_stmt(node.children[1])
            self.emit("goto", "", "", l_start)
            self.emit("label", "", "", l_end)

        elif kind == "For":
            self.enter_scope()
            init_node, cond_node, step_node, body_node = node.children
            self.gen_stmt(init_node)
            l_start = self.new_label()
            l_end = self.new_label()
            self.emit("label", "", "", l_start)
            if cond_node.kind != "SentenciaVacia":
                cond_val, _ = self.gen_expr(cond_node)
                self.emit("if_false", cond_val, "", l_end)
            self.gen_stmt(body_node)
            if step_node.kind != "SentenciaVacia":
                self.gen_expr(step_node)
            self.emit("goto", "", "", l_start)
            self.emit("label", "", "", l_end)
            self.exit_scope()

        elif kind == "Return":
            ret_type = self.func_return_types.get(self.current_func, 'void')
            if node.children:
                val, expr_type = self.gen_expr(node.children[0])
                val = self.convert(val, expr_type, ret_type)
                self.emit("return", val, "", "")
            else:
                self.emit("return", "", "", "")

    def gen_expr(self, node: ASTNode) -> Tuple[str, str]:
        kind = node.kind
        expr_type = node.type or 'int'

        if kind == "Entero":
            return node.value, 'int'

        if kind == "Flotante":
            return node.value, 'float'

        if kind == "Cadena":
            return node.value, 'string'

        if kind == "Identificador":
            return self.resolve_variable(node.value)

        if kind == "Asignacion":
            u_name, target_type = self.resolve_variable(node.value)
            rhs_val, rhs_type = self.gen_expr(node.children[0])
            rhs_val = self.convert(rhs_val, rhs_type, target_type)
            self.emit("=", rhs_val, "", u_name)
            return u_name, target_type

        if kind == "OpUnaria":
            val, op_type = self.gen_expr(node.children[0])
            t = self.new_temp(op_type)
            self.emit("neg", val, "", t)
            return t, op_type

        if kind == "OpBinaria":
            op = node.value
            l_val, l_type = self.gen_expr(node.children[0])
            r_val, r_type = self.gen_expr(node.children[1])

            if 'float' in (l_type, r_type):
                l_val = self.convert(l_val, l_type, 'float')
                r_val = self.convert(r_val, r_type, 'float')

            res_type = expr_type
            t = self.new_temp(res_type)
            self.emit(op, l_val, r_val, t)
            return t, res_type

        if kind == "Llamada":
            func_name = node.value
            expected_params = self.func_param_types.get(func_name, [])

            evaluated_args: List[str] = []
            for i, arg_node in enumerate(node.children):
                arg_val, arg_type = self.gen_expr(arg_node)
                if i < len(expected_params):
                    arg_val = self.convert(arg_val, arg_type, expected_params[i])
                evaluated_args.append(arg_val)

            for arg_val in evaluated_args:
                self.emit("param", arg_val, "", "")

            ret_type = self.func_return_types.get(func_name, 'void')
            if ret_type == 'void':
                self.emit("call", func_name, str(len(evaluated_args)), "")
                return "", 'void'
            else:
                t = self.new_temp(ret_type)
                self.emit("call", func_name, str(len(evaluated_args)), t)
                return t, ret_type

        return "0", 'int'

    def format_three_address(self) -> str:
        lines: List[str] = []
        indent = ""
        for idx, q in enumerate(self.quads):
            op, a1, a2, res = q
            if op == "func":
                text = f"func {a1}({a2}):"
                lines.append(f"{idx:4d}: {text}")
                indent = "    "
                continue
            elif op == "end_func":
                indent = ""
                text = "end_func"
            elif op == "label":
                lines.append(f"{idx:4d}: {res}:")
                continue
            elif op == "=":
                text = f"{res} = {a1}"
            elif op in ("+", "-", "*", "/", "<", ">", "<=", ">=", "==", "!="):
                text = f"{res} = {a1} {op} {a2}"
            elif op == "neg":
                text = f"{res} = -{a1}"
            elif op == "itof":
                text = f"{res} = (float) {a1}"
            elif op == "goto":
                text = f"goto {res}"
            elif op == "if_false":
                text = f"if_false {a1} goto {res}"
            elif op == "param":
                text = f"param {a1}"
            elif op == "call":
                text = f"{res} = call {a1}, {a2}" if res else f"call {a1}, {a2}"
            elif op == "return":
                text = f"return {a1}".strip()
            elif op == "halt":
                text = "halt"
            else:
                text = f"{op} {a1} {a2} {res}"

            lines.append(f"{idx:4d}: {indent}{text}")
        return "\n".join(lines)

    def format_quadruples_table(self) -> str:
        headers = ("#", "op", "arg1", "arg2", "resultado")
        rows = [(str(i), q.op, q.arg1, q.arg2, q.result) for i, q in enumerate(self.quads)]
        widths = [len(h) for h in headers]
        for r in rows:
            for i, val in enumerate(r):
                widths[i] = max(widths[i], len(val))

        lines = [
            " | ".join(h.ljust(widths[i]) for i, h in enumerate(headers)),
            "-+-".join("-" * w for w in widths)
        ]
        for r in rows:
            lines.append(" | ".join(r[i].ljust(widths[i]) for i in range(len(headers))))
        return "\n".join(lines)
