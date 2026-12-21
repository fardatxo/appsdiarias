<?php
declare(strict_types=1);

// Proceso auxiliar del test de concurrencia: espera al instante indicado e intenta reservar.
// Uso: php reservar-a-la-vez.php <base de datos> <id de socio> <instante Unix>

require __DIR__ . '/../src/autoload.php';

use Reservas\BaseDatos;
use Reservas\ErrorReserva;
use Reservas\Pistas;
use Reservas\Reservas;

[, $ruta, $socio, $instante] = $argv;
$pdo = BaseDatos::conectar($ruta);
$reservas = new Reservas($pdo, new Pistas($pdo));
if (($espera = (float) $instante - microtime(true)) > 0) {
    usleep((int) ($espera * 1_000_000));
}
try {
    $reservas->crear((int) $socio, 1, '2026-12-22', 540, 1, new DateTimeImmutable('2026-12-21 10:15'));
    echo 'reservada';
} catch (ErrorReserva $e) {
    echo str_contains($e->getMessage(), 'acaba de reservar') ? 'ocupada' : $e->getMessage();
}
