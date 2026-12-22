<?php
declare(strict_types=1);

namespace Reservas;

use DateTimeImmutable;

/** Convierte pistas + reservas en la cuadrícula de un día. No toca la base de datos. */
final class Agenda
{
    /** Altura de cada fila de la cuadrícula, en minutos */
    public const PASO = 30;

    /**
     * Parte el día de una pista en tramos consecutivos, sin huecos ni solapes.
     *
     * Estados: libre, pasada, mia, ocupada, fija (reserva semanal de una escuela...),
     * bloqueada (un cierre puesto por la administración) y cerrada (fuera de horario, o un
     * resto demasiado corto para un turno, que aparece si cambia la duración de los turnos).
     *
     * $reservas son las reservas y los cierres de la pista, ordenados y sin pisarse.
     *
     * @return list<array{inicio: int, fin: int, estado: string, reserva: ?array}>
     */
    public static function tramos(array $pista, array $reservas, string $fecha, ?int $usuarioId, DateTimeImmutable $ahora, int $desde, int $hasta): array
    {
        $tramos = [];
        $t = $desde;
        while ($t < $hasta) {
            $proxima = $reservas[0] ?? null;
            if ($proxima !== null && $proxima['inicio'] <= $t) {
                array_shift($reservas);
                if ($proxima['fin'] <= $t) {
                    continue; // tapada entera por el tramo anterior (no debería pasar, pero nunca retrocedemos)
                }
                $estado = match (true) {
                    isset($proxima['motivo_cierre']) => 'bloqueada',
                    isset($proxima['fija']) => 'fija',
                    $proxima['usuario_id'] === $usuarioId => 'mia',
                    default => 'ocupada',
                };
                $tramos[] = ['inicio' => $t, 'fin' => $proxima['fin'], 'estado' => $estado, 'reserva' => $proxima];
                $t = $proxima['fin'];
                continue;
            }
            $tope = min($hasta, $proxima['inicio'] ?? $hasta);
            $abierta = $t >= $pista['apertura'] && $t < $pista['cierre'];
            $resto = $abierta ? ($t - $pista['apertura']) % $pista['turno'] : 0;
            $fin = $t + $pista['turno'];

            if ($abierta && $resto === 0 && $fin <= min($tope, $pista['cierre'])) {
                $estado = Hora::momento($fecha, $t) <= $ahora ? 'pasada' : 'libre';
            } else {
                $estado = 'cerrada';
                $fin = match (true) {
                    $t < $pista['apertura'] => min($tope, $pista['apertura']),
                    $abierta && $resto > 0 => min($tope, $t + $pista['turno'] - $resto),
                    default => $tope,
                };
            }
            $tramos[] = ['inicio' => $t, 'fin' => $fin, 'estado' => $estado, 'reserva' => null];
            $t = $fin;
        }
        return $tramos;
    }

    /**
     * Junta reservas y cierres de cada pista en una sola lista ordenada por hora. Los
     * cierres llevan 'motivo_cierre' para distinguirlos.
     */
    public static function mezclar(array $reservasPorPista, array $cierresPorPista): array
    {
        foreach ($cierresPorPista as $pistaId => $cierres) {
            foreach ($cierres as $c) {
                $reservasPorPista[$pistaId][] = ['inicio' => $c['inicio'], 'fin' => $c['fin'], 'motivo_cierre' => $c['motivo']];
            }
            usort($reservasPorPista[$pistaId], fn (array $a, array $b): int => $a['inicio'] <=> $b['inicio']);
        }
        return $reservasPorPista;
    }

    /**
     * Cuadrícula completa: para cada fila (hora) y pista, el tramo que EMPIEZA ahí con el
     * número de filas que ocupa (rowspan), o nada si lo tapa el tramo de arriba.
     *
     * @return array{filas: list<int>, celdas: array<int, array<int, array>>, libres: int}
     */
    public static function cuadricula(array $pistas, array $reservasPorPista, string $fecha, ?int $usuarioId, DateTimeImmutable $ahora): array
    {
        if ($pistas === []) {
            return ['filas' => [], 'celdas' => [], 'libres' => 0];
        }
        // Las reservas también cuentan: puede quedar alguna fuera del horario actual
        $reservas = array_merge(...array_map(fn (array $p): array => $reservasPorPista[$p['id']] ?? [], $pistas));
        $desde = min([...array_column($pistas, 'apertura'), ...array_column($reservas, 'inicio')]);
        $hasta = max([...array_column($pistas, 'cierre'), ...array_column($reservas, 'fin')]);

        $celdas = [];
        $libres = 0;
        foreach ($pistas as $pista) {
            $tramos = self::tramos($pista, $reservasPorPista[$pista['id']] ?? [], $fecha, $usuarioId, $ahora, $desde, $hasta);
            foreach ($tramos as $tramo) {
                $tramo['filas'] = intdiv($tramo['fin'] - $tramo['inicio'], self::PASO);
                $celdas[$tramo['inicio']][$pista['id']] = $tramo;
                $libres += $tramo['estado'] === 'libre' ? 1 : 0;
            }
        }
        return ['filas' => range($desde, $hasta - self::PASO, self::PASO), 'celdas' => $celdas, 'libres' => $libres];
    }
}
