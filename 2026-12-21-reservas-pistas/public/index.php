<?php
declare(strict_types=1);

// Controlador frontal: todas las peticiones pasan por aquí.
// Arranque:  php -S localhost:8000 -t public public/index.php

// Con el servidor integrado, los ficheros estáticos (CSS) se sirven tal cual
if (PHP_SAPI === 'cli-server') {
    $fichero = __DIR__ . rawurldecode((string) parse_url($_SERVER['REQUEST_URI'], PHP_URL_PATH));
    if (is_file($fichero) && $fichero !== __FILE__) {
        return false;
    }
}

require __DIR__ . '/../src/autoload.php';

use Reservas\App;
use Reservas\BaseDatos;

session_set_cookie_params([
    'httponly' => true,             // JavaScript no puede leer la cookie
    'samesite' => 'Lax',            // no viaja en formularios enviados desde otras webs
    'secure' => !empty($_SERVER['HTTPS']),
]);
session_start();

// La ruta de la base de datos se puede cambiar con la variable RESERVAS_DB
$pdo = BaseDatos::conectar(getenv('RESERVAS_DB') ?: __DIR__ . '/../datos/reservas.sqlite');

$app = new App($pdo, __DIR__ . '/../vistas');
$app->manejar($_SERVER['REQUEST_METHOD'] ?? 'GET', $_SERVER['REQUEST_URI'] ?? '/', $_POST)->enviar();
