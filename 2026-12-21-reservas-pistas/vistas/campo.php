<?php
// Un campo de formulario con su etiqueta y su error. Espera $campo = [nombre, etiqueta, tipo, autocomplete]
use Reservas\Vista;

[$nombre, $etiqueta, $tipo, $autocompletar] = $campo;
$error = $errores[$nombre] ?? null;
?>
<label class="campo">
  <span><?= Vista::e($etiqueta) ?></span>
  <input type="<?= $tipo ?>" name="<?= $nombre ?>" autocomplete="<?= $autocompletar ?>" required
    value="<?= Vista::e($valores[$nombre] ?? '') ?>"<?= $error ? " aria-invalid=\"true\" aria-describedby=\"error-$nombre\"" : '' ?>>
  <?php if ($error): ?><small class="error" id="error-<?= $nombre ?>"><?= Vista::e($error) ?></small><?php endif ?>
</label>
