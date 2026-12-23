<?php
declare(strict_types=1);

// Llena la base de datos con socios y reservas inventados para ver la agenda con vida.
// Uso: php bin/demo.php     (se puede repetir: solo añade reservas si faltan socios de demo)

require __DIR__ . '/../src/autoload.php';

use Reservas\BaseDatos;
use Reservas\ErrorReserva;
use Reservas\Hora;
use Reservas\ListaEspera;
use Reservas\Pistas;
use Reservas\Reservas;
use Reservas\Usuarios;

$pdo = BaseDatos::conectar(getenv('RESERVAS_DB') ?: __DIR__ . '/../datos/reservas.sqlite');
$usuarios = new Usuarios($pdo);
$pistas = new Pistas($pdo);
$reservas = new Reservas($pdo, $pistas);
$espera = new ListaEspera($pdo, $pistas, $reservas);
$reservas->alLiberar($espera->asignar(...));
$ahora = new DateTimeImmutable();

if ($usuarios->porEmail('demo1@example.com') !== null) {
    echo "Los datos de demo ya estaban creados.\n";
    exit(0);
}

mt_srand(21); // mismas reservas en cada máquina (salvo por la fecha de hoy)
$hechas = 0;
for ($n = 1; $n <= 20; $n++) {
    $id = $usuarios->registrar("Socio Demo $n", "demo$n@example.com", 'demo-1234', $ahora);
    for ($i = 0; $i < Reservas::MAX_PENDIENTES; $i++) {
        $todas = $pistas->activas();
        $pista = $todas[mt_rand(0, count($todas) - 1)];
        $turnosDia = intdiv($pista['cierre'] - $pista['apertura'], $pista['turno']);
        $inicio = $pista['apertura'] + mt_rand(0, $turnosDia - 1) * $pista['turno'];
        $fecha = Hora::sumarDias($ahora->format('Y-m-d'), mt_rand(0, 4));
        try {
            $reservas->crear($id, $pista['id'], $fecha, $inicio, mt_rand(1, 2), $ahora);
            $hechas++;
        } catch (ErrorReserva) {
            // hueco ocupado, pasado o fuera de horario: se prueba con la siguiente
        }
    }
}
// Algunos socios se apuntan a la lista de espera de huecos ya ocupados
$apuntados = 0;
$ocupadas = $pdo->query("SELECT pista_id, fecha, inicio FROM reservas WHERE estado = 'activa' ORDER BY id")->fetchAll();
foreach ($ocupadas as $i => $r) {
    try {
        $espera->apuntar(($i % 20) + 1, $r['pista_id'], $r['fecha'], $r['inicio'], 1, $ahora);
        $apuntados++;
    } catch (ErrorReserva) {
        // ya es suyo, ya está apuntado o ya ha empezado
    }
    if ($apuntados >= 8) {
        break;
    }
}
echo "Creados 20 socios, $hechas reservas y $apuntados apuntados a listas de espera.\nEntra con demo1@example.com / demo-1234\n";
