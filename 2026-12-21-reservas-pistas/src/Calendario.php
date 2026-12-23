<?php
declare(strict_types=1);

namespace Reservas;

use DateTimeImmutable;
use DateTimeZone;

/**
 * Exporta una reserva como fichero iCalendar (.ics, RFC 5545), el formato que entienden
 * Google Calendar, Outlook y el calendario del móvil.
 */
final class Calendario
{
    public const DOMINIO = 'polideportivo.local';

    /** $reserva debe traer 'pista' y 'deporte' (como Reservas::buscar). */
    public static function ics(array $reserva, DateTimeImmutable $ahora): string
    {
        $cancelada = $reserva['estado'] === 'cancelada';
        $lineas = [
            'BEGIN:VCALENDAR',
            'VERSION:2.0',
            'PRODID:-//appsdiarias//Reservas de pistas//ES',
            'CALSCALE:GREGORIAN',
            'METHOD:' . ($cancelada ? 'CANCEL' : 'PUBLISH'),
            'BEGIN:VEVENT',
            // El mismo UID siempre: si se vuelve a importar, el calendario actualiza el evento
            'UID:reserva-' . $reserva['id'] . '@' . self::DOMINIO,
            'DTSTAMP:' . self::utc($ahora),
            'DTSTART:' . self::utc(Hora::momento($reserva['fecha'], $reserva['inicio'])),
            'DTEND:' . self::utc(Hora::momento($reserva['fecha'], $reserva['fin'])),
            'SUMMARY:' . self::escapar($reserva['deporte'] . ' · ' . $reserva['pista']),
            'LOCATION:' . self::escapar('Polideportivo, ' . $reserva['pista']),
            'DESCRIPTION:' . self::escapar(sprintf(
                "Reserva nº %d. Precio: %s (se paga en recepción).\nPuedes cancelar hasta %d horas antes desde «Mis reservas».",
                $reserva['id'], Vista::euros($reserva['precio']), Reservas::HORAS_CANCELAR
            )),
            'STATUS:' . ($cancelada ? 'CANCELLED' : 'CONFIRMED'),
        ];
        if (!$cancelada) {
            // Aviso una hora antes
            array_push($lineas, 'BEGIN:VALARM', 'ACTION:DISPLAY', 'TRIGGER:-PT1H',
                'DESCRIPTION:' . self::escapar('Dentro de una hora: ' . $reserva['pista']), 'END:VALARM');
        }
        array_push($lineas, 'END:VEVENT', 'END:VCALENDAR');

        // El estándar pide saltos de línea CRLF, también al final
        return implode("\r\n", array_map(self::plegar(...), $lineas)) . "\r\n";
    }

    /** Hora en UTC ("20261222T080000Z"): así no hace falta describir la zona horaria. */
    public static function utc(DateTimeImmutable $momento): string
    {
        return $momento->setTimezone(new DateTimeZone('UTC'))->format('Ymd\THis\Z');
    }

    /** En los textos, \ ; , y los saltos de línea tienen significado y se escapan. */
    public static function escapar(string $texto): string
    {
        return str_replace(['\\', ';', ',', "\r\n", "\n"], ['\\\\', '\;', '\,', '\n', '\n'], $texto);
    }

    /**
     * Las líneas no pueden pasar de 75 BYTES: se parten y cada continuación empieza con un
     * espacio. Se corta por caracteres, nunca por la mitad de una letra con tilde (UTF-8).
     */
    public static function plegar(string $linea): string
    {
        $trozos = [];
        $actual = '';
        $maximo = 75;
        foreach (mb_str_split($linea) as $caracter) {
            if (strlen($actual) + strlen($caracter) > $maximo) {
                $trozos[] = $actual;
                $actual = ' ';
                $maximo = 75; // el espacio inicial ya cuenta dentro de los 75
            }
            $actual .= $caracter;
        }
        $trozos[] = $actual;
        return implode("\r\n", $trozos);
    }
}
