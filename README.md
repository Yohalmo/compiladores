# Compilador Completo (Léxico, Sintáctico, Semántico, Código Intermedio y MIPS32)

## 1. Manual de Usuario

### Compilar un archivo fuente
```bash
python main.py tests/caso_valido.txt
```
Esto genera automáticamente `tests/caso_valido.asm` en el mismo directorio del archivo fuente.

### Opciones de línea de comandos
- `--tokens`: Muestra la lista detallada de tokens de la Fase 1.
- `--ast`: Imprime el Árbol de Sintaxis Abstracta (y el AST decorado con tipos tras la Fase 3).
- `--cuadruplos`: Muestra la tabla tabular de cuádruplos `(op, arg1, arg2, resultado)`.
- `--asm`: Imprime en consola el código ensamblador MIPS generado.

Ejemplo completo:
```bash
python main.py tests/caso_valido.txt --ast --cuadruplos --asm
```

### Ejecutar en MARS 4.5
Desde terminal:
```bash
java -jar Mars4_5.jar nc tests/caso_valido.asm
```
O bien abriendo `caso_valido.asm` en la interfaz gráfica de MARS 4.5 y presionando **Assemble (F3)** y **Run (F5)**.

---

## 2. Arquitectura y Flujo de Fases

```text
Código Fuente (.txt)
   │
   ▼  [lexer.py - Fase 1]
Lista de Tokens (Token(type, value, line, column))
   │
   ▼  [sintactico.py - Fase 2]
Árbol de Sintaxis Abstracta (AST)
   │
   ▼  [semantico.py - Fase 3]
AST Decorado con Tipos + Tabla de Símbolos
   │
   ▼  [intermedio.py - Fase 4A]
Código de Tres Direcciones (Cuádruplos)
   │
   ▼  [mips.py - Fase 4B]
Código Ensamblador MIPS32 (.asm)
```

---

## 3. Conjunto de Instrucciones del Código Intermedio (Cuádruplos)

| Cuádruplo | Código Tres Direcciones | Descripción |
| :--- | :--- | :--- |
| `(=, a, -, x)` | `x = a` | Copia / asignación |
| `(op, a, b, t)` | `t = a op b` | Aritmética (`+`, `-`, `*`, `/`) o comparación (`<`, `>`, `<=`, `>=`, `==`, `!=`) |
| `(neg, a, -, t)` | `t = -a` | Menos unario |
| `(itof, a, -, t)` | `t = (float) a` | Promoción implícita de `int` a `float` |
| `(label, -, -, L)` | `L:` | Definición de etiqueta |
| `(goto, -, -, L)` | `goto L` | Salto incondicional |
| `(if_false, a, -, L)` | `if_false a goto L` | Salto condicional si `a == 0` |
| `(param, a, -, -)` | `param a` | Apila argumento para llamada |
| `(call, f, n, t)` | `t = call f, n` | Invoca función `f` con `n` argumentos |
| `(return, a, -, -)` | `return a` | Retorna de función |
| `(func, f, params, -)` | `func f(params):` | Inicio de definición de función |
| `(end_func, -, -, -)` | `end_func` | Fin de definición de función |
| `(halt, -, -, -)` | `halt` | Terminación del programa |

### Ejemplo de salida comentado (Código Intermedio)
Para la función:
```c
int promedio(int n1, int n2, int n3) {
    return (n1 + n2 + n3) / 3;
}
```
Se genera:
```text
func promedio(n1, n2, n3):   # Inicio de función y registro de parámetros
    t1 = n1 + n2             # Suma parcial izquierda
    t2 = t1 + n3             # Suma total de las 3 notas
    t3 = t2 / 3              # División entera entre 3
    return t3                # Devuelve el resultado en $v0
end_func                     # Epílogo de función
```

---

## 4. Convención de Llamadas y Registro de Activación en MIPS32

Cada valor en el marco de pila ocupa **8 bytes** (los enteros usan los 4 bytes inferiores, reservando espacio uniforme para extensiones de punto flotante de doble precisión).

### Protocolo de llamada
1. **Llamador (`param` y `call`)**:
   - Por cada argumento se decrementa `$sp` en 8 bytes (`addi $sp, $sp, -8`) y se almacena el valor en `0($sp)`. El primer argumento queda en la dirección más alta.
   - Se ejecuta `jal f_<nombre>`.
   - Al retornar, el llamador libera los argumentos (`addi $sp, $sp, 8*n`) y recupera el retorno desde `$v0`.
2. **Prólogo de función (`f_<nombre>`)**:
   - Reserva 16 bytes para guardar `$ra` (`8($sp)`) y el `$fp` anterior (`0($sp)`).
   - Actualiza `move $fp, $sp` y reserva `8 * L` bytes adicionales para variables locales y temporales (`L`).
   - Incrementa el contador global `__depth` y aborta si supera 1000 llamadas anidadas.
3. **Epílogo (`f_<nombre>_ret`)**:
   - Decrementa `__depth`, restaura `$sp`, `$fp` y `$ra`, y retorna con `jr $ra`.

### Diagrama del Registro de Activación

```text
Direcciones altas
+-----------------------------------+
| Parámetro 0 (primer argumento)    |  $fp + 16 + 8*(n - 1)
| ...                               |
| Parámetro k                       |  $fp + 16 + 8*(n - 1 - k)
| Parámetro n-1 (último argumento)  |  $fp + 16
+-----------------------------------+
| Dirección de retorno ($ra)        |  $fp + 8
| Puntero de marco anterior ($fp)   |  $fp + 0   <-- $fp actual
+-----------------------------------+
| Local / Temporal 0                |  $fp - 8
| Local / Temporal 1                |  $fp - 16
| ...                               |
| Local / Temporal i                |  $fp - 8*(i + 1)  <-- $sp actual
+-----------------------------------+
Direcciones bajas
```
