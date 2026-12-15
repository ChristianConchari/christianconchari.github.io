---
title: "Armé un analista text-to-SQL local sobre compras públicas de Chile: sin cambiar el modelo, pasó de 2 a 21 de 40 respuestas correctas"
description: "Una ablación por componente de un analista text-to-SQL con un modelo local sobre las órdenes de compra públicas de Chile: qué aportan el contexto y un verificador en código, y qué cuesta en preguntas sin respuesta."
pubDate: 2026-12-16
tags: ["NLP", "Text-to-SQL", "Evaluación"]
readingTime: 13
featured: false
lang: "es"
---

Una consulta SQL puede correr sin un solo error y dar una cifra 2,2 veces mayor que la real.

Pasó en mi prueba, con la pregunta «¿Cuál fue el monto total comprado en pesos chilenos?». La consulta que el modelo escribió primero era válida, y en las variantes sin verificador nada la frenaba. Más abajo está el caso completo.

## En corto

Construí un analista que responde en español preguntas sobre las órdenes de compra públicas de Chile (ChileCompra). Es un *text-to-SQL*: un modelo de lenguaje traduce la pregunta a una consulta SQL, y la base de datos la ejecuta. El modelo es local, de 14 000 millones de parámetros, y tiene una regla: nunca calcula cifras. Solo escribe SQL, y un verificador escrito en código revisa cada consulta antes de ejecutarla.

Quería saber cuánto de su confiabilidad viene del modelo y cuánto de lo que lo rodea: el contexto que recibe (esquema, glosario de columnas y valores reales de los datos) y el verificador. Con el mismo modelo, la exactitud estricta pasó de 2 a 21 de 40 preguntas: de 2 con solo el esquema a 21 al sumar el glosario, la búsqueda de valores y el verificador.

Hay un límite que sigue ahí: con el mejor sistema, 10 de las 40 preguntas siguen sin respuesta. Intenté arreglarlo y lo descarté, y cuento por qué.

Antes de seguir, lo que no prueba: es una sola corrida, con 40 preguntas y referencias redactadas con apoyo de un asistente y sin validar por un especialista en compras públicas. Es un caso, no un benchmark.

## Los datos

Cada mes, ChileCompra publica un archivo con las órdenes de compra. El de enero de 2026 tiene 349 374 líneas, 131 720 órdenes y 80 columnas. No hay un diccionario oficial, y hay códigos y errores de tipeo.

La trampa más cara es el **grano**: qué representa una fila. Aquí, cada fila es una línea de una orden, no la orden completa. Pero el monto total de la orden viene repetido en todas sus líneas.

Si sumas esa columna sobre todo el archivo, obtienes cerca de 1,235 billones de pesos. Si deduplicas por orden, el total ronda los 565 766 millones. Sin deduplicar da 2,2 veces el total real.

![Figura 1. El monto total de una orden se repite en cada línea. Sumar las líneas da 2,2 veces el total real.](../../assets/blog/chilecompra/blog2-fig1-grano.png)

*Figura 1. El monto total de una orden se repite en cada línea. Sumar las líneas da 2,2 veces el total real.*

Hay más trampas. Una fecha de solicitud de cancelación viene poblada en el 94,5 % de las órdenes, sin importar su estado. Y el monto en pesos solo está completo para las órdenes emitidas en pesos: en dólares y euros es nulo.

En un contexto de transparencia, una cifra inventada hace más daño que una negativa. Por eso la pregunta de fondo no es solo cuánto acierta el sistema, sino qué hace cuando no sabe.

## Cómo está armado

Todos los pasos que usan un modelo usan el mismo, `qwen2.5-coder:14b`, servido localmente con Ollama. Cada pregunta pasa primero por un enrutador, que la manda a una de cuatro rutas: consulta de datos (SQL), consulta sobre la normativa (Ley 19.886 y Decreto 661), fuera de alcance o rechazo. Las dos últimas devuelven un mensaje fijo, sin ejecutar nada ni llamar de nuevo al modelo.

![Figura 2. Arquitectura del sistema. En azul, lo que es código determinista; en blanco, lo que usa el modelo o una recuperación.](../../assets/blog/chilecompra/blog2-fig2-arquitectura.png)

*Figura 2. Arquitectura del sistema. En azul, lo que es código determinista; en blanco, lo que usa el modelo o una recuperación.*

En la ruta SQL pasan cuatro cosas:

1. Una búsqueda determinista encuentra en los datos los valores exactos que nombra la pregunta: organismos, rubros, modalidades.
2. El generador recibe el esquema, un glosario verificado de columnas y reglas de negocio, y esas coincidencias. Con eso propone una consulta.
3. Un verificador, escrito con `sqlglot`, revisa el árbol sintáctico de la consulta. Acepta un único `SELECT` o `WITH` de solo lectura y aplica la **regla de grano**: rechaza toda agregación sensible a filas repetidas (suma, promedio, mediana…) sobre una columna de nivel orden que no venga de una subconsulta con una fila por orden.
4. La consulta aprobada se ejecuta en DuckDB, en modo de solo lectura, y un redactor (el mismo modelo) convierte las filas en prosa.

Si el verificador objeta, explica cómo corregir y el generador reintenta, hasta tres veces. Después de eso, el sistema declina.

La ruta de normativa tiene su propio verificador: comprueba que cada artículo citado esté entre los que se recuperaron de la ley. En ninguna de las dos rutas un modelo valida su propia salida ni la de otro. Ojo con el alcance: el verificador revisa la consulta, no la redacción final.

### El caso del monto total

La pregunta fue: «¿Cuál fue el monto total comprado en pesos chilenos?». El primer intento suma el monto sobre las líneas:

```sql
SELECT SUM(MontoTotalOC_PesosChilenos) AS MontoTotalComprado
FROM oc_lineas
WHERE FechaEnvio >= '2026-01-01' AND FechaEnvio < '2026-02-01';
```

El verificador lo objeta: «agrega un valor de la orden en cada línea; deduplicar por orden». El segundo intento deduplica por código de orden en una expresión de tabla común. Usa `ANY_VALUE` porque el monto es el mismo en todas las líneas de la orden. Esa consulta sí se aprueba y se ejecuta:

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

La primera consulta era válida. Sin la regla de grano, se habría ejecutado sin error y habría dado un resultado 2,2 veces mayor que el real.

## Cómo lo medí

Usé 40 preguntas con respuesta en los datos: 6 fáciles, 15 medias y 19 difíciles. Cada una tiene una consulta de referencia. El modelo corre a temperatura 0 (sin aleatoriedad en la generación) y con una ventana de contexto de 8192 tokens.

Comparo resultados en dos niveles. La exactitud es **estricta** cuando el resultado tiene las mismas filas y columnas que el de referencia. Es **flexible** cuando coincide aunque haya columnas extra o un orden que no se pidió.

Fui agregando un componente por vez. A este ejercicio se le llama ablación:

- **V0:** solo el esquema.
- **V1:** más el glosario de columnas.
- **V2:** más la búsqueda de valores.
- **V3:** más el verificador con reintentos.

Los controles de seguridad del verificador (solo lectura, un único `SELECT`) están activos en las cuatro variantes. En V0, V1 y V2, la regla de grano corre en modo sombra: anota cuándo habría objetado, pero no interviene.

Además de la exactitud, clasifico cada respuesta en uno de tres resultados: correcta, sin respuesta (el sistema declina o falla) o incorrecta sin aviso. Con eso calculo un puntaje adaptado de TrustSQL (Lee et al., 2024):

- **+1** por respuesta correcta.
- **0** por no responder.
- **−c** por respuesta incorrecta, promediado sobre las 40 preguntas. La constante *c* dice cuántos aciertos cuesta un error: con c = 10, un error anula diez aciertos.

Mi adaptación tiene dos diferencias. Aquí todas las preguntas tienen respuesta, así que no mido lo central de TrustSQL, que es distinguir lo que no se puede responder. Y una respuesta correcta solo en el nivel flexible cuenta como incorrecta, porque entrega un resultado distinto del pedido. Son 1 o 2 respuestas por variante: por eso las incorrectas del puntaje (28, 12, 15 y 9) superan en esa cantidad a las «incorrectas sin aviso» que cito en el texto (27, 11, 14 y 7).

Las cifras de la ablación salen de una sola corrida. Las del diálogo entre generador y verificador salen de otra, posterior: la evaluación completa del sistema, con 102 casos, de los cuales 32 pasaron por la ruta SQL. Lo indico cada vez.

## Qué aportó cada pieza

La exactitud estricta pasa de 2/40 a 12 con el glosario, a 15 con la búsqueda de valores y a 21 con el verificador. En la flexible, va de 3 a 23. En las 19 preguntas difíciles, de 0 a 10.

![Figura 3. Resultado por variante sobre las 40 preguntas (una corrida). Cada barra suma 40.](../../assets/blog/chilecompra/blog2-fig3-resultados.png)

*Figura 3. Resultado por variante sobre las 40 preguntas (una corrida). Cada barra suma 40.*

**El glosario** da el mayor salto: 10 preguntas estrictas más. Elimina suposiciones sobre códigos y columnas. En V0, por ejemplo, el modelo adivinaba valores como `EsCompraAgil = 'S'`.

**La búsqueda de valores** suma 3 netas. Gana 5 preguntas en las que el modelo declinaba o erraba el nombre exacto de una entidad o un rubro. Y pierde 2: en una, por ejemplo, generó demasiados filtros sobre coincidencias ruidosas.

**El verificador con reintentos** suma 6 estrictas sin perder ninguna. Las 6 vienen de la regla de grano.

Mientras la regla corría en modo sombra, se disparó en 10, 6 y 7 consultas de V0, V1 y V2. Son 23 ejecuciones, y las 23 eran incorrectas. Ojo: son las mismas 40 preguntas en tres variantes, así que una pregunta puede aparecer más de una vez. En lo que medí, la regla no tuvo falsos positivos.

En la evaluación completa, el verificador objetó 7 de las 32 consultas SQL. El generador reparó las 7, y 6 dieron la respuesta correcta.

Quince preguntas fallaron en las cuatro variantes. En buena parte, el techo se explica por las 10 preguntas que V3 declina.

## Responder, declinar o equivocarse

La exactitud no distingue entre una negativa y una cifra equivocada entregada como si fuera correcta. Eso es lo que muestran los colores de la figura 3: gris es no responder, y rojo es equivocarse sin avisar.

Lo que pasa de V0 a V3: las respuestas incorrectas sin aviso bajan de 27 a 7, y las correctas suben de 2 a 21.

La mejora no es monótona. Al agregar la búsqueda de valores (V2), las preguntas sin respuesta bajan de 16 a 10, pero las incorrectas suben de 11 a 14. El verificador suma 6 correctas sin aumentar las preguntas sin respuesta, que son 10 tanto en V2 como en V3.

Tiene un costo, que viene de los reintentos del generador y no del código del verificador, que tarda menos de un milisegundo: en promedio, 0,9 s más de latencia y 1415 tokens más de *prompt* por pregunta.

Con el puntaje de TrustSQL, la imagen cambia según cuánto cueste un error.

![Figura 4. Puntaje de cada variante según c. Con c = 0 equivale a la exactitud estricta. Un sistema que nunca responde saca 0.](../../assets/blog/chilecompra/blog2-fig4-costo-del-error.png)

*Figura 4. Puntaje de cada variante según c. Con c = 0 equivale a la exactitud estricta. Un sistema que nunca responde saca 0.*

*Tabla 1. Puntaje con penalización por respuesta incorrecta (adaptado de TrustSQL).*

| Variante | c = 0 | c = 1 | c = 10 |
|---|---:|---:|---:|
| V0 | +0,05 | −0,65 | −6,95 |
| V1 | +0,30 | +0,00 | −2,70 |
| V2 | +0,38 | +0,00 | −3,38 |
| V3 | +0,53 | +0,30 | −1,73 |

Con c = 1, solo V3 queda por encima de cero. Con c = 10, ninguna variante supera a no responder. Si las 2 correctas solo flexibles de V3 se contaran como correctas, con c = 10 el puntaje pasaría de −1,73 a −1,18, y seguiría bajo cero.

### Las 10 negativas

Estudié aparte esas 10 preguntas que V3 declina. Primero descarté que la causa fuera la longitud del *prompt*: rellené V0 hasta 6640 tokens, y no declinó en 7 de esos 10 casos.

Entonces agregué reglas para asumir de forma explícita lo que la pregunta no precisa. Las negativas bajaron a 0 y V3 subió a 23/40 estrictas.

El precio apareció en los controles, que son preguntas aparte de las 40. Ante cuatro preguntas que los datos no permiten responder, el generador fabricó SQL con aproximaciones silenciosas, y la respuesta final no las informó. En una segunda fase probé el cambio con 10 preguntas nuevas, reservadas para validar: solo aprobó 4, y además provocó regresiones en las 40 originales, donde V3 bajó de 23 a 20.

Dejé el comportamiento conservador. Prefiero una negativa que resta exactitud a una cifra inventada.

## Lo que descarté

Hubo cambios que mejoraban una métrica y empeoraban otra.

**Compartir el prefijo en caché.** El generador reutiliza un bloque fijo de unos 6600 tokens (reglas, esquema y glosario) que el servidor guarda ya procesado. El enrutador y el redactor lo desalojan entre preguntas, porque usan otras instrucciones. Anteponer ese bloque también a ambos redujo la latencia de extremo a extremo un 38 %. A cambio, 13 casos que el enrutador rechazaba dejaron de rechazarse, la exactitud estricta cayó de 21 a 18 y el redactor empezó a devolver código SQL en lugar de prosa. Preferí conservar la seguridad.

**Otras formas de buscar en la normativa.** Adopté la búsqueda por similitud semántica con `BAAI/bge-m3`. Combinarla con la búsqueda clásica por palabras (BM25) bajó el acierto en la primera posición de 0,68 a 0,48, y un *re-ranker* mejoró solo una pregunta de 25 a cambio de 0,8 s de CPU. No adopté ninguno de los dos.

## Si construyes algo parecido

Lo que me llevo, con el límite de una sola corrida:

- **Empieza por el contexto.** El glosario de columnas fue la pieza que más subió la exactitud, y no requiere nada sofisticado.
- **Un verificador en código atrapa lo que el modelo no ve.** Las 6 preguntas que ganó V3 vienen de una regla escrita a mano sobre el árbol de la consulta, no de un segundo modelo. Es coherente con lo que muestran Huang et al. (2024): los modelos no se corrigen de forma fiable sin retroalimentación externa.
- **Mide las negativas y los errores por separado.** Una mejora de exactitud puede venir con más errores sin aviso, como pasó al agregar la búsqueda de valores.
- **Mide la seguridad junto con la velocidad.** El cambio de prefijo ahorraba un 38 % de latencia y rompía el rechazo del enrutador.

## Lo que no puedo afirmar

- **El tamaño.** Con 40 preguntas, cada una vale 2,5 %. Una diferencia de dos o tres preguntas puede no repetirse.
- **Una corrida, una máquina, un modelo.** No tengo varianza entre corridas ni comparación con otros modelos. La ablación muestra qué agrega cada componente a este modelo, y nada más.
- **Referencias propias.** Las redacté con apoyo de un asistente y no las validó un especialista en compras públicas.
- **Exactitud de ejecución.** Comparar resultados sobre una sola base puede aceptar una consulta equivocada (Zhong et al., 2020).
- **La regla de grano.** Se basa en nombres de columna. Una subconsulta sin deduplicar que renombre el monto no la detectaría, y tampoco comprueba que la clave de agrupación sea la correcta. Los cero falsos positivos valen para las 23 ejecuciones que medí, y no sé cuántos errores de grano se le escapan.
- **El resto de los errores.** Con el verificador activo, V3 todavía entrega 7 respuestas incorrectas sin aviso. No las desglosé por causa.
- **La redacción final.** El verificador revisa la consulta, no el texto que el redactor escribe a partir de las filas.
- **Una alternativa que no probé.** Mantuve el archivo como una sola tabla plana, tal como lo publica ChileCompra. Separarlo en órdenes y líneas evitaría el error de grano para las consultas a nivel de orden, aunque seguiría apareciendo al cruzar ambas tablas.
- **El costo del error.** Con c = 10, ninguna variante supera a no responder. Todavía no serviría donde un error cuesta diez aciertos.

## Referencias

- Huang, J. et al. (2024). *Large Language Models Cannot Self-Correct Reasoning Yet.* ICLR. https://arxiv.org/abs/2310.01798
- Lee, G., Chay, W., Cho, S. y Choi, E. (2024). *TrustSQL: Benchmarking Text-to-SQL Reliability with Penalty-Based Scoring.* arXiv. https://arxiv.org/abs/2403.15879
- Zhong, R., Yu, T. y Klein, D. (2020). *Semantic Evaluation for Text-to-SQL with Distilled Test Suites.* EMNLP. https://aclanthology.org/2020.emnlp-main.29

---

**Abstract.** This note measures how much of the reliability of a local text-to-SQL analyst over real Chilean public procurement data comes from context and deterministic external verification rather than from the model. With the same 14-billion-parameter model, strict execution accuracy on 40 questions rises from 2/40 (schema only) to 21/40 (column glossary, value lookup and a code verifier with retries). A grain rule run in shadow mode flagged 23 query executions, all of them wrong. Still, 10 questions remain unanswered. Relaxing those declines reached 23/40 but fabricated SQL on unanswerable control questions, so it was dropped. One run, 40 questions, references drafted with an assistant and not validated by a domain expert.
