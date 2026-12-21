<?php
declare(strict_types=1);

namespace Reservas;

/** Datos de formulario incorrectos: un mensaje por cada campo con problemas. */
final class ErrorValidacion extends \RuntimeException
{
    /** @param array<string, string> $errores campo => mensaje */
    public function __construct(public readonly array $errores)
    {
        parent::__construct(implode(' ', $errores));
    }
}
