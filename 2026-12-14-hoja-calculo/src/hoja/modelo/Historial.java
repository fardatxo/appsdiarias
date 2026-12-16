package hoja.modelo;

import java.util.ArrayDeque;
import java.util.Deque;
import java.util.Map;

/**
 * Deshacer y rehacer con dos pilas. No se guarda una copia de la hoja en cada paso, solo las
 * celdas que cambiaron, con su contenido de antes y de después.
 */
final class Historial {

    static final int MAX_PASOS = 100;

    /** Contenido y formato de una celda. Los dos pueden ser null (celda vacía, formato general). */
    record Estado(Hoja.Celda celda, Formato formato) {}

    /** Un paso: las celdas tocadas, antes y después (los dos mapas tienen las mismas claves). */
    record Cambio(Map<Referencia, Estado> antes, Map<Referencia, Estado> despues) {}

    private final Deque<Cambio> hechos = new ArrayDeque<>();
    private final Deque<Cambio> deshechos = new ArrayDeque<>();

    /** Apunta un cambio nuevo. Lo que estaba deshecho ya no se puede rehacer: la historia va por otro camino. */
    void apuntar(Cambio c) {
        hechos.push(c);
        deshechos.clear();
        if (hechos.size() > MAX_PASOS) hechos.removeLast();
    }

    /** Saca el último cambio para deshacerlo, o null si no hay. */
    Cambio deshacer() {
        return pasar(hechos, deshechos);
    }

    /** Saca el último cambio deshecho para volver a aplicarlo, o null si no hay. */
    Cambio rehacer() {
        return pasar(deshechos, hechos);
    }

    private static Cambio pasar(Deque<Cambio> de, Deque<Cambio> a) {
        if (de.isEmpty()) return null;
        Cambio c = de.pop();
        a.push(c);
        return c;
    }
}
