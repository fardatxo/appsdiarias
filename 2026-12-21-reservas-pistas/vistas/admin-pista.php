<?php
use Reservas\Vista;

$actual = 'pistas';
?>
<h1>Editar <?= Vista::e($pista['nombre']) ?></h1>
<?php require __DIR__ . '/admin-menu.php'; ?>
<form class="ficha" method="post" action="/admin/pistas/<?= $pista['id'] ?>">
  <?= Vista::csrf() ?>
  <?php require __DIR__ . '/admin-campos-pista.php'; ?>
  <p class="nota">Cambiar el horario o el turno no mueve las reservas ya hechas; el precio nuevo vale para las próximas.</p>
  <button>Guardar cambios</button>
  <a href="/admin/pistas">Volver</a>
</form>
