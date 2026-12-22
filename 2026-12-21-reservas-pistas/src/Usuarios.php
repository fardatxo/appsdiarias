<?php
declare(strict_types=1);

namespace Reservas;

use DateTimeImmutable;
use PDO;

/** Registro e inicio de sesión. */
final class Usuarios
{
    public const CLAVE_MIN = 8;
    /** bcrypt ignora lo que pase de 72 bytes: mejor avisar que recortar en silencio */
    public const CLAVE_MAX = 72;
    public const MAX_INTENTOS = 5;
    public const MINUTOS_BLOQUEO = 15;

    public function __construct(private PDO $pdo)
    {
    }

    /** @return int id del usuario nuevo */
    public function registrar(string $nombre, string $email, string $clave, DateTimeImmutable $ahora): int
    {
        $nombre = trim($nombre);
        $email = trim($email);
        $errores = [];
        if ($nombre === '' || mb_strlen($nombre) > 60) {
            $errores['nombre'] = 'Escribe tu nombre (máximo 60 caracteres).';
        }
        if (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
            $errores['email'] = 'Ese correo no parece válido.';
        } elseif ($this->porEmail($email) !== null) {
            $errores['email'] = 'Ya hay una cuenta con ese correo.';
        }
        if (mb_strlen($clave) < self::CLAVE_MIN) {
            $errores['clave'] = 'La contraseña necesita al menos ' . self::CLAVE_MIN . ' caracteres.';
        } elseif (strlen($clave) > self::CLAVE_MAX) {
            $errores['clave'] = 'La contraseña es demasiado larga (máximo ' . self::CLAVE_MAX . ' bytes).';
        }
        if ($errores) {
            throw new ErrorValidacion($errores);
        }

        $sql = 'INSERT INTO usuarios (nombre, email, clave, creado_en) VALUES (?, ?, ?, ?)';
        $this->pdo->prepare($sql)->execute([
            $nombre, $email, password_hash($clave, PASSWORD_BCRYPT), $ahora->format('Y-m-d H:i:s'),
        ]);
        return (int) $this->pdo->lastInsertId();
    }

    /**
     * Comprueba correo y contraseña. El mensaje de error es el mismo exista o no la cuenta,
     * para no revelar qué correos están registrados.
     */
    public function entrar(string $email, string $clave, DateTimeImmutable $ahora): array
    {
        $email = trim($email);
        $desde = $ahora->getTimestamp() - self::MINUTOS_BLOQUEO * 60;
        $this->pdo->prepare('DELETE FROM intentos_acceso WHERE momento <= ?')->execute([$desde]);

        $consulta = $this->pdo->prepare('SELECT COUNT(*) FROM intentos_acceso WHERE email = ?');
        $consulta->execute([$email]);
        if ((int) $consulta->fetchColumn() >= self::MAX_INTENTOS) {
            throw new ErrorValidacion(['email' => 'Demasiados intentos. Espera ' . self::MINUTOS_BLOQUEO . ' minutos y vuelve a probar.']);
        }

        $usuario = $this->porEmail($email);
        // Sin cuenta también se calcula un hash: así las dos respuestas tardan parecido
        $hash = $usuario['clave'] ?? self::hashFalso();
        if (!password_verify($clave, $hash) || $usuario === null) {
            $this->pdo->prepare('INSERT INTO intentos_acceso (email, momento) VALUES (?, ?)')
                ->execute([$email, $ahora->getTimestamp()]);
            throw new ErrorValidacion(['email' => 'El correo o la contraseña no son correctos.']);
        }
        $this->pdo->prepare('DELETE FROM intentos_acceso WHERE email = ?')->execute([$email]);
        return $usuario;
    }

    /** Convierte a alguien en administrador (o lo devuelve a socio). */
    public function cambiarRol(int $id, string $rol): void
    {
        if (!in_array($rol, ['socio', 'admin'], true)) {
            throw new \InvalidArgumentException("Rol desconocido: $rol");
        }
        $this->pdo->prepare('UPDATE usuarios SET rol = ? WHERE id = ?')->execute([$rol, $id]);
    }

    public static function esAdmin(?array $usuario): bool
    {
        return ($usuario['rol'] ?? null) === 'admin';
    }

    public function buscar(int $id): ?array
    {
        $consulta = $this->pdo->prepare('SELECT * FROM usuarios WHERE id = ?');
        $consulta->execute([$id]);
        return $consulta->fetch() ?: null;
    }

    public function porEmail(string $email): ?array
    {
        $consulta = $this->pdo->prepare('SELECT * FROM usuarios WHERE email = ?');
        $consulta->execute([$email]);
        return $consulta->fetch() ?: null;
    }

    private static function hashFalso(): string
    {
        static $hash = null;
        return $hash ??= password_hash('una clave cualquiera', PASSWORD_BCRYPT);
    }
}
