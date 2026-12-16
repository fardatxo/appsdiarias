package hoja.modelo;

import hoja.formula.Desplazador;
import hoja.formula.Valor;

import java.text.Normalizer;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

/**
 * Ordena las filas de un rango por una o varias columnas.
 *
 * Van primero los números, luego los textos y luego los lógicos; los errores y las celdas vacías
 * quedan siempre al final, también en orden descendente. Es un orden estable: las filas que
 * empatan conservan el orden que tenían.
 */
public final class Ordenador {

    /** Una columna por la que ordenar. */
    public record Clave(int columna, boolean descendente) {}

    private Ordenador() {}

    /** Devuelve el área ordenada de verdad (recortada a la parte usada de la hoja). */
    public static Area ordenar(Hoja hoja, Area area, List<Clave> claves) {
        if (claves.isEmpty()) throw new IllegalArgumentException("Falta la columna por la que ordenar");
        for (Clave k : claves) {
            if (k.columna() < area.desde().columna() || k.columna() > area.hasta().columna()) {
                throw new IllegalArgumentException("La columna " + Referencia.letrasDeColumna(k.columna())
                        + " no está en " + area);
            }
        }
        Referencia fin = hoja.esquinaInferiorDerecha();
        if (fin == null || fin.fila() < area.desde().fila() || fin.columna() < area.desde().columna()) return area;
        // Ordenar A1:ZZ9999 no debe recorrer millones de celdas vacías
        area = new Area(area.desde(), new Referencia(
                Math.min(fin.columna(), area.hasta().columna()), Math.min(fin.fila(), area.hasta().fila())));

        List<Integer> filas = new ArrayList<>();
        for (int f = area.desde().fila(); f <= area.hasta().fila(); f++) filas.add(f);
        filas.sort(comparador(hoja, claves));

        Map<Referencia, String> entradas = new HashMap<>();
        Map<Referencia, Formato> formatos = new HashMap<>();
        for (int i = 0; i < filas.size(); i++) {
            int origen = filas.get(i);
            int destino = area.desde().fila() + i;
            if (origen == destino) continue;
            for (int c = area.desde().columna(); c <= area.hasta().columna(); c++) {
                Referencia de = new Referencia(c, origen);
                Referencia a = new Referencia(c, destino);
                String entrada = hoja.entrada(de);
                if (entrada.startsWith("=")) {
                    entrada = "=" + Desplazador.cambiarFila(entrada.substring(1), origen, destino);
                }
                entradas.put(a, entrada);
                formatos.put(a, hoja.formato(de));
            }
        }
        hoja.cambiar(entradas, formatos);
        return area;
    }

    private static Comparator<Integer> comparador(Hoja hoja, List<Clave> claves) {
        return (f1, f2) -> {
            for (Clave k : claves) {
                int c = comparar(hoja.valor(new Referencia(k.columna(), f1)),
                        hoja.valor(new Referencia(k.columna(), f2)), k.descendente());
                if (c != 0) return c;
            }
            return 0;
        };
    }

    static int comparar(Valor a, Valor b, boolean descendente) {
        int ta = tipo(a);
        int tb = tipo(b);
        if (ta >= 3 || tb >= 3) return Integer.compare(ta, tb); // errores y vacías: al final pase lo que pase
        int c = ta != tb ? Integer.compare(ta, tb) : switch (a) {
            case Valor.Numero n -> Double.compare(n.valor(), ((Valor.Numero) b).valor());
            case Valor.Texto t -> alfabetico(t.valor()).compareTo(alfabetico(((Valor.Texto) b).valor()));
            case Valor.Logico l -> Boolean.compare(l.valor(), ((Valor.Logico) b).valor());
            default -> 0;
        };
        return descendente ? -c : c;
    }

    private static int tipo(Valor v) {
        return switch (v) {
            case Valor.Numero n -> 0;
            case Valor.Texto t -> 1;
            case Valor.Logico l -> 2;
            case Valor.Error e -> 3;
            case Valor.Vacio vacio -> 4;
        };
    }

    /**
     * Texto para comparar en orden alfabético español: sin mayúsculas ni tildes (Ángel va con la A)
     * y con la ñ detrás de la n. Con compareTo a secas, "Ángel" iría después de "Zoe".
     */
    static String alfabetico(String s) {
        String t = Normalizer.normalize(s.toLowerCase(), Normalizer.Form.NFC).replace("ñ", "n￿");
        return Normalizer.normalize(t, Normalizer.Form.NFD).replaceAll("\\p{M}", "");
    }
}
