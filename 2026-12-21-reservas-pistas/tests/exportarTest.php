<?php
declare(strict_types=1);

use Reservas\Calendario;
use Reservas\Cierres;
use Reservas\Csv;
use Reservas\Estadisticas;
use Reservas\Pistas;

// Calendario (.ics), CSV y estadísticas. Reloj parado el lunes 21/12/2026 a las 10:15.

function estadisticas(PDO $pdo): Estadisticas
{
    return new Estadisticas($pdo, new Pistas($pdo), new Cierres($pdo, reservas($pdo)));
}

/** Lee un CSV generado (sin BOM) como lista de filas */
function leerCsv(string $csv): array
{
    $lineas = explode("\r\n", rtrim(substr($csv, 3), "\r\n"));
    return array_map(fn (string $l): array => str_getcsv($l, ';', '"', ''), $lineas);
}

// ---------- Calendario ----------

function test_ics_de_una_reserva(): void
{
    $pdo = bd();
    $id = reservas($pdo)->crear(socio($pdo), 1, MANANA, 540, 1, ahora()); // 9:00-10:30, hora de Madrid
    $ics = Calendario::ics(reservas($pdo)->buscar($id), ahora());
    contiene("BEGIN:VCALENDAR\r\nVERSION:2.0\r\n", $ics);
    contiene("UID:reserva-$id@polideportivo.local\r\n", $ics);
    contiene("DTSTART:20261222T080000Z\r\n", $ics);   // en invierno Madrid = UTC+1
    contiene("DTEND:20261222T093000Z\r\n", $ics);
    contiene("DTSTAMP:20261221T091500Z\r\n", $ics);
    contiene('SUMMARY:Pádel · Pádel 1', $ics);
    contiene('TRIGGER:-PT1H', $ics);
    comprobar(str_ends_with($ics, "END:VCALENDAR\r\n"));
    // Ninguna línea pasa de 75 bytes
    foreach (explode("\r\n", $ics) as $linea) {
        comprobar(strlen($linea) <= 75, "línea larga: $linea");
    }
}

function test_ics_en_verano_y_cancelada(): void
{
    $r = ['id' => 7, 'fecha' => '2027-07-01', 'inicio' => 1200, 'fin' => 1260, 'precio' => 1000,
        'estado' => 'cancelada', 'pista' => 'Tenis', 'deporte' => 'Tenis'];
    $ics = Calendario::ics($r, ahora());
    contiene('DTSTART:20270701T180000Z', $ics);       // en verano Madrid = UTC+2
    contiene('METHOD:CANCEL', $ics);
    contiene('STATUS:CANCELLED', $ics);
    comprobar(!str_contains($ics, 'VALARM'), 'sin alarma si está cancelada');
}

function test_ics_escapa_y_pliega_sin_romper_letras(): void
{
    igual('a\, b\; c\\\\ d\nе', Calendario::escapar("a, b; c\\ d\nе"));
    $larga = 'DESCRIPTION:' . str_repeat('ñ', 80); // 12 + 160 bytes
    $plegada = Calendario::plegar($larga);
    $partes = explode("\r\n", $plegada);
    comprobar(count($partes) === 3);
    foreach ($partes as $i => $parte) {
        comprobar(strlen($parte) <= 75 && mb_check_encoding($parte, 'UTF-8'), "parte $i");
        comprobar($i === 0 || $parte[0] === ' ', "la parte $i empieza por espacio");
    }
    // Al desplegar (quitar CRLF + espacio) se recupera la línea original
    igual($larga, str_replace("\r\n ", '', $plegada));
}

function test_ics_desde_la_web_solo_para_el_dueno(): void
{
    $pdo = bd();
    $ana = socio($pdo);
    reservas($pdo)->crear($ana, 3, MANANA, 540, 1, ahora());
    $app = app($pdo);
    igual(303, $app->manejar('GET', '/reservas/1/calendario.ics')->estado);
    $_SESSION['usuario_id'] = socio($pdo, 'Luis');
    igual(404, $app->manejar('GET', '/reservas/1/calendario.ics')->estado);
    $_SESSION['usuario_id'] = $ana;
    $r = $app->manejar('GET', '/reservas/1/calendario.ics');
    igual([200, 'text/calendar; charset=utf-8'], [$r->estado, $r->cabeceras['Content-Type']]);
    contiene('reserva-1.ics', $r->cabeceras['Content-Disposition']);
    contiene('/reservas/1/calendario.ics', $app->manejar('GET', '/mis-reservas')->cuerpo);
    // La administración puede descargar la de cualquiera
    $_SESSION['usuario_id'] = admin($pdo);
    igual(200, $app->manejar('GET', '/reservas/1/calendario.ics')->estado);
}

// ---------- CSV ----------

function test_csv_con_bom_punto_y_coma_y_comillas(): void
{
    $csv = Csv::generar(['nombre', 'precio'], [['Pádel; "el bueno"', '16,50'], ['Tenis', null]]);
    comprobar(str_starts_with($csv, "\u{FEFF}nombre;precio\r\n"));
    contiene("\"Pádel; \"\"el bueno\"\"\";16,50\r\n", $csv); // comillas solo donde hacen falta
    igual([['nombre', 'precio'], ['Pádel; "el bueno"', '16,50'], ['Tenis', '']], leerCsv($csv));
}

function test_csv_neutraliza_formulas(): void
{
    igual("'=HIPERVINCULO(\"x\")", Csv::celda('=HIPERVINCULO("x")'));
    igual("'+34 600", Csv::celda('+34 600'));
    igual("'@SUMA(A1)", Csv::celda('@SUMA(A1)'));
    igual("'-1", Csv::celda('-1'));
    igual('Ana', Csv::celda('Ana'));
    igual('-5', Csv::celda(-5)); // los números de verdad se quedan como están
    igual('16,50', Csv::euros(1650));
}

function test_csv_de_reservas_desde_la_administracion(): void
{
    $pdo = bd();
    $res = reservas($pdo);
    $ana = socio($pdo, '=Ana');
    $res->crear($ana, 3, MANANA, 540, 2, ahora());
    $id = $res->crear($ana, 1, '2026-12-23', 540, 1, ahora());
    $res->cancelar($id, $ana, ahora());
    $res->crear(socio($pdo, 'Luis'), 3, '2027-03-01', 540, 1, ahora('10:15', '2027-02-25')); // fuera del periodo
    $_SESSION['usuario_id'] = admin($pdo);
    $r = app($pdo)->manejar('GET', '/admin/reservas.csv?desde=2026-12-21&hasta=2026-12-31');
    igual('text/csv; charset=utf-8', $r->cabeceras['Content-Type']);
    contiene('reservas-2026-12-21-a-2026-12-31.csv', $r->cabeceras['Content-Disposition']);
    $filas = leerCsv($r->cuerpo);
    igual(3, count($filas));
    igual(['1', '2026-12-22', '09:00', '11:00', 'Tenis', 'Tenis', "'=Ana", "'=ana@example.com", '20,00', 'activa', 'no'],
        array_slice($filas[1], 0, 11));
    igual('cancelada', $filas[2][9]);
}

// ---------- Estadísticas ----------

function test_restar_cierres_y_repartir_por_horas(): void
{
    igual([[540, 600], [720, 1350]], Estadisticas::restar([540, 1350], [['inicio' => 600, 'fin' => 720]]));
    igual([], Estadisticas::restar([540, 1350], [['inicio' => 0, 'fin' => 1440]]));
    igual([[540, 600]], Estadisticas::restar([540, 1350], [['inicio' => 600, 'fin' => 1440]]));
    igual([9 => 30, 10 => 60, 11 => 30], Estadisticas::porHoras(570, 690));
    igual([23 => 60], Estadisticas::porHoras(1380, 1440));
    igual(null, Estadisticas::ocupacion(0, 0));
    igual(0.25, Estadisticas::ocupacion(30, 120));
}

function test_ocupacion_e_ingresos_por_pista_hora_y_dia(): void
{
    $pdo = bd();
    $res = reservas($pdo);
    $res->crear(socio($pdo), 3, MANANA, 540, 2, ahora());        // tenis 9:00-11:00, 20 €
    $res->crear(socio($pdo, 'Luis'), 1, MANANA, 540, 1, ahora()); // pádel 9:00-10:30, 16 €
    $datos = estadisticas($pdo)->calcular(MANANA, MANANA);

    $tenis = array_values(array_filter($datos['pistas'], fn ($p) => $p['nombre'] === 'Tenis'))[0];
    igual([780, 120, 1, 2000.0], [$tenis['abiertos'], $tenis['reservados'], $tenis['reservas'], (float) $tenis['ingresos']]);
    igual(round(120 / 780, 6), round($tenis['ocupacion'], 6));

    igual([2, 3600.0], [$datos['total']['reservas'], (float) $datos['total']['ingresos']]);
    igual(120, $datos['horas'][9]['reservados']);
    igual(90, $datos['horas'][10]['reservados']);
    // A las 10 caen 60 min de tenis (10 €) y 30 de los 90 del pádel (16 € / 3)
    igual(round(1000 + 1600 / 3, 2), round($datos['horas'][10]['ingresos'], 2));
    igual(210, $datos['semana'][2]['reservados'], 'martes');
    igual(0, $datos['semana'][1]['reservados'], 'lunes');
    comprobar(!isset($datos['horas'][3]), 'de madrugada no sale nada');
}

function test_los_cierres_restan_horas_abiertas_y_las_canceladas_no_suman(): void
{
    $pdo = bd();
    $res = reservas($pdo);
    $ana = socio($pdo);
    $id = $res->crear($ana, 3, MANANA, 900, 1, ahora());
    $res->cancelar($id, $ana, ahora());
    cierres($pdo)->crear(['pista' => '3', 'fecha' => MANANA, 'inicio' => '09:00', 'fin' => '12:00', 'motivo' => 'Pintura'], false, admin($pdo), ahora());
    $datos = estadisticas($pdo)->calcular(MANANA, MANANA);
    $tenis = array_values(array_filter($datos['pistas'], fn ($p) => $p['nombre'] === 'Tenis'))[0];
    igual([600, 0, 0, 1], [$tenis['abiertos'], $tenis['reservados'], $tenis['reservas'], $tenis['canceladas']]);
    igual(0.0, $tenis['ocupacion']);
    igual(1, $datos['total']['canceladas']);
}

function test_periodo_por_defecto_ordenado_y_limitado(): void
{
    igual(['2026-11-21', '2027-01-04'], Estadisticas::periodo('', 'x', ahora()));
    igual(['2026-12-01', '2026-12-10'], Estadisticas::periodo('2026-12-10', '2026-12-01', ahora()));
    igual(['2026-01-01', '2026-04-02'], Estadisticas::periodo('2026-01-01', '2026-12-31', ahora()));
    igual(92, Estadisticas::dias('2026-01-01', '2026-04-02'));
}

function test_pagina_de_estadisticas_y_csv_por_pista(): void
{
    $pdo = bd();
    reservas($pdo)->crear(socio($pdo, '+Ana'), 3, MANANA, 540, 2, ahora());
    $_SESSION['usuario_id'] = admin($pdo);
    $app = app($pdo);
    $pagina = $app->manejar('GET', '/admin/estadisticas?desde=2026-12-22&hasta=2026-12-22')->cuerpo;
    contiene('<meter min="0" max="1"', $pagina);
    contiene("20,00\u{A0}€", $pagina);
    contiene('09:00–10:00', $pagina);
    contiene('/admin/reservas.csv?desde=2026-12-22&amp;hasta=2026-12-22', $pagina);

    $filas = leerCsv($app->manejar('GET', '/admin/estadisticas.csv?desde=2026-12-22&hasta=2026-12-22')->cuerpo);
    igual(['pista', 'deporte', 'horas_abierta', 'horas_reservadas', 'ocupacion_%', 'reservas', 'canceladas', 'ingresos_eur'], $filas[0]);
    igual(['Tenis', 'Tenis', '13', '2', '15,4', '1', '0', '20,00'], $filas[3]);
    igual(6, count($filas));
}
