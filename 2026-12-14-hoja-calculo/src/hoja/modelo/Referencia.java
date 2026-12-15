package hoja.modelo;

import java.util.regex.Matcher;
import java.util.regex.Pattern;

/**
 * Dirección de una celda: columna y fila, ambas empezando en 0.
 * "A1" es (0, 0), "B3" es (1, 2) y "AA10" es (26, 9).
 */
public record Referencia(int columna, int fila) implements Comparable<Referencia> {

    /** Límites de la hoja: columnas A..ZZ y filas 1..9999. */
    public static final int MAX_COLUMNAS = 26 + 26 * 26;
    public static final int MAX_FILAS = 9999;

    /** Los $ de $A$1 se aceptan pero no cambian la celda: solo importan al copiar (ver Desplazador). */
    private static final Pattern FORMATO = Pattern.compile("\\$?([A-Za-z]{1,2})\\$?([0-9]{1,4})");

    public Referencia {
        if (columna < 0 || columna >= MAX_COLUMNAS || fila < 0 || fila >= MAX_FILAS) {
            throw new IllegalArgumentException("Referencia fuera de la hoja: col " + columna + ", fila " + fila);
        }
    }

    /** Convierte un texto como "B12" en una referencia. Lanza IllegalArgumentException si no es válido. */
    public static Referencia parsear(String texto) {
        Matcher m = FORMATO.matcher(texto.trim());
        if (!m.matches()) {
            throw new IllegalArgumentException("Referencia no válida: " + texto);
        }
        int fila = Integer.parseInt(m.group(2));
        if (fila < 1) {
            throw new IllegalArgumentException("Las filas empiezan en 1: " + texto);
        }
        return new Referencia(columnaDesdeLetras(m.group(1)), fila - 1);
    }

    /** ¿Tiene el texto forma de referencia (A1, ZZ9999)? No comprueba los límites. */
    public static boolean pareceReferencia(String texto) {
        return FORMATO.matcher(texto.trim()).matches();
    }

    /** "A" → 0, "Z" → 25, "AA" → 26 (numeración biyectiva en base 26, como en Excel). */
    public static int columnaDesdeLetras(String letras) {
        int n = 0;
        for (char c : letras.toUpperCase().toCharArray()) {
            n = n * 26 + (c - 'A' + 1);
        }
        return n - 1;
    }

    /** 0 → "A", 25 → "Z", 26 → "AA". */
    public static String letrasDeColumna(int columna) {
        StringBuilder sb = new StringBuilder();
        int n = columna + 1;
        while (n > 0) {
            int resto = (n - 1) % 26;
            sb.insert(0, (char) ('A' + resto));
            n = (n - 1) / 26;
        }
        return sb.toString();
    }

    /** Devuelve una referencia desplazada; útil para recorrer rangos. */
    public Referencia mover(int dCol, int dFila) {
        return new Referencia(columna + dCol, fila + dFila);
    }

    @Override
    public String toString() {
        return letrasDeColumna(columna) + (fila + 1);
    }

    /** Orden por filas y, dentro de cada fila, por columnas (el orden de lectura). */
    @Override
    public int compareTo(Referencia otra) {
        if (fila != otra.fila) return Integer.compare(fila, otra.fila);
        return Integer.compare(columna, otra.columna);
    }
}
