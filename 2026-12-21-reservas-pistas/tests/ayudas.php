<?php
declare(strict_types=1);

use Reservas\App;
use Reservas\BaseDatos;
use Reservas\Csrf;
use Reservas\Pistas;
use Reservas\Reservas;
use Reservas\Usuarios;

// Un aviso de PHP (variable sin definir, etc.) también cuenta como fallo
set_error_handler(function (int $nivel, string $mensaje, string $fichero, int $linea): never {
    throw new ErrorException($mensaje, 0, $nivel, $fichero, $linea);
});

const HOY = '2026-12-21';

function comprobar(bool $condicion, string $mensaje = 'la condición es falsa'): void
{
    if (!$condicion) {
        throw new AssertionError($mensaje);
    }
}

function igual(mixed $esperado, mixed $real, string $que = ''): void
{
    if ($esperado !== $real) {
        throw new AssertionError(trim(sprintf('%s esperado %s, obtenido %s', $que, var_export($esperado, true), var_export($real, true))));
    }
}

function contiene(string $trozo, string $texto): void
{
    comprobar(str_contains($texto, $trozo), "no aparece «{$trozo}»");
}

/** Comprueba que $fn lanza la excepción indicada (y que su mensaje contiene $trozo). */
function lanza(string $clase, callable $fn, string $trozo = ''): Throwable
{
    try {
        $fn();
    } catch (Throwable $e) {
        comprobar($e instanceof $clase, "se esperaba $clase y llegó " . $e::class . ': ' . $e->getMessage());
        contiene($trozo, $e->getMessage());
        return $e;
    }
    throw new AssertionError("se esperaba la excepción $clase");
}

function ahora(string $hora = '10:15', string $fecha = HOY): DateTimeImmutable
{
    return new DateTimeImmutable("$fecha $hora");
}

function bd(): PDO
{
    return BaseDatos::conectar(':memory:');
}

function reservas(PDO $pdo): Reservas
{
    return new Reservas($pdo, new Pistas($pdo));
}

/** Crea un socio directamente (con un hash barato, para que los tests vayan rápidos). */
function socio(PDO $pdo, string $nombre = 'Ana', string $clave = 'secreta-1'): int
{
    $hash = password_hash($clave, PASSWORD_BCRYPT, ['cost' => 4]);
    $pdo->prepare('INSERT INTO usuarios (nombre, email, clave, creado_en) VALUES (?, ?, ?, ?)')
        ->execute([$nombre, strtolower($nombre) . '@example.com', $hash, HOY]);
    return (int) $pdo->lastInsertId();
}

/** Aplicación con el reloj parado */
function app(PDO $pdo, string $hora = '10:15'): App
{
    return new App($pdo, __DIR__ . '/../vistas', fn (): DateTimeImmutable => ahora($hora));
}

/** Datos de formulario con el token CSRF válido */
function form(array $datos = []): array
{
    return ['csrf' => Csrf::token()] + $datos;
}
