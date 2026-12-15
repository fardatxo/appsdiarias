package hoja.datos;

import hoja.formula.ErrorSintaxis;
import hoja.formula.Valor;
import hoja.modelo.Hoja;
import hoja.modelo.Referencia;

import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Importar y exportar CSV con las reglas habituales (RFC 4180): un campo con separadores,
 * comillas o saltos de línea va entre comillas, y las comillas de dentro se escriben dobles.
 *
 * Con ';' como separador los decimales llevan coma (3,5), que es lo que usa Excel en español.
 */
public final class Csv {

    private Csv() {}

    /** Valores calculados de la hoja, desde A1 hasta la última celda usada. */
    public static String exportar(Hoja hoja, char separador) {
        Referencia fin = hoja.esquinaInferiorDerecha();
        if (fin == null) return "";
        StringBuilder sb = new StringBuilder();
        for (int f = 0; f <= fin.fila(); f++) {
            for (int c = 0; c <= fin.columna(); c++) {
                if (c > 0) sb.append(separador);
                Valor v = hoja.valor(new Referencia(c, f));
                String t = v.mostrar();
                if (v instanceof Valor.Numero && separador == ';') t = t.replace('.', ',');
                sb.append(entrecomillar(t, separador));
            }
            sb.append('\n');
        }
        return sb.toString();
    }

    private static String entrecomillar(String t, char separador) {
        boolean especial = t.indexOf(separador) >= 0 || t.contains("\"") || t.contains("\n") || t.contains("\r");
        return especial ? "\"" + t.replace("\"", "\"\"") + "\"" : t;
    }

    /** Escribe el CSV en la hoja a partir de una celda. Devuelve cuántas filas tenía. */
    public static int importar(Hoja hoja, String texto, Referencia esquina) {
        if (texto.startsWith("\uFEFF")) texto = texto.substring(1); // marca BOM que añade Excel
        char separador = detectarSeparador(texto);
        List<List<String>> filas = leer(texto, separador);
        Map<Referencia, String> cambios = new HashMap<>();
        for (int f = 0; f < filas.size(); f++) {
            for (int c = 0; c < filas.get(f).size(); c++) {
                cambios.put(esquina.mover(c, f), aEntrada(filas.get(f).get(c), separador));
            }
        }
        hoja.establecerVarias(cambios);
        return filas.size();
    }

    private static String aEntrada(String campo, char separador) {
        String s = campo.strip();
        if (separador == ';' && s.matches("[+-]?\\d*,\\d+")) return s.replace(',', '.');
        try {
            Hoja.validar(s);
            return s;
        } catch (ErrorSintaxis e) {
            return "'" + s; // empieza por '=' pero no es una fórmula nuestra: se queda como texto
        }
    }

    /**
     * Si en la primera línea hay algún ';' fuera de comillas, es el separador. No vale contar cuál
     * aparece más: en "3,5;2,5" hay más comas, pero son decimales.
     */
    static char detectarSeparador(String texto) {
        boolean comillas = false;
        for (char c : texto.toCharArray()) {
            if (c == '"') comillas = !comillas;
            if (comillas) continue;
            if (c == '\n') break;
            if (c == ';') return ';';
        }
        return ',';
    }

    /** Parte el texto en filas y campos, carácter a carácter. */
    static List<List<String>> leer(String texto, char separador) {
        List<List<String>> filas = new ArrayList<>();
        List<String> fila = new ArrayList<>();
        StringBuilder campo = new StringBuilder();
        boolean comillas = false;
        for (int i = 0; i < texto.length(); i++) {
            char c = texto.charAt(i);
            if (comillas) {
                if (c != '"') {
                    campo.append(c);
                } else if (i + 1 < texto.length() && texto.charAt(i + 1) == '"') {
                    campo.append('"'); // "" dentro de comillas es una comilla
                    i++;
                } else {
                    comillas = false;
                }
            } else if (c == '"' && campo.isEmpty()) {
                comillas = true;
            } else if (c == separador) {
                fila.add(campo.toString());
                campo.setLength(0);
            } else if (c == '\n') {
                fila.add(campo.toString());
                campo.setLength(0);
                filas.add(fila);
                fila = new ArrayList<>();
            } else if (c != '\r') {
                campo.append(c);
            }
        }
        if (comillas) throw new IllegalArgumentException("CSV mal formado: faltan unas comillas de cierre");
        if (!campo.isEmpty() || !fila.isEmpty()) { // última línea sin salto final
            fila.add(campo.toString());
            filas.add(fila);
        }
        return filas;
    }
}
