<?php
use Reservas\Hora;
use Reservas\Vista;

$actual = 'pistas';
?>
<h1>Pistas</h1>
<?php require __DIR__ . '/admin-menu.php'; ?>

<div class="desplaza">
<table class="tabla">
  <thead><tr><th>Pista</th><th>Deporte</th><th>Horario</th><th>Turno</th><th>Precio</th><th>Estado</th></tr></thead>
  <tbody>
  <?php foreach ($pistas as $p): ?>
    <tr<?= $p['activa'] ? '' : ' class="tachada"' ?>>
      <td><a href="/admin/pistas/<?= $p['id'] ?>"><?= Vista::e($p['nombre']) ?></a></td>
      <td><?= Vista::e($p['deporte']) ?></td>
      <td><?= Hora::texto($p['apertura']) ?>–<?= Hora::texto($p['cierre']) ?></td>
      <td><?= $p['turno'] ?> min</td>
      <td><?= Vista::euros($p['precio']) ?></td>
      <td>
        <form method="post" action="/admin/pistas/<?= $p['id'] ?>/activa">
          <?= Vista::csrf() ?>
          <input type="hidden" name="activa" value="<?= $p['activa'] ? '0' : '1' ?>">
          <?= $p['activa'] ? 'Activa' : 'Desactivada' ?>
          <button class="enlace"><?= $p['activa'] ? 'Desactivar' : 'Activar' ?></button>
        </form>
      </td>
    </tr>
  <?php endforeach ?>
  </tbody>
</table>
</div>

<h2>Nueva pista</h2>
<form class="ficha" method="post" action="/admin/pistas">
  <?= Vista::csrf() ?>
  <?php require __DIR__ . '/admin-campos-pista.php'; ?>
  <button>Crear pista</button>
</form>
