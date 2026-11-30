# Gramática Formal del Lenguaje (EBNF)

```ebnf
Programa          ::= { DeclaracionGlobal }
DeclaracionGlobal ::= Funcion | DeclaracionVar | Sentencia

Funcion           ::= Tipo ID '(' [ ListaParametros ] ')' Bloque
ListaParametros   ::= Parametro { ',' Parametro }
Parametro         ::= Tipo ID

DeclaracionVar    ::= Tipo ListaVars ';'
ListaVars         ::= InitVar { ',' InitVar }
InitVar           ::= ID [ '=' Expresion ]
Tipo              ::= 'int' | 'float' | 'string' | 'void'

Bloque            ::= '{' { Sentencia } '}'
Sentencia         ::= DeclaracionVar
                    | SentenciaIf
                    | SentenciaWhile
                    | SentenciaFor
                    | SentenciaReturn
                    | Bloque
                    | ';'
                    | Expresion ';'

SentenciaIf       ::= 'if' '(' Expresion ')' Sentencia [ 'else' Sentencia ]
SentenciaWhile    ::= 'while' '(' Expresion ')' Sentencia
SentenciaFor      ::= 'for' '(' ForInit ';' [ Expresion ] ';' [ Expresion ] ')' Sentencia
ForInit           ::= Tipo ListaVars | Expresion | ε
SentenciaReturn   ::= 'return' [ Expresion ] ';'

Expresion         ::= Asignacion
Asignacion        ::= ID '=' Asignacion | Igualdad
Igualdad          ::= Relacional { ( '==' | '!=' ) Relacional }
Relacional        ::= Aditiva { ( '<' | '>' | '<=' | '>=' ) Aditiva }
Aditiva           ::= Multiplicativa { ( '+' | '-' ) Multiplicativa }
Multiplicativa    ::= Unaria { ( '*' | '/' ) Unaria }
Unaria            ::= '-' Unaria | Primaria
Primaria          ::= INT_LITERAL | FLOAT_LITERAL | STRING_LITERAL
                    | ID [ '(' [ ListaArgs ] ')' ]
                    | '(' Expresion ')'
ListaArgs         ::= Expresion { ',' Expresion }
```

## Tabla de Precedencia y Asociatividad

| Nivel | Operadores | Descripción | Asociatividad |
| :---: | :--- | :--- | :--- |
| 1 (Mayor) | `()`, `f(...)` | Agrupación y llamadas a función | Izquierda |
| 2 | `-` (unario) | Negación aritmética | Derecha |
| 3 | `*`, `/` | Multiplicación y división | Izquierda |
| 4 | `+`, `-` | Suma, concatenación y resta | Izquierda |
| 5 | `<`, `>`, `<=`, `>=` | Relacionales | Izquierda |
| 6 | `==`, `!=` | Igualdad | Izquierda |
| 7 (Menor) | `=` | Asignación | Derecha |

## Estrategia de Recuperación de Errores (Modo Pánico)

Cuando se detecta un token inesperado, se registra el `ParseError` con línea y columna y se invoca `synchronize()`, que descarta tokens hasta alcanzar `;` (consumiéndolo) o el inicio de una nueva construcción (`}`, `int`, `float`, `string`, `void`, `if`, `while`, `for`, `return`), permitiendo continuar analizando el resto del archivo sin detenerse en el primer fallo.
