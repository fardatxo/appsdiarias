package hoja.formula;

/**
 * Excepción interna del evaluador: cuando algo sale mal (dividir entre 0, sumar un texto...)
 * se lanza con el código de error y se convierte en un {@link Valor.Error} al final.
 * Así no hay que comprobar errores en cada paso de la evaluación.
 */
public class ErrorFormula extends RuntimeException {

    private static final long serialVersionUID = 1L;

    private final String codigo;

    public ErrorFormula(String codigo) {
        super(codigo, null, false, false); // sin traza: es un flujo normal, no un fallo del programa
        this.codigo = codigo;
    }

    public String codigo() {
        return codigo;
    }
}
