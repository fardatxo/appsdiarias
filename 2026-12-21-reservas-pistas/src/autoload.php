<?php
declare(strict_types=1);

// Carga automática: Reservas\Agenda → src/Agenda.php
spl_autoload_register(function (string $clase): void {
    if (str_starts_with($clase, 'Reservas\\')) {
        $fichero = __DIR__ . '/' . substr($clase, strlen('Reservas\\')) . '.php';
        if (is_file($fichero)) {
            require $fichero;
        }
    }
});

// Todas las fechas y horas de la aplicación son hora local del polideportivo
date_default_timezone_set('Europe/Madrid');
