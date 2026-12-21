<?php
declare(strict_types=1);

namespace Reservas;

use DateTimeImmutable;
use PDO;
use PDOException;

/** Crear, listar y cancelar reservas, con todas las reglas del polideportivo. */
final class Reservas
{
    public const DIAS_ANTELACION = 14;
    public const MAX_TURNOS = 2;
    public const MAX_PENDIENTES = 3;
    public const HORAS_CANCELAR = 2;

    public function __construct(private PDO $pdo, private Pistas $pistas)
    {
    }

    /**
     * Reserva $turnos turnos seguidos. Lanza ErrorReserva si incumple alguna regla.
     *
     * @return int id de la reserva
     */
    public function crear(int $usuarioId, int $pistaId, string $fecha, int $inicio, int $turnos, DateTimeImmutable $ahora): int
    {
        return BaseDatos::transaccion($this->pdo, function () use ($usuarioId, $pistaId, $fecha, $inicio, $turnos, $ahora): int {
            $pista = $this->pistas->buscar($pistaId);
            if ($pista === null || !$pista['activa']) {
                throw new ErrorReserva('Esa pista no está disponible.');
            }
            $this->comprobarHorario($pista, $fecha, $inicio, $turnos, $ahora);
            $fin = $inicio + $turnos * $pista['turno'];

            if ($this->solapadas('pista_id', $pistaId, $fecha, $inicio, $fin) > 0) {
                throw new ErrorReserva('Alguien acaba de reservar ese hueco. Elige otro.');
            }
            if ($this->solapadas('usuario_id', $usuarioId, $fecha, $inicio, $fin) > 0) {
                throw new ErrorReserva('Ya tienes otra reserva a esa hora.');
            }
            if (count($this->pendientes($usuarioId, $ahora)) >= self::MAX_PENDIENTES) {
                throw new ErrorReserva('Puedes tener como máximo ' . self::MAX_PENDIENTES . ' reservas pendientes. Cancela una para hacer otra.');
            }

            $sql = 'INSERT INTO reservas (pista_id, usuario_id, fecha, inicio, fin, precio, creada_en) VALUES (?, ?, ?, ?, ?, ?, ?)';
            try {
                $this->pdo->prepare($sql)->execute([
                    $pistaId, $usuarioId, $fecha, $inicio, $fin, $turnos * $pista['precio'], $ahora->format('Y-m-d H:i:s'),
                ]);
            } catch (PDOException $e) {
                if (str_contains($e->getMessage(), 'solape')) { // lo ha parado el trigger
                    throw new ErrorReserva('Alguien acaba de reservar ese hueco. Elige otro.', previous: $e);
                }
                throw $e;
            }
            return (int) $this->pdo->lastInsertId();
        });
    }

    /** Reglas que solo dependen de la pista y del reloj, no de las demás reservas. */
    public function comprobarHorario(array $pista, string $fecha, int $inicio, int $turnos, DateTimeImmutable $ahora): void
    {
        if (!Hora::fechaValida($fecha)) {
            throw new ErrorReserva('La fecha no es válida.');
        }
        if ($turnos < 1 || $turnos > self::MAX_TURNOS) {
            throw new ErrorReserva('Puedes reservar entre 1 y ' . self::MAX_TURNOS . ' turnos seguidos.');
        }
        $desfase = $inicio - $pista['apertura'];
        if ($desfase < 0 || $desfase % $pista['turno'] !== 0) {
            throw new ErrorReserva('A esa hora no empieza ningún turno de esta pista.');
        }
        if ($inicio + $turnos * $pista['turno'] > $pista['cierre']) {
            throw new ErrorReserva('La pista cierra a las ' . Hora::texto($pista['cierre']) . '.');
        }
        if (Hora::momento($fecha, $inicio) <= $ahora) {
            throw new ErrorReserva('Ese turno ya ha empezado.');
        }
        if ($fecha > Hora::sumarDias($ahora->format('Y-m-d'), self::DIAS_ANTELACION)) {
            throw new ErrorReserva('Solo se puede reservar con ' . self::DIAS_ANTELACION . ' días de antelación.');
        }
    }

    /** Cuántos turnos seguidos (0 a MAX_TURNOS) están libres desde $inicio. */
    public function turnosLibres(array $pista, string $fecha, int $inicio): int
    {
        for ($n = 0; $n < self::MAX_TURNOS; $n++) {
            $fin = $inicio + ($n + 1) * $pista['turno'];
            if ($fin > $pista['cierre'] || $this->solapadas('pista_id', $pista['id'], $fecha, $inicio, $fin) > 0) {
                break;
            }
        }
        return $n;
    }

    /** Cancela una reserva propia. No se borra: queda en el historial como cancelada. */
    public function cancelar(int $id, int $usuarioId, DateTimeImmutable $ahora): void
    {
        BaseDatos::transaccion($this->pdo, function () use ($id, $usuarioId, $ahora): void {
            $consulta = $this->pdo->prepare('SELECT * FROM reservas WHERE id = ? AND usuario_id = ?');
            $consulta->execute([$id, $usuarioId]);
            $reserva = $consulta->fetch();
            if (!$reserva) {
                // La misma respuesta si no existe o si es de otra persona
                throw new ErrorHttp(404, 'Esa reserva no existe.');
            }
            if ($reserva['estado'] === 'cancelada') {
                throw new ErrorReserva('Esa reserva ya estaba cancelada.');
            }
            if (!self::sePuedeCancelar($reserva, $ahora)) {
                throw new ErrorReserva('Solo se puede cancelar hasta ' . self::HORAS_CANCELAR . ' horas antes.');
            }
            $this->pdo->prepare("UPDATE reservas SET estado = 'cancelada', cancelada_en = ? WHERE id = ?")
                ->execute([$ahora->format('Y-m-d H:i:s'), $id]);
        });
    }

    public static function sePuedeCancelar(array $reserva, DateTimeImmutable $ahora): bool
    {
        $limite = $ahora->modify('+' . self::HORAS_CANCELAR . ' hours');
        return $reserva['estado'] === 'activa' && Hora::momento($reserva['fecha'], $reserva['inicio']) >= $limite;
    }

    /** Reservas activas de un día, agrupadas por pista y ordenadas por hora. */
    public function delDia(string $fecha): array
    {
        $consulta = $this->pdo->prepare("SELECT * FROM reservas WHERE fecha = ? AND estado = 'activa' ORDER BY inicio");
        $consulta->execute([$fecha]);
        $porPista = [];
        foreach ($consulta as $reserva) {
            $porPista[$reserva['pista_id']][] = $reserva;
        }
        return $porPista;
    }

    /** Reservas activas del usuario que todavía no han empezado, la más próxima primero. */
    public function pendientes(int $usuarioId, DateTimeImmutable $ahora): array
    {
        return array_values(array_filter(
            array_reverse($this->todas($usuarioId)),
            fn (array $r): bool => $r['estado'] === 'activa' && Hora::momento($r['fecha'], $r['inicio']) > $ahora
        ));
    }

    /** Las ya jugadas (o empezadas) y las canceladas, la más reciente primero. */
    public function historial(int $usuarioId, DateTimeImmutable $ahora, int $limite = 20): array
    {
        $pasadas = array_filter(
            $this->todas($usuarioId),
            fn (array $r): bool => $r['estado'] === 'cancelada' || Hora::momento($r['fecha'], $r['inicio']) <= $ahora
        );
        return array_slice(array_values($pasadas), 0, $limite);
    }

    private function todas(int $usuarioId): array
    {
        $consulta = $this->pdo->prepare(
            'SELECT r.*, p.nombre AS pista, p.deporte FROM reservas r JOIN pistas p ON p.id = r.pista_id
             WHERE r.usuario_id = ? ORDER BY r.fecha DESC, r.inicio DESC'
        );
        $consulta->execute([$usuarioId]);
        return $consulta->fetchAll();
    }

    /**
     * Dos intervalos se pisan si cada uno empieza antes de que acabe el otro.
     * Con < estricto, 10:00-11:00 y 11:00-12:00 se tocan pero no se pisan.
     */
    private function solapadas(string $columna, int $id, string $fecha, int $inicio, int $fin): int
    {
        // $columna es siempre un literal de esta clase, nunca un dato del usuario
        $consulta = $this->pdo->prepare(
            "SELECT COUNT(*) FROM reservas
             WHERE $columna = ? AND fecha = ? AND estado = 'activa' AND inicio < ? AND fin > ?"
        );
        $consulta->execute([$id, $fecha, $fin, $inicio]);
        return (int) $consulta->fetchColumn();
    }
}
