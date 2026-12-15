package hoja.formula;

import hoja.formula.Lexer.Tipo;
import hoja.formula.Lexer.Token;
import hoja.modelo.Referencia;

import java.util.List;

/**
 * Ajusta las referencias de una fórmula al copiarla a otra celda: copiar =A1*$B$1 una fila
 * más abajo da =A2*$B$1 (lo que lleva $ no se mueve).
 *
 * Trabaja sobre los tokens y no sobre el árbol para respetar los espacios y paréntesis
 * que escribió el usuario, y para no tocar textos como "A1".
 */
public final class Desplazador {

    private Desplazador() {}

    /** Fórmula sin el '=' inicial. Una referencia que se sale de la hoja se convierte en #REF!. */
    public static String desplazar(String formula, int dCol, int dFila) {
        List<Token> tokens = Lexer.tokenizar(formula);
        StringBuilder sb = new StringBuilder();
        int copiado = 0; // hasta dónde llevamos copiado el texto original
        for (int i = 0; i < tokens.size(); i++) {
            Token t = tokens.get(i);
            if (t.tipo() != Tipo.REF) continue;
            sb.append(formula, copiado, t.posicion());
            String nueva = mover(t.texto(), dCol, dFila);
            Token ultimo = t;
            if (tokens.get(i + 1).tipo() == Tipo.DOS_PUNTOS && tokens.get(i + 2).tipo() == Tipo.REF) {
                // Un rango se trata entero: si una esquina se sale, todo el rango es #REF!
                ultimo = tokens.get(i + 2);
                String otra = mover(ultimo.texto(), dCol, dFila);
                nueva = nueva == null || otra == null ? null : nueva + ":" + otra;
                i += 2;
            }
            sb.append(nueva == null ? Valor.REF : nueva);
            copiado = ultimo.posicion() + ultimo.texto().length();
        }
        return sb.append(formula.substring(copiado)).toString();
    }

    /** Mueve una referencia escrita como A1, $A1, A$1 o $A$1; null si cae fuera de la hoja. */
    private static String mover(String texto, int dCol, int dFila) {
        boolean colFija = texto.startsWith("$");
        boolean filaFija = texto.lastIndexOf('$') > 0;
        Referencia r = Referencia.parsear(texto);
        int c = r.columna() + (colFija ? 0 : dCol);
        int f = r.fila() + (filaFija ? 0 : dFila);
        if (c < 0 || c >= Referencia.MAX_COLUMNAS || f < 0 || f >= Referencia.MAX_FILAS) return null;
        return (colFija ? "$" : "") + Referencia.letrasDeColumna(c) + (filaFija ? "$" : "") + (f + 1);
    }
}
