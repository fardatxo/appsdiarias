package hoja.modelo;

import hoja.formula.ErrorSintaxis;
import hoja.formula.Evaluador;
import hoja.formula.Expr;
import hoja.formula.Parser;
import hoja.formula.Valor;

import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;
import java.util.Set;
import java.util.SortedMap;
import java.util.TreeMap;
import java.util.TreeSet;

/**
 * Una hoja de cálculo: un mapa disperso de celdas (solo se guardan las que tienen algo).
 *
 * Al cambiar una celda solo se recalculan ella y las que dependen de ella, en orden: primero
 * las que otros necesitan (ver {@link Grafo}). Las celdas que se usan en círculo valen #CICLO!.
 */
public class Hoja {

    /** Lo que el usuario escribió en una celda y, si es fórmula, su árbol ya analizado. */
    public record Celda(String entrada, Expr formula, Valor literal) {
        public boolean esFormula() {
            return formula != null;
        }
    }

    private final SortedMap<Referencia, Celda> celdas = new TreeMap<>();

    private final Map<Referencia, Formato> formatos = new TreeMap<>();
    private final Historial historial = new Historial();

    private final Grafo grafo = new Grafo();
    private final Map<Referencia, Valor> valores = new HashMap<>();
    private List<Referencia> ultimoRecalculo = List.of();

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
        establecerVarias(Collections.singletonMap(ref, entrada));
    }

    /**
     * Escribe varias celdas con un único recálculo. Es "todo o nada": si alguna fórmula está
     * mal escrita, no cambia ninguna.
     */
    public void establecerVarias(Map<Referencia, String> entradas) {
        cambiar(entradas, Map.of());
    }

    /**
     * Cambia a la vez contenidos y formatos (un formato null es "general"). Por aquí pasan todos
     * los cambios de la hoja, y cada llamada es un paso de deshacer.
     */
    public void cambiar(Map<Referencia, String> entradas, Map<Referencia, Formato> nuevosFormatos) {
        Map<Referencia, Celda> nuevas = new TreeMap<>(); // null = borrar
        entradas.forEach((ref, entrada) -> {
            String e = entrada == null ? "" : entrada.strip();
            nuevas.put(ref, e.isEmpty() ? null : interpretar(e));
        });
        Map<Referencia, Historial.Estado> antes = new TreeMap<>();
        Map<Referencia, Historial.Estado> despues = new TreeMap<>();
        Set<Referencia> tocadas = new TreeSet<>(nuevas.keySet());
        tocadas.addAll(nuevosFormatos.keySet());
        for (Referencia ref : tocadas) {
            Historial.Estado viejo = new Historial.Estado(celdas.get(ref), formatos.get(ref));
            Historial.Estado nuevo = new Historial.Estado(
                    nuevas.containsKey(ref) ? nuevas.get(ref) : viejo.celda(),
                    nuevosFormatos.containsKey(ref) ? nuevosFormatos.get(ref) : viejo.formato());
            if (viejo.equals(nuevo)) continue; // escribir lo mismo no es un cambio
            antes.put(ref, viejo);
            despues.put(ref, nuevo);
        }
        if (!despues.isEmpty()) historial.apuntar(new Historial.Cambio(antes, despues));
        aplicar(despues);
    }

    /** Deshace el último cambio y devuelve las celdas que ha tocado (ninguna si no había qué deshacer). */
    public Set<Referencia> deshacer() {
        Historial.Cambio c = historial.deshacer();
        return c == null ? Set.of() : aplicar(c.antes());
    }

    /** Vuelve a aplicar el último cambio deshecho. */
    public Set<Referencia> rehacer() {
        Historial.Cambio c = historial.rehacer();
        return c == null ? Set.of() : aplicar(c.despues());
    }

    /** Deja las celdas en el estado indicado y recalcula las que han cambiado de contenido. */
    private Set<Referencia> aplicar(Map<Referencia, Historial.Estado> estados) {
        List<Referencia> cambiadas = new ArrayList<>();
        estados.forEach((ref, estado) -> {
            if (estado.formato() == null) {
                formatos.remove(ref);
            } else {
                formatos.put(ref, estado.formato());
            }
            Celda celda = estado.celda();
            if (Objects.equals(celda, celdas.get(ref))) return; // solo cambiaba el formato
            if (celda == null) {
                celdas.remove(ref);
            } else {
                celdas.put(ref, celda);
            }
            grafo.actualizar(ref, celda == null ? null : celda.formula());
            cambiadas.add(ref);
        });
        recalcular(cambiadas);
        return estados.keySet();
    }

    /** Vacía la hoja y la llena con estas celdas y formatos (para abrir un fichero). */
    public void reemplazarTodo(Map<Referencia, String> entradas, Map<Referencia, Formato> nuevosFormatos) {
        Map<Referencia, String> cambios = new HashMap<>();
        celdas.keySet().forEach(r -> cambios.put(r, ""));
        cambios.putAll(entradas);
        Map<Referencia, Formato> cambiosFormato = new HashMap<>();
        formatos.keySet().forEach(r -> cambiosFormato.put(r, null));
        cambiosFormato.putAll(nuevosFormatos);
        cambiar(cambios, cambiosFormato);
    }

    /** Pone un formato a todas las celdas de un área; null vuelve al formato general. */
    public void formatear(Area area, Formato formato) {
        if (area.tamano() > Copiador.MAX_CELDAS) {
            throw new IllegalArgumentException("Demasiadas celdas: " + area.tamano() + " (máximo " + Copiador.MAX_CELDAS + ")");
        }
        Map<Referencia, Formato> cambios = new HashMap<>();
        area.celdas().forEach(r -> cambios.put(r, formato));
        cambiar(Map.of(), cambios);
    }

    /** Formato de una celda, o null si es el general. */
    public Formato formato(Referencia ref) {
        return formatos.get(ref);
    }

    public Map<Referencia, Formato> formatos() {
        return Collections.unmodifiableMap(formatos);
    }

    /** El valor de una celda como se ve en la tabla, con su formato aplicado. */
    public String mostrar(Referencia ref) {
        Formato f = formatos.get(ref);
        return f == null ? valor(ref).mostrar() : f.aplicar(valor(ref));
    }

    /** Lanza {@link ErrorSintaxis} si la entrada es una fórmula mal escrita. */
    public static void validar(String entrada) {
        String e = entrada.strip();
        if (!e.isEmpty()) interpretar(e);
    }

    public void establecer(String ref, String entrada) {
        establecer(Referencia.parsear(ref), entrada);
    }

    public void borrar(Referencia ref) {
        establecer(ref, "");
    }

    /** Vacía todas las celdas de un área. Devuelve cuántas tenían algo. */
    public int borrar(Area area) {
        Map<Referencia, String> cambios = new HashMap<>();
        for (Referencia r : celdas.keySet()) {
            if (area.contiene(r)) cambios.put(r, "");
        }
        establecerVarias(cambios);
        return cambios.size();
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
        if (Valor.pareceNumero(e)) {
            return new Celda(e, null, Valor.numero(Double.parseDouble(e)));
        }
        return new Celda(e, null, Valor.texto(e));
    }

    /** Valor calculado de una celda (VACIO si no tiene nada). */
    public Valor valor(Referencia ref) {
        return valores.getOrDefault(ref, Valor.Vacio.VACIO);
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
        return grafo.dependientes(ref);
    }

    /** Un camino como [A1, B1, A1] por cada referencia circular de la hoja. */
    public List<List<Referencia>> ciclos() {
        return grafo.ciclos();
    }

    /** El ciclo en el que está una celda, o lista vacía si no está en ninguno. */
    public List<Referencia> cicloDe(Referencia ref) {
        return grafo.caminoCircular(ref);
    }

    /** Celdas calculadas en el último cambio, en el orden en que se calcularon. */
    public List<Referencia> ultimoRecalculo() {
        return ultimoRecalculo;
    }

    // ---------- recálculo ----------

    /** Recalcula las celdas cambiadas y todo lo que depende de ellas. */
    private void recalcular(Collection<Referencia> cambiadas) {
        Evaluador evaluador = new Evaluador(this::valor);
        List<Referencia> orden = new ArrayList<>();
        for (Grafo.Grupo grupo : grafo.ordenDeRecalculo(cambiadas)) {
            for (Referencia ref : grupo.celdas()) {
                Celda c = celdas.get(ref);
                if (c == null) {
                    valores.remove(ref);
                } else if (grupo.ciclo()) {
                    valores.put(ref, new Valor.Error(Valor.CICLO));
                } else {
                    // Por el orden del grafo, lo que usa esta fórmula ya está calculado
                    valores.put(ref, c.esFormula() ? evaluador.evaluar(c.formula()) : c.literal());
                }
                orden.add(ref);
            }
        }
        ultimoRecalculo = List.copyOf(orden);
    }
}
