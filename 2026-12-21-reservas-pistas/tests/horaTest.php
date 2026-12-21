<?php
declare(strict_types=1);

use Reservas\Hora;

function test_hora_ida_y_vuelta(): void
{
    igual('09:30', Hora::texto(570));
    igual(570, Hora::minutos('09:30'));
    igual(570, Hora::minutos('9:30'));
    igual(1440, Hora::minutos('24:00'));
}

function test_hora_rechaza_textos_raros(): void
{
    foreach (['', '9', '25:00', '24:30', '10:60', '-1:00', "10:00\n", '10:00; DROP'] as $mala) {
        igual(null, Hora::minutos($mala), $mala);
    }
}

function test_fecha_valida(): void
{
    comprobar(Hora::fechaValida('2028-02-29'));
    foreach (['2026-02-29', '2026-13-01', '21/12/2026', '', '2026-1-1', "2026-01-01\n"] as $mala) {
        comprobar(!Hora::fechaValida($mala), $mala);
    }
}

function test_sumar_dias_cruza_el_anio(): void
{
    igual('2027-01-04', Hora::sumarDias(HOY, 14));
    igual('2026-12-20', Hora::sumarDias(HOY, -1));
}

function test_momento_en_el_cambio_de_hora(): void
{
    // El 28/03/2027 a las 2:00 pasan a ser las 3:00: las 12:00 siguen siendo las 12:00
    igual('2027-03-28 12:00', Hora::momento('2027-03-28', 720)->format('Y-m-d H:i'));
}

function test_fechas_en_castellano(): void
{
    igual('lunes, 21 de diciembre', Hora::fechaLarga(HOY));
    igual(['mié', '23'], Hora::fechaCorta('2026-12-23'));
}
