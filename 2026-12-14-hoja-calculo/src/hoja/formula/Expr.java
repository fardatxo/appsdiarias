package hoja.formula;

import hoja.modelo.Area;
import hoja.modelo.Referencia;

import java.util.LinkedHashSet;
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
    record Rango(Area area) implements Expr {}

    /** Un error escrito en la fórmula: aparece al copiar (=A1 copiada fuera de la hoja da =#REF!). */
    record Error(String codigo) implements Expr {}

    record Unaria(String op, Expr operando) implements Expr {}

    record Binaria(String op, Expr izquierda, Expr derecha) implements Expr {}

    record Llamada(String nombre, List<Expr> argumentos) implements Expr {}

    /** Lo que usa una fórmula: celdas nombradas una a una y rangos (sin expandir). */
    record Dependencias(Set<Referencia> sueltas, Set<Area> areas) {}

    default Dependencias dependencias() {
        Dependencias d = new Dependencias(new TreeSet<>(), new LinkedHashSet<>());
        recoger(this, d);
        return d;
    }

    /** Todas las celdas de las que depende la expresión (las de los rangos incluidas). */
    default Set<Referencia> referencias() {
        Dependencias d = dependencias();
        Set<Referencia> res = new TreeSet<>(d.sueltas());
        d.areas().forEach(a -> res.addAll(a.celdas()));
        return res;
    }

    private static void recoger(Expr e, Dependencias d) {
        switch (e) {
            case Ref r -> d.sueltas().add(r.ref());
            case Rango r -> d.areas().add(r.area());
            case Unaria u -> recoger(u.operando(), d);
            case Binaria b -> {
                recoger(b.izquierda(), d);
                recoger(b.derecha(), d);
            }
            case Llamada l -> l.argumentos().forEach(a -> recoger(a, d));
            case Numero n -> { }
            case Texto t -> { }
            case Logico l -> { }
            case Error err -> { }
        }
    }

    /** Vuelve a escribir la expresión como texto, con paréntesis explícitos (útil para depurar y en tests). */
    default String aTexto() {
        return switch (this) {
            case Numero n -> Valor.formatearNumero(n.valor());
            case Texto t -> "\"" + t.valor().replace("\"", "\"\"") + "\"";
            case Logico l -> l.valor() ? "VERDADERO" : "FALSO";
            case Ref r -> r.ref().toString();
            case Rango r -> r.area().toString();
            case Error err -> err.codigo();
            case Unaria u -> "(" + u.op() + u.operando().aTexto() + ")";
            case Binaria b -> "(" + b.izquierda().aTexto() + b.op() + b.derecha().aTexto() + ")";
            case Llamada l -> l.nombre() + "(" + l.argumentos().stream().map(Expr::aTexto).collect(Collectors.joining(";")) + ")";
        };
    }
}
