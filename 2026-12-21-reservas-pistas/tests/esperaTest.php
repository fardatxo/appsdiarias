<?php
declare(strict_types=1);

use Reservas\ErrorHttp;
use Reservas\ErrorReserva;
use Reservas\ListaEspera;
use Reservas\Pistas;
use Reservas\Reservas;

// Lista de espera. Reloj parado el lunes 21/12/2026 a las 10:15. Pista 3 = tenis, turnos de 60 min.

/** Reservas y lista de espera conectadas como en la aplicación */
function conEspera(PDO $pdo): array
{
    $pistas = new Pistas($pdo);
    $reservas = new Reservas($pdo, $pistas);
    $espera = new ListaEspera($pdo, $pistas, $reservas);
    $reservas->alLiberar($espera->asignar(...));
    return [$reservas, $espera];
}

function estadoEspera(PDO $pdo, int $id): string
{
    return (string) $pdo->query("SELECT estado FROM esperas WHERE id = $id")->fetchColumn();
}

function test_al_cancelar_el_hueco_pasa_al_primero_de_la_lista(): void
{
    $pdo = bd();
    [$res, $espera] = conEspera($pdo);
    $ana = socio($pdo);
    $id = $res->crear($ana, 3, MANANA, 600, 1, ahora());
    $e1 = $espera->apuntar(socio($pdo, 'Luis'), 3, MANANA, 600, 1, ahora());
    $e2 = $espera->apuntar($eva = socio($pdo, 'Eva'), 3, MANANA, 600, 1, ahora());
    igual([1, 2], [$espera->delSocio(2, ahora())[0]['puesto'], $espera->delSocio($eva, ahora())[0]['puesto']]);

    $res->cancelar($id, $ana, ahora());
    igual(['asignada', 'esperando'], [estadoEspera($pdo, $e1), estadoEspera($pdo, $e2)]);
    $nueva = $res->pendientes(2, ahora())[0];
    igual([600, 660, 1], [$nueva['inicio'], $nueva['fin'], $nueva['de_espera']]);
    // Eva sigue esperando, y ahora es la primera
    igual(1, $espera->delSocio($eva, ahora())[0]['puesto']);
}

function test_se_salta_a_quien_no_puede_reservar(): void
{
    $pdo = bd();
    [$res, $espera] = conEspera($pdo);
    $ana = socio($pdo);
    $luis = socio($pdo, 'Luis');
    $eva = socio($pdo, 'Eva');
    $id = $res->crear($ana, 3, MANANA, 600, 1, ahora());
    $eLuis = $espera->apuntar($luis, 3, MANANA, 600, 1, ahora());
    $espera->apuntar($eva, 3, MANANA, 600, 1, ahora());
    // Después de apuntarse, Luis llena su cupo de 3 reservas pendientes
    foreach ([540, 720, 900] as $inicio) {
        $res->crear($luis, 1, '2026-12-23', $inicio, 1, ahora());
    }
    $res->cancelar($id, $ana, ahora());
    igual('esperando', estadoEspera($pdo, $eLuis), 'Luis');
    igual(1, count($res->pendientes($eva, ahora())), 'Eva');
}

function test_una_reserva_de_dos_turnos_puede_repartirse_entre_dos_esperas(): void
{
    $pdo = bd();
    [$res, $espera] = conEspera($pdo);
    $ana = socio($pdo);
    $id = $res->crear($ana, 3, MANANA, 600, 2, ahora()); // 10:00-12:00
    $espera->apuntar($luis = socio($pdo, 'Luis'), 3, MANANA, 600, 1, ahora()); // 10:00-11:00
    $espera->apuntar($eva = socio($pdo, 'Eva'), 3, MANANA, 660, 1, ahora());   // 11:00-12:00
    $res->cancelar($id, $ana, ahora());
    igual(600, $res->pendientes($luis, ahora())[0]['inicio']);
    igual(660, $res->pendientes($eva, ahora())[0]['inicio']);
}

function test_una_espera_de_dos_turnos_necesita_los_dos_libres(): void
{
    $pdo = bd();
    [$res, $espera] = conEspera($pdo);
    $ana = socio($pdo);
    $leo = socio($pdo, 'Leo');
    $a = $res->crear($ana, 3, MANANA, 600, 1, ahora());   // 10:00-11:00
    $b = $res->crear($leo, 3, MANANA, 660, 1, ahora());   // 11:00-12:00
    $e = $espera->apuntar($luis = socio($pdo, 'Luis'), 3, MANANA, 600, 2, ahora());
    $res->cancelar($a, $ana, ahora());
    igual('esperando', estadoEspera($pdo, $e), 'con 11:00 aún ocupado');
    $res->cancelar($b, $leo, ahora());
    igual('asignada', estadoEspera($pdo, $e));
    igual([600, 720], [$res->pendientes($luis, ahora())[0]['inicio'], $res->pendientes($luis, ahora())[0]['fin']]);
}

function test_cerca_de_la_hora_no_se_reserva_por_sorpresa(): void
{
    $pdo = bd();
    [$res, $espera] = conEspera($pdo);
    $ana = socio($pdo);
    $id = $res->crear($ana, 3, HOY, 780, 1, ahora()); // hoy 13:00
    $e = $espera->apuntar($luis = socio($pdo, 'Luis'), 3, HOY, 780, 1, ahora());
    // Ana cancela como administración a las 11:30: faltan 90 minutos (< 2 h)
    $res->cancelarComoAdmin($id, admin($pdo), 'Lluvia en la pista', ahora('11:30'));
    igual('caducada', estadoEspera($pdo, $e));
    igual([], $res->pendientes($luis, ahora('11:30')));
    comprobar($res->turnosLibres((new Pistas($pdo))->buscar(3), HOY, 780) >= 1, 'el hueco queda libre');
}

function test_reglas_para_apuntarse(): void
{
    $pdo = bd();
    [$res, $espera] = conEspera($pdo);
    $ana = socio($pdo);
    $luis = socio($pdo, 'Luis');
    $res->crear($ana, 3, MANANA, 600, 1, ahora());
    $casos = [
        [$luis, 3, MANANA, 720, 1, 'está libre'],
        [$luis, 3, MANANA, 540, 1, 'está libre'],           // 9:00 libre (solo cuenta el turno pedido)
        [$ana, 3, MANANA, 600, 1, 'tuyo'],
        [$luis, 3, MANANA, 630, 1, 'no empieza ningún turno'],
        [$luis, 3, HOY, 600, 1, 'ya ha empezado'],
        [$luis, 99, MANANA, 600, 1, 'no está disponible'],
    ];
    foreach ($casos as [$quien, $pista, $fecha, $inicio, $turnos, $mensaje]) {
        lanza(ErrorReserva::class, fn () => $espera->apuntar($quien, $pista, $fecha, $inicio, $turnos, ahora()), $mensaje);
    }
    // 9:00-11:00 tiene el segundo turno ocupado: sí se puede esperar
    $espera->apuntar($luis, 3, MANANA, 540, 2, ahora());
    lanza(ErrorReserva::class, fn () => $espera->apuntar($luis, 3, MANANA, 600, 1, ahora()), 'Ya estás en la lista');
}

function test_maximo_de_esperas_por_socio(): void
{
    $pdo = bd();
    [$res, $espera] = conEspera($pdo);
    $luis = socio($pdo, 'Luis');
    // Cuatro huecos ocupados, cada uno por un socio distinto
    foreach ([[1, 540], [2, 540], [3, 540], [4, 600]] as $i => [$pista, $inicio]) {
        $res->crear(socio($pdo, "Socio$i"), $pista, MANANA, $inicio, 1, ahora());
    }
    foreach ([1, 2, 3] as $pista) {
        $espera->apuntar($luis, $pista, MANANA, 540, 1, ahora());
    }
    lanza(ErrorReserva::class, fn () => $espera->apuntar($luis, 4, MANANA, 600, 1, ahora()), 'como máximo');
    // Al salir de una lista vuelve a tener sitio
    $espera->retirar($espera->delSocio($luis, ahora())[0]['id'], $luis, ahora());
    $espera->apuntar($luis, 4, MANANA, 600, 1, ahora());
    igual(3, count($espera->delSocio($luis, ahora())));
}

function test_retirarse_y_no_retirar_la_de_otro(): void
{
    $pdo = bd();
    [$res, $espera] = conEspera($pdo);
    $ana = socio($pdo);
    $id = $res->crear($ana, 3, MANANA, 600, 1, ahora());
    $e = $espera->apuntar($luis = socio($pdo, 'Luis'), 3, MANANA, 600, 1, ahora());
    lanza(ErrorHttp::class, fn () => $espera->retirar($e, $ana, ahora()));
    $espera->retirar($e, $luis, ahora());
    lanza(ErrorHttp::class, fn () => $espera->retirar($e, $luis, ahora()), 'No estás');
    $res->cancelar($id, $ana, ahora());
    igual([], $res->pendientes($luis, ahora()), 'retirado: no se le asigna');
}

function test_un_cierre_no_reasigna_los_huecos_que_cierra(): void
{
    $pdo = bd();
    [$res, $espera] = conEspera($pdo);
    $id = $res->crear(socio($pdo), 3, MANANA, 600, 1, ahora());
    $e = $espera->apuntar($luis = socio($pdo, 'Luis'), 3, MANANA, 600, 1, ahora());
    $cierres = new \Reservas\Cierres($pdo, $res);
    $cierres->crear(['pista' => '3', 'fecha' => MANANA, 'inicio' => '', 'fin' => '', 'motivo' => 'Cambio de red'], true, admin($pdo), ahora());
    igual('esperando', estadoEspera($pdo, $e));
    igual([], $res->pendientes($luis, ahora()));
    igual('cancelada', $pdo->query("SELECT estado FROM reservas WHERE id = $id")->fetchColumn());
}

function test_las_esperas_de_turnos_pasados_no_se_listan(): void
{
    $pdo = bd();
    [$res, $espera] = conEspera($pdo);
    $res->crear(socio($pdo), 3, HOY, 720, 1, ahora());
    $espera->apuntar($luis = socio($pdo, 'Luis'), 3, HOY, 720, 1, ahora());
    igual(1, count($espera->delSocio($luis, ahora())));
    igual(0, count($espera->delSocio($luis, ahora('12:30'))));
}

function test_lista_de_espera_desde_la_web(): void
{
    $pdo = bd();
    reservas($pdo)->crear(socio($pdo), 3, MANANA, 600, 1, ahora());
    $app = app($pdo);
    // La agenda ofrece la lista de espera en los huecos ocupados
    $agenda = $app->manejar('GET', '/?fecha=' . MANANA . '&deporte=Tenis')->cuerpo;
    contiene('/espera?pista=3&amp;fecha=2026-12-22&amp;inicio=10%3A00', $agenda);
    // Sin sesión, a entrar
    igual(303, $app->manejar('GET', '/espera?pista=3&fecha=2026-12-22&inicio=10:00')->estado);

    $_SESSION['usuario_id'] = $luis = socio($pdo, 'Luis');
    contiene('Apuntarme', $app->manejar('GET', '/espera?pista=3&fecha=2026-12-22&inicio=10:00')->cuerpo);
    $r = $app->manejar('POST', '/esperas', form(['pista' => '3', 'fecha' => MANANA, 'inicio' => '10:00', 'turnos' => '1']));
    igual('/mis-reservas', $r->cabeceras['Location']);
    $pagina = $app->manejar('GET', '/mis-reservas')->cuerpo;
    contiene('En lista de espera (1 de 3)', $pagina);
    contiene('Eres el primero de la lista', $pagina);

    // Ana cancela desde la web: a Luis le aparece la reserva
    $_SESSION = ['usuario_id' => 1];
    $app->manejar('POST', '/reservas/1/cancelar', form());
    $_SESSION = ['usuario_id' => $luis];
    contiene('conseguida en la lista de espera', $app->manejar('GET', '/mis-reservas')->cuerpo);

    // Apuntarse a un hueco libre avisa y devuelve a la agenda
    $r = $app->manejar('POST', '/esperas', form(['pista' => '3', 'fecha' => MANANA, 'inicio' => '12:00', 'turnos' => '1']));
    igual('/?fecha=2026-12-22', $r->cabeceras['Location']);
    contiene('reservarlo directamente', $app->manejar('GET', '/')->cuerpo);
}

function test_retirarse_desde_la_web(): void
{
    $pdo = bd();
    reservas($pdo)->crear(socio($pdo), 3, MANANA, 600, 1, ahora());
    $_SESSION['usuario_id'] = $luis = socio($pdo, 'Luis');
    $app = app($pdo);
    $app->manejar('POST', '/esperas', form(['pista' => '3', 'fecha' => MANANA, 'inicio' => '10:00', 'turnos' => '1']));
    igual(303, $app->manejar('POST', '/esperas/1/retirar', form())->estado);
    comprobar(!str_contains($app->manejar('GET', '/mis-reservas')->cuerpo, 'En lista de espera'));
    igual(404, $app->manejar('POST', '/esperas/1/retirar', form())->estado);
}
