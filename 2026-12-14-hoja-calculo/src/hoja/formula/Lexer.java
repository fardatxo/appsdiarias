package hoja.formula;

import hoja.modelo.Referencia;

import java.util.ArrayList;
import java.util.List;

/**
 * Analizador léxico: parte el texto de una fórmula en "tokens" (números, referencias,
 * operadores...). Por ejemplo "SUMA(A1:A3)*2" → IDENT PAR_ABRE REF DOS_PUNTOS REF PAR_CIERRA OP NUMERO.
 */
public final class Lexer {

    public enum Tipo { NUMERO, TEXTO, REF, IDENT, ERROR, OP, PAR_ABRE, PAR_CIERRA, SEPARADOR, DOS_PUNTOS, FIN }

    /** Un token: su tipo, el texto original y dónde empieza (para dar buenos mensajes de error). */
    public record Token(Tipo tipo, String texto, int posicion) {
        @Override
        public String toString() {
            return tipo + "(" + texto + ")";
        }
    }

    private final String fuente;
    private int pos = 0;

    private Lexer(String fuente) {
        this.fuente = fuente;
    }

    public static List<Token> tokenizar(String fuente) {
        return new Lexer(fuente).todos();
    }

    private List<Token> todos() {
        List<Token> tokens = new ArrayList<>();
        while (true) {
            saltarEspacios();
            if (pos >= fuente.length()) {
                tokens.add(new Token(Tipo.FIN, "", pos));
                return tokens;
            }
            tokens.add(siguiente());
        }
    }

    private void saltarEspacios() {
        while (pos < fuente.length() && Character.isWhitespace(fuente.charAt(pos))) pos++;
    }

    private Token siguiente() {
        int inicio = pos;
        char c = fuente.charAt(pos);

        if (Character.isDigit(c) || (c == '.' && pos + 1 < fuente.length() && Character.isDigit(fuente.charAt(pos + 1)))) {
            return numero(inicio);
        }
        if (c == '"') {
            return texto(inicio);
        }
        if (Character.isLetter(c) || c == '_' || c == '$') {
            return palabra(inicio);
        }
        if (c == '#') {
            for (String codigo : Valor.CODIGOS) {
                if (fuente.startsWith(codigo, pos)) {
                    pos += codigo.length();
                    return new Token(Tipo.ERROR, codigo, inicio);
                }
            }
        }
        pos++;
        return switch (c) {
            case '(' -> new Token(Tipo.PAR_ABRE, "(", inicio);
            case ')' -> new Token(Tipo.PAR_CIERRA, ")", inicio);
            // En español el separador de argumentos es ';' pero aceptamos también ','
            case ';', ',' -> new Token(Tipo.SEPARADOR, String.valueOf(c), inicio);
            case ':' -> new Token(Tipo.DOS_PUNTOS, ":", inicio);
            case '+', '-', '*', '/', '^', '&', '=' -> new Token(Tipo.OP, String.valueOf(c), inicio);
            case '<' -> {
                if (pos < fuente.length() && (fuente.charAt(pos) == '=' || fuente.charAt(pos) == '>')) {
                    yield new Token(Tipo.OP, "<" + fuente.charAt(pos++), inicio);
                }
                yield new Token(Tipo.OP, "<", inicio);
            }
            case '>' -> {
                if (pos < fuente.length() && fuente.charAt(pos) == '=') {
                    pos++;
                    yield new Token(Tipo.OP, ">=", inicio);
                }
                yield new Token(Tipo.OP, ">", inicio);
            }
            default -> throw new ErrorSintaxis("Carácter inesperado '" + c + "'", inicio);
        };
    }

    /** 12, 3.5, .5, 1e3, 2.5E-2 */
    private Token numero(int inicio) {
        while (pos < fuente.length() && Character.isDigit(fuente.charAt(pos))) pos++;
        if (pos < fuente.length() && fuente.charAt(pos) == '.') {
            pos++;
            while (pos < fuente.length() && Character.isDigit(fuente.charAt(pos))) pos++;
        }
        if (pos < fuente.length() && (fuente.charAt(pos) == 'e' || fuente.charAt(pos) == 'E')) {
            int marca = pos;
            pos++;
            if (pos < fuente.length() && (fuente.charAt(pos) == '+' || fuente.charAt(pos) == '-')) pos++;
            if (pos < fuente.length() && Character.isDigit(fuente.charAt(pos))) {
                while (pos < fuente.length() && Character.isDigit(fuente.charAt(pos))) pos++;
            } else {
                pos = marca; // la 'e' no era un exponente
            }
        }
        return new Token(Tipo.NUMERO, fuente.substring(inicio, pos), inicio);
    }

    /** "hola" — las comillas dentro se escriben dobles: "di ""hola""" */
    private Token texto(int inicio) {
        pos++; // comilla de apertura
        StringBuilder sb = new StringBuilder();
        while (pos < fuente.length()) {
            char c = fuente.charAt(pos++);
            if (c == '"') {
                if (pos < fuente.length() && fuente.charAt(pos) == '"') {
                    sb.append('"');
                    pos++;
                } else {
                    return new Token(Tipo.TEXTO, sb.toString(), inicio);
                }
            } else {
                sb.append(c);
            }
        }
        throw new ErrorSintaxis("Falta cerrar las comillas", inicio);
    }

    /** Una palabra es una referencia (B2, $B$2) o un nombre de función/constante (SUMA, VERDADERO). */
    private Token palabra(int inicio) {
        while (pos < fuente.length()
                && (Character.isLetterOrDigit(fuente.charAt(pos)) || "_.$".indexOf(fuente.charAt(pos)) >= 0)) {
            pos++;
        }
        String p = fuente.substring(inicio, pos);
        if (Referencia.pareceReferencia(p)) {
            return new Token(Tipo.REF, p.toUpperCase(), inicio);
        }
        return new Token(Tipo.IDENT, p.toUpperCase(), inicio);
    }
}
