<?php
declare(strict_types=1);

use Reservas\BaseDatos;
use Reservas\ErrorHttp;
use Reservas\ErrorReserva;
use Reservas\Pistas;

// Pistas de serie: 1 y 2 pádel (9:00-22:30, 90 min) · 3 tenis (9:00-22:00, 60 min)
// 4 fútbol sala (10:00-22:00, 60 min) · 5 bádminton (9:00-21:00, 60 min)
const MANANA = '2026-12-22';

function test_reservar_guarda_horas_y_precio(): void
{
    $pdo = bd();
    $id = reservas($pdo)->crear(socio($pdo), 1, MANANA, 540, 2, ahora());
    $r = $pdo->query("SELECT * FROM reservas WHERE id = $id")->fetch();
    igual([540, 720, 3200, 'activa'], [$r['inicio'], $r['fin'], $r['precio'], $r['estado']]);
}

function test_no_se_puede_pisar_otra_reserva(): void
{
    $pdo = bd();
    $res = reservas($pdo);
    $ana = socio($pdo);
    $luis = socio($pdo, 'Luis');
    $res->crear($ana, 3, MANANA, 600, 2, ahora()); // 10:00-12:00
    foreach ([[540, 2], [600, 1], [660, 1], [660, 2]] as [$inicio, $turnos]) {
        lanza(ErrorReserva::class, fn () => $res->crear($luis, 3, MANANA, $inicio, $turnos, ahora()), 'acaba de reservar');
    }
}

function test_reservas_pegadas_no_se_pisan(): void
{
    $pdo = bd();
    $res = reservas($pdo);
    $res->crear(socio($pdo), 3, MANANA, 600, 1, ahora());
    $luis = socio($pdo, 'Luis');
    $res->crear($luis, 3, MANANA, 540, 1, ahora());
    $res->crear($luis, 3, MANANA, 660, 1, ahora());
    igual(3, count($res->delDia(MANANA)[3]));
}

function test_misma_hora_en_otra_pista_u_otro_dia(): void
{
    $pdo = bd();
    $res = reservas($pdo);
    $res->crear(socio($pdo), 1, MANANA, 540, 1, ahora());
    $luis = socio($pdo, 'Luis');
    $res->crear($luis, 2, MANANA, 540, 1, ahora());
    $res->crear($luis, 1, '2026-12-23', 540, 1, ahora());
    igual(2, count($res->pendientes($luis, ahora())));
}

function test_nadie_puede_estar_en_dos_pistas_a_la_vez(): void
{
    $pdo = bd();
    $res = reservas($pdo);
    $ana = socio($pdo);
    $res->crear($ana, 1, MANANA, 540, 1, ahora()); // 9:00-10:30
    lanza(ErrorReserva::class, fn () => $res->crear($ana, 3, MANANA, 600, 1, ahora()), 'otra reserva a esa hora');
}

function test_reglas_de_horario(): void
{
    $pdo = bd();
    $res = reservas($pdo);
    $ana = socio($pdo);
    $casos = [
        [3, MANANA, 570, 1, 'no empieza ningún turno'],  // 9:30 en una pista de turnos en punto
        [3, MANANA, 480, 1, 'no empieza ningún turno'],  // antes de abrir
        [3, MANANA, 1260, 2, 'cierra a las 22:00'],
        [3, MANANA, 540, 0, 'entre 1 y 2'],
        [3, MANANA, 540, 3, 'entre 1 y 2'],
        [3, HOY, 600, 1, 'ya ha empezado'],              // son las 10:15
        [3, '2026-12-20', 1200, 1, 'ya ha empezado'],
        [3, '2027-01-05', 540, 1, '14 días'],
        [3, '2027-02-30', 540, 1, 'fecha no es válida'],
        [99, MANANA, 540, 1, 'no está disponible'],
    ];
    foreach ($casos as [$pista, $fecha, $inicio, $turnos, $mensaje]) {
        lanza(ErrorReserva::class, fn () => $res->crear($ana, $pista, $fecha, $inicio, $turnos, ahora()), $mensaje);
    }
    $res->crear($ana, 3, '2027-01-04', 1260, 1, ahora()); // último día y último turno: sí
}

function test_pista_desactivada_no_se_reserva(): void
{
    $pdo = bd();
    $pdo->exec('UPDATE pistas SET activa = 0 WHERE id = 3');
    lanza(ErrorReserva::class, fn () => reservas($pdo)->crear(socio($pdo), 3, MANANA, 540, 1, ahora()), 'no está disponible');
}

function test_maximo_de_reservas_pendientes(): void
{
    $pdo = bd();
    $res = reservas($pdo);
    $ana = socio($pdo);
    $primera = $res->crear($ana, 3, HOY, 780, 1, ahora()); // hoy a las 13:00
    $res->crear($ana, 3, MANANA, 540, 1, ahora());
    $res->crear($ana, 3, MANANA, 660, 1, ahora());
    $cuarta = fn (string $hora) => $res->crear($ana, 3, '2026-12-23', 540, 1, ahora($hora));
    lanza(ErrorReserva::class, fn () => $cuarta('10:15'), 'como máximo 3');
    comprobar($primera > 0);
    $cuarta('13:00'); // la de las 13:00 ya ha empezado: deja de contar
}

function test_cancelar_libera_el_hueco_y_queda_en_el_historial(): void
{
    $pdo = bd();
    $res = reservas($pdo);
    $ana = socio($pdo);
    $id = $res->crear($ana, 3, MANANA, 540, 1, ahora());
    $res->cancelar($id, $ana, ahora());
    igual([], $res->pendientes($ana, ahora()));
    igual('cancelada', $res->historial($ana, ahora())[0]['estado']);
    $res->crear(socio($pdo, 'Luis'), 3, MANANA, 540, 1, ahora());
    lanza(ErrorReserva::class, fn () => $res->cancelar($id, $ana, ahora()), 'ya estaba cancelada');
}

function test_limite_exacto_para_cancelar(): void
{
    $pdo = bd();
    $res = reservas($pdo);
    $ana = socio($pdo);
    $id = $res->crear($ana, 3, HOY, 780, 1, ahora()); // 13:00
    lanza(ErrorReserva::class, fn () => $res->cancelar($id, $ana, ahora('11:01')), 'hasta 2 horas antes');
    $res->cancelar($id, $ana, ahora('11:00'));
}

function test_no_se_cancela_la_reserva_de_otro(): void
{
    $pdo = bd();
    $res = reservas($pdo);
    $id = $res->crear(socio($pdo), 3, MANANA, 540, 1, ahora());
    $luis = socio($pdo, 'Luis');
    igual(404, lanza(ErrorHttp::class, fn () => $res->cancelar($id, $luis, ahora()))->estado);
    igual(1, count($res->delDia(MANANA)[3]));
}

function test_turnos_libres_seguidos(): void
{
    $pdo = bd();
    $res = reservas($pdo);
    $tenis = (new Pistas($pdo))->buscar(3);
    $res->crear(socio($pdo), 3, MANANA, 660, 1, ahora()); // 11:00-12:00
    igual(2, $res->turnosLibres($tenis, MANANA, 540));
    igual(1, $res->turnosLibres($tenis, MANANA, 600));
    igual(0, $res->turnosLibres($tenis, MANANA, 660));
    igual(1, $res->turnosLibres($tenis, MANANA, 1260), 'último turno del día');
}

function test_el_trigger_para_solapes_aunque_falle_el_php(): void
{
    $pdo = bd();
    $ana = socio($pdo);
    $meter = fn (int $inicio, int $fin, string $estado = 'activa') => $pdo->exec(
        "INSERT INTO reservas (pista_id, usuario_id, fecha, inicio, fin, precio, estado, creada_en)
         VALUES (3, $ana, '2026-12-22', $inicio, $fin, 0, '$estado', '')"
    );
    $meter(600, 720);
    lanza(PDOException::class, fn () => $meter(660, 780), 'solape');
    lanza(PDOException::class, fn () => $meter(630, 660), 'solape');
    $meter(720, 780);
    $meter(600, 660, 'cancelada');
    lanza(PDOException::class, fn () => $pdo->exec("UPDATE reservas SET estado = 'activa'"), 'solape');
}

function test_la_transaccion_deshace_todo_si_algo_falla(): void
{
    $pdo = bd();
    lanza(RuntimeException::class, fn () => BaseDatos::transaccion($pdo, function () use ($pdo): void {
        socio($pdo);
        throw new RuntimeException('algo ha ido mal');
    }));
    igual(0, $pdo->query('SELECT COUNT(*) FROM usuarios')->fetchColumn());
    igual(1, BaseDatos::transaccion($pdo, fn () => 1), 'se puede abrir otra después');
}

/** Ocho procesos de verdad intentan reservar el mismo turno a la vez: solo gana uno. */
function test_ocho_procesos_a_la_vez_una_sola_reserva(): void
{
    $ruta = sys_get_temp_dir() . '/reservas-test-' . getmypid() . '.sqlite';
    try {
        $pdo = BaseDatos::conectar($ruta);
        $socios = array_map(fn (int $i): int => socio($pdo, "Socio$i"), range(1, 8));
        $salida = sprintf('%.3F', microtime(true) + 0.8); // todos esperan al mismo instante
        $procesos = [];
        foreach ($socios as $socio) {
            $orden = [PHP_BINARY, __DIR__ . '/reservar-a-la-vez.php', $ruta, (string) $socio, $salida];
            $proceso = proc_open($orden, [1 => ['pipe', 'w'], 2 => ['pipe', 'w']], $tubos);
            $procesos[] = [$proceso, $tubos];
        }
        $salidas = [];
        foreach ($procesos as [$proceso, $tubos]) {
            $salidas[] = trim(stream_get_contents($tubos[1]) . stream_get_contents($tubos[2]));
            proc_close($proceso);
        }
        $cuenta = array_count_values($salidas);
        ksort($cuenta);
        igual(['ocupada' => 7, 'reservada' => 1], $cuenta);
        igual(1, $pdo->query('SELECT COUNT(*) FROM reservas')->fetchColumn());
    } finally {
        array_map(unlink(...), glob($ruta . '*'));
    }
}
