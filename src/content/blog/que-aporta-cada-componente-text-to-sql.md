---
title: "Consultas en lenguaje natural sobre las compras públicas de Chile con un modelo local"
description: "Un prototipo para preguntar en lenguaje natural sobre las compras públicas de Chile con un modelo local: cómo está construido, cómo un verificador en código revisa cada consulta y cuánto aportó cada pieza."
pubDate: 2026-12-16
tags: ["NLP", "Text-to-SQL", "Evaluación"]
readingTime: 5
featured: false
lang: "es"
cover: "../../assets/blog/chilecompra/portada.png"
coverAlt: "Captura de la herramienta: ante la pregunta por el monto total comprado, el verificador SQL objeta el primer intento, el modelo genera un segundo y la respuesta es 565,766,247,167 CLP."
---

El Estado de Chile publica cada mes sus órdenes de compra. Los datos están abiertos, pero responder con ellos una pregunta como «¿cuánto se compró en enero?» exige saber prepararlos: entender qué representa cada fila, qué significan 80 columnas sin diccionario oficial y cómo evitar sumar dos veces lo mismo.

¿Qué pasa si quien quiere esa respuesta no tiene ese conocimiento técnico? Un modelo de lenguaje puede hacer parte del trabajo. Se puede intentar con la suscripción de IA que uno ya usa, y yo quise ir un paso más allá: un prototipo de herramienta especializada en estos datos, que ya conoce sus columnas y sus trampas, y que revisa cada consulta antes de ejecutarla.

En este blog te cuento qué construí, por qué, cómo funciona y cuánto aportó cada pieza.

## La herramienta

Es un analista que responde preguntas sobre las órdenes de compra de ChileCompra y sobre la normativa de compras públicas. Muestra los pasos que siguió, la consulta SQL que ejecutó o el artículo de la ley en el que se apoya.

![Demo: una consulta sobre los datos (con una corrección en el camino), una pregunta sobre la ley con su cita y una solicitud rechazada.](/blog/chilecompra/demo.gif)

*Demo: una consulta sobre los datos (con una corrección en el camino), una pregunta sobre la ley con su cita y una solicitud rechazada.*

## Cómo está construido

Todo corre en local, en una GPU de 12 GB, con un modelo de 14 000 millones de parámetros (`qwen2.5-coder:14b`, con Ollama). Un enrutador decide qué hacer con cada pregunta:

- **Datos:** el modelo traduce la pregunta a SQL (*text-to-SQL*), un verificador escrito en código la revisa y DuckDB la ejecuta en modo de solo lectura.
- **Ley:** busca los artículos relevantes de la Ley 19.886 y el Decreto 661, redacta la respuesta y un verificador comprueba que cada artículo citado esté entre los recuperados.
- **Fuera de alcance o rechazo:** devuelve un mensaje fijo, sin ejecutar nada.

![Figura 1. Arquitectura del sistema. El modelo propone; el código revisa antes de ejecutar o de citar.](../../assets/blog/chilecompra/blog4-fig1-arquitectura.svg)

*Figura 1. Arquitectura del sistema. El modelo propone; el código revisa antes de ejecutar o de citar.*

La regla principal es que el modelo nunca calcula cifras: escribe consultas y redacta con lo que la base de datos devuelve.

El núcleo está separado de la configuración de ChileCompra, y 311 pruebas automatizadas corren sin GPU.

## El problema: cada fila repite el total de su orden

El archivo de enero de 2026 tiene 349 374 líneas y 131 720 órdenes. Cada fila es una línea de una orden, no la orden completa, y el monto total de la orden se repite en todas sus líneas.

Si sumas esa columna sobre todo el archivo, obtienes cerca de 1,235 billones de pesos. Si antes dejas una sola fila por orden, el total por orden, entre las que informan monto en pesos, ronda los 565 766 millones. La primera cifra es 2,2 veces la segunda.

![Figura 2. Sumar las líneas cuenta el total de cada orden varias veces.](../../assets/blog/chilecompra/blog2-fig1-grano.svg)

*Figura 2. Sumar las líneas cuenta el total de cada orden varias veces.*

Este es el tipo de preparación que una persona sin conocimiento técnico no tiene por qué saber, y que la herramienta debe resolver por ella.

## Qué hace el verificador

El verificador revisa la estructura de la consulta (con `sqlglot`). Solo acepta lecturas y aplica una **regla de grano**: rechaza toda suma o promedio de un monto de la orden si antes no se dejó una fila por orden. Cuando objeta, explica cómo corregir y el modelo vuelve a intentar, hasta tres veces. Si no lo logra, el sistema declina. Reconoce las columnas por su nombre, así que no cubre todos los casos.

![Figura 3. El verificador rechaza la primera consulta y el modelo la corrige en el segundo intento.](../../assets/blog/chilecompra/blog4-fig3-verificador.svg)

*Figura 3. El verificador rechaza la primera consulta y el modelo la corrige en el segundo intento.*

Ante la pregunta por el monto total, el primer intento fue este:

```sql
SELECT SUM(MontoTotalOC_PesosChilenos) AS MontoTotalComprado
FROM oc_lineas
WHERE FechaEnvio >= '2026-01-01' AND FechaEnvio < '2026-02-01';
```

Es SQL válido y se habría ejecutado sin error. Con la objeción del verificador, el segundo intento quedó así:

```sql
WITH ordenes_deduplicadas AS (
    SELECT
        Codigo,
        ANY_VALUE(MontoTotalOC_PesosChilenos) AS MontoTotalComprado,
        ANY_VALUE(FechaEnvio) AS FechaEnvio
    FROM oc_lineas
    WHERE FechaEnvio >= '2026-01-01' AND FechaEnvio < '2026-02-01'
    GROUP BY Codigo
)
SELECT SUM(MontoTotalComprado) AS MontoTotalComprado
FROM ordenes_deduplicadas;
```

## Cuánto aportó cada pieza

Armé 40 preguntas, cada una con su consulta de referencia, y fui sumando un componente por vez al mismo modelo. Estas son las respuestas correctas en cada paso:

- Solo el esquema: 2 de 40.
- Más un glosario de columnas: 12.
- Más la búsqueda de los nombres exactos en los datos (organismos, rubros): 15.
- Más el verificador con reintentos: 21.

![Figura 4. Respuestas correctas que suma cada pieza, sobre 40 preguntas, en una sola ejecución.](../../assets/blog/chilecompra/blog4-fig4-escalera.svg)

*Figura 4. Respuestas correctas que suma cada pieza, sobre 40 preguntas, en una sola ejecución.*

El mayor salto vino del glosario, que no tiene nada de sofisticado: son notas sobre qué significa cada columna y sobre las reglas de negocio. El verificador sumó 6 sin perder ninguna, a cambio de 0,9 s y 1415 tokens más de prompt por pregunta, en promedio. En la evaluación completa, el verificador objetó 7 consultas; el modelo las corrigió todas y 6 dieron el resultado exacto. En la parte de la ley, 23 de 25 respuestas salieron con citas verificadas.

Me quedo con esto: buena parte de la mejora no vino de cambiar el modelo, sino de darle contexto y de revisar con código lo que escribe. Es coherente con Huang et al. (2024), que muestran que los modelos no se corrigen de forma fiable sin retroalimentación externa.

## Qué sigue

El sistema ya responde bien 21 preguntas que empezaron en 2. Las respuestas incorrectas sin aviso bajaron de 27 a 7. De las 40, 10 quedan sin respuesta, 7 todavía se responden mal y 2 aciertan solo con un criterio más flexible: ahí está el siguiente margen de mejora.

Probé que el modelo asumiera lo que la pregunta no precisa: respondió más, pero inventó aproximaciones en preguntas que los datos no permiten contestar. Por eso lo dejé conservador. Lo próximo es reducir las negativas y los errores.

Sobre el alcance de las cifras: son 40 preguntas, una sola ejecución y referencias que no validó un especialista en compras públicas.

## Referencias

- Huang, J. et al. (2024). *Large Language Models Cannot Self-Correct Reasoning Yet.* ICLR. https://arxiv.org/abs/2310.01798

---

**Abstract.** A prototype that answers natural-language questions about Chilean public procurement data with a local 14-billion-parameter model. The model writes SQL and deterministic code verifies it before execution. With the same model, strict execution accuracy on 40 questions rises from 2/40 (schema only) to 21/40 (column glossary, value lookup and verifier with retries). Single evaluation run; reference queries not validated by a domain expert.
