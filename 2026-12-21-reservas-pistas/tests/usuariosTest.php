<?php
declare(strict_types=1);

use Reservas\ErrorValidacion;
use Reservas\Usuarios;

function test_registrar_guarda_un_hash_y_no_la_clave(): void
{
    $u = new Usuarios(bd());
    $id = $u->registrar(' Ana ', 'ana@example.com', 'secreta-1', ahora());
    $ana = $u->buscar($id);
    igual(['Ana', 'socio'], [$ana['nombre'], $ana['rol']]);
    comprobar(!str_contains($ana['clave'], 'secreta-1') && password_verify('secreta-1', $ana['clave']));
}

function test_registro_con_errores_por_campo(): void
{
    $u = new Usuarios(bd());
    $e = lanza(ErrorValidacion::class, fn () => $u->registrar('', 'no-es-correo', 'corta', ahora()));
    igual(['nombre', 'email', 'clave'], array_keys($e->errores));
    $e = lanza(ErrorValidacion::class, fn () => $u->registrar('Ana', 'a@example.com', str_repeat('ñ', 40), ahora()));
    igual(['clave'], array_keys($e->errores), '80 bytes');
}

function test_correo_repetido_aunque_cambien_las_mayusculas(): void
{
    $pdo = bd();
    socio($pdo);
    $e = lanza(ErrorValidacion::class, fn () => (new Usuarios($pdo))->registrar('Otra', 'ANA@example.com', 'secreta-1', ahora()));
    contiene('Ya hay una cuenta', $e->errores['email']);
}

function test_entrar_no_revela_si_la_cuenta_existe(): void
{
    $pdo = bd();
    socio($pdo);
    $u = new Usuarios($pdo);
    igual('Ana', $u->entrar('Ana@example.com', 'secreta-1', ahora())['nombre']);
    $a = lanza(ErrorValidacion::class, fn () => $u->entrar('ana@example.com', 'mala', ahora()));
    $b = lanza(ErrorValidacion::class, fn () => $u->entrar('nadie@example.com', 'mala', ahora()));
    igual($a->errores, $b->errores);
}

function test_bloqueo_tras_cinco_fallos_y_desbloqueo(): void
{
    $pdo = bd();
    socio($pdo);
    $u = new Usuarios($pdo);
    for ($i = 0; $i < 5; $i++) {
        lanza(ErrorValidacion::class, fn () => $u->entrar('ana@example.com', 'mala', ahora('10:00')), 'no son correctos');
    }
    // Bloqueada incluso con la contraseña buena
    lanza(ErrorValidacion::class, fn () => $u->entrar('ana@example.com', 'secreta-1', ahora('10:14')), 'Demasiados intentos');
    igual('Ana', $u->entrar('ana@example.com', 'secreta-1', ahora('10:15'))['nombre']);
}
