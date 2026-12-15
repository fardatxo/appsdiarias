package hoja.modelo;

import java.util.ArrayList;
import java.util.List;

/** Un rectángulo de celdas como A1:B3. "desde" es siempre la esquina superior izquierda. */
public record Area(Referencia desde, Referencia hasta) {

    /** Normaliza las esquinas: C3:A1 es lo mismo que A1:C3. */
    public Area {
        Referencia a = new Referencia(Math.min(desde.columna(), hasta.columna()), Math.min(desde.fila(), hasta.fila()));
        Referencia b = new Referencia(Math.max(desde.columna(), hasta.columna()), Math.max(desde.fila(), hasta.fila()));
        desde = a;
        hasta = b;
    }

    /** Lee "A1:B3" o una sola celda "A1" (un área de 1×1). */
    public static Area parsear(String texto) {
        String[] partes = texto.strip().split(":", -1);
        if (partes.length > 2) throw new IllegalArgumentException("Rango no válido: " + texto);
        Referencia a = Referencia.parsear(partes[0]);
        return new Area(a, partes.length == 2 ? Referencia.parsear(partes[1]) : a);
    }

    public int columnas() {
        return hasta.columna() - desde.columna() + 1;
    }

    public int filas() {
        return hasta.fila() - desde.fila() + 1;
    }

    public int tamano() {
        return columnas() * filas();
    }

    public boolean contiene(Referencia r) {
        return r.columna() >= desde.columna() && r.columna() <= hasta.columna()
                && r.fila() >= desde.fila() && r.fila() <= hasta.fila();
    }

    /** Todas las celdas, por filas. */
    public List<Referencia> celdas() {
        List<Referencia> lista = new ArrayList<>(tamano());
        for (int f = desde.fila(); f <= hasta.fila(); f++) {
            for (int c = desde.columna(); c <= hasta.columna(); c++) {
                lista.add(new Referencia(c, f));
            }
        }
        return lista;
    }

    @Override
    public String toString() {
        return desde + ":" + hasta;
    }
}
