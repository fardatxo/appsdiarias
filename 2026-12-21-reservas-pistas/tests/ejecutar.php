<?php
declare(strict_types=1);

// Mini runner de tests sin PHPUnit: php tests/ejecutar.php [filtro]
// Cada fichero *Test.php define funciones test_*; cada una usa su propia base en memoria
// y un reloj fijo (lunes 21/12/2026 a las 10:15), así el resultado no depende del día.

require __DIR__ . '/../src/autoload.php';
require __DIR__ . '/ayudas.php';

foreach (glob(__DIR__ . '/*Test.php') as $fichero) {
    require $fichero;
}

$filtro = $argv[1] ?? '';
$bien = 0;
$fallos = 0;
foreach (get_defined_functions()['user'] as $test) {
    if (!str_starts_with($test, 'test_') || ($filtro !== '' && !str_contains($test, $filtro))) {
        continue;
    }
    $_SESSION = [];
    try {
        $test();
        $bien++;
        echo '  ok  ', str_replace('_', ' ', substr($test, 5)), "\n";
    } catch (Throwable $e) {
        $fallos++;
        echo "FALLO $test: {$e->getMessage()} ({$e->getFile()}:{$e->getLine()})\n";
    }
}
echo "\n$bien correctos, $fallos fallidos\n";
exit($fallos > 0 || $bien === 0 ? 1 : 0);
