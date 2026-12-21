<?php
declare(strict_types=1);

namespace Reservas;

/** Corta la petición con un código de estado (404, 403, 419...). */
final class ErrorHttp extends \RuntimeException
{
    public function __construct(public readonly int $estado, string $mensaje)
    {
        parent::__construct($mensaje);
    }
}
