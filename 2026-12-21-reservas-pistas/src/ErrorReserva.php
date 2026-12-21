<?php
declare(strict_types=1);

namespace Reservas;

/** La reserva (o la cancelación) incumple una regla. El mensaje se enseña tal cual. */
final class ErrorReserva extends \RuntimeException
{
}
