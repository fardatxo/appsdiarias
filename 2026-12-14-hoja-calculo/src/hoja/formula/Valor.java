package hoja.formula;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.List;

/**
 * Resultado de evaluar una celda o una fórmula.
 * Es una interfaz "sellada": solo existen estos cinco tipos de valor.
 */
public sealed interface Valor {

    /** Un número (como en las hojas de cálculo, todos son double). */
    record Numero(double valor) implements Valor {}

    /** Un texto. */
    record Texto(String valor) implements Valor {}

    /** VERDADERO o FALSO. */
    record Logico(boolean valor) implements Valor {}

    /** Un error como #DIV/0! que se propaga por las fórmulas que lo usan. */
    record Error(String codigo) implements Valor {}

    /** Celda sin contenido. */
    enum Vacio implements Valor { VACIO }

    // Códigos de error (los mismos nombres que usa una hoja de cálculo en español)
    String DIV0 = "#DIV/0!";
    String VALOR = "#VALOR!";
    String REF = "#REF!";
    String NOMBRE = "#NOMBRE?";
    String CICLO = "#CICLO!";
    String NUM = "#NUM!";

    /** Todos los códigos, para reconocerlos dentro de una fórmula. */
    List<String> CODIGOS = List.of(DIV0, VALOR, REF, NOMBRE, CICLO, NUM);

    /** ¿Es el texto un número? No usamos parseDouble a secas porque acepta "NaN", "Infinity" o "1d". */
    static boolean pareceNumero(String s) {
        return s.matches("[+-]?(\\d+\\.?\\d*|\\.\\d+)([eE][+-]?\\d+)?");
    }

    static Valor numero(double d) { return new Numero(d); }
    static Valor texto(String s) { return new Texto(s); }
    static Valor logico(boolean b) { return new Logico(b); }

    /** Texto que se muestra en la tabla para este valor. */
    default String mostrar() {
        return switch (this) {
            case Numero n -> formatearNumero(n.valor());
            case Texto t -> t.valor();
            case Logico l -> l.valor() ? "VERDADERO" : "FALSO";
            case Error e -> e.codigo();
            case Vacio v -> "";
        };
    }

    /**
     * Muestra un número sin decimales sobrantes: 3.0 → "3", 0.1+0.2 → "0.3".
     * Redondea a 10 decimales para esconder los errores típicos de coma flotante.
     */
    static String formatearNumero(double d) {
        if (Double.isNaN(d) || Double.isInfinite(d)) return NUM;
        if (d == Math.rint(d) && Math.abs(d) < 1e15) {
            return Long.toString((long) d);
        }
        BigDecimal bd = new BigDecimal(d).setScale(10, RoundingMode.HALF_UP).stripTrailingZeros();
        return bd.toPlainString();
    }
}
