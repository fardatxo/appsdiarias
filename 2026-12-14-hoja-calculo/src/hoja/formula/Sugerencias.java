package hoja.formula;

import hoja.formula.Lexer.Tipo;
import hoja.formula.Lexer.Token;

import java.util.List;
import java.util.Optional;

/** Busca funciones que no existen en una fórmula y propone la más parecida: SUMMA → SUMA. */
public final class Sugerencias {

    private Sugerencias() {}

    /** Aviso sobre la primera función desconocida de la fórmula (sin '='), si hay alguna. */
    public static Optional<String> revisar(String formula) {
        List<Token> tokens = Lexer.tokenizar(formula);
        for (int i = 0; i + 1 < tokens.size(); i++) {
            String nombre = tokens.get(i).texto();
            boolean esLlamada = tokens.get(i).tipo() == Tipo.IDENT && tokens.get(i + 1).tipo() == Tipo.PAR_ABRE;
            if (esLlamada && !Funciones.nombres().contains(nombre)) {
                return Optional.of("no existe la función " + nombre
                        + parecida(nombre).map(p -> ". ¿Querías decir " + p + "?").orElse(" (escribe 'funciones')"));
            }
        }
        return Optional.empty();
    }

    /** La función con menos letras de diferencia; con más de 2, o si cambia casi todo el nombre, ninguna. */
    static Optional<String> parecida(String nombre) {
        String mejor = null;
        int menor = 3;
        for (String candidata : Funciones.nombres()) {
            int d = distancia(nombre, candidata);
            if (d < menor && d * 2 < candidata.length()) {
                menor = d;
                mejor = candidata;
            }
        }
        return Optional.ofNullable(mejor);
    }

    /** Distancia de Levenshtein: cuántas letras hay que añadir, quitar o cambiar para pasar de a a b. */
    static int distancia(String a, String b) {
        int[] anterior = new int[b.length() + 1]; // solo hacen falta dos filas de la tabla
        for (int j = 0; j <= b.length(); j++) anterior[j] = j;
        for (int i = 1; i <= a.length(); i++) {
            int[] fila = new int[b.length() + 1];
            fila[0] = i;
            for (int j = 1; j <= b.length(); j++) {
                int cambiar = anterior[j - 1] + (a.charAt(i - 1) == b.charAt(j - 1) ? 0 : 1);
                fila[j] = Math.min(cambiar, 1 + Math.min(anterior[j], fila[j - 1]));
            }
            anterior = fila;
        }
        return anterior[b.length()];
    }
}
