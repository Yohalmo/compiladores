import os
import sys
from lexer import Lexer
from sintactico import Parser
from semantico import SemanticAnalyzer
from intermedio import IntermediateCodeGenerator
from mips import MIPSGenerator

def main():
    if len(sys.argv) < 2:
        print("Uso: python main.py <archivo_fuente> [--tokens] [--ast] [--cuadruplos] [--asm]")
        sys.exit(1)

    filepath = sys.argv[1]
    flags = set(sys.argv[2:])
    show_tokens = "--tokens" in flags
    show_ast = "--ast" in flags
    show_quads = "--cuadruplos" in flags
    show_asm = "--asm" in flags

    if not os.path.isfile(filepath):
        print(f"Error: No se encontró el archivo '{filepath}'")
        sys.exit(1)

    with open(filepath, "r", encoding="utf-8") as f:
        code = f.read()

    lexer = Lexer(code)
    tokens, lex_errors = lexer.tokenize()

    if show_tokens:
        print("=== ANÁLISIS LÉXICO ===")
        for tok in tokens:
            print(f"[TOKEN] Tipo: {tok.type:<15} | Lexema: {tok.value!r:<12} | Posición: [Línea {tok.line}, Col {tok.column}]")

    if lex_errors:
        if not show_tokens:
            print("=== ANÁLISIS LÉXICO ===")
        for err in lex_errors:
            print(f"[ERROR LÉXICO] {err.message} '{err.char}' en Posición: [Línea {err.line}, Col {err.column}]")
        print(f"\nErrores léxicos: {len(lex_errors)}")
        print("Análisis sintáctico omitido: corrija primero los errores anteriores.")
        sys.exit(1)

    parser = Parser(tokens)
    ast, parse_errors = parser.parse()

    if parse_errors:
        print("=== ANÁLISIS SINTÁCTICO ===")
        for err in parse_errors:
            print(err)
        print(f"\nErrores sintácticos: {len(parse_errors)}")
        print("Análisis semántico omitido: corrija primero los errores anteriores.")
        sys.exit(1)

    if show_ast:
        print("=== ANÁLISIS SINTÁCTICO ===")
        print("Análisis sintáctico completado sin errores.")
        print(ast.format_tree(show_types=False).rstrip())

    semantic = SemanticAnalyzer()
    sym_table, sem_errors = semantic.analyze(ast)

    print("\n=== ANÁLISIS SEMÁNTICO ===" if (show_tokens or show_ast) else "=== ANÁLISIS SEMÁNTICO ===")
    if sem_errors:
        for err in sem_errors:
            print(err)
        print("\n=== TABLA DE SÍMBOLOS ===")
        print(sym_table.format_table())
        print(f"\nErrores semánticos: {len(sem_errors)}")
        print(f"Resultado: {len(sem_errors)} error(es) encontrados")
        sys.exit(1)

    print("Análisis semántico completado sin errores.")

    if show_ast:
        print("\n=== AST DECORADO ===")
        print(ast.format_tree(show_types=True).rstrip())

    print("\n=== TABLA DE SÍMBOLOS ===")
    print(sym_table.format_table())

    icg = IntermediateCodeGenerator()
    icg.generate(ast)

    print("\n=== CÓDIGO INTERMEDIO (TRES DIRECCIONES) ===")
    print(icg.format_three_address())

    if show_quads:
        print("\n=== CUÁDRUPLOS ===")
        print(icg.format_quadruples_table())

    mips_gen = MIPSGenerator(icg)
    asm_code = mips_gen.generate()

    base_name, _ = os.path.splitext(filepath)
    asm_path = f"{base_name}.asm"
    with open(asm_path, "w", encoding="utf-8") as out:
        out.write(asm_code)

    line_count = len(asm_code.splitlines())
    print("\n=== CÓDIGO MIPS ===")
    print(f"Ensamblador generado: {os.path.basename(asm_path)} ({line_count} líneas)")
    print(f"Para ejecutarlo:  java -jar Mars4_5.jar nc {os.path.basename(asm_path)}")

    if show_asm:
        print("\n=== ENSAMBLADOR GENERADO ===")
        print(asm_code.rstrip())

    print("\nResultado: COMPILACIÓN EXITOSA")


if __name__ == "__main__":
    main()
