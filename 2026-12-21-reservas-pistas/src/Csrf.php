<?php
declare(strict_types=1);

namespace Reservas;

/** Token secreto por sesión: impide que otra web envíe formularios en nombre del usuario. */
final class Csrf
{
    public static function token(): string
    {
        return $_SESSION['csrf'] ??= bin2hex(random_bytes(32));
    }

    public static function comprobar(array $post): void
    {
        $recibido = $post['csrf'] ?? null;
        if (!is_string($recibido) || !hash_equals(self::token(), $recibido)) {
            throw new ErrorHttp(419, 'El formulario ha caducado. Vuelve atrás, recarga la página y prueba otra vez.');
        }
    }
}
