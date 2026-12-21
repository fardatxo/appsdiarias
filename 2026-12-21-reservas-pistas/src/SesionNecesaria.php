<?php
declare(strict_types=1);

namespace Reservas;

/** La página exige haber entrado: App la convierte en una redirección a /entrar. */
final class SesionNecesaria extends \RuntimeException
{
    public function __construct(public readonly string $volver)
    {
        parent::__construct('Hay que iniciar sesión.');
    }
}
