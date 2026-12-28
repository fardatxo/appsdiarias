// demo.js — Mazos de ejemplo que se crean la primera vez que se abre la app,
// para poder probarla sin escribir tarjetas.
(function (global) {
  'use strict';

  const Datos = (typeof module !== 'undefined' && module.exports)
    ? require('./datos.js')
    : global.Datos;

  const MAZOS_DEMO = [
    {
      nombre: 'Python básico',
      descripcion: 'Funciones y conceptos que conviene saber de memoria.',
      tarjetas: [
        ['¿Qué devuelve len([1, 2, 3])?', '3'],
        ['¿Cómo se crea una lista con los cuadrados del 0 al 4 en una línea?', '[x ** 2 for x in range(5)]'],
        ['¿Diferencia entre lista y tupla?', 'La lista es mutable; la tupla no se puede modificar.'],
        ['¿Qué hace "with open(f) as fich:"?', 'Abre el fichero y lo cierra solo al salir del bloque, aunque haya un error.'],
        ['¿Qué es un diccionario?', 'Una colección de pares clave → valor con búsqueda rápida por clave.'],
        ['¿Qué hace enumerate(lista)?', 'Recorre la lista dando pares (índice, elemento).'],
        ['¿Para qué sirve "if __name__ == \'__main__\':"?', 'Ejecuta ese código solo si el fichero se lanza directamente, no al importarlo.'],
        ['¿Qué es *args en una función?', 'Recoge los argumentos posicionales sobrantes en una tupla.'],
      ],
    },
    {
      nombre: 'Inteligencia artificial',
      descripcion: 'Vocabulario de aprendizaje automático.',
      tarjetas: [
        ['¿Qué es el sobreajuste (overfitting)?', 'Cuando el modelo memoriza el entrenamiento y generaliza mal a datos nuevos.'],
        ['¿Para qué se separa un conjunto de test?', 'Para medir el rendimiento con datos que el modelo no ha visto al entrenar.'],
        ['¿Qué mide la precisión (precision)?', 'De lo que el modelo marcó como positivo, qué parte lo era de verdad.'],
        ['¿Qué mide el recall (exhaustividad)?', 'De los positivos reales, qué parte encontró el modelo.'],
        ['¿Qué es el descenso de gradiente?', 'Ajustar los parámetros poco a poco en la dirección que más reduce el error.'],
        ['¿Qué es la tasa de aprendizaje?', 'El tamaño del paso en cada actualización del descenso de gradiente.'],
        ['¿Qué es k-means?', 'Agrupamiento no supervisado: reparte los puntos en k grupos alrededor de sus centros.'],
        ['¿Qué es la perplejidad de un modelo de lenguaje?', 'Lo "sorprendido" que está ante el texto: menor es mejor.'],
      ],
    },
  ];

  // Añade los mazos de ejemplo al estado. Devuelve cuántas tarjetas ha creado.
  function cargarDemo(estado, ahora) {
    let n = 0;
    MAZOS_DEMO.forEach((def) => {
      if (estado.mazos.some((m) => m.nombre === def.nombre)) return;
      const mazo = Datos.crearMazo(estado, { nombre: def.nombre, descripcion: def.descripcion, limiteNuevas: 10 }, ahora);
      def.tarjetas.forEach(([a, r], i) => {
        // +i ms para que el orden de creación sea el mismo que el de la lista.
        Datos.crearTarjeta(estado, mazo.id, a, r, ahora + i);
        n++;
      });
    });
    return n;
  }

  const Demo = { MAZOS_DEMO, cargarDemo };
  if (typeof module !== 'undefined' && module.exports) module.exports = Demo;
  else global.Demo = Demo;
})(typeof window !== 'undefined' ? window : globalThis);
