package hoja.cli;

import hoja.formula.ErrorSintaxis;
import hoja.formula.Evaluador;
import hoja.formula.Funciones;
import hoja.formula.Parser;
import hoja.formula.Valor;
import hoja.modelo.Hoja;
import hoja.modelo.Referencia;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.PrintStream;
import java.util.Set;
import java.util.stream.Collectors;

/**
 * Consola interactiva (REPL: leer → evaluar → imprimir → repetir).
 * Separada de {@link hoja.Main} para poder probarla en los tests con textos de entrada y salida.
 */
public class Consola {

    private final Hoja hoja;
    private final PrintStream salida;
    private boolean terminado = false;

    public Consola(Hoja hoja, PrintStream salida) {
        this.hoja = hoja;
        this.salida = salida;
    }

    /** Lee órdenes línea a línea hasta "salir" o el final de la entrada. */
    public void ejecutar(BufferedReader entrada, boolean interactiva) throws IOException {
        if (interactiva) {
            salida.println("Hoja de cálculo en la terminal. Escribe 'ayuda' para ver las órdenes.");
        }
        while (!terminado) {
            if (interactiva) salida.print("> ");
            String linea = entrada.readLine();
            if (linea == null) break;
            procesar(linea);
        }
    }

    /** Procesa una orden. Devuelve false si la orden era "salir". */
    public boolean procesar(String linea) {
        String l = linea.strip();
        if (l.isEmpty() || l.startsWith("#")) return true; // líneas vacías y comentarios (útil en scripts)

        String[] partes = l.split("\\s+", 2);
        String orden = partes[0].toLowerCase();
        String resto = partes.length > 1 ? partes[1] : "";

        try {
            switch (orden) {
                case "ayuda", "?" -> ayuda();
                case "ver" -> salida.print(Tabla.valores(hoja));
                case "formulas", "fórmulas" -> salida.print(Tabla.formulas(hoja));
                case "celda" -> celda(Referencia.parsear(resto));
                case "borrar" -> {
                    hoja.borrar(Referencia.parsear(resto));
                    salida.println("Borrada " + resto.toUpperCase());
                }
                case "calc" -> calc(resto);
                case "funciones" -> Funciones.ayuda().forEach(f -> salida.println("  " + f));
                case "salir" -> {
                    terminado = true;
                    return false;
                }
                default -> {
                    // "A1 =B1*2" o "A1 hola": la primera palabra es una celda
                    if (Referencia.pareceReferencia(partes[0])) {
                        asignar(Referencia.parsear(partes[0]), resto);
                    } else {
                        salida.println("Orden desconocida: " + partes[0] + " (escribe 'ayuda')");
                    }
                }
            }
        } catch (ErrorSintaxis e) {
            salida.println("Error de sintaxis: " + e.getMessage());
        } catch (IllegalArgumentException e) {
            salida.println("Error: " + e.getMessage());
        }
        return true;
    }

    private void asignar(Referencia ref, String entrada) {
        hoja.establecer(ref, entrada);
        if (entrada.isBlank()) {
            salida.println(ref + " vacía");
        } else {
            salida.println(ref + " = " + hoja.valor(ref).mostrar());
        }
    }

    private void celda(Referencia ref) {
        salida.println("Celda      " + ref);
        salida.println("Entrada    " + (hoja.entrada(ref).isEmpty() ? "(vacía)" : hoja.entrada(ref)));
        salida.println("Valor      " + describir(hoja.valor(ref)));
        salida.println("Usa        " + lista(hoja.precedentes(ref)));
        salida.println("La usan    " + lista(hoja.dependientes(ref)));
    }

    /** Evalúa una expresión sin guardarla en ninguna celda (como una calculadora). */
    private void calc(String expr) {
        String e = expr.startsWith("=") ? expr.substring(1) : expr;
        Valor v = new Evaluador(hoja::valor).evaluar(Parser.parsear(e));
        salida.println(v.mostrar());
    }

    private static String describir(Valor v) {
        String tipo = switch (v) {
            case Valor.Numero n -> "número";
            case Valor.Texto t -> "texto";
            case Valor.Logico l -> "lógico";
            case Valor.Error e -> "error";
            case Valor.Vacio vacio -> "vacío";
        };
        return v == Valor.Vacio.VACIO ? "(vacío)" : v.mostrar() + "  [" + tipo + "]";
    }

    private static String lista(Set<Referencia> refs) {
        if (refs.isEmpty()) return "-";
        return refs.stream().map(Referencia::toString).collect(Collectors.joining(", "));
    }

    private void ayuda() {
        salida.println("""
                Órdenes:
                  A1 5              escribe un número en A1
                  A2 =A1*2+1        escribe una fórmula (empieza por '=')
                  A3 hola           escribe un texto ('123 para forzar texto)
                  borrar A1         vacía una celda
                  ver               muestra la hoja con los valores
                  formulas          muestra la hoja con las fórmulas
                  celda A2          detalle de una celda (valor, de quién depende...)
                  calc SUMA(A1:A3)  calcula una expresión sin guardarla
                  funciones         lista de funciones disponibles
                  salir             termina
                Fórmulas: + - * / ^ (potencia) & (unir textos) = <> < > <= >=,
                rangos como A1:B3 y argumentos separados por ';'.""");
    }
}
