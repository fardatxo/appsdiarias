package hoja.formula;

import hoja.modelo.Referencia;

import java.util.List;
import java.util.Set;
import java.util.TreeSet;
import java.util.stream.Collectors;

/**
 * Árbol de sintaxis abstracta (AST) de una fórmula.
 * "=A1+2*B1" se convierte en Binaria(+, Ref(A1), Binaria(*, Numero(2), Ref(B1))).
 */
public sealed interface Expr {

    record Numero(double valor) implements Expr {}

    record Texto(String valor) implements Expr {}

    record Logico(boolean valor) implements Expr {}

    record Ref(Referencia ref) implements Expr {}

    /** A1:B3 — solo tiene sentido como argumento de una función. */
    record Rango(Referencia desde, Referencia hasta) implements Expr {
        /** Normaliza el rango para que "desde" sea la esquina superior izquierda. */
        public Rango {
            Referencia a = new Referencia(Math.min(desde.columna(), hasta.columna()), Math.min(desde.fila(), hasta.fila()));
            Referencia b = new Referencia(Math.max(desde.columna(), hasta.columna()), Math.max(desde.fila(), hasta.fila()));
            desde = a;
            hasta = b;
        }

        /** Todas las celdas del rango, por filas. */
        public List<Referencia> celdas() {
            List<Referencia> lista = new java.util.ArrayList<>();
            for (int f = desde.fila(); f <= hasta.fila(); f++) {
                for (int c = desde.columna(); c <= hasta.columna(); c++) {
                    lista.add(new Referencia(c, f));
                }
            }
            return lista;
        }
    }

    record Unaria(String op, Expr operando) implements Expr {}

    record Binaria(String op, Expr izquierda, Expr derecha) implements Expr {}

    record Llamada(String nombre, List<Expr> argumentos) implements Expr {}

    /** Celdas de las que depende la expresión (las de los rangos incluidas). */
    default Set<Referencia> referencias() {
        Set<Referencia> res = new TreeSet<>();
        recoger(this, res);
        return res;
    }

    private static void recoger(Expr e, Set<Referencia> res) {
        switch (e) {
            case Ref r -> res.add(r.ref());
            case Rango r -> res.addAll(r.celdas());
            case Unaria u -> recoger(u.operando(), res);
            case Binaria b -> {
                recoger(b.izquierda(), res);
                recoger(b.derecha(), res);
            }
            case Llamada l -> l.argumentos().forEach(a -> recoger(a, res));
            case Numero n -> { }
            case Texto t -> { }
            case Logico l -> { }
        }
    }

    /** Vuelve a escribir la expresión como texto, con paréntesis explícitos (útil para depurar y en tests). */
    default String aTexto() {
        return switch (this) {
            case Numero n -> Valor.formatearNumero(n.valor());
            case Texto t -> "\"" + t.valor().replace("\"", "\"\"") + "\"";
            case Logico l -> l.valor() ? "VERDADERO" : "FALSO";
            case Ref r -> r.ref().toString();
            case Rango r -> r.desde() + ":" + r.hasta();
            case Unaria u -> "(" + u.op() + u.operando().aTexto() + ")";
            case Binaria b -> "(" + b.izquierda().aTexto() + b.op() + b.derecha().aTexto() + ")";
            case Llamada l -> l.nombre() + "(" + l.argumentos().stream().map(Expr::aTexto).collect(Collectors.joining(";")) + ")";
        };
    }
}
