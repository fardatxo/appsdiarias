package hoja.formula;

/** Error al leer una fórmula mal escrita, con la posición donde se detectó. */
public class ErrorSintaxis extends RuntimeException {

    private static final long serialVersionUID = 1L;

    private final int posicion;

    public ErrorSintaxis(String mensaje, int posicion) {
        super(mensaje + " (posición " + (posicion + 1) + ")");
        this.posicion = posicion;
    }

    public int posicion() {
        return posicion;
    }
}
