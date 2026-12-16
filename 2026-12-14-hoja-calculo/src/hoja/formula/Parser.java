package hoja.formula;

import hoja.formula.Lexer.Tipo;
import hoja.formula.Lexer.Token;
import hoja.modelo.Area;
import hoja.modelo.Referencia;

import java.util.ArrayList;
import java.util.List;
import java.util.Set;

/**
 * Analizador sintáctico de descenso recursivo. Cada nivel de precedencia es un método
 * (de menor a mayor prioridad):
 *
 * <pre>
 *   comparacion := concatenacion (("=" | "&lt;&gt;" | "&lt;" | "&gt;" | "&lt;=" | "&gt;=") concatenacion)*
 *   concatenacion := suma ("&amp;" suma)*
 *   suma        := producto (("+" | "-") producto)*
 *   producto    := potencia (("*" | "/") potencia)*
 *   potencia    := unario ("^" unario)*
 *   unario      := ("-" | "+") unario | primario
 *   primario    := NUMERO | TEXTO | REF [":" REF] | IDENT "(" argumentos ")" | VERDADERO | FALSO | ERROR | "(" comparacion ")"
 * </pre>
 *
 * Como en Excel, el signo menos va antes que la potencia: -2^2 = 4.
 */
public final class Parser {

    private static final Set<String> COMPARADORES = Set.of("=", "<>", "<", ">", "<=", ">=");

    private final List<Token> tokens;
    private int i = 0;

    private Parser(List<Token> tokens) {
        this.tokens = tokens;
    }

    /** Convierte el texto de una fórmula (sin el '=' inicial) en un árbol. */
    public static Expr parsear(String formula) {
        try {
            return parsearTodo(formula);
        } catch (ErrorSintaxis e) {
            throw e.en(formula); // para poder señalar el fallo en el texto original
        }
    }

    private static Expr parsearTodo(String formula) {
        Parser p = new Parser(Lexer.tokenizar(formula));
        if (p.actual().tipo() == Tipo.FIN) {
            throw new ErrorSintaxis("La fórmula está vacía", 0);
        }
        Expr e = p.comparacion();
        if (p.actual().tipo() != Tipo.FIN) {
            throw new ErrorSintaxis("Sobra '" + p.actual().texto() + "'", p.actual().posicion());
        }
        return e;
    }

    // ---------- utilidades ----------

    private Token actual() {
        return tokens.get(i);
    }

    private Token avanzar() {
        return tokens.get(i++);
    }

    private boolean esOp(String... ops) {
        if (actual().tipo() != Tipo.OP) return false;
        for (String op : ops) {
            if (actual().texto().equals(op)) return true;
        }
        return false;
    }

    private Token esperar(Tipo tipo, String descripcion) {
        if (actual().tipo() != tipo) {
            String encontrado = actual().tipo() == Tipo.FIN ? "el final" : "'" + actual().texto() + "'";
            throw new ErrorSintaxis("Se esperaba " + descripcion + " y se encontró " + encontrado, actual().posicion());
        }
        return avanzar();
    }

    // ---------- niveles de precedencia ----------

    private Expr comparacion() {
        Expr izq = concatenacion();
        while (actual().tipo() == Tipo.OP && COMPARADORES.contains(actual().texto())) {
            String op = avanzar().texto();
            izq = new Expr.Binaria(op, izq, concatenacion());
        }
        return izq;
    }

    private Expr concatenacion() {
        Expr izq = suma();
        while (esOp("&")) {
            avanzar();
            izq = new Expr.Binaria("&", izq, suma());
        }
        return izq;
    }

    private Expr suma() {
        Expr izq = producto();
        while (esOp("+", "-")) {
            String op = avanzar().texto();
            izq = new Expr.Binaria(op, izq, producto());
        }
        return izq;
    }

    private Expr producto() {
        Expr izq = potencia();
        while (esOp("*", "/")) {
            String op = avanzar().texto();
            izq = new Expr.Binaria(op, izq, potencia());
        }
        return izq;
    }

    private Expr potencia() {
        Expr izq = unario();
        while (esOp("^")) {
            avanzar();
            izq = new Expr.Binaria("^", izq, unario()); // asociativa por la izquierda, como en Excel
        }
        return izq;
    }

    private Expr unario() {
        if (esOp("-", "+")) {
            String op = avanzar().texto();
            return new Expr.Unaria(op, unario());
        }
        return primario();
    }

    private Expr primario() {
        Token t = actual();
        switch (t.tipo()) {
            case NUMERO -> {
                avanzar();
                return new Expr.Numero(Double.parseDouble(t.texto()));
            }
            case TEXTO -> {
                avanzar();
                return new Expr.Texto(t.texto());
            }
            case ERROR -> {
                avanzar();
                return new Expr.Error(t.texto());
            }
            case REF -> {
                avanzar();
                Referencia desde = referencia(t);
                if (actual().tipo() == Tipo.DOS_PUNTOS) {
                    avanzar();
                    Referencia hasta = referencia(esperar(Tipo.REF, "una celda después de ':'"));
                    return new Expr.Rango(new Area(desde, hasta));
                }
                return new Expr.Ref(desde);
            }
            case IDENT -> {
                avanzar();
                if (actual().tipo() == Tipo.PAR_ABRE) {
                    return llamada(t);
                }
                if (t.texto().equals("VERDADERO")) return new Expr.Logico(true);
                if (t.texto().equals("FALSO")) return new Expr.Logico(false);
                throw new ErrorSintaxis("Nombre desconocido '" + t.texto() + "'", t.posicion());
            }
            case PAR_ABRE -> {
                avanzar();
                Expr dentro = comparacion();
                esperar(Tipo.PAR_CIERRA, "')'");
                return dentro;
            }
            default -> {
                String encontrado = t.tipo() == Tipo.FIN ? "el final" : "'" + t.texto() + "'";
                throw new ErrorSintaxis("Se esperaba un valor y se encontró " + encontrado, t.posicion());
            }
        }
    }

    private Expr llamada(Token nombre) {
        esperar(Tipo.PAR_ABRE, "'('");
        List<Expr> args = new ArrayList<>();
        if (actual().tipo() != Tipo.PAR_CIERRA) {
            args.add(comparacion());
            while (actual().tipo() == Tipo.SEPARADOR) {
                avanzar();
                args.add(comparacion());
            }
        }
        esperar(Tipo.PAR_CIERRA, "')' o ';'");
        return new Expr.Llamada(nombre.texto(), List.copyOf(args));
    }

    private Referencia referencia(Token t) {
        try {
            return Referencia.parsear(t.texto());
        } catch (IllegalArgumentException e) {
            throw new ErrorSintaxis("Referencia no válida '" + t.texto() + "'", t.posicion());
        }
    }
}
