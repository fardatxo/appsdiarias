package hoja.modelo;

import hoja.formula.Desplazador;

import java.util.HashMap;
import java.util.Map;

/** Copiar y rellenar celdas ajustando las referencias de las fórmulas. */
public final class Copiador {

    /** Tope de celdas por operación, para no llenar la memoria con un rellenar A1:ZZ9999. */
    static final int MAX_CELDAS = 100_000;

    private Copiador() {}

    /**
     * Copia un área en otra. Si el destino es una sola celda, es la esquina donde se pega;
     * si es un área mayor, el origen se repite hasta llenarla (su tamaño debe ser múltiplo).
     * Devuelve el área escrita.
     */
    public static Area copiar(Hoja hoja, Area origen, Area destino) {
        if (destino.tamano() == 1) {
            destino = new Area(destino.desde(),
                    destino.desde().mover(origen.columnas() - 1, origen.filas() - 1));
        }
        if (destino.columnas() % origen.columnas() != 0 || destino.filas() % origen.filas() != 0) {
            throw new IllegalArgumentException("El destino " + destino + " no es múltiplo del origen " + origen);
        }
        if (destino.tamano() > MAX_CELDAS) {
            throw new IllegalArgumentException("Demasiadas celdas: " + destino.tamano() + " (máximo " + MAX_CELDAS + ")");
        }
        // Primero se calculan todas las entradas y luego se escriben: así origen y destino pueden solaparse
        Map<Referencia, String> cambios = new HashMap<>();
        Map<Referencia, Formato> formatos = new HashMap<>();
        for (Referencia d : destino.celdas()) {
            int dc = (d.columna() - destino.desde().columna()) % origen.columnas();
            int df = (d.fila() - destino.desde().fila()) % origen.filas();
            Referencia o = origen.desde().mover(dc, df);
            String entrada = hoja.entrada(o);
            if (entrada.startsWith("=")) {
                entrada = "=" + Desplazador.desplazar(entrada.substring(1),
                        d.columna() - o.columna(), d.fila() - o.fila());
            }
            cambios.put(d, entrada);
            formatos.put(d, hoja.formato(o));
        }
        hoja.cambiar(cambios, formatos);
        return destino;
    }

    /** Copia la primera fila del área hacia abajo o, si solo hay una fila, la primera celda hacia la derecha. */
    public static Area rellenar(Hoja hoja, Area area) {
        if (area.tamano() == 1) {
            throw new IllegalArgumentException("Para rellenar hace falta un rango, por ejemplo D2:D10");
        }
        Referencia a = area.desde();
        Area origen = area.filas() > 1
                ? new Area(a, new Referencia(area.hasta().columna(), a.fila()))
                : new Area(a, a);
        return copiar(hoja, origen, area);
    }
}
