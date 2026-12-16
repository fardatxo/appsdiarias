package hoja.datos;

import hoja.modelo.Formato;
import hoja.modelo.Hoja;
import hoja.modelo.Referencia;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

/**
 * Formato .hoja: texto plano con una celda por línea, "A1 [tabulador] lo que se escribió".
 * Los formatos van al final, en líneas "@A1 [tabulador] 2€". Se guardan las entradas y no los resultados: al abrir, la hoja los vuelve a calcular.
 */
public final class FicheroHoja {

    static final String CABECERA = "#hoja-calculo v2";
    private static final String CABECERA_V1 = "#hoja-calculo v1"; // sin formatos; se sigue pudiendo abrir

    /** Lo que hay en un fichero. */
    public record Contenido(Map<Referencia, String> celdas, Map<Referencia, Formato> formatos) {}

    private FicheroHoja() {}

    public static String aTexto(Hoja hoja) {
        StringBuilder sb = new StringBuilder(CABECERA).append('\n');
        hoja.celdas().forEach((ref, celda) ->
                sb.append(ref).append('\t').append(escapar(celda.entrada())).append('\n'));
        hoja.formatos().forEach((ref, f) -> sb.append('@').append(ref).append('\t').append(f).append('\n'));
        return sb.toString();
    }

    /** Lee el contenido de un fichero .hoja; si algo está mal lanza IllegalArgumentException con la línea. */
    public static Contenido desdeTexto(String texto) {
        List<String> lineas = texto.lines().toList();
        if (lineas.isEmpty() || !List.of(CABECERA, CABECERA_V1).contains(lineas.get(0).strip())) {
            throw new IllegalArgumentException("No es un fichero .hoja (falta la cabecera '" + CABECERA + "')");
        }
        Map<Referencia, String> celdas = new LinkedHashMap<>();
        Map<Referencia, Formato> formatos = new LinkedHashMap<>();
        for (int i = 1; i < lineas.size(); i++) {
            String l = lineas.get(i);
            if (l.isBlank()) continue;
            int tab = l.indexOf('\t');
            if (tab < 0) throw new IllegalArgumentException("Línea " + (i + 1) + ": falta el tabulador");
            String entrada = desescapar(l.substring(tab + 1));
            try {
                if (l.startsWith("@")) {
                    formatos.put(Referencia.parsear(l.substring(1, tab)), Formato.parsear(entrada));
                    continue;
                }
                Hoja.validar(entrada);
                celdas.put(Referencia.parsear(l.substring(0, tab)), entrada);
            } catch (RuntimeException e) { // referencia o fórmula mal escrita
                throw new IllegalArgumentException("Línea " + (i + 1) + ": " + e.getMessage());
            }
        }
        return new Contenido(celdas, formatos);
    }

    public static void guardar(Hoja hoja, Path fichero) throws IOException {
        Files.writeString(fichero, aTexto(hoja), StandardCharsets.UTF_8);
    }

    /** Sustituye el contenido de la hoja. Si el fichero no es válido, la hoja se queda como estaba. */
    public static void abrir(Hoja hoja, Path fichero) throws IOException {
        Contenido c = desdeTexto(Files.readString(fichero, StandardCharsets.UTF_8));
        hoja.reemplazarTodo(c.celdas(), c.formatos());
    }

    // Un texto importado de un CSV puede tener saltos de línea: se escriben como \n, igual que en Java
    private static String escapar(String s) {
        return s.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r");
    }

    private static String desescapar(String s) {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            if (c == '\\' && i + 1 < s.length()) {
                char sig = s.charAt(++i);
                sb.append(sig == 'n' ? '\n' : sig == 'r' ? '\r' : sig);
            } else {
                sb.append(c);
            }
        }
        return sb.toString();
    }
}
