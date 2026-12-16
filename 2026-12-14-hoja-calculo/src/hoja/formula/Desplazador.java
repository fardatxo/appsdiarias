package hoja.formula;

import hoja.formula.Lexer.Tipo;
import hoja.formula.Lexer.Token;
import hoja.modelo.Referencia;

import java.util.List;

/**
 * Reescribe las referencias de una fórmula cuando algo se mueve:
 * <ul>
 *   <li>{@link #desplazar}: al copiarla. =A1*$B$1 una fila más abajo da =A2*$B$1.</li>
 *   <li>{@link #insertar} y {@link #eliminar}: al meter o quitar filas o columnas. Aquí el $ da
 *       igual, porque la celda a la que apunta se ha movido de verdad.</li>
 *   <li>{@link #cambiarFila}: al ordenar. Solo se ajusta lo que apunta a la propia fila.</li>
 * </ul>
 *
 * Trabaja sobre los tokens y no sobre el árbol para respetar los espacios y paréntesis
 * que escribió el usuario, y para no tocar textos como "A1".
 *
 * Todas las fórmulas van sin el '=' inicial.
 */
public final class Desplazador {

    /** Una referencia tal como está escrita, recordando sus $. */
    private record Escrita(int columna, int fila, boolean colFija, boolean filaFija) {
        static Escrita de(String texto) {
            Referencia r = Referencia.parsear(texto);
            return new Escrita(r.columna(), r.fila(), texto.startsWith("$"), texto.lastIndexOf('$') > 0);
        }

        Escrita con(int nuevaCol, int nuevaFila) {
            return new Escrita(nuevaCol, nuevaFila, colFija, filaFija);
        }

        int indice(Eje eje) {
            return eje == Eje.FILA ? fila : columna;
        }

        Escrita conIndice(Eje eje, int i) {
            return eje == Eje.FILA ? con(columna, i) : con(i, fila);
        }

        boolean cabe() {
            return columna >= 0 && columna < Referencia.MAX_COLUMNAS && fila >= 0 && fila < Referencia.MAX_FILAS;
        }

        @Override
        public String toString() {
            return (colFija ? "$" : "") + Referencia.letrasDeColumna(columna) + (filaFija ? "$" : "") + (fila + 1);
        }
    }

    /** Filas o columnas: insertar y eliminar es lo mismo en las dos direcciones. */
    public enum Eje {
        FILA(Referencia.MAX_FILAS), COLUMNA(Referencia.MAX_COLUMNAS);

        public final int maximo;

        Eje(int maximo) {
            this.maximo = maximo;
        }
    }

    /** Qué hacer con cada referencia. Devolver null significa #REF!. */
    private interface Regla {
        Escrita celda(Escrita e);

        /** Un rango se trata entero: si una esquina se pierde, todo el rango es #REF!. */
        default Escrita[] rango(Escrita a, Escrita b) {
            Escrita na = celda(a);
            Escrita nb = celda(b);
            return na == null || nb == null ? null : new Escrita[] {na, nb};
        }
    }

    private Desplazador() {}

    /** Para copiar: mueve lo que no lleva $. Lo que se sale de la hoja se convierte en #REF!. */
    public static String desplazar(String formula, int dCol, int dFila) {
        return reescribir(formula, e ->
                e.con(e.columna + (e.colFija ? 0 : dCol), e.fila + (e.filaFija ? 0 : dFila)));
    }

    /** Para ordenar: la fórmula pasa de una fila a otra y las referencias a su misma fila la siguen. */
    public static String cambiarFila(String formula, int deFila, int aFila) {
        return reescribir(formula, new Regla() {
            @Override
            public Escrita celda(Escrita e) {
                return e.fila == deFila && !e.filaFija ? e.con(e.columna, aFila) : e;
            }

            @Override
            public Escrita[] rango(Escrita a, Escrita b) {
                // A2:C2 sigue a su fila, pero A2:A9 es un bloque que no se mueve
                return a.fila == b.fila ? Regla.super.rango(a, b) : new Escrita[] {a, b};
            }
        });
    }

    /** Se han insertado n filas (o columnas) delante de la posición p. */
    public static String insertar(String formula, Eje eje, int p, int n) {
        return reescribir(formula, new Regla() {
            @Override
            public Escrita celda(Escrita e) {
                int i = e.indice(eje);
                return i < p ? e : e.conIndice(eje, i + n);
            }

            @Override
            public Escrita[] rango(Escrita a, Escrita b) {
                // A1:A9999 no puede crecer más: el final se queda en el borde de la hoja
                Escrita na = celda(a);
                Escrita nb = celda(b);
                if (!na.cabe() && !nb.cabe()) return null;
                int tope = eje.maximo - 1;
                return new Escrita[] {
                        na.conIndice(eje, Math.min(tope, na.indice(eje))),
                        nb.conIndice(eje, Math.min(tope, nb.indice(eje)))};
            }
        });
    }

    /** Se han eliminado n filas (o columnas) desde la posición p: [p, p + n). */
    public static String eliminar(String formula, Eje eje, int p, int n) {
        return reescribir(formula, new Regla() {
            @Override
            public Escrita celda(Escrita e) {
                int i = e.indice(eje);
                if (i < p) return e;
                return i < p + n ? null : e.conIndice(eje, i - n);
            }

            @Override
            public Escrita[] rango(Escrita a, Escrita b) {
                // El rango encoge: SUMA(A1:A5) sin la fila 5 es SUMA(A1:A4). Solo es #REF! si no queda nada
                boolean enOrden = a.indice(eje) <= b.indice(eje); // se puede escribir A5:A1
                Escrita ini = enOrden ? a : b;
                Escrita fin = enOrden ? b : a;
                int i = ini.indice(eje);
                int f = fin.indice(eje);
                int ni = i < p ? i : Math.max(p, i - n);
                int nf = f < p ? f : Math.max(p - 1, f - n);
                if (ni > nf) return null;
                ini = ini.conIndice(eje, ni);
                fin = fin.conIndice(eje, nf);
                return enOrden ? new Escrita[] {ini, fin} : new Escrita[] {fin, ini};
            }
        });
    }

    private static String reescribir(String formula, Regla regla) {
        List<Token> tokens = Lexer.tokenizar(formula);
        StringBuilder sb = new StringBuilder();
        int copiado = 0; // hasta dónde llevamos copiado el texto original
        for (int i = 0; i < tokens.size(); i++) {
            Token t = tokens.get(i);
            if (t.tipo() != Tipo.REF) continue;
            sb.append(formula, copiado, t.posicion());
            Escrita e = Escrita.de(t.texto());
            Token ultimo = t;
            Escrita[] nuevas;
            if (tokens.get(i + 1).tipo() == Tipo.DOS_PUNTOS && tokens.get(i + 2).tipo() == Tipo.REF) {
                ultimo = tokens.get(i + 2);
                nuevas = regla.rango(e, Escrita.de(ultimo.texto()));
                i += 2;
            } else {
                Escrita nueva = regla.celda(e);
                nuevas = nueva == null ? null : new Escrita[] {nueva};
            }
            sb.append(aTexto(nuevas));
            copiado = ultimo.posicion() + ultimo.texto().length();
        }
        return sb.append(formula.substring(copiado)).toString();
    }

    private static String aTexto(Escrita[] refs) {
        if (refs == null) return Valor.REF;
        for (Escrita e : refs) {
            if (!e.cabe()) return Valor.REF;
        }
        return refs.length == 1 ? refs[0].toString() : refs[0] + ":" + refs[1];
    }
}
