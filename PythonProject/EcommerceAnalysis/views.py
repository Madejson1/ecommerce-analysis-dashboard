import sqlite3
import io
import base64
from pathlib import Path

import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import StrMethodFormatter
import seaborn as sns

from django.shortcuts import render
from django.http import HttpRequest


# =========================
# Paths & DB
# =========================

# python_project_ecommerce/
BASE_DIR = Path(__file__).resolve().parents[2]
DB_PATH = BASE_DIR / "olist.db"


# =========================
# Helpers
# =========================
def fig_to_base64(fig) -> str:
    buf = io.BytesIO()
    fig.tight_layout()
    fig.savefig(buf, format="png", dpi=150)
    plt.close(fig)
    buf.seek(0)
    return base64.b64encode(buf.read()).decode("utf-8")


def df_to_html(df: pd.DataFrame) -> str:
    return df.to_html(
        classes="table table-sm table-striped table-bordered",
        border=0,
        index=False,
    )


def safe_int(val, default, min_v, max_v):
    try:
        v = int(val)
    except (TypeError, ValueError):
        return default
    return max(min_v, min(max_v, v))


def load_table(table_name: str) -> pd.DataFrame:
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql(f"SELECT * FROM {table_name}", conn)


def _nice_num(x: float) -> str:
    if pd.isna(x):
        return "NA"
    if float(x).is_integer():
        return str(int(x))
    return f"{float(x):.2f}".rstrip("0").rstrip(".")


def _is_mostly_integer(series: pd.Series) -> bool:
    s = pd.to_numeric(series, errors="coerce").dropna()
    if s.empty:
        return False
    frac = (s % 1 != 0).mean()
    return frac < 0.05


# =========================
# RQ1 — Categories & Profit
# =========================
def rq1_view(request: HttpRequest):
    df = load_table("category_revenue")

    n_head = safe_int(request.GET.get("n_head"), 10, 1, 200)
    top_n = safe_int(request.GET.get("top_n"), 10, 3, 30)
    metric = request.GET.get("metric", "revenue")
    box_y = request.GET.get("box_y", "price")

    if metric not in df.columns:
        metric = "revenue"

    charts = {}

    # Chart 1
    top_df = df.sort_values(metric, ascending=False).head(top_n)
    fig, ax = plt.subplots(figsize=(9, 6))
    ax.barh(top_df["product_category_name_english"], top_df[metric])
    ax.invert_yaxis()
    ax.set_title(f"Top {top_n} Categories by {metric}")
    ax.set_xlabel(metric)
    ax.ticklabel_format(axis="x", style="plain", useOffset=False)
    ax.xaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
    charts["rq1_top_categories"] = fig_to_base64(fig)

    # Chart 2
    fig, ax = plt.subplots(figsize=(7, 6))
    ax.scatter(df["items_sold"], df["revenue"], alpha=0.6)
    ax.set_xlabel("Items sold")
    ax.set_ylabel("Revenue")
    ax.set_title("Items sold vs Revenue (Category)")

    label_df = df.sort_values("revenue", ascending=False).head(top_n)
    for _, row in label_df.iterrows():
        ax.annotate(
            str(row["product_category_name_english"]),
            (row["items_sold"], row["revenue"]),
            textcoords="offset points",
            xytext=(6, 4),
            fontsize=8,
        )
    charts["rq1_items_vs_revenue"] = fig_to_base64(fig)

    # Chart 3 (boxplot item-level)
    ipb = load_table("item_product_base")
    top_cats = top_df["product_category_name_english"].dropna().unique().tolist()
    ipb = ipb[ipb["product_category_name_english"].isin(top_cats)].copy()

    if (not ipb.empty) and (box_y in ipb.columns):
        fig, ax = plt.subplots(figsize=(10, 6))
        sns.boxplot(data=ipb, x="product_category_name_english", y=box_y, ax=ax)
        ax.set_title(f"Distribution of {box_y} by Top {top_n} Categories (item level)")
        ax.set_xlabel("Category")
        ax.set_ylabel(box_y)
        ax.tick_params(axis="x", rotation=30)
        charts["rq1_boxplot"] = fig_to_base64(fig)

    context = {
        "active_tab": "rq1",
        "page_title": "RQ1 · Categories & Profit",
        "shape": df.shape,
        "columns": df.columns.tolist(),
        "head_table": df_to_html(df.head(n_head)),
        "controls": {"n_head": n_head, "top_n": top_n, "metric": metric, "box_y": box_y},
        "charts": charts,
    }
    return render(request, "EcommerceAnalysis/page.html", context)


# =========================
# RQ2 — Popularity Factors
# =========================
def rq2_view(request: HttpRequest):
    df = load_table("product_popularity_single_item")

    n_head = safe_int(request.GET.get("n_head"), 10, 1, 200)
    top_n = safe_int(request.GET.get("top_n"), 5, 3, 10)
    bins = safe_int(request.GET.get("bins"), 20, 5, 80)
    mode = request.GET.get("mode", "scatter")
    x = request.GET.get("x", "avg_price")
    y = request.GET.get("y", "purchases_single_item")
    log_y = request.GET.get("log_y") == "1"

    # fallback if invalid param provided
    if x not in df.columns:
        x = "avg_price"
    if y not in df.columns:
        y = "purchases_single_item"

    charts = {}
    fig, ax = plt.subplots(figsize=(7, 6))

    if mode == "scatter":
        ax.scatter(df[x], df[y], alpha=0.6)
        ax.set_xlabel(x)
        ax.set_ylabel(y)
        if log_y:
            ax.set_yscale("log")
        ax.set_title(f"{x} vs {y}")

    elif mode == "hist":
        ax.hist(df[y].dropna(), bins=bins)
        ax.set_xlabel(y)
        ax.set_ylabel("Count")
        ax.set_title(f"Distribution of {y} (bins={bins})")

    elif mode == "box":
        tmp = df[[x, y]].dropna().copy()
        if not tmp.empty:
            tmp[x] = pd.to_numeric(tmp[x], errors="coerce")
            tmp = tmp.dropna(subset=[x, y])

            if not tmp.empty:
                integer_like = _is_mostly_integer(tmp[x])

                try:
                    buckets = pd.qcut(tmp[x], q=top_n, duplicates="drop")
                except Exception:
                    buckets = pd.cut(tmp[x], bins=top_n)

                tmp["x_bucket"] = buckets

                labels = []
                for b in tmp["x_bucket"].cat.categories:
                    if hasattr(b, "left") and hasattr(b, "right"):
                        left = b.left
                        right = b.right
                        if integer_like:
                            left_lbl = str(int(round(left)))
                            right_lbl = str(int(round(right)))
                        else:
                            left_lbl = _nice_num(left)
                            right_lbl = _nice_num(right)
                        labels.append(f"{left_lbl}–{right_lbl}")
                    else:
                        labels.append(str(b))

                tmp["x_bucket_lbl"] = tmp["x_bucket"].cat.rename_categories(labels)

                sns.boxplot(data=tmp, x="x_bucket_lbl", y=y, ax=ax)
                ax.set_title(f"{y} by {x} buckets (N={top_n})")
                ax.set_xlabel(f"{x} value buckets")
                ax.set_ylabel(y)
                ax.tick_params(axis="x", rotation=30)

    elif mode == "corr":
        corr = df.select_dtypes("number").corr()
        sns.heatmap(corr, cmap="coolwarm", center=0, ax=ax)
        ax.set_title("Correlation heatmap")

    charts["rq2_main"] = fig_to_base64(fig)

    context = {
        "active_tab": "rq2",
        "page_title": "RQ2 · Popularity Factors",
        "shape": df.shape,
        "columns": df.columns.tolist(),
        "head_table": df_to_html(df.head(n_head)),
        "controls": {
            "n_head": n_head,
            "top_n": top_n,
            "bins": bins,
            "mode": mode,
            "x": x,
            "y": y,
            "log_y": log_y,
        },
        "charts": charts,
        "rq2_x_options": [
            {"value": c, "label": c, "default": c == "avg_price"}
            for c in ["avg_price", "avg_desc_len", "avg_photos_qty", "avg_name_len", "avg_review_score"]
        ],
        "rq2_y_options": [
            {"value": "purchases_single_item", "label": "Total purchases per product type", "default": True},
            {"value": "avg_total_price", "label": "Average total price", "default": False},
        ],
    }
    return render(request, "EcommerceAnalysis/page.html", context)


# =========================
# RQ3 — Seller Performance
# =========================
def rq3_view(request: HttpRequest):
    df = load_table("seller_performance")

    n_head = safe_int(request.GET.get("n_head"), 10, 1, 200)
    top_n = safe_int(request.GET.get("top_n"), 10, 3, 30)

    # expected column names:
    y = request.GET.get("y", "total_revenue")
    x = request.GET.get("x", "marketing_channel")

    # robust fallback if user passes invalid values
    valid_x = ["business_segment", "business_type", "lead_type", "lead_behaviour_profile", "marketing_channel"]
    valid_y = ["total_revenue", "items_sold"]
    if x not in valid_x or x not in df.columns:
        x = "marketing_channel"
    if y not in valid_y or y not in df.columns:
        y = "total_revenue"

    charts = {}

    # Always attempt charts 1/2 if possible
    counts = df[x].astype(str).value_counts().head(top_n)
    keep = counts.index.tolist()
    plot_df = df[df[x].astype(str).isin(keep)].copy()

    if not plot_df.empty:
        # 1) Boxplot
        fig, ax = plt.subplots(figsize=(10, 6))
        sns.boxplot(data=plot_df, x=x, y=y, ax=ax)
        ax.set_title(f"{y} by {x} (Top {top_n} groups by count)")
        ax.tick_params(axis="x", rotation=30)
        charts["rq3_box"] = fig_to_base64(fig)

        # 2) Totals bar
        totals = plot_df.groupby(x)[y].sum().sort_values(ascending=False).head(top_n)
        fig, ax = plt.subplots(figsize=(10, 6))
        ax.bar(totals.index.astype(str), totals.values)
        ax.set_ylabel(f"Total {y}")
        ax.set_title(f"Total {y} by {x} (Top {top_n})")
        ax.tick_params(axis="x", rotation=30)
        charts["rq3_bar"] = fig_to_base64(fig)

    # 3) strategy scatter
    if "avg_item_price" in df.columns and "items_sold" in df.columns:
        fig, ax = plt.subplots(figsize=(7, 6))
        ax.scatter(df["avg_item_price"], df["items_sold"], alpha=0.6)
        ax.set_xlabel("avg_item_price")
        ax.set_ylabel("items_sold")
        ax.set_title("Seller strategy: avg_item_price vs items_sold")
        charts["rq3_strategy_scatter"] = fig_to_base64(fig)

    context = {
        "active_tab": "rq3",
        "page_title": "RQ3 · Seller Performance",
        "shape": df.shape,
        "columns": df.columns.tolist(),
        "head_table": df_to_html(df.head(n_head)),
        "controls": {"n_head": n_head, "top_n": top_n, "x": x, "y": y},
        "charts": charts,
        "rq3_x_options": [
            {"value": c, "label": c, "default": c == "marketing_channel"}
            for c in ["business_segment", "business_type", "lead_type", "lead_behaviour_profile", "marketing_channel"]
        ],
    }
    return render(request, "EcommerceAnalysis/page.html", context)
