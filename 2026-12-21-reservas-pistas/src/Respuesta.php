<?php
declare(strict_types=1);

namespace Reservas;

/** Lo que se devuelve al navegador. Separarlo de echo/header permite probar la app sin servidor. */
final class Respuesta
{
    public function __construct(
        public readonly string $cuerpo,
        public readonly int $estado = 200,
        public readonly array $cabeceras = ['Content-Type' => 'text/html; charset=utf-8'],
    ) {
    }

    /** 303: después de un POST el navegador hace un GET, y recargar no repite la reserva. */
    public static function redirigir(string $ruta): self
    {
        return new self('', 303, ['Location' => $ruta]);
    }

    public function enviar(): void
    {
        http_response_code($this->estado);
        $seguridad = [
            'Content-Security-Policy' => "default-src 'self'; frame-ancestors 'none'; form-action 'self'",
            'X-Content-Type-Options' => 'nosniff',
            'Referrer-Policy' => 'same-origin',
        ];
        foreach ($this->cabeceras + $seguridad as $nombre => $valor) {
            header("$nombre: $valor");
        }
        echo $this->cuerpo;
    }
}
