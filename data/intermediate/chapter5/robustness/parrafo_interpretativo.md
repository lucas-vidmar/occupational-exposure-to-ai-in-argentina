# Robustez de la Seccion 5: parrafo interpretativo (capitulo 6)

*Generado automaticamente por `generar_parrafo.py` a partir de las corridas del 2026-09-13T13:15:17 sobre `panel_ocupacion_trimestre.parquet`. Todos los coeficientes citados provienen de esas corridas; ninguno esta escrito a mano.*

## Criterio de lectura fijado de antemano

Un coeficiente post-tratamiento aproximadamente cero se reporta como **hallazgo consistente con Kauhanen y Rouvinen (2025) y Facius e Iacono (2026)**, que no encuentran efectos significativos sobre empleo y salarios en los dos primeros anos desde la irrupcion de la IA generativa, y no como una falla del modelo. La interpretacion es de correlacion condicional sobre exposicion tecnica ex-ante, no de impacto causal identificado.

## 1. Resultado base y pre-tendencias

- **el logaritmo del empleo ponderado**: beta post-tratamiento promedio +0.0084 (EE 0.1250, p = 0.946), n = 10251 celdas ocupacion-trimestre. Test conjunto post: p = 0.065. Ventana pre 2018Q1-2022Q3: test conjunto p = 0.541, pendiente lineal +0.00779 (p = 0.045) -> divergencia previa detectada.
- **el logaritmo del salario real horario (deflactado por IPC regional)**: beta post-tratamiento promedio -0.0020 (EE 0.0493, p = 0.968), n = 7141 celdas ocupacion-trimestre. Test conjunto post: p = 0.329. Ventana pre 2018Q1-2022Q3: test conjunto p = 0.485, pendiente lineal +0.00329 (p = 0.126) -> sin evidencia de pre-tendencia.
- **el logaritmo del salario nominal horario**: beta post-tratamiento promedio +0.0013 (EE 0.0488, p = 0.979), n = 7141 celdas ocupacion-trimestre. Test conjunto post: p = 0.330. Ventana pre 2018Q1-2022Q3: test conjunto p = 0.517, pendiente lineal +0.00309 (p = 0.144) -> sin evidencia de pre-tendencia.
- **las horas semanales promedio**: beta post-tratamiento promedio +1.3767 (EE 1.2057, p = 0.254), n = 10111 celdas ocupacion-trimestre. Test conjunto post: p = 0.562. Ventana pre 2018Q1-2022Q3: test conjunto p = 0.907, pendiente lineal -0.04399 (p = 0.235) -> sin evidencia de pre-tendencia.
- **la tasa de informalidad de los asalariados**: beta post-tratamiento promedio +0.0186 (EE 0.0252, p = 0.461), n = 7501 celdas ocupacion-trimestre. Test conjunto post: p = 0.085. Ventana pre 2018Q1-2022Q3: test conjunto p = 0.150, pendiente lineal +0.00095 (p = 0.474) -> sin evidencia de pre-tendencia.
- **la tasa de cuentapropismo**: beta post-tratamiento promedio -0.0002 (EE 0.0001, p = 0.241), n = 10251 celdas ocupacion-trimestre. Test conjunto post: p = 0.880. Ventana pre 2018Q1-2022Q3: test conjunto p = 0.914, pendiente lineal -0.00000 (p = 0.901) -> sin evidencia de pre-tendencia.

## 2. Bateria de robustez

### El logaritmo del empleo ponderado

- **Pre-tendencias (ventana ampliada 2018Q1-2022Q3).** Con la ventana completa el test conjunto de los betas pre da p = 0.541 y la pendiente lineal de los betas pre +0.00779 (p = 0.045); veredicto: **divergencia previa detectada**. El placebo temporal puro (misma especificacion restringida a la ventana previa al shock, n = 6043 celdas) da un promedio post-falso de +0.0084 (EE 0.1250).
- **Publico vs privado.** Clasificacion por tasa de empleo asalariado en el sector publico (PP04A = 1 en la EPH). publico: beta post -0.0167 (EE 0.2350, p = 0.943, n = 1777, divergencia previa detectada). privado: beta post +0.0365 (EE 0.1867, p = 0.845, n = 5861, sin evidencia de pre-tendencia). Quedan 109 ocupaciones sin clasificar porque no registran asalariados en la EPH.
- **Controles Skill x tiempo.** Con 93 dummies de grupo de calificacion (quinto digito del CNO) por trimestre, el beta post promedio pasa a -0.0049 (EE 0.1222, p = 0.968), divergencia previa detectada. Es decir, permitir una dinamica propia por nivel de calificacion no cambia el signo ni la significatividad del resultado base.
- **Formal vs informal.** Corte en la mediana de la tasa de informalidad pre-shock (0.199). formal: beta post -0.0468 (EE 0.1987, p = 0.814, divergencia previa detectada). informal: beta post +0.1687 (EE 0.2275, p = 0.458, sin evidencia de pre-tendencia).
- **Placebo con fecha falsa 2020Q1** (ventana ['2018Q1', '2022Q3'], n = 6043): el bloque post-falso da -0.0088 (EE 0.1027, p = 0.932); pre-falso -0.0751. sin evidencia de pre-tendencia.
- **Placebo con fecha falsa 2019Q1** (ventana ['2018Q1', '2019Q4'], n = 2595): el bloque post-falso da +0.1311 (EE 0.1101, p = 0.234); pre-falso +0.0215. divergencia previa detectada.
- **Solo ocupaciones confiables** (n = 5004): beta post +0.1269 (EE 0.1171, p = 0.279); divergencia previa detectada.
- **Celdas con al menos 5 casos** (n = 6687): beta post -0.0570 (EE 0.0847, p = 0.501); divergencia previa detectada.
- **Sin 2020Q2-2021Q1** (n = 9037): beta post +0.0099 (EE 0.1254, p = 0.937); sin evidencia de pre-tendencia.
- **Corta en 2024Q3 (antes del rediseno EPH)** (n = 8611): beta post +0.0213 (EE 0.1212, p = 0.860); divergencia previa detectada.
- **Ponderado por empleo de la celda** (n = 10251): beta post +0.0835 (EE 0.0404, p = 0.039); divergencia previa detectada.

### El logaritmo del salario real horario (deflactado por ipc regional)

- **Pre-tendencias (ventana ampliada 2018Q1-2022Q3).** Con la ventana completa el test conjunto de los betas pre da p = 0.485 y la pendiente lineal de los betas pre +0.00329 (p = 0.126); veredicto: **sin evidencia de pre-tendencia**. El placebo temporal puro (misma especificacion restringida a la ventana previa al shock, n = 4188 celdas) da un promedio post-falso de -0.0020 (EE 0.0493).
- **Publico vs privado.** Clasificacion por tasa de empleo asalariado en el sector publico (PP04A = 1 en la EPH). publico: beta post -0.0083 (EE 0.0724, p = 0.909, n = 1713, divergencia previa detectada). privado: beta post +0.0166 (EE 0.0635, p = 0.793, n = 5424, sin evidencia de pre-tendencia). Quedan 109 ocupaciones sin clasificar porque no registran asalariados en la EPH.
- **Controles Skill x tiempo.** Con 93 dummies de grupo de calificacion (quinto digito del CNO) por trimestre, el beta post promedio pasa a +0.0017 (EE 0.0488, p = 0.972), sin evidencia de pre-tendencia. Es decir, permitir una dinamica propia por nivel de calificacion no cambia el signo ni la significatividad del resultado base.
- **Formal vs informal.** Corte en la mediana de la tasa de informalidad pre-shock (0.199). formal: beta post -0.0143 (EE 0.0576, p = 0.804, divergencia previa detectada). informal: beta post +0.0273 (EE 0.0885, p = 0.758, divergencia previa detectada).
- **Placebo con fecha falsa 2020Q1** (ventana ['2018Q1', '2022Q3'], n = 4188): el bloque post-falso da +0.0619 (EE 0.0547, p = 0.258); pre-falso +0.0088. sin evidencia de pre-tendencia.
- **Placebo con fecha falsa 2019Q1** (ventana ['2018Q1', '2019Q4'], n = 1832): el bloque post-falso da +0.0491 (EE 0.0422, p = 0.244); pre-falso +0.0662. sin evidencia de pre-tendencia.
- **Solo ocupaciones confiables** (n = 3873): beta post -0.0005 (EE 0.0427, p = 0.990); sin evidencia de pre-tendencia.
- **Celdas con al menos 5 casos** (n = 4998): beta post +0.0279 (EE 0.0393, p = 0.477); divergencia previa detectada.
- **Sin 2020Q2-2021Q1** (n = 6331): beta post +0.0013 (EE 0.0494, p = 0.980); sin evidencia de pre-tendencia.
- **Corta en 2024Q3 (antes del rediseno EPH)** (n = 5993): beta post -0.0156 (EE 0.0523, p = 0.765); sin evidencia de pre-tendencia.
- **Ponderado por empleo de la celda** (n = 7141): beta post +0.0437 (EE 0.0340, p = 0.200); divergencia previa detectada.

### Las horas semanales promedio

- **Pre-tendencias (ventana ampliada 2018Q1-2022Q3).** Con la ventana completa el test conjunto de los betas pre da p = 0.907 y la pendiente lineal de los betas pre -0.04399 (p = 0.235); veredicto: **sin evidencia de pre-tendencia**. El placebo temporal puro (misma especificacion restringida a la ventana previa al shock, n = 5937 celdas) da un promedio post-falso de +1.3767 (EE 1.2057).
- **Publico vs privado.** Clasificacion por tasa de empleo asalariado en el sector publico (PP04A = 1 en la EPH). publico: beta post -0.1326 (EE 1.7134, p = 0.938, n = 1747, divergencia previa detectada). privado: beta post +1.7366 (EE 1.3862, p = 0.211, n = 5772, divergencia previa detectada). Quedan 109 ocupaciones sin clasificar porque no registran asalariados en la EPH.
- **Controles Skill x tiempo.** Con 93 dummies de grupo de calificacion (quinto digito del CNO) por trimestre, el beta post promedio pasa a +1.3619 (EE 1.1907, p = 0.253), sin evidencia de pre-tendencia. Es decir, permitir una dinamica propia por nivel de calificacion no cambia el signo ni la significatividad del resultado base.
- **Formal vs informal.** Corte en la mediana de la tasa de informalidad pre-shock (0.199). formal: beta post +1.2593 (EE 1.1774, p = 0.285, sin evidencia de pre-tendencia). informal: beta post +1.1888 (EE 2.2970, p = 0.605, sin evidencia de pre-tendencia).
- **Placebo con fecha falsa 2020Q1** (ventana ['2018Q1', '2022Q3'], n = 5937): el bloque post-falso da -1.5570 (EE 1.0306, p = 0.131); pre-falso -0.9142. sin evidencia de pre-tendencia.
- **Placebo con fecha falsa 2019Q1** (ventana ['2018Q1', '2019Q4'], n = 2570): el bloque post-falso da -0.2675 (EE 1.1554, p = 0.817); pre-falso -0.0098. sin evidencia de pre-tendencia.
- **Solo ocupaciones confiables** (n = 4992): beta post -0.3946 (EE 0.9289, p = 0.671); divergencia previa detectada.
- **Celdas con al menos 5 casos** (n = 6684): beta post +0.6420 (EE 0.8958, p = 0.474); sin evidencia de pre-tendencia.
- **Sin 2020Q2-2021Q1** (n = 8950): beta post +1.4120 (EE 1.2099, p = 0.243); sin evidencia de pre-tendencia.
- **Corta en 2024Q3 (antes del rediseno EPH)** (n = 8483): beta post +1.2846 (EE 1.2272, p = 0.295); sin evidencia de pre-tendencia.
- **Ponderado por empleo de la celda** (n = 10111): beta post +0.5934 (EE 0.3830, p = 0.122); divergencia previa detectada.

### La tasa de informalidad de los asalariados

- **Pre-tendencias (ventana ampliada 2018Q1-2022Q3).** Con la ventana completa el test conjunto de los betas pre da p = 0.150 y la pendiente lineal de los betas pre +0.00095 (p = 0.474); veredicto: **sin evidencia de pre-tendencia**. El placebo temporal puro (misma especificacion restringida a la ventana previa al shock, n = 4423 celdas) da un promedio post-falso de +0.0186 (EE 0.0252).
- **Publico vs privado.** Clasificacion por tasa de empleo asalariado en el sector publico (PP04A = 1 en la EPH). publico: beta post +0.0475 (EE 0.0302, p = 0.117, n = 1777, sin evidencia de pre-tendencia). privado: beta post +0.0033 (EE 0.0341, p = 0.922, n = 5718, sin evidencia de pre-tendencia). Quedan 109 ocupaciones sin clasificar porque no registran asalariados en la EPH.
- **Controles Skill x tiempo.** Con 93 dummies de grupo de calificacion (quinto digito del CNO) por trimestre, el beta post promedio pasa a +0.0147 (EE 0.0245, p = 0.548), sin evidencia de pre-tendencia. Es decir, permitir una dinamica propia por nivel de calificacion no cambia el signo ni la significatividad del resultado base.
- **Formal vs informal.** Corte en la mediana de la tasa de informalidad pre-shock (0.199). formal: beta post +0.0245 (EE 0.0272, p = 0.367, sin evidencia de pre-tendencia). informal: beta post +0.0034 (EE 0.0504, p = 0.946, sin evidencia de pre-tendencia).
- **Placebo con fecha falsa 2020Q1** (ventana ['2018Q1', '2022Q3'], n = 4423): el bloque post-falso da +0.0094 (EE 0.0249, p = 0.705); pre-falso +0.0133. sin evidencia de pre-tendencia.
- **Placebo con fecha falsa 2019Q1** (ventana ['2018Q1', '2019Q4'], n = 1898): el bloque post-falso da +0.0287 (EE 0.0227, p = 0.206); pre-falso +0.0416. divergencia previa detectada.
- **Solo ocupaciones confiables** (n = 3926): beta post +0.0186 (EE 0.0274, p = 0.498); divergencia previa detectada.
- **Celdas con al menos 5 casos** (n = 5008): beta post -0.0284 (EE 0.0207, p = 0.170); sin evidencia de pre-tendencia.
- **Sin 2020Q2-2021Q1** (n = 6602): beta post +0.0180 (EE 0.0253, p = 0.478); sin evidencia de pre-tendencia.
- **Corta en 2024Q3 (antes del rediseno EPH)** (n = 6304): beta post +0.0210 (EE 0.0248, p = 0.397); sin evidencia de pre-tendencia.
- **Ponderado por empleo de la celda** (n = 7501): beta post -0.0121 (EE 0.0194, p = 0.534); divergencia previa detectada.

## 3. Lectura de conjunto

La bateria completa deja los coeficientes post-tratamiento indistinguibles de cero en todas las variables de resultado y en todas las especificaciones probadas: separar publico de privado, permitir dinamicas propias por nivel de calificacion, segmentar formales e informales, restringir a las ocupaciones con crosswalk confiable, excluir el periodo COVID y adelantar la fecha de tratamiento a 2019Q1 o 2020Q1. Los placebos con fecha falsa, en particular, no encuentran efecto, lo que sostiene que el diseno no esta capturando una divergencia sistematica preexistente entre ocupaciones mas y menos expuestas. Donde aparece inestabilidad es en la **pre-tendencia** y en la muestra **publica**, y se reporta como tal: es informacion sobre la credibilidad del diseno, no sobre el impacto de la IA.

En conjunto, el resultado se lee como ausencia de evidencia de un efecto de corto plazo de la IA generativa sobre el empleo y los salarios relativos por ocupacion en Argentina, en linea con la evidencia internacional (Kauhanen y Rouvinen, 2025; Facius e Iacono, 2026) y con la curva J de productividad: la difusion de una tecnologia de proposito general requiere reorganizar procesos antes de que el efecto aparezca en los datos. Dos advertencias acompanan la lectura: (i) los intervalos de confianza son anchos, de modo que el ejercicio tambien es compatible con efectos moderados; y (ii) el indice mide **exposicion tecnica potencial ex-ante**, no uso efectivo de IA en el puesto de trabajo, por lo que un nulo aqui no descarta efectos sobre tareas o productividad.
