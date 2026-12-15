package hoja.cli;

import hoja.datos.Csv;
import hoja.datos.FicheroHoja;
import hoja.formula.ErrorSintaxis;
import hoja.formula.Evaluador;
import hoja.formula.Expr;
import hoja.formula.Funciones;
import hoja.formula.Parser;
import hoja.formula.Valor;
import hoja.modelo.Area;
import hoja.modelo.Copiador;
import hoja.modelo.Hoja;
import hoja.modelo.Referencia;

import java.io.BufferedReader;
import java.io.IOException;
import java.io.PrintStream;
import java.nio.charset.CharacterCodingException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.util.List;
import java.util.Set;
import java.util.stream.Collectors;
import java.util.stream.Stream;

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
                    int n = hoja.borrar(Area.parsear(resto));
                    salida.println("Borrado " + resto.toUpperCase() + " (celdas con contenido: " + n + ")");
                }
                case "calc" -> calc(resto);
                case "copiar" -> {
                    String[] a = resto.split("\\s+");
                    if (a.length != 2) throw new IllegalArgumentException("Uso: copiar ORIGEN DESTINO (copiar D2 D3:D9)");
                    salida.println("Copiado en " + Copiador.copiar(hoja, Area.parsear(a[0]), Area.parsear(a[1])));
                }
                case "rellenar" -> salida.println("Rellenado " + Copiador.rellenar(hoja, Area.parsear(resto)));
                case "ciclos" -> ciclos();
                case "recalculo", "recálculo" -> salida.println("Último recálculo: " + resumir(hoja.ultimoRecalculo()));
                case "guardar" -> {
                    FicheroHoja.guardar(hoja, ruta(resto));
                    salida.println("Guardado en " + resto);
                }
                case "abrir" -> {
                    FicheroHoja.abrir(hoja, ruta(resto));
                    salida.println("Abierto " + resto + " (" + hoja.celdas().size() + " celdas)");
                }
                case "importar" -> importar(resto);
                case "exportar" -> exportar(resto);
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
        } catch (NoSuchFileException e) {
            salida.println("Error: no existe la ruta " + e.getFile());
        } catch (CharacterCodingException e) {
            salida.println("Error: el fichero no es texto UTF-8");
        } catch (IOException e) {
            salida.println("Error con el fichero: " + e.getMessage());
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
            List<Referencia> ciclo = hoja.cicloDe(ref);
            if (!ciclo.isEmpty()) salida.println("Aviso: referencia circular " + camino(ciclo));
        }
    }

    private void ciclos() {
        List<List<Referencia>> ciclos = hoja.ciclos();
        if (ciclos.isEmpty()) salida.println("No hay referencias circulares");
        ciclos.forEach(c -> salida.println(camino(c)));
    }

    /** importar datos.csv [celda] — por defecto desde A1. */
    private void importar(String resto) throws IOException {
        Referencia esquina = new Referencia(0, 0);
        int espacio = resto.lastIndexOf(' ');
        if (espacio > 0 && Referencia.pareceReferencia(resto.substring(espacio + 1))) {
            esquina = Referencia.parsear(resto.substring(espacio + 1));
            resto = resto.substring(0, espacio).strip();
        }
        int filas = Csv.importar(hoja, Files.readString(ruta(resto), StandardCharsets.UTF_8), esquina);
        salida.println("Importadas " + filas + " filas de " + resto + " desde " + esquina);
    }

    /** exportar datos.csv [;] — con ';' usa coma decimal, como Excel en español. */
    private void exportar(String resto) throws IOException {
        char separador = ',';
        if (resto.endsWith(" ;")) {
            separador = ';';
            resto = resto.substring(0, resto.length() - 2).strip();
        }
        Files.writeString(ruta(resto), Csv.exportar(hoja, separador), StandardCharsets.UTF_8);
        salida.println("Exportado a " + resto);
    }

    private static Path ruta(String texto) {
        if (texto.isBlank()) throw new IllegalArgumentException("Falta el nombre del fichero");
        return Path.of(texto);
    }

    private static String camino(List<Referencia> celdas) {
        return celdas.stream().map(Referencia::toString).collect(Collectors.joining(" → "));
    }

    private static String resumir(List<Referencia> celdas) {
        String primeras = camino(celdas.subList(0, Math.min(15, celdas.size())));
        return celdas.size() + " celdas: " + primeras + (celdas.size() > 15 ? " → …" : "");
    }

    private void celda(Referencia ref) {
        salida.println("Celda      " + ref);
        salida.println("Entrada    " + (hoja.entrada(ref).isEmpty() ? "(vacía)" : hoja.entrada(ref)));
        salida.println("Valor      " + describir(hoja.valor(ref)));
        salida.println("Usa        " + usa(ref));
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

    /** Los rangos se muestran como rangos (A1:A9), no celda a celda. */
    private String usa(Referencia ref) {
        Expr formula = hoja.celda(ref).map(Hoja.Celda::formula).orElse(null);
        if (formula == null) return "-";
        Expr.Dependencias d = formula.dependencias();
        String texto = Stream.concat(d.sueltas().stream(), d.areas().stream())
                .map(Object::toString).collect(Collectors.joining(", "));
        return texto.isEmpty() ? "-" : texto;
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
                  borrar A1         vacía una celda o un rango (borrar A1:B3)
                  copiar D2 D3:D9   copia ajustando las fórmulas ($A$1 no se mueve)
                  rellenar D2:D9    copia la primera fila hacia abajo (o la celda a la derecha)
                  ver               muestra la hoja con los valores
                  formulas          muestra la hoja con las fórmulas
                  celda A2          detalle de una celda (valor, de quién depende...)
                  calc SUMA(A1:A3)  calcula una expresión sin guardarla
                  ciclos            lista las referencias circulares
                  recalculo         qué celdas recalculó el último cambio y en qué orden
                  guardar f.hoja    guarda la hoja            abrir f.hoja     la recupera
                  importar f.csv B2 lee un CSV desde B2 (sin celda, desde A1)
                  exportar f.csv ;  escribe los valores en CSV (';' opcional: formato español)
                  funciones         lista de funciones disponibles
                  salir             termina
                Fórmulas: + - * / ^ (potencia) & (unir textos) = <> < > <= >=,
                rangos como A1:B3 y argumentos separados por ';'.""");
    }
}
