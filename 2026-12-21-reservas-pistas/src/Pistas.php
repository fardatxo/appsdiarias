<?php
declare(strict_types=1);

namespace Reservas;

use DateTimeImmutable;
use PDO;

/** Consultas sobre las pistas y su gestión desde la administración. */
final class Pistas
{
    public function __construct(private PDO $pdo)
    {
    }

    /** Pistas abiertas al público, opcionalmente de un solo deporte. */
    public function activas(string $deporte = ''): array
    {
        $consulta = $this->pdo->prepare(
            "SELECT * FROM pistas WHERE activa = 1 AND (:d = '' OR deporte = :d) ORDER BY id"
        );
        $consulta->execute(['d' => $deporte]);
        return $consulta->fetchAll();
    }

    /** Todas, también las desactivadas (para la administración). */
    public function todas(): array
    {
        return $this->pdo->query('SELECT * FROM pistas ORDER BY id')->fetchAll();
    }

    /** @return list<string> */
    public function deportes(): array
    {
        return $this->pdo->query('SELECT deporte FROM pistas WHERE activa = 1 GROUP BY deporte ORDER BY MIN(id)')
            ->fetchAll(PDO::FETCH_COLUMN);
    }

    public function buscar(int $id): ?array
    {
        $consulta = $this->pdo->prepare('SELECT * FROM pistas WHERE id = ?');
        $consulta->execute([$id]);
        return $consulta->fetch() ?: null;
    }

    /**
     * Crea ($id null) o modifica una pista con los datos de un formulario (horas "09:00",
     * precio "16,50"). Cambiar el horario no toca las reservas ya hechas: la agenda sabe
     * pintar las que hayan quedado fuera.
     *
     * @return int id de la pista
     */
    public function guardar(?int $id, array $form): int
    {
        $datos = $this->validar($id, $form);
        if ($id === null) {
            $sql = 'INSERT INTO pistas (nombre, deporte, apertura, cierre, turno, precio) VALUES (:nombre, :deporte, :apertura, :cierre, :turno, :precio)';
            $this->pdo->prepare($sql)->execute($datos);
            return (int) $this->pdo->lastInsertId();
        }
        $sql = 'UPDATE pistas SET nombre = :nombre, deporte = :deporte, apertura = :apertura, cierre = :cierre, turno = :turno, precio = :precio WHERE id = :id';
        $this->pdo->prepare($sql)->execute($datos + ['id' => $id]);
        return $id;
    }

    /**
     * Activa o desactiva una pista. No se desactiva si tiene reservas pendientes: los
     * socios se quedarían con una reserva en una pista "fantasma".
     */
    public function cambiarActiva(int $id, bool $activa, DateTimeImmutable $ahora): void
    {
        $pista = $this->buscar($id) ?? throw new ErrorHttp(404, 'Esa pista no existe.');
        if (!$activa) {
            $consulta = $this->pdo->prepare(
                "SELECT COUNT(*) FROM reservas WHERE pista_id = ? AND estado = 'activa' AND (fecha > ? OR (fecha = ? AND inicio > ?))"
            );
            $hoy = $ahora->format('Y-m-d');
            $consulta->execute([$id, $hoy, $hoy, (int) $ahora->format('G') * 60 + (int) $ahora->format('i')]);
            $pendientes = (int) $consulta->fetchColumn();
            if ($pendientes > 0) {
                throw new ErrorReserva("«{$pista['nombre']}» tiene $pendientes reservas pendientes. Cancélalas (o pon un cierre) antes de desactivarla.");
            }
        }
        $this->pdo->prepare('UPDATE pistas SET activa = ? WHERE id = ?')->execute([(int) $activa, $id]);
    }

    /** Comprueba el formulario y lo convierte a los tipos de la base de datos. */
    private function validar(?int $id, array $form): array
    {
        $texto = fn (string $clave): string => trim(is_string($form[$clave] ?? null) ? $form[$clave] : '');
        $errores = [];

        $nombre = $texto('nombre');
        if ($nombre === '' || mb_strlen($nombre) > 40) {
            $errores['nombre'] = 'Escribe un nombre (máximo 40 caracteres).';
        } else {
            $consulta = $this->pdo->prepare('SELECT id FROM pistas WHERE nombre = ? AND id IS NOT ?');
            $consulta->execute([$nombre, $id]);
            if ($consulta->fetchColumn() !== false) {
                $errores['nombre'] = 'Ya hay otra pista con ese nombre.';
            }
        }
        $deporte = $texto('deporte');
        if ($deporte === '' || mb_strlen($deporte) > 30) {
            $errores['deporte'] = 'Escribe el deporte (máximo 30 caracteres).';
        }

        $apertura = Hora::minutos($texto('apertura'));
        $cierre = Hora::minutos($texto('cierre'));
        if ($apertura === null || $apertura % 30 !== 0 || $apertura >= 1440) {
            $errores['apertura'] = 'Hora en punto o y media, por ejemplo 09:00.';
        }
        if ($cierre === null || $cierre % 30 !== 0) {
            $errores['cierre'] = 'Hora en punto o y media, por ejemplo 22:30.';
        }
        $turno = filter_var($texto('turno'), FILTER_VALIDATE_INT);
        if ($turno === false || $turno < 30 || $turno > 240 || $turno % 30 !== 0) {
            $errores['turno'] = 'Entre 30 y 240 minutos, de 30 en 30.';
        }
        if (!isset($errores['apertura']) && !isset($errores['cierre']) && !isset($errores['turno'])) {
            if ($cierre - $apertura < $turno) {
                $errores['cierre'] = 'Entre la apertura y el cierre debe caber al menos un turno.';
            }
        }
        $precio = self::centimos($texto('precio'));
        if ($precio === null) {
            $errores['precio'] = 'Precio en euros, por ejemplo 16 o 16,50.';
        }

        if ($errores) {
            throw new ErrorValidacion($errores);
        }
        return compact('nombre', 'deporte', 'apertura', 'cierre', 'turno', 'precio');
    }

    /** "16,50" o "16.5" → 1650. Null si no es un precio válido (hasta 999,99 €). */
    public static function centimos(string $texto): ?int
    {
        if (!preg_match('/^(\d{1,3})(?:[.,](\d{1,2}))?$/D', trim($texto), $m)) {
            return null;
        }
        return (int) $m[1] * 100 + (int) str_pad($m[2] ?? '0', 2, '0');
    }
}
