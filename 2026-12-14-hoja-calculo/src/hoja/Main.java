package hoja;

import hoja.cli.Consola;
import hoja.modelo.Hoja;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.InputStreamReader;
import java.io.PrintStream;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

/**
 * Punto de entrada.
 * <ul>
 *   <li>Sin argumentos: consola interactiva.</li>
 *   <li>Con un fichero: ejecuta sus órdenes (una por línea) y termina. Ej.: ejemplos/presupuesto.txt</li>
 *   <li>Con un fichero .hoja: lo abre y deja la consola lista para seguir.</li>
 * </ul>
 */
public class Main {

    public static void main(String[] args) throws IOException {
        PrintStream salida = new PrintStream(System.out, true, StandardCharsets.UTF_8);
        Consola consola = new Consola(new Hoja(), salida);

        if (args.length > 0 && args[0].endsWith(".hoja")) {
            consola.procesar("abrir " + args[0]);
        } else if (args.length > 0) {
            Path fichero = Path.of(args[0]);
            if (!Files.exists(fichero)) {
                System.err.println("No existe el fichero " + fichero);
                System.exit(1);
            }
            try (BufferedReader r = Files.newBufferedReader(fichero, StandardCharsets.UTF_8)) {
                consola.ejecutar(r, false);
            }
            return;
        }
        // System.console() es null cuando la entrada viene de una tubería: entonces no mostramos el prompt
        boolean interactiva = System.console() != null;
        consola.ejecutar(new BufferedReader(new InputStreamReader(System.in, StandardCharsets.UTF_8)), interactiva);
    }
}
