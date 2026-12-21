<?php
declare(strict_types=1);

namespace Reservas;

use PDO;

/** Consultas sobre las pistas. */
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
}
