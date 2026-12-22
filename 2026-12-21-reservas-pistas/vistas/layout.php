<?php use Reservas\Vista; ?>
<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title><?= Vista::e($titulo) ?> · Polideportivo</title>
  <link rel="stylesheet" href="/estilos.css">
</head>
<body>
  <header class="barra">
    <a class="marca" href="/">Polideportivo</a>
    <nav>
      <?php if ($usuario): ?>
        <?php if (($usuario['rol'] ?? '') === 'admin'): ?><a href="/admin">Administración</a><?php endif ?>
        <a href="/mis-reservas">Mis reservas</a>
        <span class="quien"><?= Vista::e($usuario['nombre']) ?></span>
        <form method="post" action="/salir"><?= Vista::csrf() ?><button class="enlace">Salir</button></form>
      <?php else: ?>
        <a href="/entrar">Entrar</a>
        <a href="/registro">Crear cuenta</a>
      <?php endif ?>
    </nav>
  </header>
  <main>
    <?php if ($aviso): ?>
      <p class="aviso <?= Vista::e($aviso['tipo']) ?>" role="status"><?= Vista::e($aviso['texto']) ?></p>
    <?php endif ?>
    <?= $contenido ?>
  </main>
</body>
</html>
