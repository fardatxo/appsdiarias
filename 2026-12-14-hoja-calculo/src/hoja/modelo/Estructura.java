package hoja.modelo;

import hoja.formula.Desplazador;
import hoja.formula.Desplazador.Eje;

import java.util.HashMap;
import java.util.Map;
import java.util.function.IntUnaryOperator;
import java.util.function.UnaryOperator;

/**
 * Insertar y eliminar filas o columnas enteras. Las celdas se mueven y TODAS las fórmulas de la
 * hoja se ajustan para seguir apuntando a lo mismo, aunque ellas no se muevan.
 */
public final class Estructura {

    private static final int ELIMINADA = -1;

    private Estructura() {}

    /** Inserta n filas o columnas vacías delante de la posición p (que empieza en 0). */
    public static void insertar(Hoja hoja, Eje eje, int p, int n) {
        comprobar(eje, p, n);
        for (Referencia r : hoja.celdas().keySet()) {
            if (indice(r, eje) >= p && indice(r, eje) + n >= eje.maximo) {
                throw new IllegalArgumentException("No se puede insertar: " + r + " se saldría de la hoja");
            }
        }
        mover(hoja, eje, i -> i < p ? i : i + n, f -> Desplazador.insertar(f, eje, p, n));
    }

    /** Elimina n filas o columnas desde la posición p. Las fórmulas que las usaban dan #REF!. */
    public static void eliminar(Hoja hoja, Eje eje, int p, int n) {
        comprobar(eje, p, n);
        mover(hoja, eje, i -> i < p ? i : i < p + n ? ELIMINADA : i - n, f -> Desplazador.eliminar(f, eje, p, n));
    }

    private static void comprobar(Eje eje, int p, int n) {
        if (p < 0 || n < 1 || n > eje.maximo - p) { // así escrito, n muy grande no desborda el int
            throw new IllegalArgumentException("Posición o cantidad fuera de la hoja");
        }
    }

    private static int indice(Referencia r, Eje eje) {
        return eje == Eje.FILA ? r.fila() : r.columna();
    }

    private static void mover(Hoja hoja, Eje eje, IntUnaryOperator nuevoIndice, UnaryOperator<String> ajustar) {
        // Primero todo vacío y encima lo que se queda: lo que no se mueve vuelve a su sitio
        Map<Referencia, String> entradas = new HashMap<>();
        hoja.celdas().keySet().forEach(r -> entradas.put(r, ""));
        hoja.celdas().forEach((r, celda) -> {
            Referencia destino = destino(r, eje, nuevoIndice);
            if (destino == null) return;
            entradas.put(destino, celda.esFormula() ? "=" + ajustar.apply(celda.entrada().substring(1)) : celda.entrada());
        });

        Map<Referencia, Formato> formatos = new HashMap<>();
        hoja.formatos().keySet().forEach(r -> formatos.put(r, null));
        hoja.formatos().forEach((r, f) -> {
            Referencia destino = destino(r, eje, nuevoIndice);
            if (destino != null) formatos.put(destino, f);
        });
        hoja.cambiar(entradas, formatos);
    }

    /** Dónde acaba una celda, o null si desaparece (eliminada, o un formato empujado fuera de la hoja). */
    private static Referencia destino(Referencia r, Eje eje, IntUnaryOperator nuevoIndice) {
        int i = nuevoIndice.applyAsInt(indice(r, eje));
        if (i == ELIMINADA || i >= eje.maximo) return null;
        return eje == Eje.FILA ? new Referencia(r.columna(), i) : new Referencia(i, r.fila());
    }
}
