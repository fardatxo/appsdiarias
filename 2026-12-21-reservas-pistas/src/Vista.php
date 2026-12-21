<?php
declare(strict_types=1);

namespace Reservas;

/** Plantillas PHP: cada vista se pinta y se mete dentro de layout.php. */
final class Vista
{
    public function __construct(private string $carpeta)
    {
    }

    public function pintar(string $nombre, array $datos): string
    {
        $contenido = $this->incluir($nombre, $datos);
        return $this->incluir('layout', ['contenido' => $contenido] + $datos);
    }

    private function incluir(string $__nombre, array $__datos): string
    {
        extract($__datos, EXTR_SKIP);
        ob_start();
        try {
            require $this->carpeta . '/' . $__nombre . '.php';
            return (string) ob_get_contents();
        } finally {
            ob_end_clean();
        }
    }

    /** Escapa texto para HTML. Todo lo que venga del usuario pasa por aquí. */
    public static function e(string|int|null $texto): string
    {
        return htmlspecialchars((string) $texto, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
    }

    /** 1600 → "16,00 €", con espacio duro para que el símbolo no salte de línea */
    public static function euros(int $centimos): string
    {
        return number_format($centimos / 100, 2, ',', '.') . "\u{A0}€";
    }

    public static function csrf(): string
    {
        return '<input type="hidden" name="csrf" value="' . Csrf::token() . '">';
    }
}
