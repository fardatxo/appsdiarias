package hoja.modelo;

import hoja.formula.ErrorSintaxis;
import hoja.formula.Evaluador;
import hoja.formula.Expr;
import hoja.formula.Parser;
import hoja.formula.Valor;

import java.util.Collections;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Map;
import java.util.Optional;
import java.util.Set;
import java.util.SortedMap;
import java.util.TreeMap;

/**
 * Una hoja de cálculo: un mapa disperso de celdas (solo se guardan las que tienen algo).
 *
 * Día 1: cada cambio recalcula toda la hoja. Los valores se calculan "bajo demanda" y se
 * guardan en una caché; si al calcular una celda volvemos a pedir esa misma celda,
 * hay una referencia circular y el resultado es #CICLO!.
 */
public class Hoja {

    /** Lo que el usuario escribió en una celda y, si es fórmula, su árbol ya analizado. */
    public record Celda(String entrada, Expr formula, Valor literal) {
        public boolean esFormula() {
            return formula != null;
        }
    }

    private final SortedMap<Referencia, Celda> celdas = new TreeMap<>();

    // Estado del recálculo
    private final Map<Referencia, Valor> cache = new HashMap<>();
    private final Set<Referencia> enCurso = new HashSet<>();

    /**
     * Escribe en una celda. Reglas:
     * <ul>
     *   <li>"" → borra la celda</li>
     *   <li>"=..." → fórmula (si está mal escrita lanza {@link ErrorSintaxis} y la celda no cambia)</li>
     *   <li>un número ("3", "-2.5", "1e3") → número</li>
     *   <li>VERDADERO / FALSO → valor lógico</li>
     *   <li>"'..." → texto literal aunque parezca número (el apóstrofo no se guarda en el valor)</li>
     *   <li>cualquier otra cosa → texto</li>
     * </ul>
     */
    public void establecer(Referencia ref, String entrada) {
        String e = entrada == null ? "" : entrada.strip();
        if (e.isEmpty()) {
            celdas.remove(ref);
        } else {
            celdas.put(ref, interpretar(e));
        }
        recalcular();
    }

    public void establecer(String ref, String entrada) {
        establecer(Referencia.parsear(ref), entrada);
    }

    public void borrar(Referencia ref) {
        establecer(ref, "");
    }

    /** Convierte lo que se escribe en una celda en su contenido. */
    static Celda interpretar(String e) {
        if (e.startsWith("=")) {
            return new Celda(e, Parser.parsear(e.substring(1)), null);
        }
        if (e.startsWith("'")) {
            return new Celda(e, null, Valor.texto(e.substring(1)));
        }
        if (e.equalsIgnoreCase("VERDADERO") || e.equalsIgnoreCase("FALSO")) {
            return new Celda(e.toUpperCase(), null, Valor.logico(e.equalsIgnoreCase("VERDADERO")));
        }
        if (pareceNumero(e)) {
            return new Celda(e, null, Valor.numero(Double.parseDouble(e)));
        }
        return new Celda(e, null, Valor.texto(e));
    }

    private static boolean pareceNumero(String s) {
        // Evitamos Double.parseDouble directamente porque acepta cosas como "NaN", "Infinity" o "1d"
        return s.matches("[+-]?(\\d+\\.?\\d*|\\.\\d+)([eE][+-]?\\d+)?");
    }

    /** Valor calculado de una celda (VACIO si no tiene nada). */
    public Valor valor(Referencia ref) {
        Valor v = cache.get(ref);
        if (v != null) return v;
        return calcular(ref);
    }

    public Valor valor(String ref) {
        return valor(Referencia.parsear(ref));
    }

    public Optional<Celda> celda(Referencia ref) {
        return Optional.ofNullable(celdas.get(ref));
    }

    /** Lo que el usuario escribió ("" si la celda está vacía). */
    public String entrada(Referencia ref) {
        Celda c = celdas.get(ref);
        return c == null ? "" : c.entrada();
    }

    /** Celdas con contenido, en orden de lectura (por filas). */
    public SortedMap<Referencia, Celda> celdas() {
        return Collections.unmodifiableSortedMap(celdas);
    }

    public boolean estaVacia() {
        return celdas.isEmpty();
    }

    /** Última columna y última fila usadas (o null si la hoja está vacía). */
    public Referencia esquinaInferiorDerecha() {
        if (celdas.isEmpty()) return null;
        int maxCol = 0;
        int maxFila = 0;
        for (Referencia r : celdas.keySet()) {
            maxCol = Math.max(maxCol, r.columna());
            maxFila = Math.max(maxFila, r.fila());
        }
        return new Referencia(maxCol, maxFila);
    }

    /** Celdas que una celda usa directamente en su fórmula. */
    public Set<Referencia> precedentes(Referencia ref) {
        Celda c = celdas.get(ref);
        return c != null && c.esFormula() ? c.formula().referencias() : Set.of();
    }

    /** Celdas cuya fórmula usa directamente a esta celda. */
    public Set<Referencia> dependientes(Referencia ref) {
        Set<Referencia> res = new java.util.TreeSet<>();
        for (Map.Entry<Referencia, Celda> e : celdas.entrySet()) {
            if (e.getValue().esFormula() && e.getValue().formula().referencias().contains(ref)) {
                res.add(e.getKey());
            }
        }
        return res;
    }

    // ---------- recálculo ----------

    /** Vacía la caché y vuelve a calcular todas las celdas. */
    public void recalcular() {
        cache.clear();
        enCurso.clear();
        for (Referencia r : celdas.keySet()) {
            valor(r);
        }
    }

    private Valor calcular(Referencia ref) {
        Celda c = celdas.get(ref);
        if (c == null) return Valor.Vacio.VACIO;
        if (!c.esFormula()) {
            cache.put(ref, c.literal());
            return c.literal();
        }
        if (!enCurso.add(ref)) {
            // Ya estábamos calculando esta celda más arriba en la pila: referencia circular
            return new Valor.Error(Valor.CICLO);
        }
        Valor v;
        try {
            v = new Evaluador(this::valor).evaluar(c.formula());
        } finally {
            enCurso.remove(ref);
        }
        // Si la celda forma parte de un ciclo, todas las del ciclo deben mostrar #CICLO!
        // (no solo la primera que lo detecta), así que una celda que recibió #CICLO!
        // a través de una referencia también se queda con ese error.
        cache.put(ref, v);
        return v;
    }
}
