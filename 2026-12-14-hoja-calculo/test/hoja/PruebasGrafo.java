package hoja;

import static hoja.Pruebas.cierto;
import static hoja.Pruebas.consola;
import static hoja.Pruebas.igual;
import static hoja.Pruebas.lanza;
import static hoja.Pruebas.prueba;
import static hoja.Pruebas.seccion;

import hoja.formula.Desplazador;
import hoja.formula.ErrorSintaxis;
import hoja.formula.Valor;
import hoja.modelo.Area;
import hoja.modelo.Copiador;
import hoja.modelo.Hoja;
import hoja.modelo.Referencia;

import java.util.HashMap;
import java.util.Map;
import java.util.Random;

/** Recálculo incremental, ciclos y copiar/rellenar. */
final class PruebasGrafo {

    private PruebasGrafo() {}

    static void todas() {
        recalculo();
        ciclos();
        copiar();
    }

    private static Referencia ref(String s) {
        return Referencia.parsear(s);
    }

    private static String valor(Hoja h, String ref) {
        return h.valor(ref).mostrar();
    }

    /** Crea una hoja con pares celda, entrada, celda, entrada... */
    static Hoja hoja(String... pares) {
        Hoja h = new Hoja();
        for (int i = 0; i < pares.length; i += 2) h.establecer(pares[i], pares[i + 1]);
        return h;
    }

    private static void recalculo() {
        seccion("Recálculo incremental");
        prueba("solo se recalcula lo que depende del cambio", () -> {
            Hoja h = hoja("A1", "1", "A2", "=A1+1", "A3", "=A2+1", "B1", "5", "B2", "=B1*2");
            h.establecer("B1", "6");
            igual("[B1, B2]", h.ultimoRecalculo().toString());
            h.establecer("A1", "10");
            igual("[A1, A2, A3]", h.ultimoRecalculo().toString());
            igual("12", valor(h, "A3"));
            igual("12", valor(h, "B2"));
        });
        prueba("orden topológico en un rombo: D1 se calcula una vez y la última", () -> {
            Hoja h = hoja("D1", "=B1+C1", "C1", "=A1*10", "B1", "=A1+C1", "A1", "1");
            igual("[A1, C1, B1, D1]", h.ultimoRecalculo().toString());
            igual("21", valor(h, "D1"));
        });
        prueba("un cambio dentro de un rango recalcula quien lo usa", () -> {
            Hoja h = hoja("B1", "=SUMA(A1:A9999)", "A5000", "3");
            igual("3", valor(h, "B1"));
            h.establecer("C1", "1");
            igual("[C1]", h.ultimoRecalculo().toString());
        });
        prueba("al cambiar una fórmula se olvidan sus dependencias viejas", () -> {
            Hoja h = hoja("A1", "1", "B1", "=A1+SUMA(A1:A3)", "B1", "7", "A1", "2");
            igual("[A1]", h.ultimoRecalculo().toString());
            igual("[]", h.dependientes(ref("A1")).toString());
        });
        prueba("establecerVarias es todo o nada", () -> {
            Hoja h = hoja("A1", "1");
            lanza(ErrorSintaxis.class, () -> h.establecerVarias(Map.of(ref("A1"), "2", ref("A2"), "=1+")));
            igual("1", valor(h, "A1"));
            igual(1, h.celdas().size());
        });
        prueba("una cadena de 9999 celdas no desborda la pila", () -> {
            Map<Referencia, String> m = new HashMap<>();
            for (int f = 1; f < Referencia.MAX_FILAS; f++) m.put(new Referencia(0, f), "=A" + f + "+1");
            Hoja h = new Hoja();
            h.establecerVarias(m);
            h.establecer("A1", "1");
            igual("9999", valor(h, "A9999"));
        });
        prueba("200 cambios al azar: incremental = calcular desde cero", () -> {
            Random azar = new Random(7);
            Hoja h = new Hoja();
            for (int i = 0; i < 200; i++) {
                h.establecer(celdaAzar(azar), entradaAzar(azar));
                Map<Referencia, String> copia = new HashMap<>();
                h.celdas().forEach((r, c) -> copia.put(r, c.entrada()));
                Hoja nueva = new Hoja();
                nueva.establecerVarias(copia);
                for (Referencia r : Area.parsear("A1:E5").celdas()) igual(nueva.valor(r), h.valor(r));
            }
        });
    }

    private static Referencia celdaAzar(Random azar) {
        return new Referencia(azar.nextInt(5), azar.nextInt(5));
    }

    private static String entradaAzar(Random azar) {
        return switch (azar.nextInt(6)) {
            case 0 -> "";
            case 1, 2 -> String.valueOf(azar.nextInt(10));
            case 3 -> "=" + celdaAzar(azar) + "+" + celdaAzar(azar);
            case 4 -> "=SUMA(" + new Area(celdaAzar(azar), celdaAzar(azar)) + ")";
            default -> "=SI(" + celdaAzar(azar) + ">3;" + celdaAzar(azar) + ";1)";
        };
    }

    private static void ciclos() {
        seccion("Ciclos");
        prueba("camino del ciclo en el sentido 'usa a'", () -> {
            Hoja h = hoja("A1", "=B1", "B1", "=C1+1", "C1", "=A1", "D1", "=A1");
            igual("[A1, B1, C1, A1]", h.cicloDe(ref("A1")).toString());
            igual("[[A1, B1, C1, A1]]", h.ciclos().toString());
            igual("[]", h.cicloDe(ref("D1")).toString()); // usa un ciclo, pero no forma parte
            igual(Valor.CICLO, valor(h, "D1"));
        });
        prueba("una celda que se usa a sí misma y otra dentro de su rango", () -> {
            Hoja h = hoja("A1", "=A1", "B3", "=SUMA(B1:B5)");
            igual("[[A1, A1], [B3, B3]]", h.ciclos().toString());
        });
        prueba("al romper el ciclo todo vuelve a calcularse", () -> {
            Hoja h = hoja("A1", "=B1", "B1", "=C1+1", "C1", "=A1", "D1", "=A1*2", "C1", "4");
            igual("10", valor(h, "D1"));
            igual("[]", h.ciclos().toString());
        });
        prueba("la consola avisa y lista los ciclos", () -> {
            String s = consola("A1 =B1", "B1 =A1", "ciclos", "B1 3", "ciclos");
            cierto(s.contains("Aviso: referencia circular B1 → A1 → B1"), s);
            cierto(s.contains("A1 → B1 → A1"), s);
            cierto(s.endsWith("No hay referencias circulares\n"), s);
        });
    }

    private static void copiar() {
        seccion("Copiar y rellenar");
        prueba("referencias relativas, absolutas y mixtas", () -> {
            igual("B3 + $A$1 + $A3 + B$1", Desplazador.desplazar("A1 + $A$1 + $A1 + A$1", 1, 2));
            igual("SUMA(B1:B3)*\"A1\"", Desplazador.desplazar("SUMA(a1:a3)*\"A1\"", 1, 0).replace("suma", "SUMA"));
        });
        prueba("salirse de la hoja da #REF!", () -> {
            igual("#REF!+$B$2", Desplazador.desplazar("A1+$B$2", 0, -1));
            igual("SUMA(#REF!)", Desplazador.desplazar("SUMA(A1:A3)", -1, 0));
            Hoja h = hoja("B2", "=A1+1");
            Copiador.copiar(h, Area.parsear("B2"), Area.parsear("A1"));
            igual("=#REF!+1", h.entrada(ref("A1")));
            igual(Valor.REF, valor(h, "A1"));
        });
        prueba("$A$1 se evalúa igual que A1 y cuenta como dependencia", () -> {
            Hoja h = hoja("A1", "4", "B1", "=$A$1+A$1+$A1", "A1", "5");
            igual("15", valor(h, "B1"));
        });
        prueba("rellenar hacia abajo y hacia la derecha", () -> {
            Hoja h = hoja("A1", "1", "A2", "2", "A3", "3", "C1", "10", "B1", "=A1*$C$1");
            Copiador.rellenar(h, Area.parsear("B1:B3"));
            igual("30", valor(h, "B3"));
            h.establecer("A5", "2");
            h.establecer("B5", "=A5*2");
            Copiador.rellenar(h, Area.parsear("B5:E5"));
            igual("32", valor(h, "E5"));
            lanza(IllegalArgumentException.class, () -> Copiador.rellenar(h, Area.parsear("B1")));
        });
        prueba("copiar un bloque que se solapa consigo mismo", () -> {
            Hoja h = hoja("A1", "1", "A2", "2", "A3", "3");
            igual("A2:A4", Copiador.copiar(h, Area.parsear("A1:A3"), Area.parsear("A2")).toString());
            igual("1 1 2 3", valor(h, "A1") + " " + valor(h, "A2") + " " + valor(h, "A3") + " " + valor(h, "A4"));
        });
        prueba("repetir un patrón y rechazar tamaños que no encajan", () -> {
            Hoja h = hoja("A1", "x", "A2", "y");
            Copiador.copiar(h, Area.parsear("A1:A2"), Area.parsear("B1:C4"));
            igual("y", valor(h, "C4"));
            lanza(IllegalArgumentException.class, () -> Copiador.copiar(h, Area.parsear("A1:A2"), Area.parsear("D1:D3")));
            lanza(IllegalArgumentException.class, () -> Copiador.rellenar(h, Area.parsear("A1:ZZ9999")));
            lanza(IllegalArgumentException.class, () -> Copiador.copiar(h, Area.parsear("A1:A2"), Area.parsear("A9999")));
        });
        prueba("borrar un rango", () -> {
            Hoja h = hoja("A1", "1", "B2", "2", "C1", "=SUMA(A1:B2)", "D9", "x");
            igual(2, h.borrar(Area.parsear("A1:B5")));
            igual("0", valor(h, "C1"));
            igual(2, h.celdas().size());
        });
    }
}
