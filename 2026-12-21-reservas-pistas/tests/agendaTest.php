<?php
declare(strict_types=1);

use Reservas\Agenda;

/** Pista inventada de 9:00 a 12:00 con turnos de 60 minutos */
function pistaPrueba(array $cambios = []): array
{
    return $cambios + ['id' => 7, 'apertura' => 540, 'cierre' => 720, 'turno' => 60];
}

/** Resume los tramos como "540-600 libre" para compararlos de un vistazo */
function resumen(array $pista, array $reservas = [], string $fecha = '2026-12-22', int $desde = 540, int $hasta = 720): array
{
    $tramos = Agenda::tramos($pista, $reservas, $fecha, 1, ahora(), $desde, $hasta);
    return array_map(fn (array $t): string => "{$t['inicio']}-{$t['fin']} {$t['estado']}", $tramos);
}

function ocupa(int $inicio, int $fin, int $usuario = 1): array
{
    return ['inicio' => $inicio, 'fin' => $fin, 'usuario_id' => $usuario];
}

function test_dia_vacio_todo_libre(): void
{
    igual(['540-600 libre', '600-660 libre', '660-720 libre'], resumen(pistaPrueba()));
}

function test_reservas_propias_y_ajenas(): void
{
    igual(
        ['540-600 mia', '600-720 ocupada'],
        resumen(pistaPrueba(), [ocupa(540, 600, 1), ocupa(600, 720, 2)])
    );
}

function test_turnos_que_ya_han_empezado_hoy(): void
{
    // Son las 10:15
    igual(['540-600 pasada', '600-660 pasada', '660-720 libre'], resumen(pistaPrueba(), [], HOY));
}

function test_fuera_de_horario_sale_cerrada(): void
{
    igual(
        ['480-540 cerrada', '540-600 libre', '600-660 libre', '660-720 libre', '720-780 cerrada'],
        resumen(pistaPrueba(), [], '2026-12-22', 480, 780)
    );
}

function test_resto_que_no_llega_a_un_turno(): void
{
    // Turnos de 90 minutos en 3 h 30 min: sobran 30 al final
    igual(
        ['540-630 libre', '630-720 libre', '720-750 cerrada'],
        resumen(pistaPrueba(['turno' => 90, 'cierre' => 750]), [], '2026-12-22', 540, 750)
    );
}

function test_reserva_antigua_descolocada_no_rompe_la_agenda(): void
{
    // Reserva de 9:30 a 10:30 hecha cuando los turnos eran otros
    igual(
        ['540-570 cerrada', '570-630 ocupada', '630-660 cerrada', '660-720 libre'],
        resumen(pistaPrueba(), [ocupa(570, 630, 2)])
    );
}

function test_cada_columna_de_la_cuadricula_suma_todas_las_filas(): void
{
    $pistas = [pistaPrueba(), pistaPrueba(['id' => 8, 'apertura' => 600, 'cierre' => 810, 'turno' => 90])];
    $c = Agenda::cuadricula($pistas, [7 => [ocupa(720, 780)]], '2026-12-22', null, ahora());
    igual(9, count($c['filas'])); // 9:00 a 13:30 de 30 en 30
    foreach ([7, 8] as $id) {
        igual(9, array_sum(array_map(fn (array $fila): int => $fila[$id]['filas'] ?? 0, $c['celdas'])));
    }
    igual(5, $c['libres']);
}

function test_cuadricula_sin_pistas(): void
{
    igual([], Agenda::cuadricula([], [], HOY, null, ahora())['filas']);
}
