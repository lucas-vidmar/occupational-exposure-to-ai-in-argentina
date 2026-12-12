#!/usr/bin/env python3
"""Genera las cinco figuras finales del trabajo con calidad editorial.

Fuentes (solo lectura, sin reestimar nada):
  - avances/VID-79/salidas/curvas_acumuladas_pizzinelli_normalizado.csv
  - avances/VID-68/artefactos/figuras/tabla_percentiles_curvas_completas.csv
  - avances/VID-68/artefactos/insumos/crosswalk_CNO_a_AIOE_validado.csv
  - avances/VID-64/data/empleo_2022_por_cno.csv
  - avances/VID-89/tablas/betas_por_k_vid89.csv
  - avances/VID-89/tablas/numeros_principal_vid89.json
  - avances/VID-89/tablas/multiplicidad_vid89.csv
"""
import json
import os
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
OUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "figuras")
os.makedirs(OUT_DIR, exist_ok=True)

# Estilo editorial uniforme (sobrío, revistas de economía)
plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans"],
    "mathtext.fontset": "dejavusans",
    "font.size": 9.5,
    "axes.titlesize": 10.5,
    "axes.titleweight": "bold",
    "axes.labelsize": 9.5,
    "xtick.labelsize": 8.5,
    "ytick.labelsize": 8.5,
    "legend.fontsize": 8.5,
    "axes.edgecolor": "#444444",
    "axes.linewidth": 0.8,
    "xtick.color": "#333333",
    "ytick.color": "#333333",
    "text.color": "#1F1F1F",
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.dpi": 300,
    "savefig.bbox": "tight",
    "savefig.pad_inches": 0.12,
})


def fmt_coma(dec=2):
    def _f(x, _pos):
        if abs(x) < 1e-12:
            x = 0.0
        s = f"{x:.{dec}f}".replace(".", ",").replace("-", "\u2212")
        return s
    return FuncFormatter(_f)


def fmt_pct(x, _pos):
    return f"{int(round(x * 100))} %"


def despine(ax):
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def save_both(fig, stem):
    for ext in ("png", "pdf"):
        p = os.path.join(OUT_DIR, f"{stem}.{ext}")
        fig.savefig(p, dpi=300)
    plt.close(fig)
    print(f"Guardada: {stem}.png y .pdf")


# =============================================================================
# FIGURA 4.1: Curvas acumuladas internacionales (AIOE y C-AIOE)
# =============================================================================
def build_fig_4_1():
    piz = pd.read_csv(
        os.path.join(ROOT, "avances/VID-79/salidas/curvas_acumuladas_pizzinelli_normalizado.csv"),
        sep=";", decimal=","
    )
    arg = pd.read_csv(
        os.path.join(ROOT, "avances/VID-68/artefactos/figuras/tabla_percentiles_curvas_completas.csv"),
        sep=";", decimal=","
    )

    name_map = {
        "India": "India (2018-19)",
        "Sudafrica": "Sudáfrica (2019)",
        "Colombia (sigla CL, inferida)": "Colombia (2022)",
        "Brasil": "Brasil (2022)",
        "Estados Unidos": "Estados Unidos (2019)",
        "Reino Unido": "Reino Unido (2022)",
    }
    piz["label"] = piz["pais"].map(name_map)

    styles = {
        "Argentina (2022)":      {"color": "#B22222", "lw": 2.6, "ls": "-",  "z": 10},
        "Reino Unido (2022)":    {"color": "#1B4F72", "lw": 1.4, "ls": "-",  "z": 6},
        "Estados Unidos (2019)": {"color": "#3A86C8", "lw": 1.4, "ls": "-",  "z": 5},
        "Brasil (2022)":         {"color": "#1E8449", "lw": 1.5, "ls": "-",  "z": 7},
        "Colombia (2022)":       {"color": "#7DCEA0", "lw": 1.3, "ls": "--", "z": 4},
        "Sudáfrica (2019)":      {"color": "#D68910", "lw": 1.3, "ls": "-.", "z": 3},
        "India (2018-19)":       {"color": "#7F8C8D", "lw": 1.3, "ls": "-",  "z": 2},
    }
    order = [
        "Argentina (2022)", "Reino Unido (2022)", "Estados Unidos (2019)",
        "Brasil (2022)", "Colombia (2022)", "Sudáfrica (2019)", "India (2018-19)"
    ]
    grid = np.round(np.linspace(0.0, 1.0, 21), 4)

    fig, axes = plt.subplots(1, 2, figsize=(10.2, 4.4), sharey=True)
    panel_titles = [
        "(a) AIOE (exposición técnica bruta)",
        "(b) C-AIOE (ajustado por complementariedad)",
    ]

    for ax, idx, title in zip(axes, ["AIOE", "C-AIOE"], panel_titles):
        # Diagonal uniforme
        ax.plot([0, 1], [0, 1], color="#999999", lw=1.0, ls=":", zorder=1, label="Reparto uniforme")

        # Líneas de referencia p40 y p80
        for cut, clab in [(0.40, "p40"), (0.80, "p80")]:
            ax.axvline(cut, color="#CCCCCC", lw=0.9, ls="--", zorder=1)
            ax.text(cut + 0.012, 0.03, clab, fontsize=8, color="#666666", va="bottom")

        # Otros 6 países
        sub_p = piz[piz["indice"] == idx]
        for lab in order:
            if lab == "Argentina (2022)":
                continue
            d = sub_p[sub_p["label"] == lab].sort_values("ocshare")
            st = styles[lab]
            ax.plot(d["ocshare"], d["empleo_acumulado"],
                    color=st["color"], lw=st["lw"], ls=st["ls"], zorder=st["z"], label=lab)

        # Argentina 2022 evaluada sobre los 21 cuantiles (exacta)
        sub_a = arg[(arg["anio"] == 2022) & (arg["muestra"] == "principal") & (arg["indice"] == idx)].sort_values("pct")
        arg_y = []
        for q in grid:
            if q <= 0:
                arg_y.append(0.0)
            else:
                le = sub_a[sub_a["pct"] <= q + 1e-9]
                arg_y.append(float(le["acum"].iloc[-1]) if len(le) else 0.0)
        st = styles["Argentina (2022)"]
        ax.plot(grid, arg_y, color=st["color"], lw=st["lw"], ls=st["ls"], zorder=st["z"], label="Argentina (2022)")

        # Verificación de cortes exactos
        p40_a = arg_y[8] * 100
        p80_a = (1.0 - arg_y[16]) * 100
        print(f"  Fig 4.1 {idx}: Arg <=p40 = {p40_a:.2f}%, >p80 = {p80_a:.2f}%")

        ax.set_title(title, pad=8)
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.set_xticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
        ax.set_yticks([0, 0.2, 0.4, 0.6, 0.8, 1.0])
        ax.xaxis.set_major_formatter(FuncFormatter(fmt_pct))
        ax.yaxis.set_major_formatter(FuncFormatter(fmt_pct))
        ax.grid(axis="y", color="#EFEFEF", lw=0.7, zorder=0)
        ax.set_xlabel("Percentil de exposición ocupacional (universo CIUO-08)")
        despine(ax)

    axes[0].set_ylabel("Participación acumulada del empleo")

    # Leyenda única ordenada arriba
    handles, labels = axes[0].get_legend_handles_labels()
    desired = order + ["Reparto uniforme"]
    hmap = dict(zip(labels, handles))
    fig.legend(
        [hmap[k] for k in desired], desired,
        loc="upper center", bbox_to_anchor=(0.5, 1.06),
        ncol=4, frameon=False, handlelength=2.2, columnspacing=1.4
    )
    plt.tight_layout(rect=[0, 0, 1, 0.91])
    save_both(fig, "fig_4_1_curvas_internacionales")


# =============================================================================
# FIGURA 4.2: Estudio de eventos del empleo ponderado (ln empleo)
# =============================================================================
def build_fig_4_2():
    betas = pd.read_csv(
        os.path.join(ROOT, "avances/VID-89/tablas/betas_por_k_vid89.csv"),
        sep=";", decimal=","
    )
    with open(os.path.join(ROOT, "avances/VID-89/tablas/numeros_principal_vid89.json")) as f:
        nums = json.load(f)["tabla"]
    row = [r for r in nums if r["variable"] == "ln_empleo" and r["ventana"] == "principal"][0]

    d = betas[(betas["variable"] == "ln_empleo") & (betas["ventana"] == "principal")].copy()
    # Insertar k = -1 (trimestre base 2022 T3) explícitamente en cero
    base_row = pd.DataFrame([{
        "k": -1, "trimestre": "2022Q3", "periodo": "base",
        "beta": 0.0, "error_estandar": 0.0, "ic_95_inf": 0.0, "ic_95_sup": 0.0
    }])
    d = pd.concat([d, base_row], ignore_index=True).sort_values("k").reset_index(drop=True)

    fig, ax = plt.subplots(figsize=(9.4, 4.3))

    # Sombreo previo al shock
    ax.axvspan(-26.8, -0.5, color="#F4F6F8", zorder=0)
    ax.axhline(0.0, color="#666666", lw=0.9, zorder=1)
    ax.axvline(-0.5, color="#B22222", lw=1.2, ls="--", zorder=2)

    # Banda suave IC 95 %
    ax.fill_between(d["k"], d["ic_95_inf"], d["ic_95_sup"], color="#2B5B84", alpha=0.10, zorder=2)

    # Línea y barras de error (excluyendo base para barras)
    ax.plot(d["k"], d["beta"], color="#2B5B84", lw=1.1, alpha=0.75, zorder=3)
    est = d[d["k"] != -1]
    yerr = np.vstack([est["beta"] - est["ic_95_inf"], est["ic_95_sup"] - est["beta"]])
    ax.errorbar(
        est["k"], est["beta"], yerr=yerr, fmt="o",
        color="#1F4E79", ecolor="#5D84A8", elinewidth=1.05, capsize=2.2,
        markersize=4.3, zorder=4, label="Coeficiente estimado e IC 95 %"
    )
    # Punto base k = -1 en blanco con borde oscuro
    ax.scatter([-1], [0.0], facecolor="white", edgecolor="#1F4E79", linewidth=1.6,
               s=42, zorder=6, label="Trimestre base (2022 T3, k = \u22121)")

    # Promedio posterior
    bpost = row["beta_post"]
    ax.hlines(bpost, xmin=0, xmax=12, colors="#B22222", linestyles="--", linewidth=1.8,
              zorder=5, label="Promedio posterior (\u03b2 = \u22120,039; p = 0,742)")

    # Etiqueta del shock
    ax.text(-0.1, 0.50, "Lanzamiento de ChatGPT\n(2022 T4, k = 0)",
            fontsize=8.3, color="#8B1A1A", ha="left", va="top", fontweight="bold")

    # Cuadro de resumen discreto arriba a la izquierda (sin colisión)
    info = (
        f"Promedio posterior: \u03b2 = \u22120,039 (EE = 0,120; p = 0,742)\n"
        f"Pendiente previa: +0,0038 (p = 0,141; sin divergencia)\n"
        f"MDE p40-p80: 17,7 % (22,8 % corregido por atenuación)"
    )
    ax.text(
        -26.2, 0.50, info, fontsize=8.0, color="#222222",
        ha="left", va="top",
        bbox=dict(boxstyle="round,pad=0.38", facecolor="white", edgecolor="#D0D7DE", alpha=0.95)
    )

    # Ticks en español (trimestre y k)
    tick_k = [-26, -20, -14, -8, -1, 5, 12]
    tick_map = {-26: "2016 T2", -20: "2017 T4", -14: "2019 T2", -8: "2020 T4",
                -1: "2022 T3", 5: "2024 T1", 12: "2025 T4"}
    ax.set_xticks(tick_k)
    ax.set_xticklabels([f"{tick_map[k]}\n(k = {k})".replace("-", "\u2212") for k in tick_k])
    ax.set_xlim(-26.8, 12.8)
    ax.set_ylim(-0.56, 0.56)
    ax.yaxis.set_major_formatter(fmt_coma(1))
    ax.grid(axis="y", color="#EFEFEF", lw=0.7, zorder=0)
    ax.set_xlabel("Trimestre calendario y tiempo relativo al evento (k)")
    ax.set_ylabel(r"Coeficiente $\beta_k$ (cambio logarítmico por punto de C-AIOE)")
    despine(ax)

    ax.legend(loc="lower center", bbox_to_anchor=(0.5, -0.27), ncol=3, frameon=False, fontsize=8.3)
    plt.tight_layout()
    save_both(fig, "fig_4_2_event_study_empleo")


# =============================================================================
# FIGURA A.1: Gradiente por calificación ocupacional (2022 T2, crosswalk adoptado)
# =============================================================================
def build_fig_A_1():
    emp22 = pd.read_csv(os.path.join(ROOT, "avances/VID-64/data/empleo_2022_por_cno.csv"), sep=";", decimal=",")
    emp22["cno5"] = emp22["cno5"].astype(str).str.zfill(5)
    cw = pd.read_csv(os.path.join(ROOT, "avances/VID-68/artefactos/insumos/crosswalk_CNO_a_AIOE_validado.csv"), sep=";", decimal=",")
    cw["pp04d_cod"] = cw["pp04d_cod"].astype(str).str.zfill(5)
    m = emp22.merge(cw, left_on="cno5", right_on="pp04d_cod", how="inner", suffixes=("_22", "_15"))
    m["cal"] = m["cno5"].str[-1].astype(int)

    cal_labels = ["Profesional", "Técnica", "Operativa", "No calificada"]
    rng = np.random.default_rng(2026)

    fig, axes = plt.subplots(1, 2, figsize=(10.0, 4.3))
    specs = [
        ("aioe_final", "(a) AIOE (exposición técnica bruta)", (4.9, 7.3), "#1F4E79", 0.14),
        ("c_aioe_final", "(b) C-AIOE (ajustado por complementariedad)", (3.4, 5.8), "#B22222", 0.16),
    ]

    for ax, (col, title, ylim, line_col, yoff) in zip(axes, specs):
        means = []
        ses = []
        for idx_c in [1, 2, 3, 4]:
            sub = m[m["cal"] == idx_c]
            w = sub["poblacion_22"].values
            y = sub[col].values
            mu = float(np.average(y, weights=w))
            # Dispersión descriptiva (error estándar descriptivo entre códigos ponderado)
            var_w = float(np.average((y - mu) ** 2, weights=w))
            se_desc = np.sqrt(var_w / len(sub))
            means.append(mu)
            ses.append(1.96 * se_desc)

            jitter = rng.uniform(-0.14, 0.14, size=len(sub))
            sizes = 8 + 95 * np.sqrt(w / w.max())
            ax.scatter(idx_c + jitter, y, s=sizes, color="#95A5A6", alpha=0.38, edgecolors="none", zorder=2)

        xs = [1, 2, 3, 4]
        ax.plot(xs, means, color=line_col, lw=2.0, zorder=4)
        ax.errorbar(xs, means, yerr=ses, fmt="o", color=line_col, ecolor=line_col,
                    elinewidth=1.3, capsize=3.5, markersize=6.0, zorder=5)

        for x, mu, se in zip(xs, means, ses):
            va = "bottom"
            y_txt = mu + se + 0.08
            if col == "c_aioe_final" and x in (1, 2):
                y_txt = mu - se - 0.12
                va = "top"
            ax.text(x, y_txt, f"{mu:.2f}".replace(".", ","),
                    ha="center", va=va, fontsize=8.8, fontweight="bold", color=line_col,
                    bbox=dict(boxstyle="round,pad=0.14", facecolor="white", edgecolor="none", alpha=0.82),
                    zorder=6)

        gap = means[0] - means[3]
        sign = "+" if gap >= 0 else "\u2212"
        gap_num = f"{abs(gap):.2f}".replace(".", ",")
        gap_txt = f"Brecha Profesional vs. No calificada: {sign}{gap_num}"
        ax.text(2.5, ylim[0] + 0.11, gap_txt, ha="center", va="bottom", fontsize=8.5,
                color="#333333", bbox=dict(boxstyle="round,pad=0.25", facecolor="#F8F9FA", edgecolor="#DCDCDC"))

        ax.set_title(title, pad=8)
        ax.set_xticks(xs)
        ax.set_xticklabels(cal_labels)
        ax.set_xlim(0.45, 4.55)
        ax.set_ylim(*ylim)
        ax.yaxis.set_major_formatter(fmt_coma(1))
        ax.grid(axis="y", color="#EFEFEF", lw=0.7, zorder=0)
        ax.set_xlabel("Nivel de calificación ocupacional (5.º dígito del CNO-2001)")
        despine(ax)

    axes[0].set_ylabel("Puntaje del índice (escala original)")
    plt.tight_layout()
    save_both(fig, "fig_A_1_gradiente_calificacion")


# =============================================================================
# FIGURA B.1: Estudio de eventos completo para las seis variables (3x2)
# =============================================================================
def build_fig_B_1():
    betas = pd.read_csv(
        os.path.join(ROOT, "avances/VID-89/tablas/betas_por_k_vid89.csv"),
        sep=";", decimal=","
    )
    with open(os.path.join(ROOT, "avances/VID-89/tablas/numeros_principal_vid89.json")) as f:
        nums = {r["variable"]: r for r in json.load(f)["tabla"] if r["ventana"] == "principal"}

    panels = [
        ("ln_empleo",                "ln(empleo ponderado)",          "2016 T2-2025 T4", "log",          1, False),
        ("salario_horario_real",     "ln(salario horario real)",      "2017 T1-2025 T4", "log",          2, True),
        ("salario_horario_nominal",  "ln(salario horario nominal)",   "2017 T1-2025 T4", "log",          2, True),
        ("horas_semanales_promedio", "Horas semanales promedio",      "2016 T2-2025 T4", "horas/sem.",   1, False),
        ("tasa_informalidad",        "Tasa de informalidad",          "2016 T2-2025 T4", "proporción",   2, True),
        ("tasa_cuentapropismo",      "Tasa de cuentapropismo",        "2016 T2-2025 T4", "proporción",   4, False),
    ]

    fig, axes = plt.subplots(3, 2, figsize=(9.6, 10.0))
    for ax, (var, title, win, unit, dec, has_pre) in zip(axes.flat, panels):
        d = betas[(betas["variable"] == var) & (betas["ventana"] == "principal")].copy()
        base_row = pd.DataFrame([{"k": -1, "beta": 0.0, "ic_95_inf": 0.0, "ic_95_sup": 0.0}])
        d = pd.concat([d[["k", "beta", "ic_95_inf", "ic_95_sup"]], base_row], ignore_index=True).sort_values("k")
        r = nums[var]

        xmin = d["k"].min() - 0.8
        ax.axvspan(xmin, -0.5, color="#F4F6F8", zorder=0)
        ax.axhline(0.0, color="#666666", lw=0.8, zorder=1)
        ax.axvline(-0.5, color="#B22222", lw=1.0, ls="--", zorder=2)

        ax.plot(d["k"], d["beta"], color="#2B5B84", lw=0.9, alpha=0.7, zorder=3)
        est = d[d["k"] != -1]
        yerr = np.vstack([est["beta"] - est["ic_95_inf"], est["ic_95_sup"] - est["beta"]])
        ax.errorbar(est["k"], est["beta"], yerr=yerr, fmt="o",
                    color="#1F4E79", ecolor="#7395B5", elinewidth=0.85, capsize=1.6,
                    markersize=3.0, zorder=4)
        ax.scatter([-1], [0.0], facecolor="white", edgecolor="#1F4E79", linewidth=1.3, s=26, zorder=6)
        ax.hlines(r["beta_post"], xmin=0, xmax=12, colors="#B22222", linestyles="--", linewidth=1.4, zorder=5)

        # Ajustar límites Y con margen arriba para el badge
        ymin_d = float(d["ic_95_inf"].min())
        ymax_d = float(d["ic_95_sup"].max())
        span = ymax_d - ymin_d
        ax.set_ylim(ymin_d - 0.08 * span, ymax_d + 0.28 * span)
        ax.set_xlim(xmin, 12.8)

        b_str = f"{r['beta_post']:+.4f}" if var == "tasa_cuentapropismo" else f"{r['beta_post']:+.3f}"
        b_str = b_str.replace(".", ",").replace("-", "\u2212")
        p_str = f"{r['p_post']:.3f}".replace(".", ",")
        pre_p_str = f"{r['pendiente_pre_p']:.3f}".replace(".", ",")
        pre_str = f"Tend. previa: p = {pre_p_str}" if has_pre else "Sin divergencia previa"
        badge_col = "#8B1A1A" if has_pre else "#2C5F2D"
        ax.text(
            0.025, 0.96, f"\u03b2 post = {b_str} (p = {p_str}) | {pre_str}",
            transform=ax.transAxes, fontsize=7.6, ha="left", va="top", color=badge_col,
            bbox=dict(boxstyle="round,pad=0.22", facecolor="white", edgecolor="#DCDCDC", alpha=0.93)
        )

        ax.set_title(f"{title} ({win})", fontsize=9.6, pad=6)
        ax.set_ylabel(rf"$\beta_k$ ({unit})", fontsize=8.5)
        ax.yaxis.set_major_formatter(fmt_coma(dec))
        ax.grid(axis="y", color="#F0F0F0", lw=0.6, zorder=0)
        despine(ax)

    for ax in axes[2, :]:
        ax.set_xlabel("Trimestres relativos al evento (k = 0 en 2022 T4; base k = \u22121)")

    plt.tight_layout(h_pad=1.3, w_pad=1.2)
    save_both(fig, "fig_B_1_event_study_seis_variables")


# =============================================================================
# FIGURA B.2: Corrección por multiplicidad sobre la familia de 152 contrastes
# =============================================================================
def build_fig_B_2():
    m = pd.read_csv(
        os.path.join(ROOT, "avances/VID-89/tablas/multiplicidad_vid89.csv"),
        sep=";", decimal=","
    ).sort_values("p_crudo").reset_index(drop=True)
    ranks = np.arange(1, len(m) + 1)

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(10.0, 3.8), gridspec_kw={"width_ratios": [1.55, 1.0]})

    # Panel (a): Curvas ordenadas
    ax1.plot(ranks, m["p_crudo"], color="#1F4E79", lw=1.9, label="p crudo")
    ax1.plot(ranks, m["p_rw_familia"], color="#B22222", lw=1.7, label="Romano-Wolf")
    ax1.plot(ranks, m["p_bh_familia"], color="#D68910", lw=1.5, ls="--", label="Benjamini-Hochberg")
    ax1.plot(ranks, m["p_bonferroni"], color="#555555", lw=1.3, ls=":", label="Bonferroni")
    ax1.axhline(0.05, color="#333333", lw=0.95, ls="-.")
    ax1.annotate("Umbral \u03b1 = 0,05 (1 de 152 crudos; 0 ajustados)",
                 xy=(3, 0.05), xytext=(28, 0.14),
                 arrowprops=dict(arrowstyle="->", color="#444444", lw=0.9),
                 fontsize=8.0, color="#333333")
    ax1.set_title("(a) Familia declarada de 152 contrastes", pad=8)
    ax1.set_xlabel("Contrastes ordenados por valor p crudo (1 a 152)")
    ax1.set_ylabel("Valor p")
    ax1.set_xlim(0, 155)
    ax1.set_ylim(-0.02, 1.05)
    ax1.yaxis.set_major_formatter(fmt_coma(1))
    ax1.grid(axis="y", color="#EFEFEF", lw=0.7)
    ax1.legend(loc="center right", frameon=True, facecolor="white", edgecolor="#E0E0E0", fontsize=8.0)
    despine(ax1)

    # Panel (b): El único contraste con p crudo < 0,05
    cand = m.iloc[0]
    labels_b = ["p crudo", "Romano-Wolf", "Benjamini-\nHochberg", "Bonferroni"]
    vals_b = [float(cand["p_crudo"]), float(cand["p_rw_familia"]),
              float(cand["p_bh_familia"]), float(cand["p_bonferroni"])]
    cols_b = ["#1F4E79", "#B22222", "#D68910", "#555555"]
    y_pos = np.arange(len(labels_b))[::-1]

    ax2.axvline(0.05, color="#333333", lw=0.95, ls="-.", zorder=1)
    ax2.hlines(y_pos, 0, vals_b, color="#CCCCCC", lw=1.4, zorder=2)
    ax2.scatter(vals_b, y_pos, color=cols_b, s=62, zorder=4)
    for y, v, c in zip(y_pos, vals_b, cols_b):
        offset = 0.04 if v < 0.88 else -0.05
        ha = "left" if v < 0.88 else "right"
        ax2.text(v + offset, y + (0.14 if v >= 0.88 else 0.0),
                 f"{v:.3f}".replace(".", ","), va="center", ha=ha,
                 fontsize=8.5, fontweight="bold", color=c)

    ax2.text(0.07, 2.38, "\u03b1 = 0,05", fontsize=7.8, color="#444444", va="center")
    ax2.set_yticks(y_pos)
    ax2.set_yticklabels(labels_b)
    ax2.set_xlim(-0.02, 1.12)
    ax2.set_ylim(-0.5, 3.6)
    ax2.xaxis.set_major_formatter(fmt_coma(1))
    ax2.set_xlabel("Valor p")
    ax2.set_title("(b) Único contraste con p crudo < 0,05\n(Informalidad, sector público, 2018 T1-2025 T4)",
                  fontsize=9.2, pad=8)
    ax2.grid(axis="x", color="#EFEFEF", lw=0.7)
    despine(ax2)

    plt.tight_layout(w_pad=1.8)
    save_both(fig, "fig_B_2_multiplicidad_152")


if __name__ == "__main__":
    print("Generando las 5 figuras finales...")
    build_fig_4_1()
    build_fig_4_2()
    build_fig_A_1()
    build_fig_B_1()
    build_fig_B_2()
    print("Todas las figuras generadas en:", OUT_DIR)
