package hoja.modelo;

import hoja.formula.Expr;

import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Deque;
import java.util.HashMap;
import java.util.HashSet;
import java.util.Iterator;
import java.util.LinkedHashSet;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeSet;

/**
 * Grafo de dependencias: quién usa a quién. Si B1 contiene =A1*2, hay una flecha A1 → B1
 * ("si cambia A1, hay que recalcular B1").
 *
 * Los rangos se guardan enteros, no celda a celda: =SUMA(A1:A9999) ocupa una entrada y no 9999.
 */
final class Grafo {

    /** Lo que usa cada fórmula. */
    private final Map<Referencia, Expr.Dependencias> usa = new HashMap<>();
    /** El índice inverso: celda → fórmulas que la nombran, y rango → fórmulas que lo nombran. */
    private final Map<Referencia, Set<Referencia>> usadaPor = new HashMap<>();
    private final Map<Area, Set<Referencia>> areaUsadaPor = new HashMap<>();

    /** Apunta las dependencias de una celda (formula = null si ya no tiene fórmula). */
    void actualizar(Referencia celda, Expr formula) {
        Expr.Dependencias antes = usa.remove(celda);
        if (antes != null) {
            antes.sueltas().forEach(r -> quitar(usadaPor, r, celda));
            antes.areas().forEach(a -> quitar(areaUsadaPor, a, celda));
        }
        if (formula != null) {
            Expr.Dependencias ahora = formula.dependencias();
            usa.put(celda, ahora);
            ahora.sueltas().forEach(r -> usadaPor.computeIfAbsent(r, k -> new HashSet<>()).add(celda));
            ahora.areas().forEach(a -> areaUsadaPor.computeIfAbsent(a, k -> new HashSet<>()).add(celda));
        }
    }

    private static <K> void quitar(Map<K, Set<Referencia>> indice, K clave, Referencia celda) {
        Set<Referencia> s = indice.get(clave);
        s.remove(celda);
        if (s.isEmpty()) indice.remove(clave);
    }

    /** Celdas cuya fórmula usa directamente a esta, en orden de lectura. */
    Set<Referencia> dependientes(Referencia ref) {
        Set<Referencia> res = new TreeSet<>(usadaPor.getOrDefault(ref, Set.of()));
        areaUsadaPor.forEach((area, celdas) -> {
            if (area.contiene(ref)) res.addAll(celdas);
        });
        return res;
    }

    /**
     * Todo lo que hay que recalcular si cambian estas celdas (ellas y sus dependientes,
     * directos e indirectos), agrupado y en el orden correcto.
     */
    List<Grupo> ordenDeRecalculo(Collection<Referencia> cambiadas) {
        // 1) Recorrido en anchura. De paso guardamos las flechas al revés: celda → las que usa
        Map<Referencia, List<Referencia>> precedentes = new HashMap<>();
        Set<Referencia> afectadas = new LinkedHashSet<>(cambiadas);
        Deque<Referencia> cola = new ArrayDeque<>(afectadas);
        while (!cola.isEmpty()) {
            Referencia r = cola.remove();
            for (Referencia d : dependientes(r)) {
                precedentes.computeIfAbsent(d, k -> new ArrayList<>()).add(r);
                if (afectadas.add(d)) cola.add(d);
            }
        }
        // 2) Orden topológico
        return new Tarjan(precedentes).ejecutar(afectadas);
    }

    /** Una celda suelta o, si ciclo es true, las celdas que se usan unas a otras en círculo. */
    record Grupo(List<Referencia> celdas, boolean ciclo) {}

    /** Un camino circular por cada grupo de celdas que forman ciclo. */
    List<List<Referencia>> ciclos() {
        List<List<Referencia>> res = new ArrayList<>();
        for (Grupo g : ordenDeRecalculo(new TreeSet<>(usa.keySet()))) {
            if (g.ciclo()) res.add(caminoCircular(g.celdas().stream().min(Referencia::compareTo).orElseThrow()));
        }
        res.sort((a, b) -> a.get(0).compareTo(b.get(0)));
        return res;
    }

    /**
     * El camino más corto que sale de una celda y vuelve a ella siguiendo "usa a":
     * [A1, B1, A1]. Lista vacía si la celda no está en ningún ciclo.
     */
    List<Referencia> caminoCircular(Referencia inicio) {
        // Vamos de inicio hacia sus dependientes y reconstruimos hacia atrás: así sale ya en orden "usa a"
        Map<Referencia, Referencia> vieneDe = new HashMap<>();
        Deque<Referencia> cola = new ArrayDeque<>(List.of(inicio));
        while (!cola.isEmpty()) {
            Referencia r = cola.remove();
            for (Referencia d : dependientes(r)) {
                if (vieneDe.putIfAbsent(d, r) != null) continue;
                if (d.equals(inicio)) {
                    List<Referencia> camino = new ArrayList<>(List.of(inicio));
                    Referencia paso = inicio;
                    do {
                        paso = vieneDe.get(paso);
                        camino.add(paso);
                    } while (!paso.equals(inicio));
                    return camino;
                }
                cola.add(d);
            }
        }
        return List.of();
    }

    /**
     * Algoritmo de Tarjan: encuentra los grupos de nodos conectados en círculo (componentes
     * fuertemente conexas). Como seguimos las flechas "usa a", cada grupo sale DESPUÉS de
     * todos los que necesita: es justo el orden topológico para calcular.
     *
     * Está escrito con una pila propia en vez de recursión para que una cadena de miles de
     * celdas (A2=A1, A3=A2...) no provoque un StackOverflowError.
     */
    private static final class Tarjan {
        private final Map<Referencia, List<Referencia>> aristas;
        private final Map<Referencia, Integer> indice = new HashMap<>();
        /** El índice más bajo que se alcanza desde cada nodo: si es menor que el suyo, hay un ciclo. */
        private final Map<Referencia, Integer> minimo = new HashMap<>();
        private final Deque<Referencia> pendientes = new ArrayDeque<>();
        private final Set<Referencia> enPendientes = new HashSet<>();
        private final List<Grupo> grupos = new ArrayList<>();

        /** Una "llamada" de la recursión simulada: el nodo y los vecinos que le quedan por mirar. */
        private record Marco(Referencia nodo, Iterator<Referencia> vecinos) {}

        Tarjan(Map<Referencia, List<Referencia>> aristas) {
            this.aristas = aristas;
        }

        List<Grupo> ejecutar(Collection<Referencia> nodos) {
            for (Referencia n : nodos) {
                if (!indice.containsKey(n)) visitar(n);
            }
            return grupos;
        }

        private void visitar(Referencia raiz) {
            Deque<Marco> pila = new ArrayDeque<>();
            pila.push(entrar(raiz));
            while (!pila.isEmpty()) {
                Marco m = pila.peek();
                if (m.vecinos().hasNext()) {
                    Referencia v = m.vecinos().next();
                    if (!indice.containsKey(v)) {
                        pila.push(entrar(v));
                    } else if (enPendientes.contains(v)) {
                        minimo.merge(m.nodo(), indice.get(v), Math::min);
                    }
                } else {
                    pila.pop();
                    if (!pila.isEmpty()) minimo.merge(pila.peek().nodo(), minimo.get(m.nodo()), Math::min);
                    if (minimo.get(m.nodo()).equals(indice.get(m.nodo()))) cerrarGrupo(m.nodo());
                }
            }
        }

        private Marco entrar(Referencia n) {
            int i = indice.size();
            indice.put(n, i);
            minimo.put(n, i);
            pendientes.push(n);
            enPendientes.add(n);
            return new Marco(n, aristas.getOrDefault(n, List.of()).iterator());
        }

        private void cerrarGrupo(Referencia cabeza) {
            List<Referencia> celdas = new ArrayList<>();
            Referencia r;
            do {
                r = pendientes.pop();
                enPendientes.remove(r);
                celdas.add(r);
            } while (!r.equals(cabeza));
            // Una celda sola también es un ciclo si se usa a sí misma (=A1 escrito en A1)
            boolean ciclo = celdas.size() > 1 || aristas.getOrDefault(cabeza, List.of()).contains(cabeza);
            grupos.add(new Grupo(celdas, ciclo));
        }
    }
}
