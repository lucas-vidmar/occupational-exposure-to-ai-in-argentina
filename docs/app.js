/* ==========================================================================
   Occupational Exposure to AI in Argentina — Interactive Web Companion
   Pure vanilla JS + responsive SVG visualizers (zero external dependencies)
   ========================================================================== */

(() => {
  "use strict";

  // ---------- i18n Dictionary ----------
  const I18N = {
    en: {
      page_title: "Occupational Exposure to Artificial Intelligence in Argentina — Interactive Brief",
      brand: "Argentina AI Exposure · 2026",
      nav_overview: "Overview",
      nav_method: "Method",
      nav_cross: "Cross-Country",
      nav_occ: "Occupations",
      nav_es: "Event Study",
      nav_rob: "Robustness",
      nav_conc: "Conclusions",
      nav_pdf: "Full PDF",
      theme_dark: "dark",
      theme_light: "light",
      eyebrow: "Interactive Research Brief · Working Paper 2026",
      hero_title: "Occupational Exposure to Artificial Intelligence in Argentina",
      hero_subtitle: "An extension of Pizzinelli et al. (2023) with time series",
      hero_inst: "Universidad Argentina de la Empresa (UADE), 2026",
      hero_lead:
        "Using a probabilistic crosswalk across 443 validated occupations and a 39-quarter panel (2016–2025), we measure Argentina's occupational exposure to generative AI and test whether more exposed jobs diverged after ChatGPT launched in late 2022. Argentina sits between the United States and Brazil in exposure, with no statistically detectable labor-market shift three years on.",
      cta_pdf: "Read Full Paper (English PDF)",
      cta_repo: "Replication Code & Data",
      stat1_label: "of 2022 employment below p40 and above p80 of C-AIOE",
      stat1_sub: "Between the US and Brazil",
      stat2_label: "Validated CNO-2001 occupations mapped probabilistically to ISCO-08",
      stat2_sub: "96.1% of 2022 EPH employment",
      stat3_unit: "quarters",
      stat3_label: "Occupation panel (2016 Q2–2025 Q4) across 6 labor margins",
      stat3_sub: "436 occupations · 13,574 cells",
      stat4_label: "Significant post-2022 Q4 effects after multiplicity correction",
      stat4_sub: "Rules out employment shifts >22.8%",

      sec1_kicker: "01 · Measurement & Crosswalk",
      sec1_title: "Translating international AI indexes to Argentina's labor market",
      sec1_p1:
        "International AI exposure scores, <strong>AIOE</strong> (Felten et al., 2021) and its complementarity-adjusted extension <strong>C-AIOE</strong> (Pizzinelli et al., 2023), are defined on <strong>ISCO-08</strong> occupations. Argentina's Permanent Household Survey (EPH, INDEC) classifies jobs using the national <strong>CNO-2001</strong> taxonomy, where a single national code routinely spans multiple international occupations.",
      sec1_p2:
        "Instead of forcing a deterministic 1-to-1 lookup, we use the two 2015 EPH waves (Q1 + Q2) that recorded both classifications for the same workers to estimate a <strong>probabilistic crosswalk</strong> over 443 validated CNO-2001 codes. For cross-country comparisons, 2022 Argentine employment is allocated fractionally into ISCO-08 cells. For the quarterly panel, scores stay at the CNO level so wages, hours, informality, and self-employment remain directly observed, and attenuation from within-code variance is quantified explicitly.",
      pipe1_title: "Dual-Coded 2015 Microdata",
      pipe1_desc:
        "EPH 2015 Q1 & Q2 observe CNO-2001 and ISCO-08 simultaneously, giving empirical transition probabilities across 443 validated codes.",
      pipe2_title: "From Raw AIOE to C-AIOE",
      pipe2_desc:
        "Pizzinelli et al.'s complementarity index (θ) discounts raw technical exposure where social interaction, responsibility, or physical context favors human oversight.",
      pipe3_title: "Cross-Section + Time Series",
      pipe3_desc:
        "Fractional allocation onto 2022 EPH enables apples-to-apples international curves, while a 2016–2025 panel tests for post-ChatGPT divergence.",

      sec2_kicker: "02 · Cross-Country Distribution",
      sec2_title: "Between the United States and Brazil, with mass in both tails",
      sec2_p1:
        "In 2022, <strong>42.8%</strong> of Argentine employment lies below the 40th percentile of C-AIOE and <strong>25.4%</strong> above the 80th. Argentina sits in an intermediate position: more low-exposure employment than the United States (38.5%) and the United Kingdom (36.0%), yet less than Brazil (44.1%), South Africa (45.2%), and India (72.1%). At the upper tail, Argentina surpasses Brazil (22.8%), Colombia (18.4%), and the US (22.5%), behind only the UK (28.4%).",
      sec2_p2:
        "Toggle between <strong>C-AIOE</strong> and <strong>AIOE</strong> below to see how adjusting for complementarity compresses the lower-tail gap across countries while widening Argentina's upper tail relative to the US.",
      idx_caioe: "C-AIOE (Adjusted)",
      idx_aioe: "AIOE (Raw technical)",
      cc_reliable: "Show reliable-only band (2022)",
      view_chart: "Chart",
      view_table: "Table",
      th_country: "Country",
      th_year: "Year",
      cc_footnote:
        "Methodological note: Percentiles are computed over the 583 ISCO-08 rows with scores in Pizzinelli et al. (2023) (excluding armed forces). Argentine 2022 employment (EPH Q2) is allocated fractionally using estimated crosswalk probabilities. India is classified at 3 digits. Restricting Argentina to reliable codes (88.6% coverage in 2022) shifts C-AIOE from 42.8%/25.4% to 42.2%/26.3%.",
      cc_xaxis: "Occupational exposure percentile (ISCO-08 reference universe)",
      cc_yaxis: "Cumulative share of employment",
      cc_uniform: "Uniform distribution",
      cc_c1_k: "Argentina below p40",
      cc_c2_k: "Argentina above p80",
      cc_c3_k: "US vs. Brazil benchmark",

      sec3_kicker: "03 · Argentine Occupations & Complementarity",
      sec3_title: "Complementarity flattens the skill and informality gradients",
      sec3_p1:
        "Under raw technical exposure (<strong>AIOE</strong>), professional occupations score 0.93 points higher than unskilled jobs (6.49 vs. 5.56), and wage-earner informality drops steeply from 52.1% below p40 to 16.8% above p80. Yet high-skill occupations also exhibit higher complementarity (θ = 0.626 vs. 0.491). Once complementarity is discounted, <strong>C-AIOE</strong> completely flattens the skill slope (4.44 to 4.54, gap −0.10) and narrows the informality gap to 39.6% vs. 33.1%.",
      sec3_p2:
        "Search any of the <strong>443 validated Argentine CNO-2001 occupations</strong> below to inspect its exposure, complementarity, and probabilistic mapping into ISCO-08.",
      occ_tab_explorer: "Explore 443 Occupations",
      occ_tab_gradients: "Skill Gradient & Informality",
      occ_header_meta: "EPH 2015 Q1+Q2 crosswalk · 2022 Q2 employment weights",
      occ_search_ph: "Search Argentine occupation or CNO code...",
      skill_all: "All levels",
      skill_1: "Professional",
      skill_2: "Technical",
      skill_3: "Operative",
      skill_4: "Unskilled",
      sort_emp: "Sort: 2022 Employment",
      sort_caioe_desc: "Sort: Highest C-AIOE",
      sort_caioe_asc: "Sort: Lowest C-AIOE",
      sort_aioe_desc: "Sort: Highest AIOE",
      sort_theta_desc: "Sort: Highest Complementarity (θ)",
      occ_rel_only: "Reliable only",
      occ_click_hint: "Click any row to inspect crosswalk",
      occ_count_suffix: "occupations",
      occ_emp22: "2022 employment",
      occ_sample15: "2015 sample",
      occ_reliable_yes: "Reliable (n≥10, ret≥80%)",
      occ_reliable_no: "Low-sample code",
      occ_cw_title: "CNO-2001 to ISCO-08 mapping",
      occ_cw_sub: "destinations in 2015 dual-coded EPH (showing top matches)",
      occ_no_results: "No occupations match your filter.",
      grad_title: "Exposure by Occupational Skill Level (2022)",
      grad_desc:
        "Employment-weighted means across CNO-2001 5th-digit skill levels. Background bubbles show individual occupations sized by 2022 employment.",
      grad_both: "Compare AIOE vs C-AIOE",
      grad_gap: "Prof. vs. Unskilled gap",
      inf_title: "Wage-Earner Informality by Exposure Band (2022)",
      inf_desc:
        "Share of unregistered wage earners (no pension contributions, PP07H) across low (<p40), middle (p40–p80), and high (>p80) exposure bands.",
      inf_low: "Low (< p40)",
      inf_mid: "Middle (p40–p80)",
      inf_high: "High (> p80)",
      occ_footnote:
        "Source: Own elaboration from EPH 2015 Q1+Q2 and 2022 Q2 (INDEC) and Pizzinelli et al. (2023). CNO-2001 descriptions and ISCO-08 group labels are translated from the official INDEC and ILO taxonomies.",

      sec4_kicker: "04 · Quarterly Event Study (2016–2025)",
      sec4_title: "No statistically detectable shift three years after ChatGPT",
      sec4_p1:
        "To test whether more exposed occupations diverged after generative AI went mainstream in <strong>2022 Q4</strong>, we estimate a quarterly event study over 436 occupations (2016 Q2–2025 Q4, normalized to 2022 Q3). None of the six post-shock averages differs statistically from zero at the 5% level, and none of the 78 individual post-shock quarterly coefficients is significant.",
      sec4_p2:
        "Select any labor market outcome below to inspect its quarterly trajectory, pre-trend diagnostics, and the <strong>Minimum Detectable Effect (MDE)</strong> between the 40th and 80th percentiles (raw and corrected for crosswalk attenuation).",
      es_th_var: "Outcome Variable",
      es_th_se: "SE",
      es_th_mde: "MDE p40–p80 (corr.)",
      es_th_pre: "Pre-trend",
      es_pre_ok: "No pre-trend",
      es_pre_warn: "Pre-trend detected",
      es_kpi_post: "Post-shock mean (β)",
      es_kpi_p: "Significance",
      es_kpi_pre: "Pre-trend slope",
      es_kpi_mde: "MDE p40–p80 (corr.)",
      es_chatgpt: "ChatGPT release (2022 Q4, k = 0)",
      es_base: "Base quarter (2022 Q3, k = −1)",
      es_xaxis: "Calendar quarter & event time (k)",
      es_yaxis: "Coefficient β_k (per C-AIOE point)",
      es_footnote:
        "Note: β_post is the average of the 13 post-shock quarterly coefficients (2022 Q4–2025 Q4) per C-AIOE point, with standard errors clustered by occupation. Wage series cover 2017 Q1–2025 Q4 (8,744 cells, 316 occupations). MDE (80% power, two-sided 5%) compares p80 vs. p40; values in parentheses correct for measurement-error attenuation from CNO-2001 aggregation.",

      sec5_kicker: "05 · Robustness & Multiple Testing",
      sec5_title: "152 specifications, zero surviving effects",
      sec5_p1:
        "The null result holds across alternative time windows (including cutting before INDEC's 2023 Q4 questionnaire expansion and 2024 Q4 sample redesign), placebo dates (2019 Q1, 2020 Q1), pandemic exclusions, skill-by-time and routine-intensity controls, public vs. private splits, and 19 demographic and regional subgroups. Across the full family of <strong>152 robustness tests</strong>, only one has a raw <em>p</em>-value below 0.05, and it disappears under Romano-Wolf, Benjamini-Hochberg, and Bonferroni corrections.",
      rob_chart_title: "Ordered p-values across 152 robustness specifications",
      rob_badge: "0 / 152 significant after correction",
      rob_xaxis: "Specifications ranked by raw p-value (1 to 152)",
      rob_yaxis: "p-value",
      rob_raw: "Raw p-value",
      rob_footnote:
        "Hover anywhere along the curve to inspect each specification. The single test with raw p < 0.05 (public-sector informality, 2018 Q1–2025 Q4, p = 0.049) adjusts to 0.769 (Romano-Wolf), 0.984 (Benjamini-Hochberg), and 1.000 (Bonferroni).",
      rob_c1_k: "Raw p < 0.05",
      rob_c1_v: "1 / 152",
      rob_c1_s: "Public-sector informality (p = 0.049)",
      rob_c2_k: "After Romano-Wolf / BH",
      rob_c2_v: "0 / 152",
      rob_c2_s: "Rank #1 adjusts to p = 0.769 (RW)",
      rob_c3_k: "Subgroup heterogeneity",
      rob_c3_v: "19 strata · 0 sig.",
      rob_c3_s: "Region, education, sex, age & sector",

      sec6_kicker: "06 · Conclusions & Economic Reading",
      sec6_title: "High technical exposure without an early aggregate shock",
      sec6_p1:
        "Having 25.4% of employment above p80 of C-AIOE without a detectable aggregate labor shift three years after late 2022 can be explained by four economic mechanisms:",
      m1_title: "The Productivity J-Curve",
      m1_desc:
        "General-purpose technologies require complementary intangible investments (workflow redesign, software integration, training) before reshaping aggregate employment, even if short-term freelance platforms adjust faster.",
      m2_title: "Technical vs. Economic Feasibility (I vs. I*)",
      m2_desc:
        "Technical exposure marks what AI could assist, not what is profitable to adopt. Low dollar wages, financing constraints, and high informality keep Argentina's economic adoption threshold well below US-based technical potential.",
      m3_title: "Within-Job Adjustment",
      m3_desc:
        "Early AI adoption often reorganizes tasks inside existing occupations, combining assistance in drafting or coding with new oversight and verification tasks instead of eliminating whole positions.",
      m4_title: "Consistent with Nordic Register Studies",
      m4_desc:
        "Administrative register studies in Finland, Norway, and Denmark likewise find null or tiny aggregate employment and wage shifts in the first 2–3 years post-ChatGPT. Our EPH design rules out large shocks (>22.8% employment, >8.0% real wage) while remaining compatible with smaller, gradual adjustments.",
      scope_title: "Scope and interpretation note",
      scope_text:
        "AIOE and C-AIOE measure ex-ante technical exposure derived from US occupational tasks, not realized AI adoption or a forecast of job destruction. Likewise, a null event-study result is not proof that AI has zero effect on Argentine labor markets; it establishes the minimum relative effect size the design rules out over 2022 Q4–2025 Q4.",
      cta_card_title: "Read the complete working paper",
      cta_card_desc:
        "The full working paper is available in both English and Spanish, including the complete theoretical framework, crosswalk validation, bootstrap uncertainty intervals, subgroup heterogeneity across 19 strata, and policy recommendations.",
      cta_pdf_btn: "Download English PDF",
      cta_pdf_alt: "Also available in Spanish (PDF) ↗",
      cta_gh_btn: "GitHub Repository",
      copy_bib: "Copy citation",
      copied_bib: "Copied!",
      footer_text:
        "Lucas Tomas Vidmar & Tomas Donato D'Acciavo (2026) · Code & derived data under MIT License · Microdata: EPH (INDEC) · Indexes: Pizzinelli et al. (2023, IMF WP/23/216)."
    },

    es: {
      page_title: "Exposicion ocupacional a la inteligencia artificial en Argentina — Resumen Interactivo",
      brand: "Exposicion IA Argentina · 2026",
      nav_overview: "Resumen",
      nav_method: "Metodologia",
      nav_cross: "Comparacion",
      nav_occ: "Ocupaciones",
      nav_es: "Estudio de eventos",
      nav_rob: "Robustez",
      nav_conc: "Conclusiones",
      nav_pdf: "PDF completo",
      theme_dark: "oscuro",
      theme_light: "claro",
      eyebrow: "Resumen Interactivo · Documento de Trabajo 2026",
      hero_title: "Exposicion ocupacional a la inteligencia artificial en Argentina",
      hero_subtitle: "Una extension de Pizzinelli et al. (2023) con series temporales",
      hero_inst: "Universidad Argentina de la Empresa (UADE), 2026",
      hero_lead:
        "Con un crosswalk probabilistico sobre 443 ocupaciones validadas y un panel de 39 trimestres (2016–2025), medimos la exposicion ocupacional argentina a la IA generativa y evaluamos si los puestos mas expuestos evolucionaron distinto tras el lanzamiento de ChatGPT a fines de 2022. Argentina se ubica entre Estados Unidos y Brasil en exposicion, sin cambios laborales estadisticamente detectables a tres anos.",
      cta_pdf: "Leer paper completo (PDF en espanol)",
      cta_repo: "Codigo y datos de replicacion",
      stat1_label: "del empleo 2022 debajo del p40 y sobre el p80 del C-AIOE",
      stat1_sub: "Entre Estados Unidos y Brasil",
      stat2_label: "Codigos CNO-2001 validados mapeados probabilisticamente a CIUO-08",
      stat2_sub: "96,1 % del empleo EPH 2022",
      stat3_unit: "trimestres",
      stat3_label: "Panel de ocupaciones (2016 T2–2025 T4) en 6 margenes laborales",
      stat3_sub: "436 ocupaciones · 13.574 celdas",
      stat4_label: "Efectos significativos post-2022 T4 tras correccion por multiplicidad",
      stat4_sub: "Descarta cambios en empleo >22,8 %",

      sec1_kicker: "01 · Medicion y Crosswalk",
      sec1_title: "Traducir los indices internacionales de IA al mercado de trabajo argentino",
      sec1_p1:
        "Los puntajes internacionales de exposicion a la IA, <strong>AIOE</strong> (Felten et al., 2021) y su version ajustada por complementariedad <strong>C-AIOE</strong> (Pizzinelli et al., 2023), estan definidos sobre la <strong>CIUO-08</strong>. La Encuesta Permanente de Hogares (EPH, INDEC) clasifica ocupaciones con el <strong>CNO-2001</strong>, donde un mismo codigo nacional agrupa trabajadores de distintas ocupaciones internacionales.",
      sec1_p2:
        "En vez de forzar una tabla deterministica 1 a 1, usamos las dos ondas de 2015 de la EPH (T1 + T2) con doble codificacion para estimar una <strong>correspondencia probabilistica</strong> sobre 443 codigos CNO-2001 validados. Para la comparacion internacional, el empleo argentino de 2022 se reparte fraccionalmente sobre celdas CIUO-08. En el panel trimestral se conserva la unidad CNO para observar directamente salarios, horas, informalidad y cuentapropismo, cuantificando la atenuacion por varianza interna.",
      pipe1_title: "Microdatos 2015 con doble codificacion",
      pipe1_desc:
        "Las ondas 2015 T1 y T2 registran CNO-2001 y CIUO-08 para las mismas personas, estimando probabilidades empiricas en 443 codigos validados.",
      pipe2_title: "Del AIOE bruto al C-AIOE",
      pipe2_desc:
        "El indice de complementariedad (θ) de Pizzinelli et al. descuenta la exposicion tecnica cuando la interaccion social, responsabilidad o contexto fisico favorecen la supervision humana.",
      pipe3_title: "Corte transversal + Serie temporal",
      pipe3_desc:
        "El reparto fraccional sobre EPH 2022 habilita curvas internacionales comparables, y el panel 2016–2025 evalua divergencias posteriores a ChatGPT.",

      sec2_kicker: "02 · Distribucion internacional",
      sec2_title: "Entre Estados Unidos y Brasil, con peso en ambas colas",
      sec2_p1:
        "En 2022, el <strong>42,8 %</strong> del empleo argentino se ubica debajo del percentil 40 del C-AIOE y el <strong>25,4 %</strong> sobre el percentil 80. Argentina ocupa una posicion intermedia: mayor empleo en baja exposicion que Estados Unidos (38,5 %) y Reino Unido (36,0 %), pero menor que Brasil (44,1 %), Sudafrica (45,2 %) e India (72,1 %). En la cola alta supera a Brasil (22,8 %), Colombia (18,4 %) y Estados Unidos (22,5 %), solo por detras del Reino Unido (28,4 %).",
      sec2_p2:
        "Alterna entre <strong>C-AIOE</strong> y <strong>AIOE</strong> abajo para ver como el ajuste por complementariedad comprime la brecha en el tramo bajo entre paises mientras amplia la cola alta argentina frente a Estados Unidos.",
      idx_caioe: "C-AIOE (Ajustado)",
      idx_aioe: "AIOE (Exposicion bruta)",
      cc_reliable: "Mostrar banda solo confiables (2022)",
      view_chart: "Grafico",
      view_table: "Tabla",
      th_country: "Pais",
      th_year: "Ano",
      cc_footnote:
        "Nota metodologica: Percentiles calculados sobre las 583 filas de la CIUO-08 con puntaje en Pizzinelli et al. (2023) (excluyendo militares). El empleo argentino 2022 (EPH T2) se reparte fraccionalmente segun las probabilidades estimadas del crosswalk. India esta clasificada a 3 digitos. Restringir a codigos confiables (88,6 % de cobertura en 2022) mueve el C-AIOE de 42,8 %/25,4 % a 42,2 %/26,3 %.",
      cc_xaxis: "Percentil de exposicion ocupacional (universo de referencia CIUO-08)",
      cc_yaxis: "Participacion acumulada del empleo",
      cc_uniform: "Reparto uniforme",
      cc_c1_k: "Argentina bajo p40",
      cc_c2_k: "Argentina sobre p80",
      cc_c3_k: "Referencia EE. UU. vs. Brasil",

      sec3_kicker: "03 · Ocupaciones argentinas y complementariedad",
      sec3_title: "La complementariedad aplana los gradientes de calificacion e informalidad",
      sec3_p1:
        "Bajo exposicion tecnica bruta (<strong>AIOE</strong>), las ocupaciones profesionales superan en 0,93 puntos a las no calificadas (6,49 frente a 5,56) y la informalidad asalariada cae de 52,1 % debajo del p40 a 16,8 % sobre el p80. Pero las ocupaciones calificadas tambien tienen mayor complementariedad (θ = 0,626 frente a 0,491). Al descontarla, el <strong>C-AIOE</strong> aplana por completo la pendiente por calificacion (4,44 a 4,54; brecha −0,10) y reduce la brecha de informalidad a 39,6 % vs. 33,1 %.",
      sec3_p2:
        "Busca cualquiera de las <strong>443 ocupaciones argentinas validadas (CNO-2001)</strong> para inspeccionar su exposicion, complementariedad y mapeo probabilistico a CIUO-08.",
      occ_tab_explorer: "Explorar 443 ocupaciones",
      occ_tab_gradients: "Gradiente de calificacion e informalidad",
      occ_header_meta: "Crosswalk EPH 2015 T1+T2 · Ponderacion empleo 2022 T2",
      occ_search_ph: "Buscar ocupacion argentina o codigo CNO...",
      skill_all: "Todas",
      skill_1: "Profesional",
      skill_2: "Tecnica",
      skill_3: "Operativa",
      skill_4: "No calificada",
      sort_emp: "Orden: Empleo 2022",
      sort_caioe_desc: "Orden: Mayor C-AIOE",
      sort_caioe_asc: "Orden: Menor C-AIOE",
      sort_aioe_desc: "Orden: Mayor AIOE",
      sort_theta_desc: "Orden: Mayor complementariedad (θ)",
      occ_rel_only: "Solo confiables",
      occ_click_hint: "Clic en una fila para ver crosswalk",
      occ_count_suffix: "ocupaciones",
      occ_emp22: "Empleo 2022",
      occ_sample15: "Muestra 2015",
      occ_reliable_yes: "Confiable (n≥10, ret≥80%)",
      occ_reliable_no: "Baja muestra",
      occ_cw_title: "Correspondencia CNO-2001 → CIUO-08",
      occ_cw_sub: "destinos en EPH 2015 con doble codificacion (principales)",
      occ_no_results: "Ninguna ocupacion coincide con el filtro.",
      grad_title: "Exposicion por nivel de calificacion ocupacional (2022)",
      grad_desc:
        "Medias ponderadas por empleo segun el 5.º digito del CNO-2001. Las burbujas de fondo muestran cada ocupacion escalada por su empleo en 2022.",
      grad_both: "Comparar AIOE vs C-AIOE",
      grad_gap: "Brecha Prof. vs. No calificada",
      inf_title: "Informalidad asalariada por tramo de exposicion (2022)",
      inf_desc:
        "Proporcion de asalariados sin descuento jubilatorio (PP07H) en los tramos bajo (<p40), medio (p40–p80) y alto (>p80) de exposicion.",
      inf_low: "Bajo (< p40)",
      inf_mid: "Medio (p40–p80)",
      inf_high: "Alto (> p80)",
      occ_footnote:
        "Fuente: Elaboracion propia sobre EPH 2015 T1+T2 y 2022 T2 (INDEC) y Pizzinelli et al. (2023). Las descripciones CNO-2001 y los grupos CIUO-08 siguen las taxonomias oficiales de INDEC y OIT.",

      sec4_kicker: "04 · Estudio de eventos trimestral (2016–2025)",
      sec4_title: "Sin cambios estadisticamente detectables a tres anos de ChatGPT",
      sec4_p1:
        "Para evaluar si las ocupaciones mas expuestas evolucionaron distinto tras la difusion de la IA generativa en <strong>2022 T4</strong>, estimamos un estudio de eventos trimestral sobre 436 ocupaciones (2016 T2–2025 T4, base 2022 T3). Ninguno de los seis promedios posteriores difiere estadisticamente de cero al 5 %, y ninguno de los 78 coeficientes trimestrales posteriores resulta significativo.",
      sec4_p2:
        "Selecciona cualquier variable laboral para explorar su trayectoria trimestral, el diagnostico de tendencia previa y el <strong>Efecto Minimo Detectable (MDE)</strong> entre los percentiles 40 y 80, bruto y corregido por atenuacion.",
      es_th_var: "Variable de resultado",
      es_th_se: "EE",
      es_th_mde: "MDE p40–p80 (corr.)",
      es_th_pre: "Tendencia previa",
      es_pre_ok: "Sin divergencia",
      es_pre_warn: "Divergencia previa",
      es_kpi_post: "Promedio post (β)",
      es_kpi_p: "Significancia",
      es_kpi_pre: "Pendiente previa",
      es_kpi_mde: "MDE p40–p80 (corr.)",
      es_chatgpt: "Lanzamiento ChatGPT (2022 T4, k = 0)",
      es_base: "Trimestre base (2022 T3, k = −1)",
      es_xaxis: "Trimestre calendario y tiempo relativo (k)",
      es_yaxis: "Coeficiente β_k (por punto de C-AIOE)",
      es_footnote:
        "Nota: β_post es el promedio de los 13 coeficientes trimestrales posteriores (2022 T4–2025 T4) por punto de C-AIOE, con errores estandar agrupados por ocupacion. Las series salariales cubren 2017 T1–2025 T4 (8.744 celdas, 316 ocupaciones). El MDE (potencia 80 %, bilateral al 5 %) compara p80 vs. p40; entre parentesis figura el valor corregido por atenuacion del enlace CNO-2001.",

      sec5_kicker: "05 · Robustez y pruebas multiples",
      sec5_title: "152 especificaciones, cero efectos que sobrevivan",
      sec5_p1:
        "El resultado nulo se mantiene en ventanas alternativas (incluyendo el corte previo al cambio de cuestionario de 2023 T4 y al rediseno muestral de 2024 T4), placebos (2019 T1, 2020 T1), exclusion de la pandemia, controles por calificacion e intensidad rutinaria, sector publico vs. privado y 19 subgrupos demograficos y regionales. Sobre la familia completa de <strong>152 pruebas de robustez</strong>, solo una obtiene un <em>p</em>-valor crudo menor a 0,05, y desaparece bajo Romano-Wolf, Benjamini-Hochberg y Bonferroni.",
      rob_chart_title: "Valores p ordenados en las 152 especificaciones de robustez",
      rob_badge: "0 / 152 significativos tras correccion",
      rob_xaxis: "Especificaciones ordenadas por valor p crudo (1 a 152)",
      rob_yaxis: "Valor p",
      rob_raw: "p crudo",
      rob_footnote:
        "Pasa el cursor sobre la curva para inspeccionar cada especificacion. El unico contraste con p crudo < 0,05 (informalidad en el sector publico, 2018 T1–2025 T4, p = 0,049) ajusta a 0,769 (Romano-Wolf), 0,984 (Benjamini-Hochberg) y 1,000 (Bonferroni).",
      rob_c1_k: "p crudo < 0,05",
      rob_c1_v: "1 / 152",
      rob_c1_s: "Informalidad sector publico (p = 0,049)",
      rob_c2_k: "Tras Romano-Wolf / BH",
      rob_c2_v: "0 / 152",
      rob_c2_s: "El rango #1 ajusta a p = 0,769 (RW)",
      rob_c3_k: "Heterogeneidad por subgrupos",
      rob_c3_v: "19 estratos · 0 sig.",
      rob_c3_s: "Region, educacion, sexo, edad y sector",

      sec6_kicker: "06 · Conclusiones e interpretacion economica",
      sec6_title: "Alta exposicion tecnica sin un shock agregado temprano",
      sec6_p1:
        "Que el 25,4 % del empleo se ubique por encima del p80 del C-AIOE sin un impacto agregado detectable a tres anos de fines de 2022 responde a cuatro mecanismos economicos:",
      m1_title: "La curva en J de la productividad",
      m1_desc:
        "Las tecnologias de proposito general exigen inversiones intangibles complementarias (rediseno de procesos, integracion de software, capacitacion) antes de alterar el empleo agregado, aun cuando plataformas freelance ajusten mas rapido.",
      m2_title: "Frontera tecnica vs. de equilibrio (I vs. I*)",
      m2_desc:
        "La exposicion tecnica indica que tareas pueden asistirse, no cuales conviene automatizar. Salarios bajos en dolares, restricciones de financiamiento y alta informalidad ubican el umbral economico argentino por debajo del potencial tecnico estadounidense.",
      m3_title: "Reorganizacion dentro del puesto",
      m3_desc:
        "La adopcion temprana suele reorganizar tareas dentro de ocupaciones existentes, combinando asistencia en redaccion o codigo con nuevas tareas de supervision y validacion en vez de eliminar puestos completos.",
      m4_title: "Convergencia con registros nordicos",
      m4_desc:
        "Estudios con registros administrativos en Finlandia, Noruega y Dinamarca tampoco hallan caidas agregadas de empleo ni salarios en los primeros 2–3 anos post-ChatGPT. Nuestro diseno con la EPH descarta shocks grandes (>22,8 % en empleo, >8,0 % en salario real) siendo compatible con ajustes graduales menores.",
      scope_title: "Nota de alcance e interpretacion",
      scope_text:
        "AIOE y C-AIOE miden exposicion tecnica ex ante derivada de ocupaciones estadounidenses, no adopcion efectiva ni un pronostico de destruccion de empleo. Asimismo, un resultado nulo en el estudio de eventos no demuestra efecto cero: establece la magnitud minima que el diseno descarta entre 2022 T4 y 2025 T4.",
      cta_card_title: "Leer el documento de trabajo completo",
      cta_card_desc:
        "El documento de trabajo completo esta disponible en espanol e ingles, con el marco teorico completo, la validacion del crosswalk, intervalos bootstrap, heterogeneidad en 19 estratos y recomendaciones de politica.",
      cta_pdf_btn: "Descargar PDF en espanol",
      cta_pdf_alt: "Tambien disponible en ingles (PDF) ↗",
      cta_gh_btn: "Repositorio en GitHub",
      copy_bib: "Copiar cita",
      copied_bib: "¡Copiado!",
      footer_text:
        "Lucas Tomas Vidmar y Tomas Donato D'Acciavo (2026) · Codigo y datos derivados bajo Licencia MIT · Microdatos: EPH (INDEC) · Indices: Pizzinelli et al. (2023, IMF WP/23/216)."
    }
  };

  // ---------- Application State ----------
  const urlLang = new URLSearchParams(window.location.search).get("lang");
  let savedTheme = null;
  try {
    savedTheme = localStorage.getItem("theme");
  } catch (e) {
    savedTheme = null;
  }
  const state = {
    lang: urlLang === "es" ? "es" : "en",
    theme: savedTheme === "dark" ? "dark" : "light",
    data: null,
    ccIndex: "C-AIOE",
    ccView: "chart",
    ccShowReliable: false,
    ccActiveCountries: new Set(["ar", "uk", "us", "br", "co", "za", "in"]),
    occSearch: "",
    occSelectedCno: null,
    gradMode: "both",
    esVar: "ln_empleo"
  };

  const t = (key) => (I18N[state.lang] && I18N[state.lang][key]) || I18N.en[key] || key;

  const fmtNum = (n, dec = 1) => {
    if (n === null || n === undefined || Number.isNaN(n)) return "—";
    const s = Number(n).toFixed(dec);
    return state.lang === "es" ? s.replace(".", ",").replace("-", "−") : s.replace("-", "−");
  };

  const fmtInt = (n) => {
    if (!n) return "0";
    return Number(n).toLocaleString(state.lang === "es" ? "es-AR" : "en-US");
  };

  const stripAccents = (str) =>
    String(str || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase();

  const svgEl = (tag, attrs = {}, text = null) => {
    const el = document.createElementNS("http://www.w3.org/2000/svg", tag);
    for (const [k, v] of Object.entries(attrs)) {
      el.setAttribute(k, v);
    }
    if (text !== null) el.textContent = text;
    return el;
  };

  // ---------- Theme Switching ----------
  function applyTheme() {
    const isDark = state.theme === "dark";
    document.documentElement.classList.toggle("dark", isDark);
    const btn = document.getElementById("theme-toggle");
    if (btn) {
      btn.textContent = isDark ? t("theme_light") : t("theme_dark");
      btn.setAttribute("aria-pressed", isDark ? "true" : "false");
    }
  }

  // ---------- Language Switching ----------
  function applyLanguage() {
    document.documentElement.lang = state.lang;
    document.title = t("page_title");
    document.querySelectorAll(".lang-btn").forEach((b) => {
      b.classList.toggle("active", b.dataset.lang === state.lang);
    });
    document.querySelectorAll("[data-i18n]").forEach((el) => {
      const key = el.dataset.i18n;
      const val = t(key);
      if (val.includes("<")) el.innerHTML = val;
      else el.textContent = val;
    });
    const searchInput = document.getElementById("occ-search");
    if (searchInput) searchInput.placeholder = t("occ_search_ph");

    // Point PDF buttons to the active language version (and secondary link to the alternate language)
    const primaryPdf =
      state.lang === "es"
        ? "paper/occupational_exposure_ai_argentina_2026.pdf"
        : "paper/occupational_exposure_ai_argentina_2026_en.pdf";
    const altPdf =
      state.lang === "es"
        ? "paper/occupational_exposure_ai_argentina_2026_en.pdf"
        : "paper/occupational_exposure_ai_argentina_2026.pdf";
    document.querySelectorAll("[data-pdf-primary]").forEach((a) => a.setAttribute("href", primaryPdf));
    document.querySelectorAll("[data-pdf-alt]").forEach((a) => a.setAttribute("href", altPdf));

    // Update URL query param cleanly
    const url = new URL(window.location.href);
    url.searchParams.set("lang", state.lang);
    window.history.replaceState({}, "", url.toString());

    applyTheme();

    if (state.data) {
      renderAll();
    }
  }

  // ---------- 1. Cross-Country Explorer ----------
  function renderCrossCountry() {
    const cc = state.data.cross_country;
    const countries = cc.countries.filter((c) => !c.sensitivity || state.ccShowReliable);

    // Country filter pills
    const pillBar = document.getElementById("cc-country-pills");
    pillBar.innerHTML = "";
    countries.forEach((c) => {
      const active = c.sensitivity ? state.ccShowReliable : state.ccActiveCountries.has(c.id);
      const btn = document.createElement("button");
      btn.className = "pill-btn country-pill" + (active ? " active" : "");
      btn.innerHTML = `<span class="pill-swatch" style="background:${c.color}"></span><span>${
        state.lang === "es" ? c.name_es : c.name_en
      } (${c.year})</span>`;
      if (!c.sensitivity) {
        btn.addEventListener("click", () => {
          if (state.ccActiveCountries.has(c.id) && state.ccActiveCountries.size > 1) {
            state.ccActiveCountries.delete(c.id);
          } else {
            state.ccActiveCountries.add(c.id);
          }
          renderCrossCountry();
        });
      }
      pillBar.appendChild(btn);
    });

    // Toggle Chart / Table views
    document.getElementById("cc-chart-view").classList.toggle("hidden", state.ccView !== "chart");
    document.getElementById("cc-table-view").classList.toggle("hidden", state.ccView !== "table");

    renderCrossCountryChart();
    renderCrossCountryTable();
    renderCrossCountryCallouts();
  }

  function renderCrossCountryCallouts() {
    const cc = state.data.cross_country;
    const byId = Object.fromEntries(cc.countries.map((c) => [c.id, c]));
    const isC = state.ccIndex === "C-AIOE";
    const ar40 = isC ? byId.ar.caioe_lt40 : byId.ar.aioe_lt40;
    const ar80 = isC ? byId.ar.caioe_gt80 : byId.ar.aioe_gt80;
    const us40 = isC ? byId.us.caioe_lt40 : byId.us.aioe_lt40;
    const br40 = isC ? byId.br.caioe_lt40 : byId.br.aioe_lt40;
    const us80 = isC ? byId.us.caioe_gt80 : byId.us.aioe_gt80;
    const br80 = isC ? byId.br.caioe_gt80 : byId.br.aioe_gt80;

    const strip = document.getElementById("cc-callout-strip");
    strip.innerHTML = `
      <div class="callout-item">
        <div class="k">${t("cc_c1_k")} (${state.ccIndex})</div>
        <div class="v">${fmtNum(ar40, 1)}%</div>
        <div class="s">${state.lang === "es" ? "EE. UU." : "US"}: ${fmtNum(us40, 1)}% &middot; ${state.lang === "es" ? "Brasil" : "Brazil"}: ${fmtNum(br40, 1)}%</div>
      </div>
      <div class="callout-item">
        <div class="k">${t("cc_c2_k")} (${state.ccIndex})</div>
        <div class="v">${fmtNum(ar80, 1)}%</div>
        <div class="s">${state.lang === "es" ? "EE. UU." : "US"}: ${fmtNum(us80, 1)}% &middot; ${state.lang === "es" ? "Brasil" : "Brazil"}: ${fmtNum(br80, 1)}%</div>
      </div>
      <div class="callout-item">
        <div class="k">${t("cc_c3_k")}</div>
        <div class="v">${state.lang === "es" ? "Posicion intermedia" : "Intermediate position"}</div>
        <div class="s">${
          isC
            ? state.lang === "es"
              ? "2.º lugar en cola alta (solo detras del Reino Unido)"
              : "2nd highest upper tail (trailing only the UK)"
            : state.lang === "es"
            ? "Empate tecnico con EE. UU. en cola alta (24,8 %)"
            : "Tied with the US in the upper tail (24.8%)"
        }</div>
      </div>
    `;
  }

  function renderCrossCountryTable() {
    const tbody = document.querySelector("#cc-table tbody");
    tbody.innerHTML = "";
    state.data.cross_country.countries.forEach((c) => {
      const tr = document.createElement("tr");
      if (c.primary) tr.className = "highlight-row";
      const name = state.lang === "es" ? c.name_es : c.name_en;
      tr.innerHTML = `
        <td><span class="pill-swatch" style="background:${c.color};display:inline-block;margin-right:0.45rem;vertical-align:middle;"></span>${name}</td>
        <td>${c.year}</td>
        <td class="num">${fmtNum(c.aioe_lt40, 1)}%</td>
        <td class="num">${fmtNum(c.aioe_gt80, 1)}%</td>
        <td class="num">${fmtNum(c.caioe_lt40, 1)}%</td>
        <td class="num">${fmtNum(c.caioe_gt80, 1)}%</td>
      `;
      tbody.appendChild(tr);
    });
  }

  function renderCrossCountryChart() {
    const stage = document.getElementById("cc-chart-stage");
    const tooltip = document.getElementById("cc-tooltip");
    stage.querySelectorAll("svg").forEach((n) => n.remove());

    const W = 980, H = 390;
    const m = { top: 20, right: 28, bottom: 50, left: 62 };
    const pw = W - m.left - m.right;
    const ph = H - m.top - m.bottom;

    const x = (v) => m.left + v * pw;
    const y = (v) => m.top + (1 - v) * ph;

    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}`, role: "img", "aria-label": state.ccIndex });

    // Horizontal grid
    [0, 0.2, 0.4, 0.6, 0.8, 1.0].forEach((tick) => {
      svg.appendChild(
        svgEl("line", {
          x1: m.left,
          x2: W - m.right,
          y1: y(tick),
          y2: y(tick),
          stroke: tick === 0 ? "var(--outline)" : "var(--border)",
          "stroke-width": 1
        })
      );
      svg.appendChild(
        svgEl(
          "text",
          {
            x: m.left - 10,
            y: y(tick) + 4,
            "text-anchor": "end",
            fill: "var(--ink-muted)",
            "font-size": 11,
            "font-family": "Inter, sans-serif"
          },
          `${Math.round(tick * 100)}%`
        )
      );
      svg.appendChild(
        svgEl(
          "text",
          {
            x: x(tick),
            y: H - m.bottom + 18,
            "text-anchor": "middle",
            fill: "var(--ink-muted)",
            "font-size": 11,
            "font-family": "Inter, sans-serif"
          },
          `p${Math.round(tick * 100)}`
        )
      );
    });

    // p40 and p80 reference lines
    [0.4, 0.8].forEach((cut) => {
      svg.appendChild(
        svgEl("line", {
          x1: x(cut),
          x2: x(cut),
          y1: m.top,
          y2: H - m.bottom,
          stroke: "var(--border-strong)",
          "stroke-dasharray": "4,4",
          "stroke-width": 1.1
        })
      );
      svg.appendChild(
        svgEl(
          "text",
          {
            x: x(cut) + 6,
            y: m.top + 14,
            fill: "var(--ink-muted)",
            "font-size": 11,
            "font-family": "Inter, sans-serif",
            "font-weight": 500
          },
          `p${Math.round(cut * 100)}`
        )
      );
    });

    // Uniform reference diagonal
    svg.appendChild(
      svgEl("line", {
        x1: x(0),
        y1: y(0),
        x2: x(1),
        y2: y(1),
        stroke: "var(--outline)",
        "stroke-dasharray": "2,4",
        "stroke-width": 1.2
      })
    );

    const curves = state.data.cross_country.curves[state.ccIndex];
    const activeList = state.data.cross_country.countries.filter((c) =>
      c.sensitivity ? state.ccShowReliable : state.ccActiveCountries.has(c.id)
    );
    // Draw non-primary first, Argentina on top
    const ordered = [...activeList.filter((c) => !c.primary), ...activeList.filter((c) => c.primary)];

    ordered.forEach((c) => {
      const pts = curves[c.id] || [];
      const d = pts.map((p, i) => `${i === 0 ? "M" : "L"}${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join(" ");
      svg.appendChild(
        svgEl("path", {
          d,
          fill: "none",
          stroke: c.color,
          "stroke-width": c.primary ? 3.2 : 1.75,
          "stroke-dasharray": c.dash ? "5,4" : "none",
          "stroke-linecap": "round",
          "stroke-linejoin": "round",
          opacity: c.primary ? 1 : 0.88
        })
      );
    });

    // Axis labels
    svg.appendChild(
      svgEl(
        "text",
        {
          x: m.left + pw / 2,
          y: H - 8,
          "text-anchor": "middle",
          fill: "var(--ink-secondary)",
          "font-size": 12,
          "font-weight": 500
        },
        t("cc_xaxis")
      )
    );
    svg.appendChild(
      svgEl(
        "text",
        {
          x: 16,
          y: m.top + ph / 2,
          "text-anchor": "middle",
          fill: "var(--ink-secondary)",
          "font-size": 12,
          "font-weight": 500,
          transform: `rotate(-90 16 ${m.top + ph / 2})`
        },
        t("cc_yaxis")
      )
    );

    // Interactive crosshair + dots
    const hoverLine = svgEl("line", {
      x1: m.left,
      x2: m.left,
      y1: m.top,
      y2: H - m.bottom,
      stroke: "var(--ink)",
      "stroke-width": 1,
      "stroke-dasharray": "3,3",
      opacity: 0
    });
    svg.appendChild(hoverLine);

    const dotsGroup = svgEl("g", { opacity: 0 });
    svg.appendChild(dotsGroup);

    const overlay = svgEl("rect", {
      x: m.left,
      y: m.top,
      width: pw,
      height: ph,
      fill: "transparent",
      style: "cursor: crosshair;"
    });

    overlay.addEventListener("mousemove", (evt) => {
      const rect = svg.getBoundingClientRect();
      const relX = ((evt.clientX - rect.left) / rect.width) * W;
      const frac = Math.max(0, Math.min(1, (relX - m.left) / pw));
      const idx = Math.round(frac * 20);
      const q = idx * 0.05;

      hoverLine.setAttribute("x1", x(q));
      hoverLine.setAttribute("x2", x(q));
      hoverLine.setAttribute("opacity", 0.55);

      dotsGroup.innerHTML = "";
      dotsGroup.setAttribute("opacity", 1);

      const rows = [];
      ordered.forEach((c) => {
        const pt = (curves[c.id] || [])[idx];
        if (!pt) return;
        dotsGroup.appendChild(
          svgEl("circle", {
            cx: x(pt[0]),
            cy: y(pt[1]),
            r: c.primary ? 5 : 3.5,
            fill: c.color,
            stroke: "var(--surface)",
            "stroke-width": 1.6
          })
        );
        rows.push({
          name: state.lang === "es" ? c.name_es : c.name_en,
          color: c.color,
          val: pt[1] * 100,
          primary: c.primary
        });
      });

      rows.sort((a, b) => b.val - a.val);
      tooltip.innerHTML =
        `<div class="tt-title">${state.ccIndex} · p${Math.round(q * 100)}</div>` +
        rows
          .map(
            (r) =>
              `<div class="tt-row"><span class="tt-label"><span class="pill-swatch" style="background:${r.color}"></span><span style="${
                r.primary ? "font-weight:500;color:var(--bg)" : ""
              }">${r.name}</span></span><span class="tt-val">${fmtNum(r.val, 1)}%</span></div>`
          )
          .join("");

      const stageRect = stage.getBoundingClientRect();
      const leftPx = evt.clientX - stageRect.left;
      const topPx = evt.clientY - stageRect.top;
      tooltip.style.left = leftPx > stageRect.width * 0.62 ? `${leftPx - 235}px` : `${leftPx + 18}px`;
      tooltip.style.top = `${Math.max(10, Math.min(stageRect.height - 190, topPx - 20))}px`;
      tooltip.classList.add("visible");
    });

    overlay.addEventListener("mouseleave", () => {
      hoverLine.setAttribute("opacity", 0);
      dotsGroup.setAttribute("opacity", 0);
      tooltip.classList.remove("visible");
    });

    svg.appendChild(overlay);
    stage.appendChild(svg);
  }

  // ---------- 2. Occupation Explorer (443 codes) ----------
  function skillLabel(sk) {
    return t(`skill_${sk}`);
  }

  function occDesc(o) {
    return state.lang === "es" ? o.desc_es : o.desc_en;
  }

  function renderOccupations() {
    renderOccupationListAndDossier();
    renderSkillGradientChart();
    renderInformalityChart();
  }

  function renderOccupationListAndDossier() {
    const all = state.data.occ_data.occupations;
    const q = stripAccents(state.occSearch.trim());

    const filtered = all
      .filter((o) => {
        if (!q) return true;
        return (
          stripAccents(o.desc_en).includes(q) ||
          stripAccents(o.desc_es).includes(q) ||
          o.cno.includes(q)
        );
      })
      .sort((a, b) => b.emp22 - a.emp22);

    document.getElementById("occ-count-label").textContent = `${filtered.length} ${t("occ_count_suffix")}`;

    if (!state.occSelectedCno || !all.some((o) => o.cno === state.occSelectedCno)) {
      state.occSelectedCno = filtered[0] ? filtered[0].cno : all[0].cno;
    }

    const listEl = document.getElementById("occ-list");
    listEl.innerHTML = "";

    if (!filtered.length) {
      listEl.innerHTML = `<div class="occ-empty">${t("occ_no_results")}</div>`;
    } else {
      const frag = document.createDocumentFragment();
      filtered.forEach((o) => {
        const row = document.createElement("div");
        row.className = "occ-row" + (o.cno === state.occSelectedCno ? " selected" : "");
        row.innerHTML = `<span class="occ-name">${occDesc(o)}</span><span class="occ-code">${o.cno}</span>`;
        row.addEventListener("click", () => {
          state.occSelectedCno = o.cno;
          renderOccupationListAndDossier();
        });
        frag.appendChild(row);
      });
      listEl.appendChild(frag);
    }

    const sel = all.find((o) => o.cno === state.occSelectedCno) || all[0];
    renderDossier(sel);
  }

  function renderDossier(o) {
    const box = document.getElementById("occ-dossier");
    const iscoPrefix = state.lang === "es" ? "CIUO-08" : "ISCO-08";
    const cwHtml = o.mappings
      .map(
        (m) => `
      <div class="cw-row">
        <span class="cw-row-label"><span class="cw-row-code">${iscoPrefix} ${m.isco}</span>${
          state.lang === "es" ? m.label_es : m.label_en
        }</span>
        <span class="cw-prob">${fmtNum(m.prob * 100, 1)}%</span>
      </div>`
      )
      .join("");

    box.innerHTML = `
      <div class="dossier-head">
        <span class="occ-code">CNO-2001 · ${o.cno}</span>
        <span class="dossier-skill">${skillLabel(o.skill)}</span>
      </div>
      <h3 class="dossier-title">${occDesc(o)}</h3>

      <dl class="dossier-metrics">
        <div class="dossier-metric"><dt>AIOE</dt><dd>${fmtNum(o.aioe, 2)}</dd></div>
        <div class="dossier-metric"><dt>θ</dt><dd>${fmtNum(o.theta, 3)}</dd></div>
        <div class="dossier-metric"><dt>C-AIOE</dt><dd>${fmtNum(o.caioe, 2)}</dd></div>
        <div class="dossier-metric"><dt>${t("occ_emp22")}</dt><dd>${fmtInt(o.emp22)}</dd></div>
      </dl>

      <div class="dossier-cw-title">${t("occ_cw_title")}</div>
      <div>${cwHtml}</div>
    `;
  }

  // ---------- 2b. Skill Gradient & Informality Charts ----------
  function renderSkillGradientChart() {
    const stage = document.getElementById("skill-chart-stage");
    const tooltip = document.getElementById("skill-tooltip");
    stage.querySelectorAll("svg").forEach((n) => n.remove());

    const W = 560, H = 310;
    const m = { top: 20, right: 24, bottom: 44, left: 48 };
    const pw = W - m.left - m.right;
    const ph = H - m.top - m.bottom;

    const mode = state.gradMode;
    const yMin = mode === "aioe" ? 4.8 : mode === "caioe" ? 3.4 : 3.4;
    const yMax = mode === "caioe" ? 5.8 : 7.3;

    const x = (sk) => m.left + ((sk - 0.5) / 4) * pw;
    const y = (v) => m.top + ((yMax - v) / (yMax - yMin)) * ph;

    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}` });

    // Grid
    const step = 0.5;
    for (let v = Math.ceil(yMin * 2) / 2; v <= yMax; v += step) {
      svg.appendChild(
        svgEl("line", { x1: m.left, x2: W - m.right, y1: y(v), y2: y(v), stroke: "var(--border)", "stroke-width": 1 })
      );
      svg.appendChild(
        svgEl(
          "text",
          { x: m.left - 8, y: y(v) + 4, "text-anchor": "end", fill: "var(--ink-muted)", "font-size": 10.5, "font-family": "Inter, sans-serif" },
          fmtNum(v, 1)
        )
      );
    }

    // X labels
    [1, 2, 3, 4].forEach((sk) => {
      svg.appendChild(
        svgEl("text", { x: x(sk), y: H - 14, "text-anchor": "middle", fill: "var(--ink-secondary)", "font-size": 11.5, "font-weight": 500 }, skillLabel(sk))
      );
    });

    // Background bubbles (deterministic jitter by CNO code)
    const occs = state.data.occ_data.occupations.filter((o) => o.emp22 > 0);
    const maxEmp = Math.max(...occs.map((o) => o.emp22));
    const drawBubbles = (field, color) => {
      occs.forEach((o) => {
        const hash = (parseInt(o.cno, 10) % 29) / 29 - 0.5;
        const cx = x(o.skill) + hash * 44;
        const cy = y(o[field]);
        if (cy < m.top || cy > H - m.bottom) return;
        const r = 2.6 + 8.5 * Math.sqrt(o.emp22 / maxEmp);
        const dot = svgEl("circle", {
          cx,
          cy,
          r,
          fill: color,
          opacity: 0.22,
          style: "cursor:pointer;"
        });
        dot.addEventListener("mouseenter", (evt) => {
          dot.setAttribute("opacity", 0.78);
          tooltip.innerHTML = `<div class="tt-title">CNO ${o.cno} · ${skillLabel(o.skill)}</div>
            <div style="margin-bottom:0.3rem;">${occDesc(o)}</div>
            <div class="tt-row"><span>AIOE</span><span class="tt-val">${fmtNum(o.aioe, 2)}</span></div>
            <div class="tt-row"><span>C-AIOE</span><span class="tt-val">${fmtNum(o.caioe, 2)}</span></div>
            <div class="tt-row"><span>${t("occ_emp22")}</span><span class="tt-val">${fmtInt(o.emp22)}</span></div>`;
          const sr = stage.getBoundingClientRect();
          const lx = evt.clientX - sr.left;
          const ty = evt.clientY - sr.top;
          tooltip.style.left = lx > sr.width * 0.55 ? `${lx - 230}px` : `${lx + 14}px`;
          tooltip.style.top = `${Math.max(6, ty - 25)}px`;
          tooltip.classList.add("visible");
        });
        dot.addEventListener("mouseleave", () => {
          dot.setAttribute("opacity", 0.22);
          tooltip.classList.remove("visible");
        });
        svg.appendChild(dot);
      });
    };

    if (mode === "aioe" || mode === "both") drawBubbles("aioe", "var(--chart-aioe)");
    if (mode === "caioe" || mode === "both") drawBubbles("caioe", "var(--chart-caioe)");

    // Mean lines
    const sum = state.data.occ_data.skill_summary;
    const drawMean = (field, color, label, dyOffset) => {
      const d = sum.map((s, i) => `${i === 0 ? "M" : "L"}${x(s.skill)},${y(s[field])}`).join(" ");
      svg.appendChild(svgEl("path", { d, fill: "none", stroke: color, "stroke-width": 2.6 }));
      sum.forEach((s) => {
        svg.appendChild(
          svgEl("circle", { cx: x(s.skill), cy: y(s[field]), r: 5.2, fill: color, stroke: "var(--surface)", "stroke-width": 1.8 })
        );
        svg.appendChild(
          svgEl(
            "text",
            {
              x: x(s.skill),
              y: y(s[field]) + dyOffset,
              "text-anchor": "middle",
              fill: color,
              "font-size": 11.5,
              "font-weight": 500,
              "font-family": "Inter, sans-serif"
            },
            fmtNum(s[field], 2)
          )
        );
      });
      const last = sum[sum.length - 1];
      svg.appendChild(
        svgEl(
          "text",
          { x: x(last.skill) + 8, y: y(last[field]) + 4, fill: color, "font-size": 10.5, "font-weight": 500 },
          label
        )
      );
    };

    if (mode === "aioe" || mode === "both") drawMean("aioe", "var(--chart-aioe)", "AIOE", -11);
    if (mode === "caioe" || mode === "both") drawMean("caioe", "var(--chart-caioe)", "C-AIOE", 19);

    stage.appendChild(svg);
  }

  function renderInformalityChart() {
    const stage = document.getElementById("inf-chart-stage");
    const tooltip = document.getElementById("inf-tooltip");
    stage.querySelectorAll("svg").forEach((n) => n.remove());

    const inf = state.data.occ_data.informality;
    const labels = [t("inf_low"), t("inf_mid"), t("inf_high")];

    const W = 440, H = 345;
    const m = { top: 34, right: 20, bottom: 48, left: 48 };
    const pw = W - m.left - m.right;
    const ph = H - m.top - m.bottom;

    const y = (v) => m.top + ((60 - v) / 60) * ph;
    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}` });

    // Legend
    svg.appendChild(svgEl("rect", { x: m.left, y: 6, width: 11, height: 11, rx: 2, fill: "var(--chart-aioe)" }));
    svg.appendChild(svgEl("text", { x: m.left + 16, y: 15, fill: "var(--ink-secondary)", "font-size": 11, "font-weight": 500 }, "AIOE"));
    svg.appendChild(svgEl("rect", { x: m.left + 72, y: 6, width: 11, height: 11, rx: 2, fill: "var(--chart-caioe)" }));
    svg.appendChild(svgEl("text", { x: m.left + 88, y: 15, fill: "var(--ink-secondary)", "font-size": 11, "font-weight": 500 }, "C-AIOE"));

    [0, 15, 30, 45, 60].forEach((tick) => {
      svg.appendChild(svgEl("line", { x1: m.left, x2: W - m.right, y1: y(tick), y2: y(tick), stroke: tick === 0 ? "var(--outline)" : "var(--border)" }));
      svg.appendChild(
        svgEl(
          "text",
          { x: m.left - 8, y: y(tick) + 4, "text-anchor": "end", fill: "var(--ink-muted)", "font-size": 10.5, "font-family": "Inter, sans-serif" },
          `${tick}%`
        )
      );
    });

    const groupW = pw / 3;
    const barW = 34;

    inf.forEach((d, i) => {
      const cx = m.left + groupW * (i + 0.5);
      const bars = [
        { val: d.aioe_rate, col: "var(--chart-aioe)", idx: "AIOE", emp: d.aioe_emp, dx: -barW - 3 },
        { val: d.caioe_rate, col: "var(--chart-caioe)", idx: "C-AIOE", emp: d.caioe_emp, dx: 3 }
      ];

      bars.forEach((b) => {
        const bx = cx + b.dx;
        const by = y(b.val);
        const bh = y(0) - by;
        const rect = svgEl("rect", {
          x: bx,
          y: by,
          width: barW,
          height: bh,
          rx: 3,
          fill: b.col,
          style: "cursor:pointer;transition:opacity 0.12s;"
        });
        rect.addEventListener("mouseenter", (evt) => {
          rect.setAttribute("opacity", 0.82);
          tooltip.innerHTML = `<div class="tt-title">${b.idx} · ${labels[i]}</div>
            <div class="tt-row"><span>${state.lang === "es" ? "Informalidad" : "Informality"}</span><span class="tt-val">${fmtNum(b.val, 1)}%</span></div>
            <div class="tt-row"><span>${state.lang === "es" ? "Asalariados" : "Wage earners"}</span><span class="tt-val">${fmtInt(b.emp)}</span></div>`;
          const sr = stage.getBoundingClientRect();
          tooltip.style.left = `${Math.min(sr.width - 195, Math.max(8, evt.clientX - sr.left - 70))}px`;
          tooltip.style.top = `${Math.max(8, evt.clientY - sr.top - 75)}px`;
          tooltip.classList.add("visible");
        });
        rect.addEventListener("mouseleave", () => {
          rect.setAttribute("opacity", 1);
          tooltip.classList.remove("visible");
        });
        svg.appendChild(rect);
        svg.appendChild(
          svgEl(
            "text",
            {
              x: bx + barW / 2,
              y: by - 6,
              "text-anchor": "middle",
              fill: b.col,
              "font-size": 10.5,
              "font-weight": 500,
              "font-family": "Inter, sans-serif"
            },
            `${fmtNum(b.val, 1)}%`
          )
        );
      });

      svg.appendChild(
        svgEl("text", { x: cx, y: H - 16, "text-anchor": "middle", fill: "var(--ink-secondary)", "font-size": 11, "font-weight": 500 }, labels[i])
      );
    });

    stage.appendChild(svg);
  }

  // ---------- 3. Event Study Explorer ----------
  function formatMde(v, unit) {
    if (unit === "pct") return `${fmtNum(v * 100, 1)}%`;
    if (unit === "hours") return `${fmtNum(v, 2)} h`;
    if (unit === "pp") return `${fmtNum(v * 100, 2)} pp`;
    return `${fmtNum(v * 100, 3)} pp`;
  }

  function renderEventStudy() {
    const vars = state.data.event_study;
    const active = vars.find((v) => v.id === state.esVar) || vars[0];

    // Variable selector pills
    const pills = document.getElementById("es-var-pills");
    pills.innerHTML = "";
    vars.forEach((v) => {
      const btn = document.createElement("button");
      btn.className = "pill-btn" + (v.id === active.id ? " active" : "");
      btn.textContent = state.lang === "es" ? v.label_es : v.label_en;
      btn.addEventListener("click", () => {
        state.esVar = v.id;
        renderEventStudy();
      });
      pills.appendChild(btn);
    });

    // KPI strip
    const dec = active.id === "tasa_cuentapropismo" ? 4 : 3;
    const preBadge = active.has_pretrend
      ? `<span class="badge badge-warn">${t("es_pre_warn")} (p = ${fmtNum(active.pre_slope_p, 3)})</span>`
      : `<span class="badge badge-ok">${t("es_pre_ok")} (p = ${fmtNum(active.pre_slope_p, 3)})</span>`;

    document.getElementById("es-kpi-strip").innerHTML = `
      <div class="es-kpi">
        <div class="k">${t("es_kpi_post")}</div>
        <div class="v">${active.beta_post >= 0 ? "+" : ""}${fmtNum(active.beta_post, dec)}</div>
        <div class="s">${t("es_th_se")} = ${fmtNum(active.se_post, dec)}</div>
      </div>
      <div class="es-kpi">
        <div class="k">${t("es_kpi_p")}</div>
        <div class="v">p = ${fmtNum(active.p_post, 3)}</div>
        <div class="s">Wald post p = ${fmtNum(active.wald_post_p, 3)}</div>
      </div>
      <div class="es-kpi">
        <div class="k">${t("es_kpi_pre")}</div>
        <div style="margin-top:0.25rem;">${preBadge}</div>
        <div class="s">${active.n_occ} ${t("occ_count_suffix")} &middot; ${fmtInt(active.n_cells)} ${
      state.lang === "es" ? "celdas" : "cells"
    }</div>
      </div>
      <div class="es-kpi">
        <div class="k">${t("es_kpi_mde")}</div>
        <div class="v">${formatMde(active.mde_raw, active.unit)} (${formatMde(
      active.mde_corr,
      active.unit
    )})</div>
        <div class="s">${state.lang === "es" ? active.window_es : active.window_en}</div>
      </div>
    `;

    renderEventStudyChart(active);
    renderEventStudyTable(vars, active.id);
  }

  function renderEventStudyTable(vars, activeId) {
    const tbody = document.querySelector("#es-summary-table tbody");
    tbody.innerHTML = "";
    vars.forEach((v) => {
      const dec = v.id === "tasa_cuentapropismo" ? 4 : 3;
      const tr = document.createElement("tr");
      tr.className = "clickable" + (v.id === activeId ? " active-row" : "");
      tr.innerHTML = `
        <td>${state.lang === "es" ? v.label_es : v.label_en}</td>
        <td class="num">${v.beta_post >= 0 ? "+" : ""}${fmtNum(v.beta_post, dec)}</td>
        <td class="num">${fmtNum(v.se_post, dec)}</td>
        <td class="num">${fmtNum(v.p_post, 3)}</td>
        <td class="num">${formatMde(v.mde_raw, v.unit)} (${formatMde(v.mde_corr, v.unit)})</td>
        <td><span class="badge ${v.has_pretrend ? "badge-warn" : "badge-ok"}">${
        v.has_pretrend ? `${t("es_pre_warn")} (${fmtNum(v.pre_slope_p, 3)})` : t("es_pre_ok")
      }</span></td>
      `;
      tr.addEventListener("click", () => {
        state.esVar = v.id;
        renderEventStudy();
      });
      tbody.appendChild(tr);
    });
  }

  function renderEventStudyChart(active) {
    const stage = document.getElementById("es-chart-stage");
    const tooltip = document.getElementById("es-tooltip");
    stage.querySelectorAll("svg").forEach((n) => n.remove());

    const pts = active.series;
    const W = 980, H = 370;
    const m = { top: 28, right: 26, bottom: 52, left: 68 };
    const pw = W - m.left - m.right;
    const ph = H - m.top - m.bottom;

    const kMin = Math.min(...pts.map((p) => p.k)) - 0.8;
    const kMax = Math.max(...pts.map((p) => p.k)) + 0.8;
    const loMin = Math.min(...pts.map((p) => p.lo), 0);
    const hiMax = Math.max(...pts.map((p) => p.hi), 0);
    const pad = (hiMax - loMin) * 0.14 || 0.1;
    const yMin = loMin - pad;
    const yMax = hiMax + pad;

    const x = (k) => m.left + ((k - kMin) / (kMax - kMin)) * pw;
    const y = (v) => m.top + ((yMax - v) / (yMax - yMin)) * ph;

    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}` });

    // Pre-shock warm shading
    svg.appendChild(
      svgEl("rect", {
        x: m.left,
        y: m.top,
        width: Math.max(0, x(-0.5) - m.left),
        height: ph,
        fill: "var(--pre-shock)"
      })
    );

    // Y grid ticks (5 ticks)
    const dec = active.id === "tasa_cuentapropismo" ? 4 : active.id === "horas_semanales_promedio" ? 1 : 2;
    for (let i = 0; i <= 4; i++) {
      const v = yMin + ((yMax - yMin) * i) / 4;
      svg.appendChild(svgEl("line", { x1: m.left, x2: W - m.right, y1: y(v), y2: y(v), stroke: "var(--border)" }));
      svg.appendChild(
        svgEl(
          "text",
          { x: m.left - 10, y: y(v) + 4, "text-anchor": "end", fill: "var(--ink-muted)", "font-size": 10.5, "font-family": "Inter, sans-serif" },
          fmtNum(v, dec)
        )
      );
    }

    // Zero line
    svg.appendChild(svgEl("line", { x1: m.left, x2: W - m.right, y1: y(0), y2: y(0), stroke: "var(--ink-muted)", "stroke-width": 1.1 }));

    // 95% CI ribbon
    const upper = pts.map((p) => `${x(p.k).toFixed(1)},${y(p.hi).toFixed(1)}`).join(" ");
    const lower = [...pts].reverse().map((p) => `${x(p.k).toFixed(1)},${y(p.lo).toFixed(1)}`).join(" ");
    svg.appendChild(svgEl("polygon", { points: `${upper} ${lower}`, fill: "var(--chart-aioe)", opacity: 0.10 }));

    // Line connecting betas
    const lineD = pts.map((p, i) => `${i === 0 ? "M" : "L"}${x(p.k).toFixed(1)},${y(p.b).toFixed(1)}`).join(" ");
    svg.appendChild(svgEl("path", { d: lineD, fill: "none", stroke: "var(--chart-aioe)", "stroke-width": 1.6, opacity: 0.78 }));

    // Error bars and points
    pts.forEach((p) => {
      if (p.k !== -1) {
        svg.appendChild(
          svgEl("line", {
            x1: x(p.k),
            x2: x(p.k),
            y1: y(p.lo),
            y2: y(p.hi),
            stroke: "var(--chart-aioe)",
            "stroke-width": 1.15
          })
        );
      }
      svg.appendChild(
        svgEl("circle", {
          cx: x(p.k),
          cy: y(p.b),
          r: p.k === -1 ? 5 : 3.6,
          fill: p.k === -1 ? "var(--surface)" : "var(--chart-aioe)",
          stroke: "var(--chart-aioe)",
          "stroke-width": p.k === -1 ? 2 : 1
        })
      );
    });

    // Post-shock mean dashed line (drawn above the data so it stays continuous)
    svg.appendChild(
      svgEl("line", {
        x1: x(0),
        x2: x(12),
        y1: y(active.beta_post),
        y2: y(active.beta_post),
        stroke: "var(--ink)",
        "stroke-dasharray": "5 4",
        "stroke-width": 1.3,
        "stroke-linecap": "butt",
        "vector-effect": "non-scaling-stroke",
        opacity: 0.7
      })
    );

    // ChatGPT release vertical dotted line at k = -0.5 (above the data)
    svg.appendChild(
      svgEl("line", {
        x1: x(-0.5),
        x2: x(-0.5),
        y1: m.top,
        y2: H - m.bottom,
        stroke: "var(--ink)",
        "stroke-dasharray": "3 3",
        "stroke-width": 1.2,
        "stroke-linecap": "butt",
        "vector-effect": "non-scaling-stroke",
        opacity: 0.5
      })
    );
    svg.appendChild(
      svgEl(
        "text",
        { x: x(-0.5) + 7, y: m.top + 14, fill: "var(--ink)", "font-size": 11, "font-weight": 500 },
        t("es_chatgpt")
      )
    );

    // X ticks (every ~6 quarters)
    const tickKs = pts.filter((p) => p.k === -26 || p.k === -20 || p.k === -14 || p.k === -8 || p.k === -1 || p.k === 5 || p.k === 12);
    tickKs.forEach((p) => {
      const qLabel = state.lang === "es" ? p.q.replace("Q", " T") : p.q.replace("Q", " Q");
      svg.appendChild(
        svgEl(
          "text",
          { x: x(p.k), y: H - m.bottom + 17, "text-anchor": "middle", fill: "var(--ink-muted)", "font-size": 10.5, "font-family": "Inter, sans-serif" },
          qLabel
        )
      );
      svg.appendChild(
        svgEl(
          "text",
          { x: x(p.k), y: H - m.bottom + 31, "text-anchor": "middle", fill: "var(--ink-muted)", "font-size": 9.5, "font-family": "Inter, sans-serif" },
          `k=${p.k}`.replace("-", "−")
        )
      );
    });

    // Axis labels
    svg.appendChild(
      svgEl("text", { x: m.left + pw / 2, y: H - 4, "text-anchor": "middle", fill: "var(--ink-secondary)", "font-size": 11.5, "font-weight": 500 }, t("es_xaxis"))
    );
    svg.appendChild(
      svgEl(
        "text",
        { x: 16, y: m.top + ph / 2, "text-anchor": "middle", fill: "var(--ink-secondary)", "font-size": 11.5, "font-weight": 500, transform: `rotate(-90 16 ${m.top + ph / 2})` },
        t("es_yaxis")
      )
    );

    // Interactive hover overlay
    const hoverLine = svgEl("line", { x1: 0, x2: 0, y1: m.top, y2: H - m.bottom, stroke: "var(--ink)", "stroke-dasharray": "3 3", "vector-effect": "non-scaling-stroke", opacity: 0 });
    const hoverDot = svgEl("circle", { cx: 0, cy: 0, r: 6, fill: "var(--chart-caioe)", stroke: "var(--surface)", "stroke-width": 2, opacity: 0 });
    svg.appendChild(hoverLine);
    svg.appendChild(hoverDot);

    const overlay = svgEl("rect", { x: m.left, y: m.top, width: pw, height: ph, fill: "transparent", style: "cursor:crosshair;" });
    overlay.addEventListener("mousemove", (evt) => {
      const rect = svg.getBoundingClientRect();
      const relX = ((evt.clientX - rect.left) / rect.width) * W;
      const kEst = kMin + ((relX - m.left) / pw) * (kMax - kMin);
      let closest = pts[0];
      let bestDist = Infinity;
      pts.forEach((p) => {
        const d = Math.abs(p.k - kEst);
        if (d < bestDist) {
          bestDist = d;
          closest = p;
        }
      });

      hoverLine.setAttribute("x1", x(closest.k));
      hoverLine.setAttribute("x2", x(closest.k));
      hoverLine.setAttribute("opacity", 0.5);
      hoverDot.setAttribute("cx", x(closest.k));
      hoverDot.setAttribute("cy", y(closest.b));
      hoverDot.setAttribute("opacity", 1);

      const qLabel = state.lang === "es" ? closest.q.replace("Q", " T") : closest.q.replace("Q", " Q");
      const d4 = active.id === "tasa_cuentapropismo" ? 4 : 3;
      tooltip.innerHTML = `
        <div class="tt-title">${qLabel} (k = ${String(closest.k).replace("-", "−")})</div>
        ${
          closest.k === -1
            ? `<div>${t("es_base")}</div>`
            : `<div class="tt-row"><span>&beta;<sub>k</sub></span><span class="tt-val">${closest.b >= 0 ? "+" : ""}${fmtNum(closest.b, d4)}</span></div>
               <div class="tt-row"><span>95% CI</span><span class="tt-val">[${fmtNum(closest.lo, d4)}, ${fmtNum(closest.hi, d4)}]</span></div>
               <div class="tt-row"><span>p-value</span><span class="tt-val">${fmtNum(closest.p, 3)}</span></div>`
        }
      `;
      const sr = stage.getBoundingClientRect();
      const lx = evt.clientX - sr.left;
      const ty = evt.clientY - sr.top;
      tooltip.style.left = lx > sr.width * 0.65 ? `${lx - 215}px` : `${lx + 16}px`;
      tooltip.style.top = `${Math.max(10, Math.min(sr.height - 110, ty - 25))}px`;
      tooltip.classList.add("visible");
    });
    overlay.addEventListener("mouseleave", () => {
      hoverLine.setAttribute("opacity", 0);
      hoverDot.setAttribute("opacity", 0);
      tooltip.classList.remove("visible");
    });

    svg.appendChild(overlay);
    stage.appendChild(svg);
  }

  // ---------- 4. Robustness & Multiplicity Explorer ----------
  function renderRobustness() {
    const stage = document.getElementById("rob-chart-stage");
    const tooltip = document.getElementById("rob-tooltip");
    stage.querySelectorAll("svg").forEach((n) => n.remove());

    const rows = state.data.multiplicity;
    const N = rows.length;
    const W = 980, H = 330;
    const m = { top: 28, right: 26, bottom: 48, left: 60 };
    const pw = W - m.left - m.right;
    const ph = H - m.top - m.bottom;

    const x = (rank) => m.left + ((rank - 1) / (N - 1)) * pw;
    const y = (p) => m.top + (1 - p) * ph;

    const svg = svgEl("svg", { viewBox: `0 0 ${W} ${H}` });

    // Legend
    const leg = [
      { label: t("rob_raw"), col: "var(--chart-aioe)", dash: "" },
      { label: "Romano-Wolf", col: "var(--chart-caioe)", dash: "" },
      { label: "Benjamini-Hochberg", col: "var(--chart-series-3)", dash: "5,3" },
      { label: "Bonferroni", col: "var(--ink-muted)", dash: "2,3" }
    ];
    leg.forEach((l, i) => {
      const lx = m.left + i * 165;
      svg.appendChild(svgEl("line", { x1: lx, x2: lx + 20, y1: 12, y2: 12, stroke: l.col, "stroke-width": 2.4, "stroke-dasharray": l.dash }));
      svg.appendChild(svgEl("text", { x: lx + 26, y: 16, fill: "var(--ink-secondary)", "font-size": 11, "font-weight": 500 }, l.label));
    });

    // Grid
    [0, 0.25, 0.5, 0.75, 1.0].forEach((tick) => {
      svg.appendChild(svgEl("line", { x1: m.left, x2: W - m.right, y1: y(tick), y2: y(tick), stroke: tick === 0 ? "var(--outline)" : "var(--border)" }));
      svg.appendChild(
        svgEl("text", { x: m.left - 10, y: y(tick) + 4, "text-anchor": "end", fill: "var(--ink-muted)", "font-size": 10.5, "font-family": "Inter, sans-serif" }, fmtNum(tick, 2))
      );
    });
    [1, 30, 60, 90, 120, 152].forEach((rk) => {
      svg.appendChild(
        svgEl("text", { x: x(rk), y: H - m.bottom + 18, "text-anchor": "middle", fill: "var(--ink-muted)", "font-size": 10.5, "font-family": "Inter, sans-serif" }, String(rk))
      );
    });

    // alpha = 0.05 line
    svg.appendChild(svgEl("line", { x1: m.left, x2: W - m.right, y1: y(0.05), y2: y(0.05), stroke: "var(--ink)", "stroke-dasharray": "4,3", "stroke-width": 1.1 }));
    svg.appendChild(svgEl("text", { x: W - m.right - 4, y: y(0.05) - 6, "text-anchor": "end", fill: "var(--ink)", "font-size": 10.5, "font-family": "Inter, sans-serif" }, "α = 0.05"));

    const drawCurve = (key, col, width, dash = "") => {
      const d = rows.map((r, i) => `${i === 0 ? "M" : "L"}${x(r.rank).toFixed(1)},${y(r[key]).toFixed(1)}`).join(" ");
      svg.appendChild(svgEl("path", { d, fill: "none", stroke: col, "stroke-width": width, "stroke-dasharray": dash }));
    };
    drawCurve("p_bonf", "var(--ink-muted)", 1.5, "2,3");
    drawCurve("p_bh", "var(--chart-series-3)", 1.8, "5,3");
    drawCurve("p_rw", "var(--chart-caioe)", 2.2);
    drawCurve("p_raw", "var(--chart-aioe)", 2.4);

    svg.appendChild(svgEl("text", { x: m.left + pw / 2, y: H - 6, "text-anchor": "middle", fill: "var(--ink-secondary)", "font-size": 11.5, "font-weight": 500 }, t("rob_xaxis")));
    svg.appendChild(
      svgEl("text", { x: 16, y: m.top + ph / 2, "text-anchor": "middle", fill: "var(--ink-secondary)", "font-size": 11.5, "font-weight": 500, transform: `rotate(-90 16 ${m.top + ph / 2})` }, t("rob_yaxis"))
    );

    const hoverLine = svgEl("line", { x1: 0, x2: 0, y1: m.top, y2: H - m.bottom, stroke: "var(--ink)", "stroke-dasharray": "3 3", "vector-effect": "non-scaling-stroke", opacity: 0 });
    svg.appendChild(hoverLine);

    const overlay = svgEl("rect", { x: m.left, y: m.top, width: pw, height: ph, fill: "transparent", style: "cursor:crosshair;" });
    overlay.addEventListener("mousemove", (evt) => {
      const rect = svg.getBoundingClientRect();
      const relX = ((evt.clientX - rect.left) / rect.width) * W;
      const idx = Math.max(0, Math.min(N - 1, Math.round(((relX - m.left) / pw) * (N - 1))));
      const r = rows[idx];

      hoverLine.setAttribute("x1", x(r.rank));
      hoverLine.setAttribute("x2", x(r.rank));
      hoverLine.setAttribute("opacity", 0.5);

      tooltip.innerHTML = `
        <div class="tt-title">#${r.rank} / ${N} · ${r.var}</div>
        <div style="margin-bottom:0.35rem;color:var(--bg);opacity:0.72;">${r.spec} · ${r.stratum} (${r.window})</div>
        <div class="tt-row"><span>${t("rob_raw")}</span><span class="tt-val">${fmtNum(r.p_raw, 3)}</span></div>
        <div class="tt-row"><span>Romano-Wolf</span><span class="tt-val">${fmtNum(r.p_rw, 3)}</span></div>
        <div class="tt-row"><span>Benjamini-Hochberg</span><span class="tt-val">${fmtNum(r.p_bh, 3)}</span></div>
        <div class="tt-row"><span>Bonferroni</span><span class="tt-val">${fmtNum(r.p_bonf, 3)}</span></div>
      `;
      const sr = stage.getBoundingClientRect();
      const lx = evt.clientX - sr.left;
      const ty = evt.clientY - sr.top;
      tooltip.style.left = lx > sr.width * 0.62 ? `${lx - 260}px` : `${lx + 16}px`;
      tooltip.style.top = `${Math.max(10, Math.min(sr.height - 150, ty - 20))}px`;
      tooltip.classList.add("visible");
    });
    overlay.addEventListener("mouseleave", () => {
      hoverLine.setAttribute("opacity", 0);
      tooltip.classList.remove("visible");
    });

    svg.appendChild(overlay);
    stage.appendChild(svg);

    document.getElementById("rob-callout-strip").innerHTML = `
      <div class="callout-item"><div class="k">${t("rob_c1_k")}</div><div class="v">${t("rob_c1_v")}</div><div class="s">${t("rob_c1_s")}</div></div>
      <div class="callout-item"><div class="k">${t("rob_c2_k")}</div><div class="v">${t("rob_c2_v")}</div><div class="s">${t("rob_c2_s")}</div></div>
      <div class="callout-item"><div class="k">${t("rob_c3_k")}</div><div class="v">${t("rob_c3_v")}</div><div class="s">${t("rob_c3_s")}</div></div>
    `;
  }

  function renderAll() {
    renderCrossCountry();
    renderOccupations();
    renderEventStudy();
    renderRobustness();
  }

  // ---------- Event Wiring ----------
  function wireEvents() {
    const themeBtn = document.getElementById("theme-toggle");
    if (themeBtn) {
      themeBtn.addEventListener("click", () => {
        state.theme = state.theme === "dark" ? "light" : "dark";
        try {
          localStorage.setItem("theme", state.theme);
        } catch (e) {}
        applyTheme();
      });
    }

    document.querySelectorAll(".lang-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.lang = btn.dataset.lang;
        applyLanguage();
      });
    });

    document.querySelectorAll("[data-cc-index]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.ccIndex = btn.dataset.ccIndex;
        document.querySelectorAll("[data-cc-index]").forEach((b) => b.classList.toggle("active", b === btn));
        renderCrossCountry();
      });
    });

    document.querySelectorAll("[data-cc-view]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.ccView = btn.dataset.ccView;
        document.querySelectorAll("[data-cc-view]").forEach((b) => b.classList.toggle("active", b === btn));
        renderCrossCountry();
      });
    });

    document.getElementById("cc-reliable-toggle").addEventListener("change", (e) => {
      state.ccShowReliable = e.target.checked;
      renderCrossCountry();
    });

    document.getElementById("occ-search").addEventListener("input", (e) => {
      state.occSearch = e.target.value;
      renderOccupationListAndDossier();
    });

    document.querySelectorAll("[data-grad-idx]").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.gradMode = btn.dataset.gradIdx;
        document.querySelectorAll("[data-grad-idx]").forEach((b) => b.classList.toggle("active", b === btn));
        renderSkillGradientChart();
      });
    });

    const copyBtn = document.getElementById("copy-bib-btn");
    copyBtn.addEventListener("click", () => {
      const text = document.getElementById("bibtex-code").textContent;
      navigator.clipboard.writeText(text).then(() => {
        copyBtn.textContent = t("copied_bib");
        setTimeout(() => {
          copyBtn.textContent = t("copy_bib");
        }, 1800);
      });
    });
  }

  // ---------- Lateral index scroll spy ----------
  function initIndexSpy() {
    const links = Array.from(document.querySelectorAll(".side-nav .side-link"));
    const sections = links
      .map((a) => document.getElementById(a.getAttribute("href").slice(1)))
      .filter(Boolean);
    if (!sections.length) return;

    const setActive = (id) => {
      links.forEach((a) => {
        const on = a.getAttribute("href") === `#${id}`;
        a.classList.toggle("active", on);
        if (on) a.setAttribute("aria-current", "location");
        else a.removeAttribute("aria-current");
      });
    };

    const update = () => {
      const marker = window.scrollY + window.innerHeight * 0.32;
      let current = sections[0].id;
      sections.forEach((sec) => {
        const top = sec.getBoundingClientRect().top + window.scrollY;
        if (top <= marker) current = sec.id;
      });
      if (window.innerHeight + window.scrollY >= document.documentElement.scrollHeight - 4) {
        current = sections[sections.length - 1].id;
      }
      setActive(current);
    };

    let ticking = false;
    window.addEventListener(
      "scroll",
      () => {
        if (!ticking) {
          requestAnimationFrame(() => {
            update();
            ticking = false;
          });
          ticking = true;
        }
      },
      { passive: true }
    );
    window.addEventListener("resize", update);
    update();
  }

  // ---------- Bootstrap ----------
  wireEvents();
  applyLanguage();
  initIndexSpy();

  fetch("data.json")
    .then((r) => {
      if (!r.ok) throw new Error(`HTTP ${r.status}`);
      return r.json();
    })
    .then((data) => {
      state.data = data;
      // Default to a great illustrative multi-ISCO occupation if present (e.g., first high-employment code with >1 ISCO mapping)
      const nice = data.occ_data.occupations.find((o) => o.n_isco >= 3 && o.emp22 > 150000) || data.occ_data.occupations[0];
      if (nice) state.occSelectedCno = nice.cno;
      renderAll();
    })
    .catch((err) => {
      console.error("Failed to load data.json:", err);
    });
})();
