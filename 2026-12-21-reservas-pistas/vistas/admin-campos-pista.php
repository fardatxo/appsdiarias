<?php
// Campos comunes de los formularios de crear y editar pista
foreach ([
    ['nombre', 'Nombre', 'text', 'off'],
    ['deporte', 'Deporte', 'text', 'off'],
    ['apertura', 'Abre a las', 'time', 'off'],
    ['cierre', 'Cierra a las', 'time', 'off'],
    ['turno', 'Duración del turno (minutos, de 30 en 30)', 'number', 'off'],
    ['precio', 'Precio por turno (€)', 'text', 'off'],
] as $campo) {
    require __DIR__ . '/campo.php';
}
