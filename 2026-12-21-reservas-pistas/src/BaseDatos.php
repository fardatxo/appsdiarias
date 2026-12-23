<?php
declare(strict_types=1);

namespace Reservas;

use PDO;

/** Conexión SQLite y migraciones del esquema. */
final class BaseDatos
{
    /** Conexiones con una transacción abierta por transaccion() */
    private static ?\WeakMap $abiertas = null;

    /**
     * Cada elemento lleva la base de datos de la versión N a la N+1. La versión actual se
     * guarda en PRAGMA user_version. Las migraciones ya publicadas no se modifican: se añaden.
     */
    private const MIGRACIONES = [
        <<<'SQL'
        CREATE TABLE usuarios (
            id        INTEGER PRIMARY KEY,
            nombre    TEXT NOT NULL,
            email     TEXT NOT NULL UNIQUE COLLATE NOCASE,
            clave     TEXT NOT NULL,                     -- hash, nunca la contraseña
            rol       TEXT NOT NULL DEFAULT 'socio' CHECK (rol IN ('socio', 'admin')),
            creado_en TEXT NOT NULL
        );

        CREATE TABLE pistas (
            id       INTEGER PRIMARY KEY,
            nombre   TEXT NOT NULL UNIQUE,
            deporte  TEXT NOT NULL,
            apertura INTEGER NOT NULL CHECK (apertura >= 0 AND apertura % 30 = 0),
            cierre   INTEGER NOT NULL CHECK (cierre <= 1440 AND cierre % 30 = 0),
            turno    INTEGER NOT NULL CHECK (turno > 0 AND turno % 30 = 0),
            precio   INTEGER NOT NULL CHECK (precio >= 0),  -- céntimos por turno
            activa   INTEGER NOT NULL DEFAULT 1,
            CHECK (apertura < cierre)
        );

        CREATE TABLE reservas (
            id           INTEGER PRIMARY KEY,
            pista_id     INTEGER NOT NULL REFERENCES pistas(id),
            usuario_id   INTEGER NOT NULL REFERENCES usuarios(id),
            fecha        TEXT NOT NULL,                  -- AAAA-MM-DD
            inicio       INTEGER NOT NULL,               -- minutos desde medianoche
            fin          INTEGER NOT NULL,
            precio       INTEGER NOT NULL,               -- céntimos, el del día en que se reservó
            estado       TEXT NOT NULL DEFAULT 'activa' CHECK (estado IN ('activa', 'cancelada')),
            creada_en    TEXT NOT NULL,
            cancelada_en TEXT,
            CHECK (inicio < fin)
        );
        CREATE INDEX reservas_por_pista ON reservas (pista_id, fecha, inicio);
        CREATE INDEX reservas_por_usuario ON reservas (usuario_id, fecha, inicio);

        -- Última barrera: aunque el código PHP tuviera un fallo, la base de datos
        -- nunca acepta dos reservas activas que se pisen en la misma pista.
        CREATE TRIGGER reservas_sin_solape BEFORE INSERT ON reservas
        WHEN NEW.estado = 'activa' AND EXISTS (
            SELECT 1 FROM reservas
            WHERE pista_id = NEW.pista_id AND fecha = NEW.fecha AND estado = 'activa'
              AND inicio < NEW.fin AND fin > NEW.inicio
        )
        BEGIN SELECT RAISE(ABORT, 'solape'); END;

        -- Lo mismo al modificar (mover una reserva o reactivar una cancelada)
        CREATE TRIGGER reservas_sin_solape_al_cambiar BEFORE UPDATE ON reservas
        WHEN NEW.estado = 'activa' AND EXISTS (
            SELECT 1 FROM reservas
            WHERE pista_id = NEW.pista_id AND fecha = NEW.fecha AND estado = 'activa'
              AND inicio < NEW.fin AND fin > NEW.inicio AND id <> NEW.id
        )
        BEGIN SELECT RAISE(ABORT, 'solape'); END;

        CREATE TABLE intentos_acceso (
            email   TEXT NOT NULL COLLATE NOCASE,
            momento INTEGER NOT NULL                     -- marca de tiempo Unix
        );
        CREATE INDEX intentos_por_email ON intentos_acceso (email, momento);

        INSERT INTO pistas (nombre, deporte, apertura, cierre, turno, precio) VALUES
            ('Pádel 1',    'Pádel',      540, 1350, 90, 1600),
            ('Pádel 2',    'Pádel',      540, 1350, 90, 1600),
            ('Tenis',      'Tenis',      540, 1320, 60, 1000),
            ('Fútbol sala','Fútbol sala',600, 1320, 60, 2400),
            ('Bádminton',  'Bádminton',  540, 1260, 60,  600);
        SQL,

        // v2: administración (cierres, reservas fijas semanales y cancelaciones con motivo)
        <<<'SQL'
        -- Reserva que se repite cada semana (una escuela, un club...). Sus reservas reales
        -- se crean todas de golpe en la tabla reservas, con fija_id apuntando aquí.
        CREATE TABLE fijas (
            id          INTEGER PRIMARY KEY,
            nombre      TEXT NOT NULL,                   -- lo que se ve en la agenda
            pista_id    INTEGER NOT NULL REFERENCES pistas(id),
            dia_semana  INTEGER NOT NULL CHECK (dia_semana BETWEEN 1 AND 7), -- 1 = lunes
            inicio      INTEGER NOT NULL CHECK (inicio % 30 = 0),
            fin         INTEGER NOT NULL CHECK (fin % 30 = 0),
            desde       TEXT NOT NULL,
            hasta       TEXT NOT NULL,
            activa      INTEGER NOT NULL DEFAULT 1,
            creada_por  INTEGER NOT NULL REFERENCES usuarios(id),
            creada_en   TEXT NOT NULL,
            CHECK (inicio < fin AND desde <= hasta)
        );

        ALTER TABLE reservas ADD COLUMN fija_id INTEGER REFERENCES fijas(id);
        ALTER TABLE reservas ADD COLUMN motivo TEXT;            -- por qué la canceló el admin
        ALTER TABLE reservas ADD COLUMN cancelada_por INTEGER REFERENCES usuarios(id);

        -- Horas en las que no se puede reservar: mantenimiento, festivos, torneos...
        -- pista_id NULL significa "todo el polideportivo".
        CREATE TABLE cierres (
            id         INTEGER PRIMARY KEY,
            pista_id   INTEGER REFERENCES pistas(id),
            fecha      TEXT NOT NULL,
            inicio     INTEGER NOT NULL CHECK (inicio >= 0 AND inicio % 30 = 0),
            fin        INTEGER NOT NULL CHECK (fin <= 1440 AND fin % 30 = 0),
            motivo     TEXT NOT NULL,
            creado_por INTEGER NOT NULL REFERENCES usuarios(id),
            creado_en  TEXT NOT NULL,
            CHECK (inicio < fin)
        );
        CREATE INDEX cierres_por_fecha ON cierres (fecha);

        -- Igual que con los solapes: la base de datos tampoco deja reservar en un cierre
        CREATE TRIGGER reservas_fuera_de_cierres BEFORE INSERT ON reservas
        WHEN NEW.estado = 'activa' AND EXISTS (
            SELECT 1 FROM cierres
            WHERE (pista_id IS NULL OR pista_id = NEW.pista_id) AND fecha = NEW.fecha
              AND inicio < NEW.fin AND fin > NEW.inicio
        )
        BEGIN SELECT RAISE(ABORT, 'cierre'); END;
        SQL,

        // v3: lista de espera. Cuando se cancela una reserva, el hueco se ofrece en orden
        // de llegada a quien estaba esperando y se le reserva automáticamente.
        <<<'SQL'
        CREATE TABLE esperas (
            id          INTEGER PRIMARY KEY,
            usuario_id  INTEGER NOT NULL REFERENCES usuarios(id),
            pista_id    INTEGER NOT NULL REFERENCES pistas(id),
            fecha       TEXT NOT NULL,
            inicio      INTEGER NOT NULL,
            fin         INTEGER NOT NULL,
            -- esperando → asignada (se le hizo la reserva), retirada (se borró él) o
            -- caducada (el turno empezó, o estaba tan cerca que ya no se podía cancelar)
            estado      TEXT NOT NULL DEFAULT 'esperando'
                        CHECK (estado IN ('esperando', 'asignada', 'retirada', 'caducada')),
            reserva_id  INTEGER REFERENCES reservas(id),
            creada_en   TEXT NOT NULL,
            resuelta_en TEXT,
            CHECK (inicio < fin)
        );
        CREATE INDEX esperas_por_hueco ON esperas (pista_id, fecha, estado);
        CREATE INDEX esperas_por_usuario ON esperas (usuario_id, estado);
        SQL,
    ];

    public static function conectar(string $ruta): PDO
    {
        if ($ruta !== ':memory:' && !is_dir(dirname($ruta))) {
            mkdir(dirname($ruta), 0775, true);
        }
        $pdo = new PDO('sqlite:' . $ruta, options: [
            PDO::ATTR_ERRMODE => PDO::ERRMODE_EXCEPTION,
            PDO::ATTR_DEFAULT_FETCH_MODE => PDO::FETCH_ASSOC,
            PDO::ATTR_TIMEOUT => 5, // si otro proceso está escribiendo, espera hasta 5 s
        ]);
        $pdo->exec('PRAGMA foreign_keys = ON');
        self::migrar($pdo);
        return $pdo;
    }

    private static function migrar(PDO $pdo): void
    {
        $total = count(self::MIGRACIONES);
        if (self::version($pdo) >= $total) {
            return;
        }
        self::transaccion($pdo, function () use ($pdo, $total): void {
            // Se vuelve a leer con el bloqueo cogido: otro proceso pudo adelantarse
            for ($v = self::version($pdo); $v < $total; $v++) {
                $pdo->exec(self::MIGRACIONES[$v]);
                $pdo->exec('PRAGMA user_version = ' . ($v + 1));
            }
        });
    }

    private static function version(PDO $pdo): int
    {
        return (int) $pdo->query('PRAGMA user_version')->fetchColumn();
    }

    /**
     * Ejecuta $fn dentro de una transacción de ESCRITURA. BEGIN IMMEDIATE coge el bloqueo
     * al empezar: entre comprobar que el hueco está libre y guardar la reserva no puede
     * colarse nadie. (PDO::beginTransaction usa BEGIN a secas, que no lo garantiza.)
     */
    public static function transaccion(PDO $pdo, callable $fn): mixed
    {
        // Si ya estamos dentro de una (p. ej. un cierre que cancela reservas), se reutiliza:
        // SQLite no admite BEGIN dentro de BEGIN, y así todo se confirma o deshace junto
        self::$abiertas ??= new \WeakMap();
        if (isset(self::$abiertas[$pdo])) {
            return $fn();
        }
        $pdo->exec('BEGIN IMMEDIATE');
        self::$abiertas[$pdo] = true;
        try {
            $resultado = $fn();
            $pdo->exec('COMMIT');
            return $resultado;
        } catch (\Throwable $e) {
            $pdo->exec('ROLLBACK');
            throw $e;
        } finally {
            unset(self::$abiertas[$pdo]);
        }
    }
}
