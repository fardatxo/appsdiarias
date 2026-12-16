package hoja.modelo;

import hoja.formula.Valor;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Cómo se enseña un número: decimales fijos, porcentaje, euros y separador de miles.
 * Solo cambia lo que se ve; las fórmulas siguen usando el valor completo.
 *
 * Se escribe "2" (2 decimales), "1%" (porcentaje con 1 decimal), "2€" y, opcionalmente,
 * "miles" detrás: "2€ miles" muestra 1234.5 como "1 234.50 €".
 */
public record Formato(int decimales, String simbolo, boolean miles) {

    private static final Pattern MODELO = Pattern.compile("(\\d{1,2})\\s*([%€]?)(\\s+miles)?");
    private static final int MAX_DECIMALES = 10;

    public static Formato parsear(String texto) {
        Matcher m = MODELO.matcher(texto.strip().toLowerCase());
        if (!m.matches() || Integer.parseInt(m.group(1)) > MAX_DECIMALES) {
            throw new IllegalArgumentException("Formato no válido: '" + texto.strip()
                    + "'. Ejemplos: 2, 1%, 2€, 0 miles, 2€ miles (máximo " + MAX_DECIMALES + " decimales)");
        }
        return new Formato(Integer.parseInt(m.group(1)), m.group(2), m.group(3) != null);
    }

    /** Aplica el formato a los números; el resto de valores se muestran como siempre. */
    public String aplicar(Valor v) {
        if (!(v instanceof Valor.Numero n)) return v.mostrar();
        BigDecimal bd = BigDecimal.valueOf(n.valor()); // valueOf: 1.005 es 1.005 y no 1.00499999...
        if (simbolo.equals("%")) bd = bd.movePointRight(2);
        String s = bd.setScale(decimales, RoundingMode.HALF_UP).toPlainString();
        if (miles) s = separarMiles(s);
        return simbolo.isEmpty() ? s : s + " " + simbolo;
    }

    /** "-1234567.5" → "-1 234 567.5". Con espacios, porque el punto ya es el separador decimal. */
    private static String separarMiles(String s) {
        int punto = s.indexOf('.');
        int fin = punto < 0 ? s.length() : punto;
        int inicio = s.startsWith("-") ? 1 : 0;
        StringBuilder sb = new StringBuilder(s);
        for (int i = fin - 3; i > inicio; i -= 3) sb.insert(i, ' ');
        return sb.toString();
    }

    /** El mismo texto que entiende {@link #parsear}. */
    @Override
    public String toString() {
        return decimales + simbolo + (miles ? " miles" : "");
    }
}
