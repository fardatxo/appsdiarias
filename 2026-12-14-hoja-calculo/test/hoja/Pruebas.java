package hoja;

import hoja.cli.Consola;
import hoja.cli.Tabla;
import hoja.formula.ErrorSintaxis;
import hoja.formula.Evaluador;
import hoja.formula.Expr;
import hoja.formula.Lexer;
import hoja.formula.Parser;
import hoja.formula.Valor;
import hoja.modelo.Hoja;
import hoja.modelo.Referencia;

import java.io.ByteArrayOutputStream;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.util.List;
import java.util.Objects;
import java.util.Set;

/**
 * Tests sin JUnit: un mini "runner" casero para no depender de Maven ni de librerías.
 * Cada prueba es un bloque de código; si lanza una excepción, la prueba falla.
 */
public class Pruebas {

    interface Prueba {
        void ejecutar() throws Exception;
    }

    private static int pasadas = 0;
    private static int falladas = 0;

    public static void main(String[] args) {
        System.setOut(new PrintStream(System.out, true, StandardCharsets.UTF_8));
        pruebasReferencia();
        pruebasLexer();
        pruebasParser();
        pruebasEvaluador();
        pruebasFunciones();
        pruebasHoja();
        pruebasConsola();
        PruebasGrafo.todas();
        PruebasDatos.todas();
        PruebasEdicion.todas();

        System.out.println();
        System.out.println(pasadas + " pruebas pasadas, " + falladas + " falladas");
        if (falladas > 0) System.exit(1);
    }

    // ---------------------------------------------------------------- Referencia

    static void pruebasReferencia() {
        seccion("Referencia");
        prueba("A1 es (0,0) y AA10 es (26,9)", () -> {
            igual(new Referencia(0, 0), Referencia.parsear("A1"));
            igual(new Referencia(26, 9), Referencia.parsear("aa10"));
        });
        prueba("letras de columna ida y vuelta", () -> {
            for (int c = 0; c < Referencia.MAX_COLUMNAS; c++) {
                igual(c, Referencia.columnaDesdeLetras(Referencia.letrasDeColumna(c)));
            }
            igual("Z", Referencia.letrasDeColumna(25));
            igual("AA", Referencia.letrasDeColumna(26));
            igual("ZZ", Referencia.letrasDeColumna(701));
        });
        prueba("referencias no válidas", () -> {
            lanza(IllegalArgumentException.class, () -> Referencia.parsear("A0"));
            lanza(IllegalArgumentException.class, () -> Referencia.parsear("1A"));
            lanza(IllegalArgumentException.class, () -> Referencia.parsear("ABC1"));
        });
        prueba("orden de lectura: por filas", () -> {
            cierto(Referencia.parsear("B1").compareTo(Referencia.parsear("A2")) < 0, "B1 va antes que A2");
        });
    }

    // ---------------------------------------------------------------- Lexer

    static void pruebasLexer() {
        seccion("Lexer");
        prueba("tokens de una fórmula", () -> {
            List<Lexer.Token> t = Lexer.tokenizar("SUMA(a1:B2; 3.5) >= 10");
            igual("[IDENT(SUMA), PAR_ABRE((), REF(A1), DOS_PUNTOS(:), REF(B2), SEPARADOR(;), NUMERO(3.5), "
                    + "PAR_CIERRA()), OP(>=), NUMERO(10), FIN()]", t.toString());
        });
        prueba("textos con comillas dobles escapadas", () -> {
            List<Lexer.Token> t = Lexer.tokenizar("\"di \"\"hola\"\"\"");
            igual("di \"hola\"", t.get(0).texto());
        });
        prueba("números con exponente y decimales", () -> {
            igual("1e3", Lexer.tokenizar("1e3").get(0).texto());
            igual(".5", Lexer.tokenizar(".5").get(0).texto());
            igual("2.5E-2", Lexer.tokenizar("2.5E-2").get(0).texto());
        });
        prueba("errores léxicos", () -> {
            lanza(ErrorSintaxis.class, () -> Lexer.tokenizar("\"sin cerrar"));
            lanza(ErrorSintaxis.class, () -> Lexer.tokenizar("1 # 2"));
        });
    }

    // ---------------------------------------------------------------- Parser

    static void pruebasParser() {
        seccion("Parser");
        prueba("precedencia: * antes que +", () -> igual("(1+(2*3))", Parser.parsear("1+2*3").aTexto()));
        prueba("paréntesis", () -> igual("((1+2)*3)", Parser.parsear("(1+2)*3").aTexto()));
        prueba("resta asociativa por la izquierda", () -> igual("((10-4)-3)", Parser.parsear("10-4-3").aTexto()));
        prueba("menos unario antes que la potencia (como Excel)", () ->
                igual("((-2)^2)", Parser.parsear("-2^2").aTexto()));
        prueba("comparación tiene la menor prioridad", () ->
                igual("((A1+1)>(B1&\"x\"))", Parser.parsear("A1+1 > B1&\"x\"").aTexto()));
        prueba("llamadas con rango y varios argumentos", () ->
                igual("SUMA(A1:B3;2;MAX(C1;1))", Parser.parsear("suma(a1:b3, 2; max(c1;1))").aTexto()));
        prueba("rango al revés se normaliza", () ->
                igual("A1:C3", Parser.parsear("SUMA(C3:A1)").aTexto().replace("SUMA(", "").replace(")", "")));
        prueba("referencias de una expresión", () -> {
            Expr e = Parser.parsear("A1 + SUMA(B1:B3) * C2");
            igual("[A1, B1, B2, C2, B3]", e.referencias().toString()); // orden de lectura
        });
        prueba("errores de sintaxis", () -> {
            lanza(ErrorSintaxis.class, () -> Parser.parsear(""));
            lanza(ErrorSintaxis.class, () -> Parser.parsear("1 +"));
            lanza(ErrorSintaxis.class, () -> Parser.parsear("(1 + 2"));
            lanza(ErrorSintaxis.class, () -> Parser.parsear("1 2"));
            lanza(ErrorSintaxis.class, () -> Parser.parsear("SUMA(1;"));
            lanza(ErrorSintaxis.class, () -> Parser.parsear("hola"));
            lanza(ErrorSintaxis.class, () -> Parser.parsear("A1:"));
        });
    }

    // ---------------------------------------------------------------- Evaluador

    /** Evalúa una fórmula sin celdas. */
    static String ev(String formula) {
        return new Evaluador(r -> Valor.Vacio.VACIO).evaluar(Parser.parsear(formula)).mostrar();
    }

    static void pruebasEvaluador() {
        seccion("Evaluador");
        prueba("aritmética básica", () -> {
            igual("7", ev("1+2*3"));
            igual("9", ev("(1+2)*3"));
            igual("2.5", ev("5/2"));
            igual("4", ev("-2^2"));
            igual("64", ev("2^3^2"));
            igual("0.3", ev("0.1+0.2"));
        });
        prueba("errores aritméticos", () -> {
            igual(Valor.DIV0, ev("1/0"));
            igual(Valor.DIV0, ev("0^-1"));
            igual(Valor.NUM, ev("(-8)^0.5"));
        });
        prueba("textos: concatenación y conversión", () -> {
            igual("hola mundo", ev("\"hola\" & \" \" & \"mundo\""));
            igual("total: 3", ev("\"total: \" & 1+2"));
            igual("5", ev("\"2\" + 3"));
            igual(Valor.VALOR, ev("\"dos\" + 3"));
        });
        prueba("comparaciones", () -> {
            igual("VERDADERO", ev("2 > 1"));
            igual("FALSO", ev("2 <> 2"));
            igual("VERDADERO", ev("\"Hola\" = \"hola\""));
            igual("VERDADERO", ev("\"a\" < \"b\""));
            igual("VERDADERO", ev("100 < \"a\""));  // número < texto
            igual("VERDADERO", ev("VERDADERO + 1 = 2"));
        });
        prueba("un rango suelto es #VALOR!", () -> igual(Valor.VALOR, ev("A1:A3")));
        prueba("función desconocida es #NOMBRE?", () -> igual(Valor.NOMBRE, ev("NOEXISTE(1)")));
    }

    // ---------------------------------------------------------------- Funciones

    static void pruebasFunciones() {
        seccion("Funciones");
        prueba("SUMA, PROMEDIO, MIN, MAX con números sueltos", () -> {
            igual("10", ev("SUMA(1;2;3;4)"));
            igual("2.5", ev("PROMEDIO(1;2;3;4)"));
            igual("-1", ev("MIN(3;-1;2)"));
            igual("3", ev("MAX(3;-1;2)"));
            igual("3", ev("SUMA(\"2\"; VERDADERO)"));
        });
        prueba("PROMEDIO sin números es #DIV/0!", () -> igual(Valor.DIV0, ev("PROMEDIO(A1:A3)")));
        prueba("SI evalúa solo la rama necesaria", () -> {
            igual("sí", ev("SI(1<2; \"sí\"; 1/0)"));
            igual("no", ev("SI(0; 1/0; \"no\")"));
            igual("FALSO", ev("SI(FALSO; 1)"));
            igual(Valor.VALOR, ev("SI(1)"));
        });
        prueba("ABS, RAIZ y REDONDEAR", () -> {
            igual("3", ev("ABS(-3)"));
            igual("1.5", ev("RAIZ(2.25)"));
            igual(Valor.NUM, ev("RAIZ(-1)"));
            igual("2.68", ev("REDONDEAR(2.675; 2)"));
            igual("-3", ev("REDONDEAR(-2.5)"));
            igual("1200", ev("REDONDEAR(1234; -2)"));
        });
    }

    // ---------------------------------------------------------------- Hoja

    static void pruebasHoja() {
        seccion("Hoja");
        prueba("tipos de entrada", () -> {
            Hoja h = new Hoja();
            h.establecer("A1", "42");
            h.establecer("A2", "hola");
            h.establecer("A3", "'007");
            h.establecer("A4", "verdadero");
            h.establecer("A5", "-1.5e2");
            cierto(h.valor("A1") instanceof Valor.Numero, "A1 es número");
            cierto(h.valor("A2") instanceof Valor.Texto, "A2 es texto");
            igual(Valor.texto("007"), h.valor("A3"));
            igual(Valor.logico(true), h.valor("A4"));
            igual(Valor.numero(-150), h.valor("A5"));
            cierto(h.valor("Z99") == Valor.Vacio.VACIO, "celda vacía");
            igual(Valor.texto("NaN"), soloValor("NaN"));
        });
        prueba("fórmulas con referencias y recálculo", () -> {
            Hoja h = new Hoja();
            h.establecer("A1", "10");
            h.establecer("A2", "20");
            h.establecer("A3", "=A1+A2");
            h.establecer("B1", "=A3*2");
            igual("60", h.valor("B1").mostrar());
            h.establecer("A1", "100");          // cambia una celda de la que dependen otras
            igual("120", h.valor("A3").mostrar());
            igual("240", h.valor("B1").mostrar());
        });
        prueba("rangos con celdas vacías y textos", () -> {
            Hoja h = new Hoja();
            h.establecer("A1", "5");
            h.establecer("A2", "texto");
            h.establecer("A4", "7");
            h.establecer("B1", "=SUMA(A1:A4)");
            h.establecer("B2", "=CONTAR(A1:A4)");
            h.establecer("B3", "=CONTARA(A1:A4)");
            h.establecer("B4", "=PROMEDIO(A1:A4)");
            igual("12", h.valor("B1").mostrar());
            igual("2", h.valor("B2").mostrar());
            igual("3", h.valor("B3").mostrar());
            igual("6", h.valor("B4").mostrar());
        });
        prueba("los errores se propagan", () -> {
            Hoja h = new Hoja();
            h.establecer("A1", "=1/0");
            h.establecer("A2", "=A1+1");
            h.establecer("A3", "=SUMA(A1:A2)");
            igual(Valor.DIV0, h.valor("A2").mostrar());
            igual(Valor.DIV0, h.valor("A3").mostrar());
        });
        prueba("referencias circulares", () -> {
            Hoja h = new Hoja();
            h.establecer("A1", "=B1+1");
            h.establecer("B1", "=A1+1");
            h.establecer("C1", "=C1");
            h.establecer("D1", "=SUMA(D2:D3)");
            h.establecer("D3", "=D1");
            igual(Valor.CICLO, h.valor("A1").mostrar());
            igual(Valor.CICLO, h.valor("B1").mostrar());
            igual(Valor.CICLO, h.valor("C1").mostrar());
            igual(Valor.CICLO, h.valor("D1").mostrar());
            h.establecer("B1", "5");            // se rompe el ciclo
            igual("6", h.valor("A1").mostrar());
        });
        prueba("una fórmula mal escrita no cambia la celda", () -> {
            Hoja h = new Hoja();
            h.establecer("A1", "1");
            lanza(ErrorSintaxis.class, () -> h.establecer("A1", "=1+"));
            igual("1", h.entrada(Referencia.parsear("A1")));
        });
        prueba("precedentes y dependientes", () -> {
            Hoja h = new Hoja();
            h.establecer("A1", "1");
            h.establecer("B1", "=A1*2");
            h.establecer("C1", "=A1+B1");
            igual(Set.of(Referencia.parsear("A1"), Referencia.parsear("B1")), h.precedentes(Referencia.parsear("C1")));
            igual("[B1, C1]", h.dependientes(Referencia.parsear("A1")).toString());
        });
        prueba("borrar una celda", () -> {
            Hoja h = new Hoja();
            h.establecer("A1", "3");
            h.establecer("A2", "=A1*2");
            h.borrar(Referencia.parsear("A1"));
            igual("0", h.valor("A2").mostrar());
            igual(1, h.celdas().size());
        });
        prueba("tabla de texto", () -> {
            Hoja h = new Hoja();
            h.establecer("A1", "Precio");
            h.establecer("B1", "10");
            h.establecer("B2", "=B1*1.21");
            String t = Tabla.valores(h);
            cierto(t.contains("| Precio |"), "texto a la izquierda:\n" + t);
            cierto(t.contains("|   10 |") && t.contains("| 12.1 |"), "número a la derecha:\n" + t);
            cierto(Tabla.formulas(h).contains("=B1*1.21"), "muestra fórmulas");
            igual("(la hoja está vacía)\n", Tabla.valores(new Hoja()));
        });
    }

    static Valor soloValor(String entrada) {
        Hoja h = new Hoja();
        h.establecer("A1", entrada);
        return h.valor("A1");
    }

    // ---------------------------------------------------------------- Consola

    static String consola(String... lineas) {
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        Consola c = new Consola(new Hoja(), new PrintStream(bytes, true, StandardCharsets.UTF_8));
        for (String l : lineas) c.procesar(l);
        return bytes.toString(StandardCharsets.UTF_8);
    }

    static void pruebasConsola() {
        seccion("Consola");
        prueba("asignar y ver el valor", () -> {
            String s = consola("A1 4", "A2 =A1^2", "calc A2 + 1");
            igual("A1 = 4\nA2 = 16\n17\n", s);
        });
        prueba("detalle de una celda", () -> {
            String s = consola("A1 2", "B1 =A1*3", "celda B1");
            cierto(s.contains("Entrada    =A1*3"), s);
            cierto(s.contains("Valor      6  [número]"), s);
            cierto(s.contains("Usa        A1"), s);
        });
        prueba("errores amables", () -> {
            String s = consola("A1 =1+", "foo", "celda 9Z", "# comentario", "");
            cierto(s.contains("Error de sintaxis"), s);
            cierto(s.contains("Orden desconocida: foo"), s);
            cierto(s.contains("Error: Referencia no válida"), s);
        });
        prueba("salir devuelve false", () -> {
            Consola c = new Consola(new Hoja(), new PrintStream(new ByteArrayOutputStream(), true, StandardCharsets.UTF_8));
            cierto(c.procesar("ver"), "ver sigue");
            cierto(!c.procesar("salir"), "salir termina");
        });
    }

    // ---------------------------------------------------------------- mini runner

    static void seccion(String nombre) {
        System.out.println("\n== " + nombre);
    }

    static void prueba(String nombre, Prueba p) {
        try {
            p.ejecutar();
            pasadas++;
            System.out.println("  ✔ " + nombre);
        } catch (Throwable t) {
            falladas++;
            System.out.println("  ✘ " + nombre + "\n      " + t);
        }
    }

    static void igual(Object esperado, Object real) {
        if (!Objects.equals(esperado, real)) {
            throw new AssertionError("se esperaba <" + esperado + "> pero fue <" + real + ">");
        }
    }

    static void cierto(boolean condicion, String mensaje) {
        if (!condicion) throw new AssertionError(mensaje);
    }

    static void lanza(Class<? extends Throwable> tipo, Prueba p) {
        try {
            p.ejecutar();
        } catch (Throwable t) {
            if (tipo.isInstance(t)) return;
            throw new AssertionError("se esperaba " + tipo.getSimpleName() + " pero se lanzó " + t);
        }
        throw new AssertionError("se esperaba " + tipo.getSimpleName() + " y no se lanzó nada");
    }
}
