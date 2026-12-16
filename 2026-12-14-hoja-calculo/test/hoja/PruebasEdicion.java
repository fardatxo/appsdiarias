package hoja;

import static hoja.Pruebas.cierto;
import static hoja.Pruebas.consola;
import static hoja.Pruebas.igual;
import static hoja.Pruebas.lanza;
import static hoja.Pruebas.prueba;
import static hoja.Pruebas.seccion;
import static hoja.PruebasGrafo.hoja;

import hoja.datos.FicheroHoja;
import hoja.formula.Desplazador;
import hoja.formula.Desplazador.Eje;
import hoja.formula.ErrorSintaxis;
import hoja.formula.Parser;
import hoja.formula.Sugerencias;
import hoja.formula.Valor;
import hoja.modelo.Area;
import hoja.modelo.Copiador;
import hoja.modelo.Estructura;
import hoja.modelo.Formato;
import hoja.modelo.Hoja;
import hoja.modelo.Ordenador;
import hoja.modelo.Ordenador.Clave;
import hoja.modelo.Referencia;

import java.util.List;
import java.util.Map;
import java.util.Random;

/** Deshacer, filas y columnas, ordenar, formatos y mensajes de error. */
final class PruebasEdicion {

    private PruebasEdicion() {}

    static void todas() {
        deshacer();
        estructura();
        ordenar();
        formatos();
        mensajes();
    }

    private static String v(Hoja h, String ref) {
        return h.valor(ref).mostrar();
    }

    private static String entrada(Hoja h, String ref) {
        return h.entrada(Referencia.parsear(ref));
    }

    /** Valores de una columna separados por espacios: "3 1 2". */
    private static String columna(Hoja h, String rango) {
        return String.join(" ", Area.parsear(rango).celdas().stream().map(r -> h.valor(r).mostrar()).toList());
    }

    private static void deshacer() {
        seccion("Deshacer y rehacer");
        prueba("ida y vuelta, recalculando lo que depende", () -> {
            Hoja h = hoja("A1", "1", "B1", "=A1*10");
            h.establecer("A1", "5");
            igual("[A1]", h.deshacer().toString());
            igual("10", v(h, "B1"));
            h.rehacer();
            igual("50", v(h, "B1"));
        });
        prueba("hasta el principio, y sin nada más que deshacer", () -> {
            Hoja h = hoja("A1", "1", "A2", "2");
            h.deshacer();
            h.deshacer();
            cierto(h.estaVacia(), "vacía");
            cierto(h.deshacer().isEmpty(), "nada que deshacer");
            h.rehacer();
            h.rehacer();
            igual("2", v(h, "A2"));
            cierto(h.rehacer().isEmpty(), "nada que rehacer");
        });
        prueba("un cambio nuevo borra lo que se podía rehacer", () -> {
            Hoja h = hoja("A1", "1", "A1", "2");
            h.deshacer();
            h.establecer("A1", "3");
            cierto(h.rehacer().isEmpty(), "no hay rehacer");
            igual("3", v(h, "A1"));
        });
        prueba("rellenar es un solo paso; escribir lo mismo no es ninguno", () -> {
            Hoja h = hoja("A1", "7");
            Copiador.rellenar(h, Area.parsear("A1:A5"));
            h.establecer("A1", "7");
            h.deshacer();
            igual(1, h.celdas().size());
        });
        prueba("una fórmula mal escrita no deja un paso a medias", () -> {
            Hoja h = hoja("A1", "1");
            lanza(ErrorSintaxis.class, () -> h.establecer("A1", "=1+"));
            h.deshacer();
            cierto(h.estaVacia(), "deshizo el 1");
        });
        prueba("solo se recuerdan 100 pasos", () -> {
            Hoja h = new Hoja();
            for (int i = 1; i <= 150; i++) h.establecer("A1", String.valueOf(i));
            int pasos = 0;
            while (!h.deshacer().isEmpty()) pasos++;
            igual(100, pasos);
            igual("50", v(h, "A1"));
        });
    }

    private static void estructura() {
        seccion("Insertar y eliminar filas y columnas");
        prueba("insertar ajusta referencias, también con $", () -> {
            igual("A1+A4+$A$4", Desplazador.insertar("A1+A3+$A$3", Eje.FILA, 2, 1));
            igual("SUMA(A1:A7)", Desplazador.insertar("SUMA(A1:A5)", Eje.FILA, 2, 2));
            igual("B2 & \"B2\"", Desplazador.insertar("A2 & \"B2\"", Eje.COLUMNA, 0, 1));
        });
        prueba("insertar en el borde de la hoja", () -> {
            igual("SUMA(A2:A9999)", Desplazador.insertar("SUMA(A1:A9999)", Eje.FILA, 0, 1));
            igual(Valor.REF, Desplazador.insertar("ZZ1", Eje.COLUMNA, 0, 1));
            Hoja h = hoja("A9999", "x");
            lanza(IllegalArgumentException.class, () -> Estructura.insertar(h, Eje.FILA, 0, 1));
            lanza(IllegalArgumentException.class, () -> Estructura.insertar(h, Eje.FILA, 5, Integer.MAX_VALUE));
            lanza(IllegalArgumentException.class, () -> Estructura.eliminar(h, Eje.FILA, 5, 0));
        });
        prueba("eliminar encoge los rangos y solo da #REF! si no queda nada", () -> {
            igual("SUMA(A1:A4)", Desplazador.eliminar("SUMA(A1:A5)", Eje.FILA, 2, 1));
            igual("SUMA(A1:A4)", Desplazador.eliminar("SUMA(A1:A5)", Eje.FILA, 4, 1)); // el final
            igual("SUMA(A1:A4)", Desplazador.eliminar("SUMA(A1:A5)", Eje.FILA, 0, 1)); // el principio
            igual("SUMA(A2:$A$1)", Desplazador.eliminar("SUMA(A3:$A$1)", Eje.FILA, 1, 1)); // escrito al revés
            igual("SUMA(#REF!)", Desplazador.eliminar("SUMA(A2:A3)", Eje.FILA, 1, 2));
            igual("#REF!+A2", Desplazador.eliminar("A2+A3", Eje.FILA, 1, 1));
            igual("SUMA(A1:B1)", Desplazador.eliminar("SUMA(A1:C1)", Eje.COLUMNA, 1, 1));
        });
        prueba("en la hoja: las celdas se mueven y deshacer lo devuelve todo", () -> {
            Hoja h = hoja("A1", "1", "A2", "2", "A3", "3", "B1", "=SUMA(A1:A3)", "B3", "=A2*10");
            String antes = FicheroHoja.aTexto(h);
            Estructura.eliminar(h, Eje.FILA, 1, 1);
            igual("4", v(h, "B1"));
            igual(Valor.REF, v(h, "B2"));
            h.deshacer();
            igual(antes, FicheroHoja.aTexto(h));
            igual("6", v(h, "B1"));
            Estructura.insertar(h, Eje.COLUMNA, 0, 2);
            igual("=SUMA(C1:C3)", entrada(h, "D1"));
            igual("6", v(h, "D1"));
        });
        prueba("aleatorio: insertar no cambia ningún valor y eliminar lo insertado lo deja igual", () -> {
            Random azar = new Random(16);
            for (int vuelta = 0; vuelta < 200; vuelta++) {
                Hoja h = new Hoja();
                for (int i = 0; i < 25; i++) {
                    String c = celdaAlAzar(azar);
                    String e = switch (azar.nextInt(4)) {
                        case 0 -> "=" + celdaAlAzar(azar) + "-2*" + celdaAlAzar(azar);
                        case 1 -> "=SUMA(" + celdaAlAzar(azar) + ":" + celdaAlAzar(azar) + ")";
                        default -> String.valueOf(azar.nextInt(50));
                    };
                    h.establecer(c, e);
                }
                Eje eje = azar.nextBoolean() ? Eje.FILA : Eje.COLUMNA;
                int p = azar.nextInt(6);
                int n = 1 + azar.nextInt(3);
                Hoja copia = new Hoja();
                FicheroHoja.Contenido original = FicheroHoja.desdeTexto(FicheroHoja.aTexto(h));
                copia.reemplazarTodo(original.celdas(), original.formatos());

                Estructura.insertar(h, eje, p, n);
                for (Referencia r : copia.celdas().keySet()) {
                    int i = eje == Eje.FILA ? r.fila() : r.columna();
                    int d = i < p ? 0 : n;
                    Referencia movida = eje == Eje.FILA ? r.mover(0, d) : r.mover(d, 0);
                    igual(copia.valor(r), h.valor(movida));
                }
                Estructura.eliminar(h, eje, p, n);
                igual(FicheroHoja.aTexto(copia), FicheroHoja.aTexto(h));
                for (Referencia r : copia.celdas().keySet()) igual(copia.valor(r), h.valor(r));
            }
        });
        prueba("órdenes de la consola", () -> {
            String s = consola("A1 1", "A2 =A1", "insertar fila 1 2", "calc A4", "eliminar columna B", "insertar fila",
                    "insertar fila 0", "deshacer", "deshacer", "rehacer");
            cierto(s.contains("Insertadas 2 filas delante de 1\n1\n"), s);
            cierto(s.contains("Eliminada columna B"), s);
            cierto(s.contains("Error: Uso: insertar fila 3"), s);
            cierto(s.contains("Error: Posición o cantidad fuera de la hoja"), s);
            cierto(s.contains("Deshecho: A1, A2, A3, A4"), s);
        });
    }

    private static String celdaAlAzar(Random azar) {
        return new Referencia(azar.nextInt(6), azar.nextInt(6)).toString();
    }

    private static void ordenar() {
        seccion("Ordenar");
        prueba("números antes que textos; errores y vacías al final en los dos sentidos", () -> {
            Hoja h = hoja("A1", "pera", "A2", "10", "A4", "=1/0", "A5", "9", "A6", "VERDADERO");
            Ordenador.ordenar(h, Area.parsear("A1:A6"), List.of(new Clave(0, false)));
            igual("9 10 pera VERDADERO #DIV/0! ", columna(h, "A1:A6"));
            Ordenador.ordenar(h, Area.parsear("A1:A6"), List.of(new Clave(0, true)));
            igual("VERDADERO pera 10 9 #DIV/0! ", columna(h, "A1:A6"));
        });
        prueba("orden alfabético español: tildes, mayúsculas y ñ", () -> {
            Hoja h = hoja("A1", "Zoe", "A2", "ñu", "A3", "Ángel", "A4", "nube", "A5", "ana", "A6", "oso");
            Ordenador.ordenar(h, Area.parsear("A1:A6"), List.of(new Clave(0, false)));
            igual("ana Ángel nube ñu oso Zoe", columna(h, "A1:A6"));
        });
        prueba("varias columnas, y los empates conservan su orden", () -> {
            Hoja h = hoja("A1", "b", "B1", "1", "A2", "a", "B2", "1", "A3", "c", "B3", "2", "A4", "a", "B4", "2");
            Ordenador.ordenar(h, Area.parsear("A1:B4"), List.of(new Clave(1, true)));
            igual("c a b a", columna(h, "A1:A4"));
            Ordenador.ordenar(h, Area.parsear("A1:B4"), List.of(new Clave(0, false), new Clave(1, false)));
            igual("a 1 a 2 b 1 c 2", columna(h, "A1:B4"));
        });
        prueba("las fórmulas siguen a su fila y no tocan lo demás", () -> {
            Hoja h = hoja("A1", "3", "B1", "=A1*$D$1+SUMA(A1:A1)", "A2", "1", "B2", "=A2*$D$1+D1", "D1", "10");
            Ordenador.ordenar(h, Area.parsear("A1:B2"), List.of(new Clave(0, false)));
            igual("=A1*$D$1+D1", entrada(h, "B1"));
            igual("=A2*$D$1+SUMA(A2:A2)", entrada(h, "B2"));
            igual("1 20 3 33", columna(h, "A1:B2"));
            h.deshacer();
            igual("3 33 1 20", columna(h, "A1:B2"));
        });
        prueba("rango enorme, hoja vacía y columna fuera del rango", () -> {
            Hoja h = hoja("A1", "2", "A2", "1");
            igual("A1:A2", Ordenador.ordenar(h, Area.parsear("A1:ZZ9999"), List.of(new Clave(0, false))).toString());
            Ordenador.ordenar(new Hoja(), Area.parsear("A1:B2"), List.of(new Clave(0, false)));
            String s = consola("ordenar A1:B5 C", "ordenar A1:B5", "ordenar A1:B5 7");
            cierto(s.contains("La columna C no está en A1:B5"), s);
            cierto(s.contains("Uso: ordenar"), s);
            cierto(s.contains("Columna no válida: '7'"), s);
        });
        prueba("orden de la consola con desc", () ->
                cierto(consola("A1 1", "A2 2", "ordenar A1:A2 A desc", "calc A1").endsWith("A1:A2\n2\n"), "desc"));
    }

    private static void formatos() {
        seccion("Formatos");
        prueba("decimales, porcentaje, euros y miles", () -> {
            igual("3.50", Formato.parsear("2").aplicar(Valor.numero(3.5)));
            igual("1.01", Formato.parsear("2").aplicar(Valor.numero(1.005)));
            igual("12.5 %", Formato.parsear("1%").aplicar(Valor.numero(0.125)));
            igual("-1 234 567.80 €", Formato.parsear("2€ miles").aplicar(Valor.numero(-1234567.8)));
            igual("-123", Formato.parsear("0 miles").aplicar(Valor.numero(-123)));
            igual("0.00", Formato.parsear("2").aplicar(Valor.numero(-0.001)));
            igual("hola", Formato.parsear("2").aplicar(Valor.texto("hola")));
        });
        prueba("formatos no válidos", () -> {
            for (String malo : new String[] {"", "x", "11", "2$", "miles"}) {
                lanza(IllegalArgumentException.class, () -> Formato.parsear(malo));
            }
        });
        prueba("no cambia el valor que usan las fórmulas, y se deshace", () -> {
            Hoja h = hoja("A1", "1.26", "B1", "=A1*2");
            h.formatear(Area.parsear("A1:B1"), Formato.parsear("1"));
            igual("1.3", h.mostrar(Referencia.parsear("A1")));
            igual("2.5", h.mostrar(Referencia.parsear("B1")));
            igual("2.52", v(h, "B1"));
            h.deshacer();
            igual("1.26", h.mostrar(Referencia.parsear("A1")));
        });
        prueba("acompaña a la celda al rellenar, insertar y ordenar", () -> {
            Hoja h = hoja("A1", "2", "A2", "1");
            h.formatear(Area.parsear("A1"), Formato.parsear("1"));
            Ordenador.ordenar(h, Area.parsear("A1:A2"), List.of(new Clave(0, false)));
            igual("{A2=1}", h.formatos().toString());
            Estructura.insertar(h, Eje.FILA, 0, 1);
            igual("{A3=1}", h.formatos().toString());
            Copiador.rellenar(h, Area.parsear("A3:A4"));
            igual("{A3=1, A4=1}", h.formatos().toString());
            Estructura.eliminar(h, Eje.FILA, 2, 2);
            igual(Map.of(), h.formatos());
        });
        prueba("se guarda en el fichero y los .hoja antiguos se siguen abriendo", () -> {
            Hoja h = hoja("A1", "5");
            h.formatear(Area.parsear("A1"), Formato.parsear("2€ miles"));
            FicheroHoja.Contenido c = FicheroHoja.desdeTexto(FicheroHoja.aTexto(h));
            igual(h.formatos(), c.formatos());
            igual("5", FicheroHoja.desdeTexto("#hoja-calculo v1\nA1\t5\n").celdas().get(Referencia.parsear("A1")));
        });
    }

    private static void mensajes() {
        seccion("Mensajes de error");
        prueba("una flecha señala el fallo", () -> {
            igual("Error de sintaxis: Se esperaba un valor y se encontró ')'\n  =SUMA(A1;)\n           ^\n",
                    consola("A1 =SUMA(A1;)"));
            igual("Error de sintaxis: Falta cerrar las comillas\n  =1 & \"a\n       ^\n", consola("calc 1 & \"a"));
        });
        prueba("la posición coincide con el carácter señalado", () -> {
            try {
                Parser.parsear("1 + ?");
                throw new AssertionError("debía fallar");
            } catch (ErrorSintaxis e) {
                igual(4, e.posicion());
                String[] lineas = e.marcado().split("\n");
                igual('?', lineas[1].charAt(lineas[2].indexOf('^')));
            }
        });
        prueba("funciones mal escritas: propone la más parecida", () -> {
            cierto(Sugerencias.revisar("1+SUMMA(A1)").orElse("").contains("¿Querías decir SUMA?"), "SUMMA");
            cierto(Sugerencias.revisar("PROMEDOI(A1)").orElse("").contains("PROMEDIO"), "PROMEDOI");
            cierto(!Sugerencias.revisar("XYZXYZ(1)").orElseThrow().contains("Querías"), "sin parecido");
            cierto(Sugerencias.revisar("SUMA(A1)").isEmpty(), "correcta");
            igual("A1 = #NOMBRE?\nAviso: no existe la función MAXX. ¿Querías decir MAX?\n", consola("A1 =MAXX(1)"));
        });
    }
}
