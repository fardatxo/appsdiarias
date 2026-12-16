package hoja.formula;

import hoja.formula.Evaluador.Argumento;
import hoja.modelo.Area;
import hoja.modelo.Referencia;

import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Set;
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

    /** Nombres de todas las funciones, en orden alfabético. */
    static Set<String> nombres() {
        return CATALOGO.keySet();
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

        registrar("ENTERO", "ENTERO(x) — redondea hacia abajo", (args, ev) -> {
            aridad("ENTERO", args, 1, 1);
            return Valor.numero(Math.floor(num(args.get(0), ev)));
        });

        registrar("RESIDUO", "RESIDUO(x; divisor) — resto de la división, con el signo del divisor", (args, ev) -> {
            aridad("RESIDUO", args, 2, 2);
            double x = num(args.get(0), ev);
            double y = num(args.get(1), ev);
            if (y == 0) throw new ErrorFormula(Valor.DIV0);
            // El % de Java toma el signo del dividendo (-7 % 3 = -1); en una hoja de cálculo es 2
            double r = x % y;
            return Valor.numero(r != 0 && (r < 0) != (y < 0) ? r + y : r);
        });

        registrar("POTENCIA", "POTENCIA(base; exponente) — igual que base^exponente", (args, ev) -> {
            aridad("POTENCIA", args, 2, 2);
            return Valor.numero(Evaluador.potencia(num(args.get(0), ev), num(args.get(1), ev)));
        });

        registrar("Y", "Y(a; b; ...) — VERDADERO si se cumplen todas", (args, ev) ->
                Valor.logico(logicos(args, ev).stream().allMatch(b -> b)));

        registrar("O", "O(a; b; ...) — VERDADERO si se cumple alguna", (args, ev) ->
                Valor.logico(logicos(args, ev).stream().anyMatch(b -> b)));

        registrar("NO", "NO(a) — lo contrario", (args, ev) -> {
            aridad("NO", args, 1, 1);
            return Valor.logico(!Evaluador.aLogico(ev.valor(args.get(0))));
        });

        registrar("SI.ERROR", "SI.ERROR(valor; si_error) — sustituye un error por otro valor", (args, ev) -> {
            aridad("SI.ERROR", args, 2, 2);
            try {
                return ev.valor(args.get(0));
            } catch (ErrorFormula e) {
                return ev.valor(args.get(1));
            }
        });

        registrar("CONTAR.SI", "CONTAR.SI(A1:A5; \">10\") — cuántas celdas cumplen el criterio", (args, ev) -> {
            aridad("CONTAR.SI", args, 2, 2);
            Criterio criterio = Criterio.de(ev.valor(args.get(1)));
            return Valor.numero(area(args.get(0)).celdas().stream()
                    .filter(r -> criterio.cumple(ev.valorCrudo(r))).count());
        });

        registrar("SUMAR.SI", "SUMAR.SI(A1:A5; \"pan\"; B1:B5) — suma las celdas cuya pareja cumple el criterio",
                (args, ev) -> {
            aridad("SUMAR.SI", args, 2, 3);
            Criterio criterio = Criterio.de(ev.valor(args.get(1)));
            Area mirar = area(args.get(0));
            Area sumar = args.size() == 3 ? area(args.get(2)) : mirar;
            if (mirar.filas() != sumar.filas() || mirar.columnas() != sumar.columnas()) {
                throw new ErrorFormula(Valor.VALOR);
            }
            int dCol = sumar.desde().columna() - mirar.desde().columna();
            int dFila = sumar.desde().fila() - mirar.desde().fila();
            double total = 0;
            for (Referencia r : mirar.celdas()) {
                if (!criterio.cumple(ev.valorCrudo(r))) continue;
                Valor v = ev.valorCrudo(r.mover(dCol, dFila));
                if (v instanceof Valor.Error e) throw new ErrorFormula(e.codigo());
                if (v instanceof Valor.Numero n) total += n.valor();
            }
            return Valor.numero(total);
        });

        registrar("CONCATENAR", "CONCATENAR(a; b; ...) — une textos (admite rangos)", (args, ev) -> {
            StringBuilder sb = new StringBuilder();
            ev.expandir(args).forEach(a -> sb.append(Evaluador.aTexto(a.valor())));
            return Valor.texto(sb.toString());
        });

        registrar("LARGO", "LARGO(texto) — número de caracteres", (args, ev) -> {
            String t = textoUnico("LARGO", args, ev);
            return Valor.numero(t.codePointCount(0, t.length())); // un emoji cuenta como 1
        });

        registrar("MAYUSC", "MAYUSC(texto) — pasa a mayúsculas", (args, ev) ->
                Valor.texto(textoUnico("MAYUSC", args, ev).toUpperCase()));

        registrar("MINUSC", "MINUSC(texto) — pasa a minúsculas", (args, ev) ->
                Valor.texto(textoUnico("MINUSC", args, ev).toLowerCase()));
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

    private static String textoUnico(String nombre, List<Expr> args, Evaluador ev) {
        aridad(nombre, args, 1, 1);
        return Evaluador.aTexto(ev.valor(args.get(0)));
    }

    /** El argumento debe ser un rango o una celda (no un valor calculado). */
    private static Area area(Expr e) {
        return switch (e) {
            case Expr.Rango r -> r.area();
            case Expr.Ref r -> new Area(r.ref(), r.ref());
            case Expr.Error err -> throw new ErrorFormula(err.codigo());
            default -> throw new ErrorFormula(Valor.VALOR);
        };
    }

    /** Condiciones de Y() y O(): en celdas y rangos se ignoran textos y vacíos. */
    private static List<Boolean> logicos(List<Expr> args, Evaluador ev) {
        List<Boolean> res = new ArrayList<>();
        for (Argumento a : ev.expandir(args)) {
            boolean ignorar = a.deCelda() && (a.valor() instanceof Valor.Texto || a.valor() == Valor.Vacio.VACIO);
            if (!ignorar) res.add(Evaluador.aLogico(a.valor()));
        }
        if (res.isEmpty()) throw new ErrorFormula(Valor.VALOR);
        return res;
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
