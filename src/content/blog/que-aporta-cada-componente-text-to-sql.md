---
title: "Armé un analista text-to-SQL local sobre compras públicas de Chile: sin cambiar el modelo, pasó de 2 a 21 de 40 respuestas correctas"
description: "Una ablación por componente de un analista text-to-SQL con un modelo local sobre las órdenes de compra públicas de Chile: qué aportan el contexto y un verificador en código, y qué cuesta en preguntas sin respuesta."
pubDate: 2026-12-16
tags: ["NLP", "Text-to-SQL", "Evaluación"]
readingTime: 7
featured: false
lang: "es"
---

Una consulta SQL puede correr sin un solo error y dar una cifra 2,2 veces mayor que la real.

Me pasó con una pregunta simple: «¿Cuál fue el monto total comprado en pesos chilenos?». El modelo escribió una consulta válida, la base de datos la ejecutó y el resultado era más del doble de lo correcto. Nada en el camino se quejó.

Este texto cuenta cómo lo encontré, qué puse para que no vuelva a pasar y cuánto mejoró el sistema. Es un caso con 40 preguntas y una sola corrida, no un benchmark.

## Qué construí

Un analista que responde en español preguntas sobre las órdenes de compra públicas de Chile (ChileCompra). Es un *text-to-SQL*: un modelo de lenguaje traduce la pregunta a una consulta SQL y la base de datos la ejecuta. El modelo es local, de 14 000 millones de parámetros (`qwen2.5-coder:14b`, con Ollama), y tiene una sola regla: nunca calcula cifras. Solo escribe SQL. Antes de ejecutarla, un verificador escrito en código revisa cada consulta.

![Figura 1. Una pregunta, de punta a punta. En azul, lo que es código determinista.](../../assets/blog/chilecompra/blog3-fig0-flujo.png)

*Figura 1. Una pregunta, de punta a punta. En azul, lo que es código determinista.*

Lo que quería saber era cuánto de su confiabilidad viene del modelo y cuánto de lo que lo rodea: el contexto que recibe (esquema, glosario de columnas, valores reales de los datos) y el verificador.

## Cómo vienen los datos: cada fila repite el total de su orden

Cada mes, ChileCompra publica un archivo con las órdenes de compra. El de enero de 2026 tiene 349 374 líneas, 131 720 órdenes y 80 columnas. No hay un diccionario oficial, y hay códigos raros y errores de tipeo.

Lo que hay que tener claro es el **grano**: qué representa una fila. Cada fila es una línea de una orden, no la orden completa, y el monto total de la orden se repite en todas sus líneas. Es una forma normal de presentar los datos, pero obliga a deduplicar antes de sumar. Si sumas esa columna sobre todo el archivo, obtienes cerca de 1,235 billones de pesos. Si deduplicas por orden, el total ronda los 565 766 millones. Es la diferencia de 2,2 veces.

![Figura 2. El monto total de una orden se repite en cada línea. Sumar las líneas da 2,2 veces el total real.](../../assets/blog/chilecompra/blog2-fig1-grano.png)

*Figura 2. El monto total de una orden se repite en cada línea. Sumar las líneas da 2,2 veces el total real.*

La consulta ingenua es la que parece correcta, y por eso el error no se nota.

## Qué hace el verificador

Tras la pregunta, la ruta de datos hace cuatro cosas. Una búsqueda determinista encuentra en los datos los valores exactos que nombra la pregunta (organismos, rubros). El generador recibe el esquema, un glosario de columnas y esas coincidencias, y propone una consulta. El verificador, escrito con `sqlglot`, revisa su árbol sintáctico: acepta un único `SELECT` de solo lectura y aplica una **regla de grano**, que rechaza toda suma o promedio sobre una columna de nivel orden si no viene de una subconsulta con una fila por orden. Si la consulta pasa, se ejecuta en DuckDB.

Si el verificador objeta, explica cómo corregir y el generador reintenta, hasta tres veces. Después, el sistema declina. En ninguna parte un modelo valida su propia salida ni la de otro.

Así se ve con la pregunta del monto. El primer intento suma sobre las líneas:

```sql
SELECT SUM(MontoTotalOC_PesosChilenos) AS MontoTotalComprado
FROM oc_lineas
WHERE FechaEnvio >= '2026-01-01' AND FechaEnvio < '2026-02-01';
```

El verificador responde que agrega un valor de la orden en cada línea y que hay que deduplicar. El segundo intento lo hace:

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

Esa sí se aprueba. Sin la regla, la primera consulta se habría ejecutado sin error.

![Figura 3. El verificador rechaza la primera consulta y el modelo la corrige en el segundo intento.](../../assets/blog/chilecompra/blog3-fig4-rechazo.png)

*Figura 3. El verificador rechaza la primera consulta y el modelo la corrige en el segundo intento.*

## Cuánto mejoró

Armé 40 preguntas con respuesta en los datos (6 fáciles, 15 medias y 19 difíciles), cada una con su consulta de referencia. El modelo corre a temperatura 0. Fui sumando un componente por vez y conté las respuestas que coinciden con la referencia en filas y columnas:

- Solo el esquema: 2 de 40.
- Más el glosario de columnas: 12.
- Más la búsqueda de valores: 15.
- Más el verificador con reintentos: 21.

![Figura 4. Respuestas correctas que suma cada pieza, sobre las 40 preguntas, en una sola corrida.](../../assets/blog/chilecompra/blog3-fig3-escalera.png)

*Figura 4. Respuestas correctas que suma cada pieza, sobre las 40 preguntas, en una sola corrida.*

El glosario dio el mayor salto, y no tiene nada de sofisticado: son notas sobre qué significa cada columna. Sin él, el modelo adivinaba valores como `EsCompraAgil = 'S'`. La búsqueda de valores sumó 3 netas: ganó 5 preguntas donde el modelo erraba el nombre de una entidad o un rubro, y perdió 2.

El verificador sumó 6 sin perder ninguna, y las 6 vienen de la regla de grano. Mientras la regla corría en las variantes anteriores sin intervenir, se disparó en 23 ejecuciones y las 23 eran incorrectas. En lo que medí no tuvo falsos positivos. En una evaluación posterior, con 102 casos de los cuales 32 pasaron por la ruta de datos, el verificador objetó 7 consultas, el generador las reparó las 7 y 6 dieron la respuesta correcta.

Un detalle de los resultados: las respuestas incorrectas sin aviso bajaron de 27 a 7, pero no de forma pareja. Al agregar la búsqueda de valores, las preguntas sin respuesta bajaron de 16 a 10 y las incorrectas subieron de 11 a 14. Es decir, una mejora de exactitud trae más errores que el sistema no avisa. Por eso conviene contar las negativas y los errores por separado.

La mejora tiene un costo: en promedio, 0,9 s más de latencia y 1415 tokens más de *prompt* por pregunta, por los reintentos.

## Lo que sigue sin funcionar

Con el sistema completo, 10 de las 40 preguntas siguen sin respuesta, y quince fallaron en las cuatro variantes. Intenté arreglar las 10. Agregué reglas para que el modelo asumiera lo que la pregunta no precisa, y las negativas bajaron a 0 y la exactitud subió a 23 de 40. Pero en cuatro preguntas de control que los datos no permiten responder, el generador inventó SQL con aproximaciones que la respuesta final no mencionaba. Al probar el cambio con 10 preguntas nuevas, aprobó solo 4, y en las 40 originales la exactitud bajó de 23 a 20.

Dejé el sistema conservador. Una negativa le cuesta exactitud al sistema, pero una cifra inventada en datos públicos es peor.

## Lo que no sé

- Son 40 preguntas, así que cada una vale 2,5 %. Una diferencia de dos o tres puede no repetirse.
- Fue una corrida, en una máquina y con un modelo. No tengo varianza entre corridas ni comparación con otros modelos. Lo que muestra la ablación es qué agrega cada pieza a este modelo, y nada más.
- Las consultas de referencia las redacté con apoyo de un asistente y no las validó un especialista en compras públicas. Además, comparar resultados sobre una sola base puede aceptar una consulta equivocada (Zhong et al., 2020).
- La regla de grano se basa en nombres de columna. Una subconsulta sin deduplicar que renombre el monto no la detectaría, y no sé cuántos errores de grano se le escapan. Con el verificador activo, además, todavía quedan 7 respuestas incorrectas sin aviso que no desglosé por causa.
- El verificador revisa la consulta, no el texto que el modelo escribe a partir de las filas.
- No probé separar el archivo en dos tablas, órdenes y líneas. Eso evitaría el error de grano en las consultas a nivel de orden.

Lo que sí me llevo es que el mayor salto vino del contexto y no del modelo, y que el verificador atrapó con una regla escrita a mano lo que el modelo no veía. Eso es coherente con lo que muestran Huang et al. (2024): los modelos no se corrigen de forma fiable sin retroalimentación externa.

Dejé fuera de este texto el costo de equivocarse medido con un puntaje de confiabilidad (TrustSQL), el prefijo en caché que bajó la latencia un 38 % a costa de la seguridad, y la búsqueda sobre la normativa. No caben aquí.

## Referencias

- Huang, J. et al. (2024). *Large Language Models Cannot Self-Correct Reasoning Yet.* ICLR. https://arxiv.org/abs/2310.01798
- Zhong, R., Yu, T. y Klein, D. (2020). *Semantic Evaluation for Text-to-SQL with Distilled Test Suites.* EMNLP. https://aclanthology.org/2020.emnlp-main.29

---

**Abstract.** This note measures how much of the reliability of a local text-to-SQL analyst over real Chilean public procurement data comes from context and deterministic external verification rather than from the model. With the same 14-billion-parameter model, strict execution accuracy on 40 questions rises from 2/40 (schema only) to 21/40 (column glossary, value lookup and a code verifier with retries). A grain rule run in shadow mode flagged 23 query executions, all of them wrong. Still, 10 questions remain unanswered. Relaxing those declines reached 23/40 but fabricated SQL on unanswerable control questions, so it was dropped. One run, 40 questions, references drafted with an assistant and not validated by a domain expert.
