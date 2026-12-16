package hoja.cli;

import hoja.formula.Valor;
import hoja.modelo.Hoja;
import hoja.modelo.Referencia;

/**
 * Dibuja la hoja como una tabla de texto:
 *
 * <pre>
 *      |   A    |  B   |
 *   ---+--------+------+
 *    1 | Precio |   10 |
 * </pre>
 *
 * Los números se alinean a la derecha y los textos a la izquierda, como en una hoja de cálculo.
 */
public final class Tabla {

    private static final int ANCHO_MAX = 20;
    private static final int ANCHO_MIN = 3;

    private Tabla() {}

    /** Tabla con los valores calculados. */
    public static String valores(Hoja hoja) {
        return dibujar(hoja, false);
    }

    /** Tabla con lo que se escribió en cada celda (las fórmulas a la vista). */
    public static String formulas(Hoja hoja) {
        return dibujar(hoja, true);
    }

    private static String dibujar(Hoja hoja, boolean mostrarFormulas) {
        Referencia fin = hoja.esquinaInferiorDerecha();
        if (fin == null) return "(la hoja está vacía)\n";
        int columnas = fin.columna() + 1;
        int filas = fin.fila() + 1;

        // 1) Texto de cada celda y ancho de cada columna
        String[][] textos = new String[filas][columnas];
        boolean[][] derecha = new boolean[filas][columnas];
        int[] anchos = new int[columnas];
        for (int c = 0; c < columnas; c++) {
            anchos[c] = Math.max(ANCHO_MIN, Referencia.letrasDeColumna(c).length());
        }
        for (int f = 0; f < filas; f++) {
            for (int c = 0; c < columnas; c++) {
                Referencia r = new Referencia(c, f);
                String t;
                if (mostrarFormulas) {
                    t = hoja.entrada(r);
                    derecha[f][c] = false;
                } else {
                    Valor v = hoja.valor(r);
                    t = hoja.mostrar(r);
                    derecha[f][c] = v instanceof Valor.Numero || v instanceof Valor.Logico || v instanceof Valor.Error;
                }
                t = recortar(t);
                textos[f][c] = t;
                anchos[c] = Math.max(anchos[c], t.length());
            }
        }

        // 2) Dibujo
        int anchoFila = String.valueOf(filas).length();
        StringBuilder sb = new StringBuilder();
        sb.append(" ".repeat(anchoFila + 1)).append('|');
        for (int c = 0; c < columnas; c++) {
            sb.append(' ').append(centrar(Referencia.letrasDeColumna(c), anchos[c])).append(" |");
        }
        sb.append('\n');
        sb.append("-".repeat(anchoFila + 1)).append('+');
        for (int c = 0; c < columnas; c++) {
            sb.append("-".repeat(anchos[c] + 2)).append('+');
        }
        sb.append('\n');
        for (int f = 0; f < filas; f++) {
            sb.append(String.format("%" + anchoFila + "d ", f + 1)).append('|');
            for (int c = 0; c < columnas; c++) {
                String t = textos[f][c];
                String relleno = " ".repeat(anchos[c] - t.length());
                sb.append(' ').append(derecha[f][c] ? relleno + t : t + relleno).append(" |");
            }
            sb.append('\n');
        }
        return sb.toString();
    }

    private static String recortar(String t) {
        t = t.replaceAll("\\R", "↵").replace('\t', ' '); // un salto de línea descuadraría la tabla
        return t.length() <= ANCHO_MAX ? t : t.substring(0, ANCHO_MAX - 1) + "…";
    }

    private static String centrar(String t, int ancho) {
        int izq = (ancho - t.length()) / 2;
        return " ".repeat(izq) + t + " ".repeat(ancho - t.length() - izq);
    }
}
