<?php
use Reservas\Hora;
use Reservas\Reservas;
use Reservas\Vista;
?>
<h1>Confirmar reserva</h1>
<form class="ficha" method="post" action="/reservas">
  <?= Vista::csrf() ?>
  <input type="hidden" name="pista" value="<?= $pista['id'] ?>">
  <input type="hidden" name="fecha" value="<?= Vista::e($fecha) ?>">
  <input type="hidden" name="inicio" value="<?= Hora::texto($inicio) ?>">
  <p class="destacado"><?= Vista::e($pista['nombre']) ?><br><?= Vista::e(ucfirst(Hora::fechaLarga($fecha))) ?></p>
  <fieldset>
    <legend>Duración</legend>
    <?php for ($n = 1; $n <= $libres; $n++): ?>
      <label class="opcion">
        <input type="radio" name="turnos" value="<?= $n ?>"<?= $n === 1 ? ' checked' : '' ?>>
        <span><?= Hora::texto($inicio) ?>–<?= Hora::texto($inicio + $n * $pista['turno']) ?></span>
        <b><?= Vista::euros($n * $pista['precio']) ?></b>
      </label>
    <?php endfor ?>
  </fieldset>
  <p class="nota">Se paga en recepción. Puedes cancelar hasta <?= Reservas::HORAS_CANCELAR ?> horas antes.</p>
  <button>Reservar</button>
  <a href="/?fecha=<?= Vista::e($fecha) ?>">Volver a la agenda</a>
</form>
