<?php
declare(strict_types=1);

// Crea una cuenta de administrador, o da permisos de administrador a una que ya existe.
// Uso:  php bin/crear-admin.php correo@ejemplo.com "Nombre"
// La contraseña se pide por la terminal (o se lee de la variable ADMIN_CLAVE, útil en scripts).
// No hay ninguna página web para hacerse administrador: solo quien tiene acceso al
// servidor puede crear uno.

require __DIR__ . '/../src/autoload.php';

use Reservas\BaseDatos;
use Reservas\ErrorValidacion;
use Reservas\Usuarios;

[$email, $nombre] = [$argv[1] ?? '', $argv[2] ?? 'Administración'];
if ($email === '') {
    fwrite(STDERR, "Uso: php bin/crear-admin.php correo@ejemplo.com \"Nombre\"\n");
    exit(2);
}

$usuarios = new Usuarios(BaseDatos::conectar(getenv('RESERVAS_DB') ?: __DIR__ . '/../datos/reservas.sqlite'));

$existente = $usuarios->porEmail($email);
if ($existente !== null) {
    $usuarios->cambiarRol($existente['id'], 'admin');
    echo "{$existente['nombre']} ($email) ya es administrador. Su contraseña no cambia.\n";
    exit(0);
}

$clave = getenv('ADMIN_CLAVE');
if ($clave === false) {
    echo 'Contraseña para la cuenta nueva: ';
    // Sin eco en terminales Unix, para que no se vea al escribirla
    $sinEco = DIRECTORY_SEPARATOR === '/' && stream_isatty(STDIN);
    if ($sinEco) {
        shell_exec('stty -echo');
    }
    $clave = rtrim((string) fgets(STDIN), "\r\n");
    if ($sinEco) {
        shell_exec('stty echo');
        echo "\n";
    }
}

try {
    $id = $usuarios->registrar($nombre, $email, $clave, new DateTimeImmutable());
} catch (ErrorValidacion $e) {
    fwrite(STDERR, 'No se ha creado: ' . implode(' ', $e->errores) . "\n");
    exit(1);
}
$usuarios->cambiarRol($id, 'admin');
echo "Cuenta de administrador creada: $email. Entra en /entrar y verás «Administración» arriba.\n";
