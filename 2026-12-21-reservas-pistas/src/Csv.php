<?php
declare(strict_types=1);

namespace Reservas;

/** Genera CSV que Excel y LibreOffice abren bien en español. */
final class Csv
{
    /**
     * Separador ";" (en español la coma es el separador decimal), BOM al principio para que
     * Excel reconozca UTF-8 (si no, "Pádel" sale como "PÃ¡del") y saltos de línea CRLF.
     *
     * @param list<string> $cabecera
     * @param iterable<list<string|int|float|null>> $filas
     */
    public static function generar(array $cabecera, iterable $filas): string
    {
        $f = fopen('php://temp', 'r+');
        fwrite($f, "\u{FEFF}");
        fputcsv($f, $cabecera, ';', '"', '', "\r\n");
        foreach ($filas as $fila) {
            fputcsv($f, array_map(self::celda(...), $fila), ';', '"', '', "\r\n");
        }
        rewind($f);
        $csv = (string) stream_get_contents($f);
        fclose($f);
        return $csv;
    }

    /**
     * Inyección de fórmulas: un socio que se llame "=HIPERVINCULO(...)" ejecutaría esa
     * fórmula al abrir el CSV en una hoja de cálculo. Los textos que empiezan por = + - @
     * (o tabulador / retorno) se anteponen con un apóstrofo para que se lean como texto.
     */
    public static function celda(string|int|float|null $valor): string
    {
        if ($valor === null) {
            return '';
        }
        if (!is_string($valor)) {
            return (string) $valor;
        }
        return preg_match('/^[=+\-@\t\r]/', $valor) ? "'" . $valor : $valor;
    }

    /** 1650 → "16,50" (sin símbolo: la hoja de cálculo lo reconoce como número) */
    public static function euros(int|float $centimos): string
    {
        return number_format($centimos / 100, 2, ',', '');
    }
}
