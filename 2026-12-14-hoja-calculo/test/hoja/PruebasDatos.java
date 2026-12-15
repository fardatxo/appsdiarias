package hoja;

import static hoja.Pruebas.cierto;
import static hoja.Pruebas.consola;
import static hoja.Pruebas.ev;
import static hoja.Pruebas.igual;
import static hoja.Pruebas.lanza;
import static hoja.Pruebas.prueba;
import static hoja.Pruebas.seccion;
import static hoja.PruebasGrafo.hoja;

import hoja.datos.Csv;
import hoja.datos.FicheroHoja;
import hoja.formula.Valor;
import hoja.modelo.Hoja;
import hoja.modelo.Referencia;

import java.nio.file.Files;
import java.nio.file.Path;

/** Funciones lógicas, condicionales y de texto, ficheros .hoja y CSV. */
final class PruebasDatos {

    private PruebasDatos() {}

    static void todas() {
        funciones();
        ficheros();
        csv();
    }

    /** Evalúa una fórmula en Z1 de la hoja dada. */
    private static String en(Hoja h, String formula) {
        h.establecer("Z1", "=" + formula);
        return h.valor("Z1").mostrar();
    }

    private static void funciones() {
        seccion("Funciones nuevas");
        prueba("Y, O, NO", () -> {
            igual("FALSO", ev("Y(1<2; 3<2)"));
            igual("VERDADERO", ev("O(1<2; 3<2)"));
            igual("VERDADERO", ev("NO(0)"));
            igual(Valor.VALOR, ev("Y()"));
            igual("VERDADERO", en(hoja("A1", "1", "A2", "texto"), "Y(A1:A5)")); // ignora texto y vacías
        });
        prueba("ENTERO, RESIDUO, POTENCIA", () -> {
            igual("-3", ev("ENTERO(-2.5)"));
            igual("1", ev("RESIDUO(7; 3)"));
            igual("2", ev("RESIDUO(-7; 3)"));
            igual("-2", ev("RESIDUO(7; -3)"));
            igual(Valor.DIV0, ev("RESIDUO(1; 0)"));
            igual("1024", ev("POTENCIA(2; 10)"));
            igual(Valor.NUM, ev("POTENCIA(-1; 0.5)"));
        });
        prueba("CONCATENAR, LARGO, MAYUSC, MINUSC", () -> {
            igual("a1VERDADERO", ev("CONCATENAR(\"a\"; 1; VERDADERO)"));
            igual("xy", en(hoja("A1", "x", "A3", "y"), "CONCATENAR(A1:A3)"));
            igual("5", ev("LARGO(\"señor\")"));
            igual("1", ev("LARGO(\"🧮\")"));
            igual("AÑO", ev("MAYUSC(\"año\")"));
            igual("año", ev("MINUSC(\"AÑO\")"));
        });
        prueba("SI.ERROR", () -> {
            igual("0", ev("SI.ERROR(1/0; 0)"));
            igual("2", ev("SI.ERROR(4/2; 0)"));
        });
        Hoja compra = hoja("A1", "pan", "B1", "2", "A2", "Leche", "B2", "5", "A3", "PAN", "B3", "3",
                "A4", "panceta", "B4", "=1/0", "A5", "12", "B5", "20");
        prueba("CONTAR.SI con números, textos, operadores y comodines", () -> {
            igual("2", en(compra, "CONTAR.SI(A1:A5; \"pan\")"));      // sin distinguir mayúsculas
            igual("3", en(compra, "CONTAR.SI(A1:A5; \"pan*\")"));
            igual("1", en(compra, "CONTAR.SI(A1:A5; \"?eche\")"));
            igual("3", en(compra, "CONTAR.SI(A1:A5; \"<>pan\")"));
            igual("1", en(compra, "CONTAR.SI(A1:A5; 12)"));
            igual("3", en(compra, "CONTAR.SI(B1:B5; \">=\" & 3)"));   // el error de B4 no cuenta
        });
        prueba("SUMAR.SI con y sin rango de suma", () -> {
            igual("5", en(compra, "SUMAR.SI(A1:A5; \"pan\"; B1:B5)"));
            igual("25", en(compra, "SUMAR.SI(B1:B5; \">3\")"));
            igual(Valor.DIV0, en(compra, "SUMAR.SI(A1:A5; \"pan*\"; B1:B5)"));
            igual(Valor.VALOR, en(compra, "SUMAR.SI(A1:A5; \"pan\"; B1:B2)"));
            igual(Valor.VALOR, en(compra, "CONTAR.SI(3; 3)"));
        });
    }

    private static void ficheros() {
        seccion("Ficheros .hoja");
        prueba("guardar y abrir devuelve la misma hoja", () -> {
            Hoja h = hoja("A1", "'007", "A2", "dos\nlíneas y \\n literal", "B1", "= A1 & \"\tx\"", "C3", "FALSO");
            Path f = Files.createTempFile("prueba", ".hoja");
            try {
                FicheroHoja.guardar(h, f);
                Hoja otra = hoja("Z9", "se pierde");
                FicheroHoja.abrir(otra, f);
                igual(h.celdas().keySet(), otra.celdas().keySet());
                for (Referencia r : h.celdas().keySet()) {
                    igual(h.entrada(r), otra.entrada(r));
                    igual(h.valor(r), otra.valor(r));
                }
            } finally {
                Files.delete(f);
            }
        });
        prueba("un fichero estropeado dice en qué línea", () -> {
            lanza(IllegalArgumentException.class, () -> FicheroHoja.desdeTexto("hola"));
            try {
                FicheroHoja.desdeTexto("#hoja-calculo v1\nA1\t3\nA2\t=1+\n");
                throw new AssertionError("debía fallar");
            } catch (IllegalArgumentException e) {
                cierto(e.getMessage().startsWith("Línea 3:"), e.getMessage());
            }
        });
        prueba("la consola avisa si el fichero no existe", () -> {
            cierto(consola("abrir /no/existe.hoja").contains("no existe la ruta"), "abrir");
            cierto(consola("guardar").contains("Falta el nombre"), "guardar");
        });
    }

    private static void csv() {
        seccion("CSV");
        prueba("exportar con comillas y en formato español", () -> {
            Hoja h = hoja("A1", "di \"hola\"", "B1", "a,b", "A2", "1.5", "B2", "=A2*2");
            igual("\"di \"\"hola\"\"\",\"a,b\"\n1.5,3\n", Csv.exportar(h, ','));
            igual("\"di \"\"hola\"\"\";a,b\n1,5;3\n", Csv.exportar(h, ';'));
            igual("", Csv.exportar(new Hoja(), ','));
        });
        prueba("importar desde una celda, con comillas y saltos de línea", () -> {
            Hoja h = new Hoja();
            igual(2, Csv.importar(h, "nombre,nota\r\n\"Ruiz, Ana\n(2º)\",7.5", Referencia.parsear("B2")));
            igual("Ruiz, Ana\n(2º)", h.valor("B3").mostrar());
            igual(Valor.numero(7.5), h.valor("C3"));
        });
        prueba("importar detecta ';' y la coma decimal", () -> {
            Hoja h = new Hoja();
            Csv.importar(h, "\uFEFFa;b\n3,5;2\n", new Referencia(0, 0));
            igual("a", h.valor("A1").mostrar());
            igual(Valor.numero(3.5), h.valor("A2"));
            Csv.importar(h, "3,5;2,5", new Referencia(0, 0)); // más comas que ';', pero son decimales
            igual(Valor.numero(2.5), h.valor("B1"));
            Csv.importar(h, "\"a;b\",c", new Referencia(0, 0));
            igual("a;b", h.valor("A1").mostrar());
        });
        prueba("fórmulas del CSV: las válidas se calculan y las demás quedan como texto", () -> {
            Hoja h = new Hoja();
            Csv.importar(h, "4,=A1*2,=esto no es", new Referencia(0, 0));
            igual("8", h.valor("B1").mostrar());
            igual("=esto no es", h.valor("C1").mostrar());
        });
        prueba("comillas sin cerrar", () ->
                lanza(IllegalArgumentException.class, () -> Csv.importar(new Hoja(), "a,\"b", new Referencia(0, 0))));
        prueba("los saltos de línea no rompen la tabla", () -> {
            String t = hoja.cli.Tabla.valores(hoja("A1", "a\nb"));
            igual(3L, t.lines().count());
        });
    }
}
