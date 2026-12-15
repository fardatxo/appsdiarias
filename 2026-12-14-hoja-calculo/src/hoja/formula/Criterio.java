package hoja.formula;

import java.util.regex.Pattern;

/**
 * Condición de CONTAR.SI y SUMAR.SI: un valor (5, "pan") o un texto con operador
 * (">=10", "&lt;&gt;pan"). En los textos, * es "lo que sea" y ? es "un carácter".
 */
final class Criterio {

    private final String op;
    private final Valor objetivo;
    private final Pattern patron; // solo para = y <> con textos

    private Criterio(String op, Valor objetivo) {
        this.op = op;
        this.objetivo = objetivo;
        this.patron = objetivo instanceof Valor.Texto t ? comodines(t.valor()) : null;
    }

    static Criterio de(Valor v) {
        if (!(v instanceof Valor.Texto t)) {
            return new Criterio("=", v == Valor.Vacio.VACIO ? Valor.numero(0) : v);
        }
        String s = t.valor();
        String op = "=";
        for (String candidato : new String[] {"<>", "<=", ">=", "=", "<", ">"}) { // los de dos letras, antes
            if (s.startsWith(candidato)) {
                op = candidato;
                s = s.substring(candidato.length());
                break;
            }
        }
        return new Criterio(op, interpretar(s.strip()));
    }

    private static Valor interpretar(String s) {
        if (s.equalsIgnoreCase("VERDADERO")) return Valor.logico(true);
        if (s.equalsIgnoreCase("FALSO")) return Valor.logico(false);
        return Valor.pareceNumero(s) ? Valor.numero(Double.parseDouble(s)) : Valor.texto(s);
    }

    private static Pattern comodines(String s) {
        StringBuilder re = new StringBuilder();
        for (char c : s.toCharArray()) {
            re.append(c == '*' ? ".*" : c == '?' ? "." : Pattern.quote(String.valueOf(c)));
        }
        return Pattern.compile(re.toString(), Pattern.CASE_INSENSITIVE | Pattern.UNICODE_CASE | Pattern.DOTALL);
    }

    boolean cumple(Valor v) {
        if (op.equals("=")) return esIgual(v);
        if (op.equals("<>")) return !esIgual(v);
        // < y > solo comparan valores del mismo tipo: un texto nunca es ">10"
        if (v.getClass() != objetivo.getClass()) return false;
        return Evaluador.comparar(op, Evaluador.comparar(v, objetivo));
    }

    private boolean esIgual(Valor v) {
        if (patron != null) {
            String texto = v == Valor.Vacio.VACIO ? "" : v instanceof Valor.Texto t ? t.valor() : null;
            return texto != null && patron.matcher(texto).matches();
        }
        return v.getClass() == objetivo.getClass() && Evaluador.comparar(v, objetivo) == 0;
    }
}
