<?php
declare(strict_types=1);

// Peticiones completas contra la aplicación, sin servidor web

function test_agenda_publica_y_enlaces(): void
{
    $r = app(bd())->manejar('GET', '/?fecha=2026-12-22');
    igual(200, $r->estado);
    contiene('Martes, 22 de diciembre', $r->cuerpo);
    contiene('/reservar?pista=1&amp;fecha=2026-12-22&amp;inicio=09%3A00', $r->cuerpo);
}

function test_agenda_ignora_parametros_raros(): void
{
    $app = app(bd());
    foreach (['/?fecha=ayer', '/?fecha[]=x', '/?fecha=2026-12-20', '/?fecha=2030-01-01', '/?deporte=Curling'] as $uri) {
        contiene('Lunes, 21 de diciembre', $app->manejar('GET', $uri)->cuerpo);
    }
}

function test_filtro_por_deporte(): void
{
    $cuerpo = app(bd())->manejar('GET', '/?deporte=Tenis')->cuerpo;
    contiene('>Tenis<small>', $cuerpo);
    comprobar(!str_contains($cuerpo, 'Pádel 1'));
}

function test_recorrido_completo_registro_reserva_y_cancelacion(): void
{
    $pdo = bd();
    $app = app($pdo);
    $turno = '/reservar?pista=3&fecha=2026-12-22&inicio=09%3A00';

    // Sin sesión: manda a entrar y recuerda adónde ibas
    igual('/entrar?volver=' . rawurlencode($turno), $app->manejar('GET', $turno)->cabeceras['Location']);
    $r = $app->manejar('POST', '/registro', form(['nombre' => 'Eva', 'email' => 'eva@example.com', 'clave' => 'secreta-1', 'volver' => $turno]));
    igual([303, $turno], [$r->estado, $r->cabeceras['Location']]);

    contiene('09:00–11:00', $app->manejar('GET', $turno)->cuerpo);
    $r = $app->manejar('POST', '/reservas', form(['pista' => '3', 'fecha' => '2026-12-22', 'inicio' => '09:00', 'turnos' => '2']));
    igual('/mis-reservas', $r->cabeceras['Location']);
    $pagina = $app->manejar('GET', '/mis-reservas')->cuerpo;
    contiene('Reserva hecha para el martes, 22 de diciembre a las 09:00.', $pagina);
    contiene("20,00\u{A0}€", $pagina);
    contiene('Tu reserva', $app->manejar('GET', '/?fecha=2026-12-22&deporte=Tenis')->cuerpo);

    $app->manejar('POST', '/reservas/1/cancelar', form());
    contiene('Cancelada', $app->manejar('GET', '/mis-reservas')->cuerpo);

    $app->manejar('POST', '/salir', form());
    igual([], $_SESSION);
}

function test_las_reservas_ajenas_no_muestran_el_nombre(): void
{
    $pdo = bd();
    reservas($pdo)->crear(socio($pdo, 'Leopoldo'), 3, '2026-12-22', 540, 1, ahora());
    $cuerpo = app($pdo)->manejar('GET', '/?fecha=2026-12-22')->cuerpo;
    contiene('Ocupada<small>09:00–10:00', $cuerpo);
    comprobar(!str_contains($cuerpo, 'Leopoldo'));
}

function test_reservar_un_hueco_ocupado_avisa(): void
{
    $pdo = bd();
    reservas($pdo)->crear(socio($pdo), 3, '2026-12-22', 540, 1, ahora());
    $_SESSION['usuario_id'] = socio($pdo, 'Luis');
    $app = app($pdo);
    $datos = ['pista' => '3', 'fecha' => '2026-12-22', 'inicio' => '09:00', 'turnos' => '1'];
    igual('/?fecha=2026-12-22', $app->manejar('POST', '/reservas', form($datos))->cabeceras['Location']);
    contiene('acaba de reservar', $app->manejar('GET', '/')->cuerpo);
}

function test_no_se_cancela_por_url_la_reserva_de_otro(): void
{
    $pdo = bd();
    reservas($pdo)->crear(socio($pdo), 3, '2026-12-22', 540, 1, ahora());
    $_SESSION['usuario_id'] = socio($pdo, 'Luis');
    igual(404, app($pdo)->manejar('POST', '/reservas/1/cancelar', form())->estado);
}

function test_post_sin_token_csrf(): void
{
    $app = app(bd());
    igual(419, $app->manejar('POST', '/salir')->estado);
    igual(419, $app->manejar('POST', '/salir', ['csrf' => ['x']])->estado);
}

function test_404_y_405(): void
{
    $app = app(bd());
    igual(404, $app->manejar('GET', '/nada')->estado);
    igual(404, $app->manejar('GET', '/reservar?pista=99&fecha=2026-12-22&inicio=09:00')->estado);
    igual(405, $app->manejar('GET', '/reservas')->estado);
}

function test_volver_no_permite_salir_a_otra_web(): void
{
    $pdo = bd();
    socio($pdo);
    foreach (['https://malo.example', '//malo.example', '/\\malo.example', 'javascript:alert(1)', "/a\r\nX: y"] as $volver) {
        $_SESSION = [];
        $r = app($pdo)->manejar('POST', '/entrar', form(['email' => 'ana@example.com', 'clave' => 'secreta-1', 'volver' => $volver]));
        igual('/', $r->cabeceras['Location'], $volver);
    }
}

function test_formulario_con_errores_escapa_y_conserva_lo_escrito(): void
{
    $r = app(bd())->manejar('POST', '/registro', form(['nombre' => '"><script>', 'email' => 'mal', 'clave' => 'secreta-1']));
    igual(422, $r->estado);
    contiene('&quot;&gt;&lt;script&gt;', $r->cuerpo);
    comprobar(!str_contains($r->cuerpo, '<script>') && !str_contains($r->cuerpo, 'secreta-1'));
}
