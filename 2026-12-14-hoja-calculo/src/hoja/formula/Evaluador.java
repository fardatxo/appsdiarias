package hoja.formula;

import hoja.modelo.Referencia;

import java.util.ArrayList;
import java.util.List;

/**
 * Recorre el árbol de una fórmula y calcula su valor.
 * No sabe nada de la hoja: pide el valor de cada celda a través de {@link Contexto}.
 */
public final class Evaluador {

    /** De dónde saca el evaluador el valor de una celda. */
    @FunctionalInterface
    public interface Contexto {
        Valor valorDe(Referencia ref);
    }

    private final Contexto contexto;

    public Evaluador(Contexto contexto) {
        this.contexto = contexto;
    }

    /** Evalúa y devuelve siempre un valor: los errores se convierten en {@link Valor.Error}. */
    public Valor evaluar(Expr e) {
        try {
            Valor v = valor(e);
            // Comprobación final de números raros (1/0 ya se controla, pero p. ej. (-1)^0.5 da NaN)
            if (v instanceof Valor.Numero n && (Double.isNaN(n.valor()) || Double.isInfinite(n.valor()))) {
                return new Valor.Error(Valor.NUM);
            }
            return v;
        } catch (ErrorFormula err) {
            return new Valor.Error(err.codigo());
        }
    }

    /** Evalúa una subexpresión; lanza {@link ErrorFormula} si hay error. Lo usan también las funciones. */
    Valor valor(Expr e) {
        return switch (e) {
            case Expr.Numero n -> Valor.numero(n.valor());
            case Expr.Texto t -> Valor.texto(t.valor());
            case Expr.Logico l -> Valor.logico(l.valor());
            case Expr.Ref r -> propagar(contexto.valorDe(r.ref()));
            // Un rango suelto (=A1:A3) no es un valor: solo vale dentro de una función
            case Expr.Rango r -> throw new ErrorFormula(Valor.VALOR);
            case Expr.Error err -> throw new ErrorFormula(err.codigo());
            case Expr.Unaria u -> unaria(u);
            case Expr.Binaria b -> binaria(b);
            case Expr.Llamada l -> Funciones.llamar(l.nombre(), l.argumentos(), this);
        };
    }

    /**
     * Valores de los argumentos de una función "de agregado" (SUMA, MAX...):
     * los rangos se expanden en la lista de sus celdas.
     * Devuelve también si cada valor venía de un rango, porque las reglas cambian
     * (en un rango se ignoran textos; escrito a mano, un texto no numérico es #VALOR!).
     */
    List<Argumento> expandir(List<Expr> args) {
        List<Argumento> res = new ArrayList<>();
        for (Expr a : args) {
            if (a instanceof Expr.Rango r) {
                for (Referencia ref : r.area().celdas()) {
                    res.add(new Argumento(propagar(contexto.valorDe(ref)), true));
                }
            } else if (a instanceof Expr.Ref r) {
                res.add(new Argumento(propagar(contexto.valorDe(r.ref())), true));
            } else {
                res.add(new Argumento(valor(a), false));
            }
        }
        return res;
    }

    /** Valor de una celda tal cual, sin propagar los errores (CONTAR.SI los salta). */
    Valor valorCrudo(Referencia ref) {
        return contexto.valorDe(ref);
    }

    /** Un valor de argumento y si procede de una celda (true) o se escribió directamente (false). */
    record Argumento(Valor valor, boolean deCelda) {}

    private static Valor propagar(Valor v) {
        if (v instanceof Valor.Error err) throw new ErrorFormula(err.codigo());
        return v;
    }

    private Valor unaria(Expr.Unaria u) {
        double x = aNumero(valor(u.operando()));
        return Valor.numero(u.op().equals("-") ? -x : x);
    }

    private Valor binaria(Expr.Binaria b) {
        Valor izq = valor(b.izquierda());
        Valor der = valor(b.derecha());
        switch (b.op()) {
            case "&":
                return Valor.texto(aTexto(izq) + aTexto(der));
            case "=", "<>", "<", ">", "<=", ">=":
                return Valor.logico(comparar(b.op(), comparar(izq, der)));
            default:
                break;
        }
        double x = aNumero(izq);
        double y = aNumero(der);
        return switch (b.op()) {
            case "+" -> Valor.numero(x + y);
            case "-" -> Valor.numero(x - y);
            case "*" -> Valor.numero(x * y);
            case "/" -> {
                if (y == 0) throw new ErrorFormula(Valor.DIV0);
                yield Valor.numero(x / y);
            }
            case "^" -> Valor.numero(potencia(x, y));
            default -> throw new IllegalStateException("Operador desconocido " + b.op());
        };
    }

    static double potencia(double x, double y) {
        if (x == 0 && y < 0) throw new ErrorFormula(Valor.DIV0);
        double r = Math.pow(x, y);
        if (Double.isNaN(r)) throw new ErrorFormula(Valor.NUM);
        return r;
    }

    static boolean comparar(String op, int c) {
        return switch (op) {
            case "=" -> c == 0;
            case "<>" -> c != 0;
            case "<" -> c < 0;
            case ">" -> c > 0;
            case "<=" -> c <= 0;
            default -> c >= 0; // ">="
        };
    }

    /**
     * Compara dos valores como lo hace una hoja de cálculo:
     * números entre sí, textos sin distinguir mayúsculas, y entre tipos distintos
     * número &lt; texto &lt; lógico. Una celda vacía cuenta como 0 o como "" según con qué se compare.
     */
    static int comparar(Valor a, Valor b) {
        if (a == Valor.Vacio.VACIO) a = (b instanceof Valor.Texto) ? Valor.texto("") : vacioComo(b);
        if (b == Valor.Vacio.VACIO) b = (a instanceof Valor.Texto) ? Valor.texto("") : vacioComo(a);
        int ra = rangoTipo(a);
        int rb = rangoTipo(b);
        if (ra != rb) return Integer.compare(ra, rb);
        return switch (a) {
            case Valor.Numero n -> Double.compare(n.valor(), ((Valor.Numero) b).valor());
            case Valor.Texto t -> t.valor().compareToIgnoreCase(((Valor.Texto) b).valor()) < 0 ? -1
                    : t.valor().equalsIgnoreCase(((Valor.Texto) b).valor()) ? 0 : 1;
            case Valor.Logico l -> Boolean.compare(l.valor(), ((Valor.Logico) b).valor());
            default -> 0;
        };
    }

    private static Valor vacioComo(Valor otro) {
        return otro instanceof Valor.Logico ? Valor.logico(false) : Valor.numero(0);
    }

    private static int rangoTipo(Valor v) {
        return switch (v) {
            case Valor.Numero n -> 0;
            case Valor.Texto t -> 1;
            case Valor.Logico l -> 2;
            default -> 3;
        };
    }

    // ---------- conversiones ----------

    /** Convierte a número: vacío = 0, VERDADERO = 1, un texto solo si parece número. */
    static double aNumero(Valor v) {
        return switch (v) {
            case Valor.Numero n -> n.valor();
            case Valor.Logico l -> l.valor() ? 1 : 0;
            case Valor.Vacio vacio -> 0;
            case Valor.Texto t -> {
                try {
                    yield Double.parseDouble(t.valor().trim());
                } catch (NumberFormatException ex) {
                    throw new ErrorFormula(Valor.VALOR);
                }
            }
            case Valor.Error err -> throw new ErrorFormula(err.codigo());
        };
    }

    static String aTexto(Valor v) {
        if (v instanceof Valor.Error err) throw new ErrorFormula(err.codigo());
        return v.mostrar();
    }

    static boolean aLogico(Valor v) {
        return switch (v) {
            case Valor.Logico l -> l.valor();
            case Valor.Numero n -> n.valor() != 0;
            case Valor.Vacio vacio -> false;
            case Valor.Texto t -> {
                if (t.valor().equalsIgnoreCase("VERDADERO")) yield true;
                if (t.valor().equalsIgnoreCase("FALSO")) yield false;
                throw new ErrorFormula(Valor.VALOR);
            }
            case Valor.Error err -> throw new ErrorFormula(err.codigo());
        };
    }
}
