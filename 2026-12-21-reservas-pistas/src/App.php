<?php
declare(strict_types=1);

namespace Reservas;

use Closure;
use DateTimeImmutable;
use PDO;

/** Rutas de la aplicación y lo que hace cada página. */
final class App
{
    private Usuarios $usuarios;
    private Pistas $pistas;
    private Reservas $reservas;
    private Vista $vista;
    private DateTimeImmutable $ahora;
    private ?array $usuario = null;

    /** @param ?Closure $reloj devuelve la hora actual; los tests ponen aquí un reloj fijo */
    public function __construct(PDO $pdo, string $carpetaVistas, private ?Closure $reloj = null)
    {
        $this->usuarios = new Usuarios($pdo);
        $this->pistas = new Pistas($pdo);
        $this->reservas = new Reservas($pdo, $this->pistas);
        $this->vista = new Vista($carpetaVistas);
    }

    public function manejar(string $metodo, string $uri, array $post = []): Respuesta
    {
        $this->ahora = $this->reloj ? ($this->reloj)() : new DateTimeImmutable();
        $id = $_SESSION['usuario_id'] ?? null;
        $this->usuario = $id === null ? null : $this->usuarios->buscar($id);

        try {
            $ruta = rawurldecode((string) parse_url($uri, PHP_URL_PATH));
            parse_str((string) parse_url($uri, PHP_URL_QUERY), $get);
            if ($metodo === 'POST') {
                Csrf::comprobar($post);
            }
            return $this->despachar($metodo === 'HEAD' ? 'GET' : $metodo, $ruta, $get, $post);
        } catch (SesionNecesaria $e) {
            return $this->avisar('error', 'Entra en tu cuenta para continuar.', '/entrar?volver=' . rawurlencode($e->volver));
        } catch (ErrorHttp $e) {
            return $this->pagina('error', 'Error ' . $e->estado, ['codigo' => $e->estado, 'mensaje' => $e->getMessage()], $e->estado);
        }
    }

    private function despachar(string $metodo, string $ruta, array $get, array $post): Respuesta
    {
        $rutas = [
            ['GET', '#^/$#', fn () => $this->agenda($get)],
            ['GET', '#^/reservar$#', fn () => $this->formularioReserva($get)],
            ['POST', '#^/reservas$#', fn () => $this->crearReserva($post)],
            ['GET', '#^/mis-reservas$#', fn () => $this->misReservas()],
            ['POST', '#^/reservas/(\d{1,15})/cancelar$#', fn (string $id) => $this->cancelar((int) $id)],
            ['GET', '#^/registro$#', fn () => $this->formularioAcceso('registro', $get)],
            ['POST', '#^/registro$#', fn () => $this->registrar($post)],
            ['GET', '#^/entrar$#', fn () => $this->formularioAcceso('entrar', $get)],
            ['POST', '#^/entrar$#', fn () => $this->entrar($post)],
            ['POST', '#^/salir$#', fn () => $this->salir()],
        ];
        $existe = false;
        foreach ($rutas as [$metodoRuta, $patron, $accion]) {
            if (preg_match($patron . 'D', $ruta, $partes)) {
                if ($metodoRuta === $metodo) {
                    return $accion(...array_slice($partes, 1));
                }
                $existe = true;
            }
        }
        throw $existe
            ? new ErrorHttp(405, 'Esa página no admite este tipo de petición.')
            : new ErrorHttp(404, 'Esta página no existe.');
    }

    // ---------- Agenda y reservas ----------

    private function agenda(array $get): Respuesta
    {
        $hoy = $this->ahora->format('Y-m-d');
        $ultimo = Hora::sumarDias($hoy, Reservas::DIAS_ANTELACION);
        $fecha = self::texto($get, 'fecha');
        // Fuera del rango reservable no hay nada que enseñar: se vuelve a hoy
        if (!Hora::fechaValida($fecha) || $fecha < $hoy || $fecha > $ultimo) {
            $fecha = $hoy;
        }
        $deportes = $this->pistas->deportes();
        $deporte = self::texto($get, 'deporte');
        $deporte = in_array($deporte, $deportes, true) ? $deporte : '';

        $pistas = $this->pistas->activas($deporte);
        return $this->pagina('agenda', 'Pistas libres', [
            'fecha' => $fecha,
            'dias' => array_map(fn (int $n): string => Hora::sumarDias($hoy, $n), range(0, Reservas::DIAS_ANTELACION)),
            'deportes' => $deportes,
            'deporte' => $deporte,
            'pistas' => $pistas,
            'cuadricula' => Agenda::cuadricula($pistas, $this->reservas->delDia($fecha), $fecha, $this->usuario['id'] ?? null, $this->ahora),
        ]);
    }

    private function formularioReserva(array $get): Respuesta
    {
        $pista = $this->pistas->buscar((int) self::texto($get, 'pista'));
        $fecha = self::texto($get, 'fecha');
        $inicio = Hora::minutos(self::texto($get, 'inicio'));
        if ($pista === null || !$pista['activa'] || $inicio === null) {
            throw new ErrorHttp(404, 'Ese turno no existe.');
        }
        $this->exigirSesion('/reservar?' . http_build_query(['pista' => $pista['id'], 'fecha' => $fecha, 'inicio' => Hora::texto($inicio)]));
        try {
            $this->reservas->comprobarHorario($pista, $fecha, $inicio, 1, $this->ahora);
            $libres = $this->reservas->turnosLibres($pista, $fecha, $inicio);
            if ($libres === 0) {
                throw new ErrorReserva('Ese hueco ya está reservado. Elige otro.');
            }
        } catch (ErrorReserva $e) {
            return $this->avisar('error', $e->getMessage(), self::enlaceDia($fecha));
        }
        return $this->pagina('reservar', 'Confirmar reserva', compact('pista', 'fecha', 'inicio', 'libres'));
    }

    private function crearReserva(array $post): Respuesta
    {
        $fecha = self::texto($post, 'fecha');
        $usuario = $this->exigirSesion(self::enlaceDia($fecha));
        try {
            $inicio = Hora::minutos(self::texto($post, 'inicio')) ?? throw new ErrorReserva('La hora no es válida.');
            $this->reservas->crear(
                $usuario['id'], (int) self::texto($post, 'pista'), $fecha, $inicio, (int) self::texto($post, 'turnos'), $this->ahora
            );
        } catch (ErrorReserva $e) {
            return $this->avisar('error', $e->getMessage(), self::enlaceDia($fecha));
        }
        return $this->avisar('ok', 'Reserva hecha para el ' . Hora::fechaLarga($fecha) . ' a las ' . Hora::texto($inicio) . '.', '/mis-reservas');
    }

    private function misReservas(): Respuesta
    {
        $usuario = $this->exigirSesion('/mis-reservas');
        return $this->pagina('mis-reservas', 'Mis reservas', [
            'pendientes' => $this->reservas->pendientes($usuario['id'], $this->ahora),
            'historial' => $this->reservas->historial($usuario['id'], $this->ahora),
            'ahora' => $this->ahora,
        ]);
    }

    private function cancelar(int $id): Respuesta
    {
        $usuario = $this->exigirSesion('/mis-reservas');
        try {
            $this->reservas->cancelar($id, $usuario['id'], $this->ahora);
        } catch (ErrorReserva $e) {
            return $this->avisar('error', $e->getMessage(), '/mis-reservas');
        }
        return $this->avisar('ok', 'Reserva cancelada. El hueco vuelve a estar libre.', '/mis-reservas');
    }

    // ---------- Cuentas ----------

    private function formularioAcceso(string $vista, array $get, array $errores = [], array $valores = []): Respuesta
    {
        $volver = self::rutaSegura(self::texto($get, 'volver'));
        if ($this->usuario !== null) {
            return Respuesta::redirigir($volver);
        }
        $titulo = $vista === 'registro' ? 'Crear cuenta' : 'Entrar';
        return $this->pagina($vista, $titulo, compact('volver', 'errores', 'valores'), $errores ? 422 : 200);
    }

    private function registrar(array $post): Respuesta
    {
        $valores = ['nombre' => self::texto($post, 'nombre'), 'email' => self::texto($post, 'email')];
        try {
            $id = $this->usuarios->registrar($valores['nombre'], $valores['email'], self::texto($post, 'clave'), $this->ahora);
        } catch (ErrorValidacion $e) {
            return $this->formularioAcceso('registro', $post, $e->errores, $valores);
        }
        $this->iniciarSesion($id);
        return $this->avisar('ok', 'Cuenta creada. Ya puedes reservar.', self::rutaSegura(self::texto($post, 'volver')));
    }

    private function entrar(array $post): Respuesta
    {
        $email = self::texto($post, 'email');
        try {
            $usuario = $this->usuarios->entrar($email, self::texto($post, 'clave'), $this->ahora);
        } catch (ErrorValidacion $e) {
            return $this->formularioAcceso('entrar', $post, $e->errores, ['email' => $email]);
        }
        $this->iniciarSesion($usuario['id']);
        return Respuesta::redirigir(self::rutaSegura(self::texto($post, 'volver')));
    }

    private function salir(): Respuesta
    {
        $_SESSION = [];
        self::renovarIdSesion();
        return Respuesta::redirigir('/');
    }

    private function iniciarSesion(int $id): void
    {
        // Id de sesión nuevo al entrar: evita la "fijación de sesión" (que alguien te
        // haga usar un id que él ya conoce)
        self::renovarIdSesion();
        $_SESSION = ['usuario_id' => $id];
    }

    private static function renovarIdSesion(): void
    {
        if (session_status() === PHP_SESSION_ACTIVE) {
            session_regenerate_id(true);
        }
    }

    private function exigirSesion(string $volver): array
    {
        return $this->usuario ?? throw new SesionNecesaria($volver);
    }

    // ---------- Ayudas ----------

    private function pagina(string $vista, string $titulo, array $datos, int $estado = 200): Respuesta
    {
        $aviso = $_SESSION['aviso'] ?? null;
        unset($_SESSION['aviso']); // los avisos se enseñan una sola vez
        $comunes = ['titulo' => $titulo, 'usuario' => $this->usuario, 'aviso' => $aviso];
        return new Respuesta($this->vista->pintar($vista, $datos + $comunes), $estado);
    }

    private function avisar(string $tipo, string $texto, string $ruta): Respuesta
    {
        $_SESSION['aviso'] = compact('tipo', 'texto');
        return Respuesta::redirigir($ruta);
    }

    private static function enlaceDia(string $fecha): string
    {
        return Hora::fechaValida($fecha) ? '/?fecha=' . $fecha : '/';
    }

    /** Lee un campo como texto: si llega un array (?fecha[]=x) o no llega, devuelve ''. */
    private static function texto(array $datos, string $clave): string
    {
        return is_string($datos[$clave] ?? null) ? $datos[$clave] : '';
    }

    /** Solo rutas internas: "//malo.com" o "https://malo.com" mandarían al usuario a otra web. */
    private static function rutaSegura(string $ruta): string
    {
        return preg_match('#^/(?![/\\\\])[^\x00-\x1f\\\\]*$#D', $ruta) ? $ruta : '/';
    }
}
