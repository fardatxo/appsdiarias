<?php
declare(strict_types=1);

namespace Reservas;

use DateTimeImmutable;
use PDO;

/** Cierres: horas en las que una pista (o todo el polideportivo) no se puede reservar. */
final class Cierres
{
    public function __construct(private PDO $pdo, private Reservas $reservas)
    {
    }

    /**
     * Crea un cierre. Si pisa reservas activas, solo se crea cuando $cancelarAfectadas es
     * true: entonces se cancelan esas reservas con el motivo del cierre. Si no, se avisa.
     *
     * @return array{id: int, canceladas: int}
     */
    public function crear(array $form, bool $cancelarAfectadas, int $adminId, DateTimeImmutable $ahora): array
    {
        $datos = $this->validar($form, $ahora);
        return BaseDatos::transaccion($this->pdo, function () use ($datos, $cancelarAfectadas, $adminId, $ahora): array {
            $afectadas = $this->afectadas($datos['pista_id'], $datos['fecha'], $datos['inicio'], $datos['fin']);
            if ($afectadas && !$cancelarAfectadas) {
                throw new ErrorValidacion(['afectadas' => sprintf(
                    'Ese cierre pisa %d %s. Marca «Cancelar las reservas afectadas» para cerrar igualmente.',
                    count($afectadas), count($afectadas) === 1 ? 'reserva' : 'reservas'
                )]);
            }
            // Primero el cierre y después las cancelaciones: así, cuando la lista de espera
            // intente dar esos huecos a otro socio, ya los encuentra cerrados
            $sql = 'INSERT INTO cierres (pista_id, fecha, inicio, fin, motivo, creado_por, creado_en)
                    VALUES (:pista_id, :fecha, :inicio, :fin, :motivo, :admin, :ahora)';
            $this->pdo->prepare($sql)->execute($datos + ['admin' => $adminId, 'ahora' => $ahora->format('Y-m-d H:i:s')]);
            $id = (int) $this->pdo->lastInsertId();
            foreach ($afectadas as $reserva) {
                $this->reservas->cancelarComoAdmin($reserva['id'], $adminId, 'Pista cerrada: ' . $datos['motivo'], $ahora);
            }
            return ['id' => $id, 'canceladas' => count($afectadas)];
        });
    }

    /** Quita un cierre: sus horas vuelven a estar libres. */
    public function borrar(int $id): void
    {
        $consulta = $this->pdo->prepare('DELETE FROM cierres WHERE id = ?');
        $consulta->execute([$id]);
        if ($consulta->rowCount() === 0) {
            throw new ErrorHttp(404, 'Ese cierre no existe.');
        }
    }

    /** Cierres de hoy en adelante, con el nombre de la pista. */
    public function proximos(DateTimeImmutable $ahora): array
    {
        $consulta = $this->pdo->prepare(
            'SELECT c.*, p.nombre AS pista FROM cierres c LEFT JOIN pistas p ON p.id = c.pista_id
             WHERE c.fecha >= ? ORDER BY c.fecha, c.inicio, c.id'
        );
        $consulta->execute([$ahora->format('Y-m-d')]);
        return $consulta->fetchAll();
    }

    /**
     * Cierres de un día preparados para la agenda: por pista, recortados a su horario y
     * fusionados (un cierre general y otro de la pista pueden solaparse, y la cuadrícula
     * necesita tramos que no se pisen).
     *
     * @return array<int, list<array{inicio: int, fin: int, motivo: string}>>
     */
    public function delDia(string $fecha, array $pistas): array
    {
        $consulta = $this->pdo->prepare('SELECT * FROM cierres WHERE fecha = ? ORDER BY inicio');
        $consulta->execute([$fecha]);
        $cierres = $consulta->fetchAll();

        $porPista = [];
        foreach ($pistas as $pista) {
            $tramos = [];
            foreach ($cierres as $c) {
                if ($c['pista_id'] !== null && $c['pista_id'] !== $pista['id']) {
                    continue;
                }
                $inicio = max($c['inicio'], $pista['apertura']);
                $fin = min($c['fin'], $pista['cierre']);
                if ($inicio >= $fin) {
                    continue; // cae fuera del horario de esta pista
                }
                $ultimo = array_key_last($tramos);
                if ($ultimo !== null && $inicio <= $tramos[$ultimo]['fin']) {
                    // Se toca o se pisa con el anterior: se alargan juntos
                    $tramos[$ultimo]['fin'] = max($tramos[$ultimo]['fin'], $fin);
                    if (!str_contains($tramos[$ultimo]['motivo'], $c['motivo'])) {
                        $tramos[$ultimo]['motivo'] .= ' · ' . $c['motivo'];
                    }
                } else {
                    $tramos[] = ['inicio' => $inicio, 'fin' => $fin, 'motivo' => $c['motivo']];
                }
            }
            if ($tramos) {
                $porPista[$pista['id']] = $tramos;
            }
        }
        return $porPista;
    }

    /** Reservas activas que pisan el intervalo (en esa pista o en todas si $pistaId es null). */
    private function afectadas(?int $pistaId, string $fecha, int $inicio, int $fin): array
    {
        $consulta = $this->pdo->prepare(
            "SELECT id FROM reservas WHERE (:p IS NULL OR pista_id = :p) AND fecha = :f AND estado = 'activa'
             AND inicio < :fin AND fin > :inicio"
        );
        $consulta->execute(['p' => $pistaId, 'f' => $fecha, 'fin' => $fin, 'inicio' => $inicio]);
        return $consulta->fetchAll();
    }

    private function validar(array $form, DateTimeImmutable $ahora): array
    {
        $texto = fn (string $clave): string => trim(is_string($form[$clave] ?? null) ? $form[$clave] : '');
        $errores = [];

        // "" = todo el polideportivo
        $pistaId = $texto('pista') === '' ? null : (int) $texto('pista');
        if ($pistaId !== null) {
            $consulta = $this->pdo->prepare('SELECT 1 FROM pistas WHERE id = ?');
            $consulta->execute([$pistaId]);
            if ($consulta->fetchColumn() === false) {
                $errores['pista'] = 'Esa pista no existe.';
            }
        }
        $fecha = $texto('fecha');
        if (!Hora::fechaValida($fecha)) {
            $errores['fecha'] = 'Elige una fecha.';
        } elseif ($fecha < $ahora->format('Y-m-d')) {
            $errores['fecha'] = 'No se puede cerrar un día que ya ha pasado.';
        }
        // Sin horas = el día entero
        $inicio = $texto('inicio') === '' ? 0 : Hora::minutos($texto('inicio'));
        $fin = $texto('fin') === '' ? 1440 : Hora::minutos($texto('fin'));
        if ($inicio === null || $inicio % 30 !== 0 || $fin === null || $fin % 30 !== 0) {
            $errores['inicio'] = 'Las horas van en punto o y media (o vacías para todo el día).';
        } elseif ($inicio >= $fin) {
            $errores['inicio'] = 'La hora de inicio debe ser anterior a la de fin.';
        } elseif (!isset($errores['fecha']) && Hora::momento($fecha, $inicio) < $ahora) {
            // Cerrar algo que ya ha pasado no tiene sentido y pisaría turnos ya jugados
            $errores['inicio'] = 'Hoy el cierre tiene que empezar a partir de ahora (prueba con la próxima media hora).';
        }
        $motivo = $texto('motivo');
        if (mb_strlen($motivo) < 3 || mb_strlen($motivo) > 80) {
            $errores['motivo'] = 'Explica el motivo (entre 3 y 80 caracteres): lo verán los socios.';
        }
        if ($errores) {
            throw new ErrorValidacion($errores);
        }
        return ['pista_id' => $pistaId, 'fecha' => $fecha, 'inicio' => $inicio, 'fin' => $fin, 'motivo' => $motivo];
    }
}
