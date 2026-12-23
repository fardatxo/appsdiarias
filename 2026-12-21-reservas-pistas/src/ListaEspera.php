<?php
declare(strict_types=1);

namespace Reservas;

use DateTimeImmutable;
use PDO;

/**
 * Lista de espera: un socio se apunta a un hueco ocupado y, si quien lo tenía cancela, se
 * le reserva automáticamente. El orden es el de llegada, pero se salta a quien en ese
 * momento no pueda reservar (ya tiene 3 pendientes, otra reserva a esa hora...).
 */
final class ListaEspera
{
    /** Huecos en los que un mismo socio puede estar esperando a la vez */
    public const MAX_ESPERAS = 3;

    public function __construct(private PDO $pdo, private Pistas $pistas, private Reservas $reservas)
    {
    }

    /**
     * Apunta al socio a la espera de $turnos turnos desde $inicio. Solo tiene sentido si el
     * hueco existe y está (al menos en parte) ocupado.
     *
     * @return int id de la espera
     */
    public function apuntar(int $usuarioId, int $pistaId, string $fecha, int $inicio, int $turnos, DateTimeImmutable $ahora): int
    {
        return BaseDatos::transaccion($this->pdo, function () use ($usuarioId, $pistaId, $fecha, $inicio, $turnos, $ahora): int {
            $pista = $this->pistas->buscar($pistaId);
            if ($pista === null || !$pista['activa']) {
                throw new ErrorReserva('Esa pista no está disponible.');
            }
            $this->reservas->comprobarHorario($pista, $fecha, $inicio, $turnos, $ahora);
            $fin = $inicio + $turnos * $pista['turno'];

            if ($cierre = $this->reservas->cierreQuePisa($pistaId, $fecha, $inicio, $fin)) {
                throw new ErrorReserva('La pista está cerrada a esa hora: ' . $cierre['motivo'] . '.');
            }
            if ($this->reservas->turnosLibres($pista, $fecha, $inicio) >= $turnos) {
                throw new ErrorReserva('Ese hueco está libre: puedes reservarlo directamente.');
            }
            if ($this->contar('SELECT COUNT(*) FROM reservas WHERE usuario_id = ? AND pista_id = ? AND fecha = ? AND estado = \'activa\' AND inicio < ? AND fin > ?',
                [$usuarioId, $pistaId, $fecha, $fin, $inicio]) > 0) {
                throw new ErrorReserva('Ese hueco ya es (en parte) tuyo.');
            }
            if ($this->contar("SELECT COUNT(*) FROM esperas WHERE usuario_id = ? AND pista_id = ? AND fecha = ? AND estado = 'esperando' AND inicio < ? AND fin > ?",
                [$usuarioId, $pistaId, $fecha, $fin, $inicio]) > 0) {
                throw new ErrorReserva('Ya estás en la lista de espera de ese hueco.');
            }
            if (count($this->delSocio($usuarioId, $ahora)) >= self::MAX_ESPERAS) {
                throw new ErrorReserva('Puedes estar en la lista de espera de ' . self::MAX_ESPERAS . ' huecos como máximo.');
            }
            $this->pdo->prepare('INSERT INTO esperas (usuario_id, pista_id, fecha, inicio, fin, creada_en) VALUES (?, ?, ?, ?, ?, ?)')
                ->execute([$usuarioId, $pistaId, $fecha, $inicio, $fin, $ahora->format('Y-m-d H:i:s')]);
            return (int) $this->pdo->lastInsertId();
        });
    }

    /** El socio se borra de la lista. Misma respuesta si no existe o es de otro. */
    public function retirar(int $id, int $usuarioId, DateTimeImmutable $ahora): void
    {
        $consulta = $this->pdo->prepare(
            "UPDATE esperas SET estado = 'retirada', resuelta_en = ? WHERE id = ? AND usuario_id = ? AND estado = 'esperando'"
        );
        $consulta->execute([$ahora->format('Y-m-d H:i:s'), $id, $usuarioId]);
        if ($consulta->rowCount() === 0) {
            throw new ErrorHttp(404, 'No estás en esa lista de espera.');
        }
    }

    /**
     * Se ha cancelado $liberada: se recorre la cola de los huecos que pisa, por orden de
     * llegada, y se reserva para el primero que pueda. Se llama desde Reservas dentro de la
     * misma transacción que la cancelación: o se hace todo o nada.
     *
     * @return list<int> ids de las reservas creadas
     */
    public function asignar(array $liberada, DateTimeImmutable $ahora): array
    {
        $pista = $this->pistas->buscar($liberada['pista_id']);
        if ($pista === null || !$pista['activa']) {
            return [];
        }
        $consulta = $this->pdo->prepare(
            "SELECT * FROM esperas WHERE pista_id = ? AND fecha = ? AND estado = 'esperando' AND inicio < ? AND fin > ?
             ORDER BY id"
        );
        $consulta->execute([$liberada['pista_id'], $liberada['fecha'], $liberada['fin'], $liberada['inicio']]);

        // Con menos de HORAS_CANCELAR por delante no se reserva por sorpresa: el socio ya
        // no podría cancelarla si no le viene bien. El hueco queda libre para cualquiera.
        $limite = $ahora->modify('+' . Reservas::HORAS_CANCELAR . ' hours');
        $creadas = [];
        foreach ($consulta->fetchAll() as $espera) {
            if (Hora::momento($espera['fecha'], $espera['inicio']) < $limite) {
                $this->resolver($espera['id'], 'caducada', null, $ahora);
                continue;
            }
            $turnos = intdiv($espera['fin'] - $espera['inicio'], $pista['turno']);
            try {
                $id = $this->reservas->crear($espera['usuario_id'], $pista['id'], $espera['fecha'], $espera['inicio'], $turnos, $ahora);
            } catch (ErrorReserva) {
                // Este socio no puede ahora (o el hueco sigue ocupado en parte): sigue esperando
                continue;
            }
            $this->resolver($espera['id'], 'asignada', $id, $ahora);
            $creadas[] = $id;
        }
        return $creadas;
    }

    /** Huecos en los que el socio sigue esperando (y que no han empezado), con su puesto en la cola. */
    public function delSocio(int $usuarioId, DateTimeImmutable $ahora): array
    {
        $consulta = $this->pdo->prepare(
            "SELECT e.*, p.nombre AS pista,
                    (SELECT COUNT(*) FROM esperas o WHERE o.pista_id = e.pista_id AND o.fecha = e.fecha
                       AND o.estado = 'esperando' AND o.inicio < e.fin AND o.fin > e.inicio AND o.id < e.id) + 1 AS puesto
             FROM esperas e JOIN pistas p ON p.id = e.pista_id
             WHERE e.usuario_id = ? AND e.estado = 'esperando' AND e.fecha >= ? ORDER BY e.fecha, e.inicio"
        );
        $consulta->execute([$usuarioId, $ahora->format('Y-m-d')]);
        return array_values(array_filter(
            $consulta->fetchAll(),
            fn (array $e): bool => Hora::momento($e['fecha'], $e['inicio']) > $ahora
        ));
    }

    public function buscar(int $id): ?array
    {
        $consulta = $this->pdo->prepare('SELECT * FROM esperas WHERE id = ?');
        $consulta->execute([$id]);
        return $consulta->fetch() ?: null;
    }

    private function resolver(int $id, string $estado, ?int $reservaId, DateTimeImmutable $ahora): void
    {
        $this->pdo->prepare('UPDATE esperas SET estado = ?, reserva_id = ?, resuelta_en = ? WHERE id = ?')
            ->execute([$estado, $reservaId, $ahora->format('Y-m-d H:i:s'), $id]);
    }

    private function contar(string $sql, array $parametros): int
    {
        $consulta = $this->pdo->prepare($sql);
        $consulta->execute($parametros);
        return (int) $consulta->fetchColumn();
    }
}
