from typing import Dict, List
from intermedio import Quadruple, IntermediateCodeGenerator

class MIPSGenerator:
    def __init__(self, icg: IntermediateCodeGenerator):
        self.quads: List[Quadruple] = icg.quads
        self.global_vars: Dict[str, str] = icg.global_vars
        self.func_return_types: Dict[str, str] = icg.func_return_types
        self.func_params: Dict[str, List[str]] = icg.func_params
        self.func_locals: Dict[str, List[str]] = icg.func_locals
        self.var_types: Dict[str, Dict[str, str]] = icg.var_types

        self.strings: Dict[str, str] = {}
        self.string_counter = 0
        self.lines: List[str] = []

        self.current_func: str = "__global__"
        self.offsets: Dict[str, int] = {}
        self.pending_params: List[str] = []

    def emit(self, line: str):
        self.lines.append(line)

    def get_string_label(self, literal: str) -> str:
        if literal not in self.strings:
            self.string_counter += 1
            self.strings[literal] = f"str{self.string_counter}"
        return self.strings[literal]

    def is_int_literal(self, token: str) -> bool:
        if not token:
            return False
        if token[0] == '-' and len(token) > 1:
            return token[1:].isdigit()
        return token.isdigit()

    def is_string_literal(self, token: str) -> bool:
        return len(token) >= 2 and token.startswith('"') and token.endswith('"')

    def is_string_operand(self, token: str) -> bool:
        if self.is_string_literal(token):
            return True
        func_types = self.var_types.get(self.current_func, {})
        if func_types.get(token) == 'string':
            return True
        global_types = self.var_types.get("__global__", {})
        return global_types.get(token) == 'string'

    def sanitize_global(self, name: str) -> str:
        return f"g_{name.replace('.', '_')}"

    def build_frame_offsets(self, func_name: str):
        self.offsets = {}
        params = self.func_params.get(func_name, [])
        locals_and_temps = self.func_locals.get(func_name, [])
        n = len(params)

        # Parámetros: $fp + 16 + 8*(n - 1 - k)
        for k, p in enumerate(params):
            self.offsets[p] = 16 + 8 * (n - 1 - k)

        # Locales y temporales: $fp - 8*(i + 1)
        for i, loc in enumerate(locals_and_temps):
            self.offsets[loc] = -8 * (i + 1)

    def load_operand(self, operand: str, reg: str):
        if self.is_int_literal(operand):
            self.emit(f"    li {reg}, {operand}")
        elif self.is_string_literal(operand):
            lbl = self.get_string_label(operand)
            self.emit(f"    la {reg}, {lbl}")
        elif operand in self.offsets:
            off = self.offsets[operand]
            self.emit(f"    lw {reg}, {off}($fp)")
        else:
            self.emit(f"    lw {reg}, {self.sanitize_global(operand)}")

    def store_operand(self, dest: str, reg: str):
        if dest in self.offsets:
            off = self.offsets[dest]
            self.emit(f"    sw {reg}, {off}($fp)")
        else:
            self.emit(f"    sw {reg}, {self.sanitize_global(dest)}")

    def format_quad_comment(self, q: Quadruple) -> str:
        op, a1, a2, res = q
        if op == "func":
            return f"# func {a1}({a2}):"
        if op == "end_func":
            return "# end_func"
        if op == "=":
            return f"# {res} = {a1}"
        if op in ("+", "-", "*", "/", "<", ">", "<=", ">=", "==", "!="):
            return f"# {res} = {a1} {op} {a2}"
        if op == "neg":
            return f"# {res} = -{a1}"
        if op == "goto":
            return f"# goto {res}"
        if op == "if_false":
            return f"# if_false {a1} goto {res}"
        if op == "param":
            return f"# param {a1}"
        if op == "call":
            return f"# {res} = call {a1}, {a2}" if res else f"# call {a1}, {a2}"
        if op == "return":
            return f"# return {a1}".strip()
        if op == "halt":
            return "# halt"
        return f"# {op} {a1} {a2} {res}"

    def generate(self) -> str:
        for q in self.quads:
            for item in (q.arg1, q.arg2):
                if self.is_string_literal(item):
                    self.get_string_label(item)

        # --- SECCIÓN .data ---
        self.emit(".data")
        self.emit(".align 2")
        self.emit("__depth: .word 0")
        self.emit('__err_div_msg: .asciiz "[ERROR DE EJECUCION] Division entre cero"')
        self.emit('__err_stack_msg: .asciiz "[ERROR DE EJECUCION] Desbordamiento de pila: mas de 1000 llamadas anidadas"')

        for func_name, ret_type in self.func_return_types.items():
            if ret_type != 'void':
                self.emit(f'__noret_{func_name}: .asciiz "[ERROR DE EJECUCION] La funcion \'{func_name}\' termino sin retornar un valor"')

        for g_name in self.global_vars:
            self.emit(f"{self.sanitize_global(g_name)}: .word 0")

        for lit, lbl in self.strings.items():
            self.emit(f"{lbl}: .asciiz {lit}")

        # --- SECCIÓN .text ---
        self.emit("")
        self.emit(".text")
        self.emit(".globl main")
        self.emit("main:")
        self.emit("    li $t0, -8")
        self.emit("    and $sp, $sp, $t0          # alinea la pila a 8 bytes")
        self.emit("    move $fp, $sp")

        for q in self.quads:
            self.translate_quad(q)

        # --- RUTINAS DE ERROR ---
        self.emit("")
        self.emit("__err_div:")
        self.emit("    la $a0, __err_div_msg")
        self.emit("    j __error")
        self.emit("__err_stack:")
        self.emit("    la $a0, __err_stack_msg")
        self.emit("    j __error")
        self.emit("__error:")
        self.emit("    li $v0, 4")
        self.emit("    syscall")
        self.emit("    li $a0, 10")
        self.emit("    li $v0, 11")
        self.emit("    syscall")
        self.emit("    li $v0, 10")
        self.emit("    syscall")

        return "\n".join(self.lines) + "\n"

    def translate_quad(self, q: Quadruple):
        op, a1, a2, res = q

        if op == "label":
            self.emit(f"{res}:")
            return

        self.emit(f"    {self.format_quad_comment(q)}")

        if op == "func":
            self.current_func = a1
            self.build_frame_offsets(a1)
            local_slots = len(self.func_locals.get(a1, []))
            self.emit(f"f_{a1}:")
            self.emit("    addi $sp, $sp, -16")
            self.emit("    sw $ra, 8($sp)")
            self.emit("    sw $fp, 0($sp)")
            self.emit("    move $fp, $sp")
            if local_slots > 0:
                self.emit(f"    addi $sp, $sp, {-8 * local_slots}")
            self.emit("    lw $t0, __depth")
            self.emit("    addi $t0, $t0, 1")
            self.emit("    sw $t0, __depth")
            self.emit("    li $t1, 1000")
            self.emit("    bgt $t0, $t1, __err_stack")

        elif op == "end_func":
            func_name = self.current_func
            ret_type = self.func_return_types.get(func_name, 'void')
            if ret_type != 'void':
                self.emit(f"    la $a0, __noret_{func_name}")
                self.emit("    j __error")
            self.emit(f"f_{func_name}_ret:")
            self.emit("    lw $t0, __depth")
            self.emit("    addi $t0, $t0, -1")
            self.emit("    sw $t0, __depth")
            self.emit("    move $sp, $fp")
            self.emit("    lw $fp, 0($sp)")
            self.emit("    lw $ra, 8($sp)")
            self.emit("    addi $sp, $sp, 16")
            self.emit("    jr $ra")
            self.current_func = "__global__"
            self.offsets = {}

        elif op == "=":
            self.load_operand(a1, "$t0")
            self.store_operand(res, "$t0")

        elif op in ("+", "-", "*", "/"):
            self.load_operand(a1, "$t0")
            self.load_operand(a2, "$t1")
            if op == "+":
                self.emit("    add $t0, $t0, $t1")
            elif op == "-":
                self.emit("    sub $t0, $t0, $t1")
            elif op == "*":
                self.emit("    mul $t0, $t0, $t1")
            elif op == "/":
                self.emit("    beq $t1, $zero, __err_div")
                self.emit("    div $t0, $t1")
                self.emit("    mflo $t0")
            self.store_operand(res, "$t0")

        elif op in ("<", ">", "<=", ">=", "==", "!="):
            self.load_operand(a1, "$t0")
            self.load_operand(a2, "$t1")
            op_map = {
                "<": "slt",
                ">": "sgt",
                "<=": "sle",
                ">=": "sge",
                "==": "seq",
                "!=": "sne",
            }
            self.emit(f"    {op_map[op]} $t0, $t0, $t1")
            self.store_operand(res, "$t0")

        elif op == "neg":
            self.load_operand(a1, "$t0")
            self.emit("    neg $t0, $t0")
            self.store_operand(res, "$t0")

        elif op == "goto":
            self.emit(f"    j {res}")

        elif op == "if_false":
            self.load_operand(a1, "$t0")
            self.emit(f"    beq $t0, $zero, {res}")

        elif op == "param":
            self.pending_params.append(a1)
            self.emit("    addi $sp, $sp, -8")
            self.load_operand(a1, "$t0")
            self.emit("    sw $t0, 0($sp)")

        elif op == "call":
            n = int(a2) if a2 else 0
            call_args = self.pending_params[-n:] if n > 0 else []
            if n > 0:
                del self.pending_params[-n:]

            if a1 == "imprimir":
                for idx, arg in enumerate(call_args):
                    offset = 8 * (n - 1 - idx)
                    self.emit(f"    lw $a0, {offset}($sp)")
                    if self.is_string_operand(arg):
                        self.emit("    li $v0, 4                  # print_string")
                    else:
                        self.emit("    li $v0, 1                  # print_int")
                    self.emit("    syscall")
                    if idx < n - 1:
                        self.emit("    li $a0, 32")
                        self.emit("    li $v0, 11                 # espacio")
                        self.emit("    syscall")
                self.emit("    li $a0, 10")
                self.emit("    li $v0, 11                 # salto de linea")
                self.emit("    syscall")
                if n > 0:
                    self.emit(f"    addi $sp, $sp, {8 * n}           # saca los argumentos")
            else:
                self.emit(f"    jal f_{a1}")
                if n > 0:
                    self.emit(f"    addi $sp, $sp, {8 * n}           # saca los argumentos")
                if res:
                    self.store_operand(res, "$v0")

        elif op == "return":
            if a1:
                self.load_operand(a1, "$v0")
            self.emit(f"    j f_{self.current_func}_ret")

        elif op == "halt":
            self.emit("    li $v0, 10")
            self.emit("    syscall")
