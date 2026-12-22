<?php
declare(strict_types=1);

namespace Reservas;

use DateTimeImmutable;
use PDO;

/**
 * Reservas fijas semanales (una escuela de pádel los martes de 18:00 a 19:30...).
 *
 * Al crearla se generan de golpe todas sus reservas reales, una por semana, en los días
 * que estén libres. Los días que ya tienen una reserva o un cierre no se pisan: se
 * avisan como conflictos, y el administrador decide antes de confirmar.
 */
final class Fijas
{
    public const DIAS = [1 => 'lunes', 2 => 'martes', 3 => 'miércoles', 4 => 'jueves', 5 => 'viernes', 6 => 'sábado', 7 => 'domingo'];
    /** Como mucho un año de reservas de una vez */
    public const MAX_DIAS = 366;

    public function __construct(private PDO $pdo, private Pistas $pistas, private Reservas $reservas)
    {
    }

    /**
     * Calcula qué días se podrían reservar sin guardar nada (la vista previa).
     *
     * @return array{datos: array, pista: array, libres: list<string>, conflictos: list<array{fecha: string, motivo: string}>}
     */
    public function planificar(array $form, DateTimeImmutable $ahora): array
    {
        [$datos, $pista] = $this->validar($form, $ahora);
        $libres = [];
        $conflictos = [];
        foreach (self::fechas($datos['desde'], $datos['hasta'], $datos['dia_semana']) as $fecha) {
            $motivo = $this->conflicto($pista, $fecha, $datos['inicio'], $datos['fin'], $ahora);
            if ($motivo === null) {
                $libres[] = $fecha;
            } else {
                $conflictos[] = ['fecha' => $fecha, 'motivo' => $motivo];
            }
        }
        return compact('datos', 'pista', 'libres', 'conflictos');
    }

    /**
     * Guarda la reserva fija y sus reservas de los días libres. Se vuelve a planificar dentro
     * de la transacción: entre la vista previa y la confirmación alguien pudo reservar.
     *
     * @return array{id: int, creadas: int, conflictos: list<array{fecha: string, motivo: string}>}
     */
    public function crear(array $form, int $adminId, DateTimeImmutable $ahora): array
    {
        return BaseDatos::transaccion($this->pdo, function () use ($form, $adminId, $ahora): array {
            $plan = $this->planificar($form, $ahora);
            if ($plan['libres'] === []) {
                throw new ErrorValidacion(['desde' => 'No queda ningún día libre en esas fechas: no se ha creado nada.']);
            }
            $d = $plan['datos'];
            $momento = $ahora->format('Y-m-d H:i:s');
            $this->pdo->prepare(
                'INSERT INTO fijas (nombre, pista_id, dia_semana, inicio, fin, desde, hasta, creada_por, creada_en)
                 VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)'
            )->execute([$d['nombre'], $d['pista_id'], $d['dia_semana'], $d['inicio'], $d['fin'], $d['desde'], $d['hasta'], $adminId, $momento]);
            $id = (int) $this->pdo->lastInsertId();

            // Precio proporcional a lo que dura (1h30 en una pista de turnos de 60 min = 1,5 turnos)
            $precio = intdiv(($d['fin'] - $d['inicio']) * $plan['pista']['precio'], $plan['pista']['turno']);
            $insertar = $this->pdo->prepare(
                'INSERT INTO reservas (pista_id, usuario_id, fecha, inicio, fin, precio, creada_en, fija_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?)'
            );
            foreach ($plan['libres'] as $fecha) {
                $insertar->execute([$d['pista_id'], $adminId, $fecha, $d['inicio'], $d['fin'], $precio, $momento, $id]);
            }
            return ['id' => $id, 'creadas' => count($plan['libres']), 'conflictos' => $plan['conflictos']];
        });
    }

    /**
     * Anula una reserva fija: cancela sus reservas que aún no han empezado (las pasadas
     * se quedan como historial) y la marca como inactiva.
     *
     * @return int cuántas reservas se han cancelado
     */
    public function anular(int $id, int $adminId, DateTimeImmutable $ahora): int
    {
        return BaseDatos::transaccion($this->pdo, function () use ($id, $adminId, $ahora): int {
            $fija = $this->buscar($id) ?? throw new ErrorHttp(404, 'Esa reserva fija no existe.');
            if (!$fija['activa']) {
                throw new ErrorReserva('Esa reserva fija ya estaba anulada.');
            }
            $consulta = $this->pdo->prepare("SELECT id, fecha, inicio FROM reservas WHERE fija_id = ? AND estado = 'activa'");
            $consulta->execute([$id]);
            $canceladas = 0;
            foreach ($consulta->fetchAll() as $r) {
                if (Hora::momento($r['fecha'], $r['inicio']) > $ahora) {
                    $this->reservas->cancelarComoAdmin($r['id'], $adminId, 'Se anula «' . $fija['nombre'] . '»', $ahora);
                    $canceladas++;
                }
            }
            $this->pdo->prepare('UPDATE fijas SET activa = 0 WHERE id = ?')->execute([$id]);
            return $canceladas;
        });
    }

    public function buscar(int $id): ?array
    {
        $consulta = $this->pdo->prepare('SELECT * FROM fijas WHERE id = ?');
        $consulta->execute([$id]);
        return $consulta->fetch() ?: null;
    }

    /** Todas, con la pista y cuántas de sus reservas quedan por jugar. */
    public function lista(DateTimeImmutable $ahora): array
    {
        $consulta = $this->pdo->prepare(
            "SELECT f.*, p.nombre AS pista,
                    (SELECT COUNT(*) FROM reservas r WHERE r.fija_id = f.id AND r.estado = 'activa' AND r.fecha >= :hoy) AS pendientes
             FROM fijas f JOIN pistas p ON p.id = f.pista_id ORDER BY f.activa DESC, f.desde, f.id"
        );
        $consulta->execute(['hoy' => $ahora->format('Y-m-d')]);
        return $consulta->fetchAll();
    }

    /** Fechas entre $desde y $hasta (incluidas) que caen en ese día de la semana (1 = lunes). */
    public static function fechas(string $desde, string $hasta, int $diaSemana): array
    {
        $d = new DateTimeImmutable($desde);
        $d = $d->modify('+' . (($diaSemana - (int) $d->format('N') + 7) % 7) . ' days'); // el primero que toca
        $fechas = [];
        for (; $d->format('Y-m-d') <= $hasta; $d = $d->modify('+7 days')) {
            $fechas[] = $d->format('Y-m-d');
        }
        return $fechas;
    }

    /** Por qué no se puede reservar ese día, o null si está libre. */
    private function conflicto(array $pista, string $fecha, int $inicio, int $fin, DateTimeImmutable $ahora): ?string
    {
        if (Hora::momento($fecha, $inicio) <= $ahora) {
            return 'ya ha empezado';
        }
        if ($cierre = $this->reservas->cierreQuePisa($pista['id'], $fecha, $inicio, $fin)) {
            return 'cerrada: ' . $cierre['motivo'];
        }
        foreach ($this->reservas->delDia($fecha)[$pista['id']] ?? [] as $r) {
            if ($r['inicio'] < $fin && $r['fin'] > $inicio) {
                $quien = $r['fija'] ?? $r['socio'];
                return sprintf('reservada por %s (%s–%s)', $quien, Hora::texto($r['inicio']), Hora::texto($r['fin']));
            }
        }
        return null;
    }

    /** @return array{0: array, 1: array} los datos ya convertidos y la pista */
    private function validar(array $form, DateTimeImmutable $ahora): array
    {
        $texto = fn (string $clave): string => trim(is_string($form[$clave] ?? null) ? $form[$clave] : '');
        $errores = [];

        $nombre = $texto('nombre');
        if (mb_strlen($nombre) < 3 || mb_strlen($nombre) > 60) {
            $errores['nombre'] = 'Ponle un nombre (entre 3 y 60 caracteres), por ejemplo «Escuela de pádel».';
        }
        $pista = $this->pistas->buscar((int) $texto('pista'));
        if ($pista === null || !$pista['activa']) {
            $errores['pista'] = 'Elige una pista activa.';
        }
        $dia = (int) $texto('dia_semana');
        if (!isset(self::DIAS[$dia])) {
            $errores['dia_semana'] = 'Elige un día de la semana.';
        }

        $inicio = Hora::minutos($texto('inicio'));
        $fin = Hora::minutos($texto('fin'));
        if ($inicio === null || $fin === null || $inicio % 30 !== 0 || $fin % 30 !== 0 || $inicio >= $fin) {
            $errores['inicio'] = 'Horas en punto o y media, y la de inicio antes que la de fin.';
        } elseif ($pista !== null && ($inicio < $pista['apertura'] || $fin > $pista['cierre'])) {
            $errores['inicio'] = sprintf('Esa pista abre de %s a %s.', Hora::texto($pista['apertura']), Hora::texto($pista['cierre']));
        }

        $desde = $texto('desde');
        $hasta = $texto('hasta');
        if (!Hora::fechaValida($desde) || !Hora::fechaValida($hasta) || $desde > $hasta) {
            $errores['desde'] = 'Elige la primera y la última fecha (la primera antes que la última).';
        } elseif ($desde < $ahora->format('Y-m-d')) {
            $errores['desde'] = 'La primera fecha no puede haber pasado.';
        } elseif ($hasta > Hora::sumarDias($desde, self::MAX_DIAS)) {
            $errores['desde'] = 'Como mucho un año de una vez.';
        }
        if ($errores) {
            throw new ErrorValidacion($errores);
        }
        $datos = ['nombre' => $nombre, 'pista_id' => $pista['id'], 'dia_semana' => $dia, 'inicio' => $inicio, 'fin' => $fin, 'desde' => $desde, 'hasta' => $hasta];
        return [$datos, $pista];
    }
}
