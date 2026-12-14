package hoja.formula;

import hoja.formula.Evaluador.Argumento;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.TreeMap;

/**
 * Catálogo de funciones de las fórmulas (con nombres en español, como en Excel/LibreOffice).
 * Cada función recibe sus argumentos SIN evaluar: así SI() solo evalúa la rama que necesita.
 */
public final class Funciones {

    /** Una función de la hoja. */
    @FunctionalInterface
    interface Funcion {
        Valor aplicar(List<Expr> args, Evaluador ev);
    }

    /** Descripción corta de cada función para el comando "funciones" de la consola. */
    private record Entrada(Funcion funcion, String uso) {}

    private static final Map<String, Entrada> CATALOGO = new TreeMap<>();

    static {
        registrar("SUMA", "SUMA(A1:A5; 3) — suma números", (args, ev) ->
                Valor.numero(numeros(args, ev).stream().mapToDouble(Double::doubleValue).sum()));

        registrar("PROMEDIO", "PROMEDIO(A1:A5) — media aritmética", (args, ev) -> {
            List<Double> xs = numeros(args, ev);
            if (xs.isEmpty()) throw new ErrorFormula(Valor.DIV0);
            return Valor.numero(xs.stream().mapToDouble(Double::doubleValue).average().orElseThrow());
        });

        registrar("MIN", "MIN(A1:A5) — el menor número (0 si no hay)", (args, ev) ->
                Valor.numero(numeros(args, ev).stream().mapToDouble(Double::doubleValue).min().orElse(0)));

        registrar("MAX", "MAX(A1:A5) — el mayor número (0 si no hay)", (args, ev) ->
                Valor.numero(numeros(args, ev).stream().mapToDouble(Double::doubleValue).max().orElse(0)));

        registrar("CONTAR", "CONTAR(A1:A5) — cuántas celdas tienen número", (args, ev) ->
                Valor.numero(ev.expandir(args).stream().filter(a -> a.valor() instanceof Valor.Numero).count()));

        registrar("CONTARA", "CONTARA(A1:A5) — cuántas celdas no están vacías", (args, ev) ->
                Valor.numero(ev.expandir(args).stream().filter(a -> a.valor() != Valor.Vacio.VACIO).count()));

        registrar("SI", "SI(condición; si_verdadero; si_falso) — elige un valor", (args, ev) -> {
            aridad("SI", args, 2, 3);
            boolean cond = Evaluador.aLogico(ev.valor(args.get(0)));
            if (cond) return ev.valor(args.get(1));
            return args.size() == 3 ? ev.valor(args.get(2)) : Valor.logico(false);
        });

        registrar("ABS", "ABS(x) — valor absoluto", (args, ev) -> {
            aridad("ABS", args, 1, 1);
            return Valor.numero(Math.abs(num(args.get(0), ev)));
        });

        registrar("RAIZ", "RAIZ(x) — raíz cuadrada", (args, ev) -> {
            aridad("RAIZ", args, 1, 1);
            double x = num(args.get(0), ev);
            if (x < 0) throw new ErrorFormula(Valor.NUM);
            return Valor.numero(Math.sqrt(x));
        });

        registrar("REDONDEAR", "REDONDEAR(x; decimales) — redondeo (la mitad, hacia fuera)", (args, ev) -> {
            aridad("REDONDEAR", args, 1, 2);
            double x = num(args.get(0), ev);
            int d = args.size() == 2 ? (int) num(args.get(1), ev) : 0;
            // BigDecimal evita sorpresas como REDONDEAR(2.675; 2) = 2.67 por la coma flotante
            java.math.BigDecimal bd = new java.math.BigDecimal(Double.toString(x))
                    .setScale(d, java.math.RoundingMode.HALF_UP);
            return Valor.numero(bd.doubleValue());
        });
    }

    private Funciones() {}

    private static void registrar(String nombre, String uso, Funcion f) {
        CATALOGO.put(nombre, new Entrada(f, uso));
    }

    /** Ejecuta la función por nombre; si no existe, el resultado es #NOMBRE?. */
    static Valor llamar(String nombre, List<Expr> args, Evaluador ev) {
        Entrada e = CATALOGO.get(nombre);
        if (e == null) throw new ErrorFormula(Valor.NOMBRE);
        return e.funcion().aplicar(args, ev);
    }

    public static boolean existe(String nombre) {
        return CATALOGO.containsKey(nombre.toUpperCase());
    }

    /** Lista "NOMBRE — uso" ordenada alfabéticamente. */
    public static List<String> ayuda() {
        List<String> res = new ArrayList<>();
        CATALOGO.values().forEach(e -> res.add(e.uso()));
        return res;
    }

    // ---------- ayudas para implementar funciones ----------

    /** Comprueba el número de argumentos; si no cuadra, #VALOR!. */
    private static void aridad(String nombre, List<Expr> args, int min, int max) {
        if (args.size() < min || args.size() > max) throw new ErrorFormula(Valor.VALOR);
    }

    private static double num(Expr e, Evaluador ev) {
        return Evaluador.aNumero(ev.valor(e));
    }

    /**
     * Números de una lista de argumentos para las funciones de agregado.
     * Regla de las hojas de cálculo: en celdas y rangos se ignoran textos, lógicos y vacíos;
     * escritos a mano se convierten (SUMA("2"; VERDADERO) = 3).
     */
    private static List<Double> numeros(List<Expr> args, Evaluador ev) {
        List<Double> xs = new ArrayList<>();
        for (Argumento a : ev.expandir(args)) {
            if (a.valor() instanceof Valor.Numero n) {
                xs.add(n.valor());
            } else if (!a.deCelda()) {
                xs.add(Evaluador.aNumero(a.valor()));
            }
        }
        return xs;
    }
}
