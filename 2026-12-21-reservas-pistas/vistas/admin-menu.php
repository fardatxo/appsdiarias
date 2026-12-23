<?php
// Pestañas de la administración. Espera $actual = 'dia' | 'pistas' | 'cierres' | 'fijas' | 'estadisticas'
$secciones = ['dia' => ['/admin', 'Reservas del día'], 'pistas' => ['/admin/pistas', 'Pistas'],
    'cierres' => ['/admin/cierres', 'Cierres'], 'fijas' => ['/admin/fijas', 'Reservas fijas'],
    'estadisticas' => ['/admin/estadisticas', 'Estadísticas']];
?>
<nav class="deportes admin-menu" aria-label="Administración">
  <?php foreach ($secciones as $clave => [$ruta, $texto]): ?>
    <a href="<?= $ruta ?>"<?= $clave === $actual ? ' aria-current="page"' : '' ?>><?= $texto ?></a>
  <?php endforeach ?>
</nav>
