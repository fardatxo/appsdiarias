package hoja.formula;

/** Error al leer una fórmula mal escrita, con la posición donde se detectó. */
public class ErrorSintaxis extends RuntimeException {

    private static final long serialVersionUID = 1L;

    private final String detalle;
    private final int posicion;
    private final String formula; // null si quien lanzó el error no la conocía (el lexer, por ejemplo)

    public ErrorSintaxis(String detalle, int posicion) {
        this(detalle, posicion, null);
    }

    private ErrorSintaxis(String detalle, int posicion, String formula) {
        super(detalle + " (posición " + (posicion + 1) + ")");
        this.detalle = detalle;
        this.posicion = posicion;
        this.formula = formula;
    }

    /** El mismo error, sabiendo en qué fórmula ocurrió (sin el '=' inicial). */
    ErrorSintaxis en(String formula) {
        return new ErrorSintaxis(detalle, posicion, formula);
    }

    public int posicion() {
        return posicion;
    }

    /**
     * El mensaje y, debajo, la fórmula con una flecha donde está el fallo:
     *
     * <pre>
     *   Se esperaba un valor y se encontró ')'
     *     =SUMA(A1;)
     *              ^
     * </pre>
     */
    public String marcado() {
        if (formula == null) return getMessage();
        // Un tabulador o un salto de línea ocuparía otro ancho y la flecha no cuadraría
        return detalle + "\n  =" + formula.replaceAll("\\s", " ") + "\n   " + " ".repeat(posicion) + "^";
    }
}
