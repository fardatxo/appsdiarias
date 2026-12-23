<?php
declare(strict_types=1);

use Reservas\Agenda;
use Reservas\BaseDatos;
use Reservas\Cierres;
use Reservas\ErrorHttp;
use Reservas\ErrorReserva;
use Reservas\ErrorValidacion;
use Reservas\Fijas;
use Reservas\Pistas;
use Reservas\Usuarios;

// Administración: permisos, pistas, cierres, cancelaciones con motivo y reservas fijas.
// El reloj está parado el lunes 21/12/2026 a las 10:15.

/** Un socio con rol de administrador */
function admin(PDO $pdo, string $nombre = 'Admin'): int
{
    $id = socio($pdo, $nombre);
    (new Usuarios($pdo))->cambiarRol($id, 'admin');
    return $id;
}

function cierres(PDO $pdo): Cierres
{
    return new Cierres($pdo, reservas($pdo));
}

function fijas(PDO $pdo): Fijas
{
    return new Fijas($pdo, new Pistas($pdo), reservas($pdo));
}

/** Formulario de reserva fija: escuela de tenis los martes de 18:00 a 20:00 durante enero */
function formFija(array $cambios = []): array
{
    return $cambios + ['nombre' => 'Escuela de tenis', 'pista' => '3', 'dia_semana' => '2',
        'inicio' => '18:00', 'fin' => '20:00', 'desde' => '2026-12-22', 'hasta' => '2027-01-31'];
}

// ---------- Esquema y permisos ----------

function test_esquema_en_la_ultima_version(): void
{
    $pdo = bd();
    igual(3, (int) $pdo->query('PRAGMA user_version')->fetchColumn());
    // Conectar otra vez no repite migraciones
    igual(5, (int) $pdo->query('SELECT COUNT(*) FROM pistas')->fetchColumn());
}

function test_admin_exige_sesion_y_rol(): void
{
    $pdo = bd();
    $rutas = ['/admin', '/admin/pistas', '/admin/pistas/1', '/admin/cierres', '/admin/fijas', '/admin/estadisticas', '/admin/reservas.csv', '/admin/estadisticas.csv'];
    foreach ($rutas as $ruta) {
        igual(303, app($pdo)->manejar('GET', $ruta)->estado, "anónimo en $ruta");
    }
    $_SESSION['usuario_id'] = socio($pdo);
    foreach ($rutas as $ruta) {
        igual(403, app($pdo)->manejar('GET', $ruta)->estado, "socio en $ruta");
    }
    // Un POST de socio tampoco pasa (aunque lleve un token CSRF válido)
    igual(403, app($pdo)->manejar('POST', '/admin/pistas/1/activa', form(['activa' => '0']))->estado);
    igual(1, (int) $pdo->query('SELECT activa FROM pistas WHERE id = 1')->fetchColumn());

    $_SESSION['usuario_id'] = admin($pdo);
    foreach ($rutas as $ruta) {
        igual(200, app($pdo)->manejar('GET', $ruta)->estado, "admin en $ruta");
    }
    contiene('href="/admin">Administración', app($pdo)->manejar('GET', '/')->cuerpo);
}

function test_quitar_el_rol_surte_efecto_en_la_siguiente_peticion(): void
{
    $pdo = bd();
    $_SESSION['usuario_id'] = $id = admin($pdo);
    igual(200, app($pdo)->manejar('GET', '/admin')->estado);
    (new Usuarios($pdo))->cambiarRol($id, 'socio');
    igual(403, app($pdo)->manejar('GET', '/admin')->estado);
}

function test_script_crear_admin(): void
{
    $db = tempnam(sys_get_temp_dir(), 'reservas-');
    unlink($db);
    $php = escapeshellarg(PHP_BINARY);
    $script = escapeshellarg(__DIR__ . '/../bin/crear-admin.php');
    $env = 'RESERVAS_DB=' . escapeshellarg($db);
    try {
        exec("$env ADMIN_CLAVE=clave-larga $php $script jefa@example.com 'Jefa' 2>&1", $salida, $codigo);
        igual(0, $codigo, implode("\n", $salida));
        $pdo = BaseDatos::conectar($db);
        igual('admin', $pdo->query("SELECT rol FROM usuarios WHERE email = 'jefa@example.com'")->fetchColumn());
        // Con la contraseña escogida se puede entrar
        (new Usuarios($pdo))->entrar('jefa@example.com', 'clave-larga', ahora());

        exec("$env ADMIN_CLAVE=corta $php $script otro@example.com 2>&1", $salida, $codigo);
        igual(1, $codigo, 'contraseña demasiado corta');
        exec("$php $script 2>&1", $salida, $codigo);
        igual(2, $codigo, 'sin argumentos');
    } finally {
        @unlink($db);
    }
}

// ---------- Pistas ----------

function test_crear_y_editar_pista(): void
{
    $pdo = bd();
    $pistas = new Pistas($pdo);
    $id = $pistas->guardar(null, ['nombre' => ' Pádel 3 ', 'deporte' => 'Pádel', 'apertura' => '08:00', 'cierre' => '23:00', 'turno' => '90', 'precio' => '18,5']);
    $p = $pistas->buscar($id);
    igual(['Pádel 3', 480, 1380, 90, 1850, 1], [$p['nombre'], $p['apertura'], $p['cierre'], $p['turno'], $p['precio'], $p['activa']]);

    $pistas->guardar($id, ['nombre' => 'Pádel 3', 'deporte' => 'Pádel', 'apertura' => '09:00', 'cierre' => '21:00', 'turno' => '60', 'precio' => '20']);
    igual([540, 1260, 60, 2000], array_values(array_intersect_key($pistas->buscar($id), array_flip(['apertura', 'cierre', 'turno', 'precio']))));
}

function test_errores_al_guardar_pista(): void
{
    $pistas = new Pistas(bd());
    $e = lanza(ErrorValidacion::class, fn () => $pistas->guardar(null, [
        'nombre' => 'Tenis', 'deporte' => '', 'apertura' => '09:15', 'cierre' => '25:00', 'turno' => '45', 'precio' => '-3',
    ]));
    igual(['nombre', 'deporte', 'apertura', 'cierre', 'turno', 'precio'], array_keys($e->errores));
    contiene('Ya hay otra pista', $e->errores['nombre']);

    // Que no quepa ni un turno
    $e = lanza(ErrorValidacion::class, fn () => $pistas->guardar(null, [
        'nombre' => 'Nueva', 'deporte' => 'Tenis', 'apertura' => '21:30', 'cierre' => '22:00', 'turno' => '60', 'precio' => '10',
    ]));
    igual(['cierre'], array_keys($e->errores));
    // Mantener su propio nombre al editar no es "repetido"
    $pistas->guardar(3, ['nombre' => 'Tenis', 'deporte' => 'Tenis', 'apertura' => '09:00', 'cierre' => '22:00', 'turno' => '60', 'precio' => '11']);
}

function test_precios_en_euros(): void
{
    foreach (['16' => 1600, '16,5' => 1650, '16.50' => 1650, '0,05' => 5, ' 7 ' => 700] as $texto => $centimos) {
        igual($centimos, Pistas::centimos((string) $texto), (string) $texto);
    }
    foreach (['', 'gratis', '1.000', '16,505', '-1', '1e3'] as $malo) {
        igual(null, Pistas::centimos($malo), $malo);
    }
}

function test_desactivar_pista_con_reservas_pendientes(): void
{
    $pdo = bd();
    $pistas = new Pistas($pdo);
    $id = reservas($pdo)->crear(socio($pdo), 3, MANANA, 540, 1, ahora());
    lanza(ErrorReserva::class, fn () => $pistas->cambiarActiva(3, false, ahora()), '1 reservas pendientes');

    reservas($pdo)->cancelar($id, 1, ahora());
    $pistas->cambiarActiva(3, false, ahora());
    comprobar(!in_array('Tenis', array_column($pistas->activas(), 'nombre'), true));
    $pistas->cambiarActiva(3, true, ahora());
    igual(5, count($pistas->activas()));
}

function test_formulario_de_pista_por_la_web(): void
{
    $pdo = bd();
    $_SESSION['usuario_id'] = admin($pdo);
    $r = app($pdo)->manejar('POST', '/admin/pistas', form(['nombre' => 'Squash', 'deporte' => 'Squash', 'apertura' => '10:00', 'cierre' => '20:00', 'turno' => '30', 'precio' => '4,5']));
    igual('/admin/pistas', $r->cabeceras['Location']);
    contiene('>Squash<small>30 min', app($pdo)->manejar('GET', '/?deporte=Squash')->cuerpo);

    // Con errores: 422, se conserva lo escrito y no se crea nada
    $r = app($pdo)->manejar('POST', '/admin/pistas/6', form(['nombre' => '<b>x</b>', 'deporte' => 'Squash', 'apertura' => '10:00', 'cierre' => '09:00', 'turno' => '30', 'precio' => '4']));
    igual(422, $r->estado);
    contiene('&lt;b&gt;x&lt;/b&gt;', $r->cuerpo);
    igual(404, app($pdo)->manejar('GET', '/admin/pistas/99')->estado);
}

// ---------- Cierres ----------

function test_un_cierre_impide_reservar(): void
{
    $pdo = bd();
    cierres($pdo)->crear(['pista' => '3', 'fecha' => MANANA, 'inicio' => '12:00', 'fin' => '14:00', 'motivo' => 'Pintar líneas'], false, admin($pdo), ahora());
    $res = reservas($pdo);
    $ana = socio($pdo, 'Ana2');
    lanza(ErrorReserva::class, fn () => $res->crear($ana, 3, MANANA, 780, 1, ahora()), 'cerrada a esa hora: Pintar líneas');
    lanza(ErrorReserva::class, fn () => $res->crear($ana, 3, MANANA, 660, 2, ahora()), 'Pintar líneas'); // 11-13 lo pisa
    $res->crear($ana, 3, MANANA, 840, 1, ahora()); // 14:00, justo al acabar, sí
    $res->crear($ana, 4, MANANA, 720, 1, ahora()); // otra pista, sí
    igual(1, $res->turnosLibres((new Pistas($pdo))->buscar(3), MANANA, 660));
}

function test_el_trigger_tambien_respeta_los_cierres(): void
{
    $pdo = bd();
    cierres($pdo)->crear(['pista' => '', 'fecha' => MANANA, 'motivo' => 'Navidad'], false, admin($pdo), ahora());
    $e = lanza(PDOException::class, fn () => $pdo->exec(
        "INSERT INTO reservas (pista_id, usuario_id, fecha, inicio, fin, precio, creada_en) VALUES (5, 1, '" . MANANA . "', 600, 660, 0, 'x')"
    ));
    contiene('cierre', $e->getMessage());
}

function test_cierre_que_pisa_reservas(): void
{
    $pdo = bd();
    $adminId = admin($pdo);
    $luis = socio($pdo, 'Luis');
    $res = reservas($pdo);
    $res->crear($luis, 1, MANANA, 540, 1, ahora());
    $res->crear($luis, 3, MANANA, 660, 1, ahora());
    $datos = ['pista' => '', 'fecha' => MANANA, 'inicio' => '09:00', 'fin' => '12:00', 'motivo' => 'Corte de luz'];

    $e = lanza(ErrorValidacion::class, fn () => cierres($pdo)->crear($datos, false, $adminId, ahora()));
    contiene('pisa 2 reservas', $e->errores['afectadas']);
    igual(0, (int) $pdo->query('SELECT COUNT(*) FROM cierres')->fetchColumn());

    igual(2, cierres($pdo)->crear($datos, true, $adminId, ahora())['canceladas']);
    igual([], $res->pendientes($luis, ahora()));
    $historial = $res->historial($luis, ahora());
    igual('Pista cerrada: Corte de luz', $historial[0]['motivo']);
    igual($adminId, $historial[0]['cancelada_por']);

    $_SESSION['usuario_id'] = $luis;
    contiene('Cancelada por el polideportivo: Pista cerrada: Corte de luz', app($pdo)->manejar('GET', '/mis-reservas')->cuerpo);
}

function test_validacion_de_cierres(): void
{
    $pdo = bd();
    $adminId = admin($pdo);
    $e = lanza(ErrorValidacion::class, fn () => cierres($pdo)->crear(['pista' => '99', 'fecha' => '2026-12-20', 'inicio' => '10:10', 'motivo' => 'x'], false, $adminId, ahora()));
    igual(['pista', 'fecha', 'inicio', 'motivo'], array_keys($e->errores));
    // Hoy no puede empezar antes de ahora (son las 10:15)
    $e = lanza(ErrorValidacion::class, fn () => cierres($pdo)->crear(['fecha' => HOY, 'inicio' => '10:00', 'fin' => '12:00', 'motivo' => 'Riego'], false, $adminId, ahora()));
    contiene('a partir de ahora', $e->errores['inicio']);
    cierres($pdo)->crear(['fecha' => HOY, 'inicio' => '10:30', 'fin' => '12:00', 'motivo' => 'Riego'], false, $adminId, ahora());
}

function test_cierres_del_dia_recortados_y_fusionados(): void
{
    $pdo = bd();
    $adminId = admin($pdo);
    $c = cierres($pdo);
    $c->crear(['pista' => '', 'fecha' => MANANA, 'inicio' => '08:00', 'fin' => '10:00', 'motivo' => 'Limpieza'], false, $adminId, ahora());
    $c->crear(['pista' => '3', 'fecha' => MANANA, 'inicio' => '09:30', 'fin' => '11:00', 'motivo' => 'Red rota'], false, $adminId, ahora());
    $c->crear(['pista' => '3', 'fecha' => MANANA, 'inicio' => '11:00', 'fin' => '12:00', 'motivo' => 'Red rota'], false, $adminId, ahora());
    $porPista = $c->delDia(MANANA, (new Pistas($pdo))->activas());

    // Tenis abre a las 9:00: el cierre de las 8:00 se recorta y se une con los otros dos
    igual([['inicio' => 540, 'fin' => 720, 'motivo' => 'Limpieza · Red rota']], $porPista[3]);
    // Fútbol sala abre a las 10:00: el cierre general no le afecta
    comprobar(!isset($porPista[4]));
    igual([['inicio' => 540, 'fin' => 600, 'motivo' => 'Limpieza']], $porPista[1]);
}

function test_la_agenda_pinta_los_cierres(): void
{
    $pdo = bd();
    cierres($pdo)->crear(['pista' => '3', 'fecha' => MANANA, 'inicio' => '12:00', 'fin' => '14:00', 'motivo' => 'Torneo <infantil>'], false, admin($pdo), ahora());
    $cuerpo = app($pdo)->manejar('GET', '/?fecha=' . MANANA . '&deporte=Tenis')->cuerpo;
    contiene('<td rowspan="4" class="bloqueada">', $cuerpo);
    contiene('Cerrada: Torneo &lt;infantil&gt;<small>12:00–14:00', $cuerpo);
    // Y el enlace directo a reservar ese turno avisa
    $_SESSION['usuario_id'] = socio($pdo, 'Luis');
    $r = app($pdo)->manejar('GET', '/reservar?pista=3&fecha=' . MANANA . '&inicio=12:00');
    igual(303, $r->estado);
    contiene('cerrada a esa hora: Torneo', app($pdo)->manejar('GET', '/')->cuerpo);
}

function test_cierre_que_corta_un_turno_por_la_mitad(): void
{
    // Pádel (turnos de 90 min desde las 9:00) cerrado de 10:00 a 11:00: el turno de 9:00
    // ya no cabe y el de 10:30 tampoco; se vuelve a poder reservar a las 12:00
    $pista = ['id' => 1, 'apertura' => 540, 'cierre' => 1350, 'turno' => 90];
    $tramos = Agenda::tramos($pista, Agenda::mezclar([], [1 => [['inicio' => 600, 'fin' => 660, 'motivo' => 'x']]])[1], MANANA, 1, ahora(), 540, 810);
    igual(['540-600 cerrada', '600-660 bloqueada', '660-720 cerrada', '720-810 libre'],
        array_map(fn (array $t): string => "{$t['inicio']}-{$t['fin']} {$t['estado']}", $tramos));
}

function test_quitar_un_cierre(): void
{
    $pdo = bd();
    $adminId = admin($pdo);
    $_SESSION['usuario_id'] = $adminId;
    cierres($pdo)->crear(['pista' => '3', 'fecha' => MANANA, 'motivo' => 'Obras'], false, $adminId, ahora());
    contiene('todo el día', app($pdo)->manejar('GET', '/admin/cierres')->cuerpo);
    igual('/admin/cierres', app($pdo)->manejar('POST', '/admin/cierres/1/borrar', form())->cabeceras['Location']);
    reservas($pdo)->crear(socio($pdo, 'Luis'), 3, MANANA, 540, 1, ahora());
    igual(404, app($pdo)->manejar('POST', '/admin/cierres/1/borrar', form())->estado);
}

// ---------- Cancelar como administrador ----------

function test_admin_cancela_sin_plazo_pero_con_motivo(): void
{
    $pdo = bd();
    $adminId = admin($pdo);
    $res = reservas($pdo);
    $id = $res->crear(socio($pdo, 'Luis'), 3, HOY, 660, 1, ahora()); // 11:00, faltan 45 minutos
    lanza(ErrorReserva::class, fn () => $res->cancelar($id, 2, ahora()), '2 horas antes');
    lanza(ErrorReserva::class, fn () => $res->cancelarComoAdmin($id, $adminId, ' ', ahora()), 'motivo');
    $res->cancelarComoAdmin($id, $adminId, 'Lluvia', ahora());
    lanza(ErrorReserva::class, fn () => $res->cancelarComoAdmin($id, $adminId, 'Lluvia', ahora()), 'ya estaba cancelada');
    lanza(ErrorReserva::class, fn () => $res->cancelarComoAdmin(
        $res->crear(2, 3, HOY, 720, 1, ahora('11:00')), $adminId, 'Lluvia', ahora('12:30')
    ), 'ya ha empezado');
    lanza(ErrorHttp::class, fn () => $res->cancelarComoAdmin(99, $adminId, 'Lluvia', ahora()));
}

function test_panel_del_dia_con_nombres(): void
{
    $pdo = bd();
    $res = reservas($pdo);
    $res->crear(socio($pdo, 'Leopoldo'), 3, MANANA, 540, 1, ahora());
    $_SESSION['usuario_id'] = admin($pdo);
    $cuerpo = app($pdo)->manejar('GET', '/admin?fecha=' . MANANA)->cuerpo;
    contiene('1 reservas · 10,00', $cuerpo);
    contiene('leopoldo@example.com', $cuerpo);
    // En la agenda pública, el admin ve el nombre en la celda
    contiene('Leopoldo<small>09:00–10:00', app($pdo)->manejar('GET', '/?fecha=' . MANANA)->cuerpo);

    $r = app($pdo)->manejar('POST', '/admin/reservas/1/cancelar', form(['fecha' => MANANA, 'motivo' => 'Pista mojada']));
    igual('/admin?fecha=' . MANANA, $r->cabeceras['Location']);
    $cuerpo = app($pdo)->manejar('GET', '/admin?fecha=' . MANANA)->cuerpo;
    contiene('Reserva cancelada. El socio verá el motivo', $cuerpo);
    contiene('Pista mojada', $cuerpo);
}

// ---------- Reservas fijas ----------

function test_fechas_de_un_dia_de_la_semana(): void
{
    // 21/12/2026 es lunes
    igual(['2026-12-22', '2026-12-29', '2027-01-05'], Fijas::fechas('2026-12-21', '2027-01-05', 2));
    igual(['2026-12-21', '2026-12-28'], Fijas::fechas('2026-12-21', '2027-01-03', 1));
    igual(['2026-12-27'], Fijas::fechas('2026-12-21', '2026-12-27', 7));
    igual([], Fijas::fechas('2026-12-22', '2026-12-27', 1));
}

function test_vista_previa_avisa_de_los_conflictos(): void
{
    $pdo = bd();
    $adminId = admin($pdo);
    reservas($pdo)->crear(socio($pdo, 'Luis'), 3, '2026-12-29', 1140, 1, ahora()); // martes 19:00
    cierres($pdo)->crear(['pista' => '', 'fecha' => '2027-01-05', 'motivo' => 'Reyes'], false, $adminId, ahora());

    $plan = fijas($pdo)->planificar(formFija(), ahora());
    igual(['2026-12-22', '2027-01-12', '2027-01-19', '2027-01-26'], $plan['libres']);
    igual([
        ['fecha' => '2026-12-29', 'motivo' => 'reservada por Luis (19:00–20:00)'],
        ['fecha' => '2027-01-05', 'motivo' => 'cerrada: Reyes'],
    ], $plan['conflictos']);
    // La vista previa no guarda nada
    igual(0, (int) $pdo->query('SELECT COUNT(*) FROM fijas')->fetchColumn());
}

function test_crear_reserva_fija(): void
{
    $pdo = bd();
    $adminId = admin($pdo);
    $hecho = fijas($pdo)->crear(formFija(['pista' => '1', 'inicio' => '18:00', 'fin' => '19:30']), $adminId, ahora());
    igual([6, []], [$hecho['creadas'], $hecho['conflictos']]);
    $filas = $pdo->query('SELECT fecha, inicio, fin, precio, usuario_id FROM reservas ORDER BY fecha')->fetchAll();
    igual(['2026-12-22', 1080, 1170, 1600, $adminId], array_values($filas[0]));

    // Precio proporcional: 2 h en tenis (turnos de 60 min a 10 €) = 20 €
    fijas($pdo)->crear(formFija(['nombre' => 'Club', 'dia_semana' => '3']), $adminId, ahora());
    igual(2000, (int) $pdo->query("SELECT precio FROM reservas WHERE pista_id = 3 LIMIT 1")->fetchColumn());

    // Ocupa el hueco para los socios, se ve en la agenda y no cuenta en "Mis reservas" del admin
    lanza(ErrorReserva::class, fn () => reservas($pdo)->crear(socio($pdo, 'Luis'), 1, MANANA, 1080, 1, ahora()), 'acaba de reservar');
    contiene('Escuela de tenis<small>18:00–19:30', app($pdo)->manejar('GET', '/?fecha=' . MANANA)->cuerpo);
    igual([], reservas($pdo)->pendientes($adminId, ahora()));
}

function test_validacion_de_reservas_fijas(): void
{
    $pdo = bd();
    $e = lanza(ErrorValidacion::class, fn () => fijas($pdo)->planificar(
        ['nombre' => 'x', 'pista' => '99', 'dia_semana' => '8', 'inicio' => '20:00', 'fin' => '19:00', 'desde' => '2026-12-01', 'hasta' => '2026-12-31'],
        ahora()
    ));
    igual(['nombre', 'pista', 'dia_semana', 'inicio', 'desde'], array_keys($e->errores));
    $e = lanza(ErrorValidacion::class, fn () => fijas($pdo)->planificar(formFija(['inicio' => '21:00', 'fin' => '23:00', 'hasta' => '2028-01-01']), ahora()));
    contiene('abre de 09:00 a 22:00', $e->errores['inicio']);
    contiene('un año', $e->errores['desde']);
}

function test_sin_dias_libres_no_se_crea_nada(): void
{
    $pdo = bd();
    $adminId = admin($pdo);
    cierres($pdo)->crear(['pista' => '3', 'fecha' => MANANA, 'motivo' => 'Obras'], false, $adminId, ahora());
    lanza(ErrorValidacion::class, fn () => fijas($pdo)->crear(formFija(['hasta' => MANANA]), $adminId, ahora()), 'ningún día libre');
    igual(0, (int) $pdo->query('SELECT COUNT(*) FROM fijas')->fetchColumn());
}

function test_anular_reserva_fija_libera_solo_lo_que_queda(): void
{
    $pdo = bd();
    $adminId = admin($pdo);
    fijas($pdo)->crear(formFija(), $adminId, ahora());
    // Una semana después: el martes 22 ya se jugó
    $n = fijas($pdo)->anular(1, $adminId, ahora('10:00', '2026-12-28'));
    igual(5, $n);
    igual(['activa' => 1, 'cancelada' => 5], $pdo->query('SELECT estado, COUNT(*) FROM reservas GROUP BY estado')->fetchAll(PDO::FETCH_KEY_PAIR));
    igual("Se anula «Escuela de tenis»", $pdo->query("SELECT motivo FROM reservas WHERE estado = 'cancelada' LIMIT 1")->fetchColumn());
    lanza(ErrorReserva::class, fn () => fijas($pdo)->anular(1, $adminId, ahora()), 'ya estaba anulada');
}

function test_reserva_fija_por_la_web_con_vista_previa(): void
{
    $pdo = bd();
    $_SESSION['usuario_id'] = admin($pdo);
    $r = app($pdo)->manejar('POST', '/admin/fijas', form(formFija()));
    igual(200, $r->estado);
    contiene('6 días libres', $r->cuerpo);
    contiene('Confirmar y reservar 6 días', $r->cuerpo);
    igual(0, (int) $pdo->query('SELECT COUNT(*) FROM reservas')->fetchColumn());

    $r = app($pdo)->manejar('POST', '/admin/fijas', form(formFija(['confirmar' => '1'])));
    igual('/admin/fijas', $r->cabeceras['Location']);
    $cuerpo = app($pdo)->manejar('GET', '/admin/fijas')->cuerpo;
    contiene('Reserva fija creada: 6 días reservados.', $cuerpo);
    contiene('6 días por jugar', $cuerpo);

    app($pdo)->manejar('POST', '/admin/fijas/1/anular', form());
    contiene('Se han liberado 6 días', app($pdo)->manejar('GET', '/admin/fijas')->cuerpo);
}

function test_transaccion_anidada_se_deshace_entera(): void
{
    // Un cierre que cancela reservas y luego falla no debe dejar reservas canceladas a medias
    $pdo = bd();
    $adminId = admin($pdo);
    $id = reservas($pdo)->crear(socio($pdo, 'Luis'), 3, MANANA, 540, 1, ahora());
    lanza(RuntimeException::class, fn () => BaseDatos::transaccion($pdo, function () use ($pdo, $id, $adminId): void {
        reservas($pdo)->cancelarComoAdmin($id, $adminId, 'Prueba', ahora()); // abre su propia transacción
        throw new RuntimeException('falla después');
    }));
    igual('activa', $pdo->query("SELECT estado FROM reservas WHERE id = $id")->fetchColumn());
    // Y la conexión sigue usable
    reservas($pdo)->cancelarComoAdmin($id, $adminId, 'Prueba', ahora());
}
