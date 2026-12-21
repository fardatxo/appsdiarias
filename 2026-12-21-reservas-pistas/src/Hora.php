<?php
declare(strict_types=1);

namespace Reservas;

use DateTimeImmutable;

/**
 * Fechas y horas. Dentro de un día las horas se guardan como MINUTOS desde medianoche
 * (9:30 → 570): sumar, comparar y buscar solapes se convierte en aritmética de enteros.
 */
final class Hora
{
    private const DIAS = ['domingo', 'lunes', 'martes', 'miércoles', 'jueves', 'viernes', 'sábado'];
    private const MESES = ['enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio', 'julio',
        'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre'];

    /** 570 → "09:30" */
    public static function texto(int $minutos): string
    {
        return sprintf('%02d:%02d', intdiv($minutos, 60), $minutos % 60);
    }

    /** "09:30" → 570. Devuelve null si no es una hora válida (se admite 24:00 como cierre). */
    public static function minutos(string $texto): ?int
    {
        if (!preg_match('/^(\d{1,2}):([0-5]\d)$/D', $texto, $m)) {
            return null;
        }
        $total = (int) $m[1] * 60 + (int) $m[2];
        return $total <= 1440 ? $total : null;
    }

    /** Comprueba que es una fecha AAAA-MM-DD que existe (rechaza 2026-02-30). */
    public static function fechaValida(string $fecha): bool
    {
        return preg_match('/^(\d{4})-(\d{2})-(\d{2})$/D', $fecha, $m) === 1
            && checkdate((int) $m[2], (int) $m[3], (int) $m[1]);
    }

    /** Suma (o resta) días de calendario a una fecha AAAA-MM-DD. */
    public static function sumarDias(string $fecha, int $dias): string
    {
        return (new DateTimeImmutable($fecha))->modify(sprintf('%+d days', $dias))->format('Y-m-d');
    }

    /** Momento exacto de una fecha y unos minutos desde medianoche. */
    public static function momento(string $fecha, int $minutos): DateTimeImmutable
    {
        // setTime y no "+N minutes": los días de cambio de hora no tienen 24 horas
        return (new DateTimeImmutable($fecha))->setTime(intdiv($minutos, 60), $minutos % 60);
    }

    /** "lunes, 21 de diciembre" */
    public static function fechaLarga(string $fecha): string
    {
        $d = new DateTimeImmutable($fecha);
        return sprintf('%s, %d de %s', self::DIAS[(int) $d->format('w')], (int) $d->format('j'), self::MESES[(int) $d->format('n') - 1]);
    }

    /** ["lun", "21"]: para los botones de cada día */
    public static function fechaCorta(string $fecha): array
    {
        $d = new DateTimeImmutable($fecha);
        return [mb_substr(self::DIAS[(int) $d->format('w')], 0, 3), $d->format('j')];
    }
}
