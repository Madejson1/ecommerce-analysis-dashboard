import pandas as pd
from pathlib import Path
import sqlite3

##Dataset links (to be inserted in the 'data' folder):
## https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce?select=olist_order_payments_dataset.csv
## https://www.kaggle.com/datasets/olistbr/marketing-funnel-olist?select=olist_marketing_qualified_leads_dataset.csv

## There are three research questions, which I would like to answer with my analysis:
## Which product categories generate the highest profits?
## What factors influence product popularity (e.g. price, length of description, number of photos, etc.)?
## What distinguishes the best sellers (that were found in the marketing dataset, which contains more information about such sellers)?

pd.set_option("display.max_columns", None)

## There are many files to be uploaded (11 in total), therefore a function automizing the import process is handy and could be used for future projects

project_root = Path(__file__).resolve().parent
data_dir = project_root / "data"
def FileLoader(data_directory: Path):
    dataframes = {}
    names = []
    for file_path in data_directory.glob("*.csv"):
        name = file_path.stem
        df = pd.read_csv(file_path)
        dataframes[name] = df
        names.append(name)

    print("Loaded datasets:")
    for name in names:
        print(f"- {name}")

    return dataframes

def IntroAnalysis(df):
    if isinstance(df, pd.DataFrame):
        print("\n")
        print(df.shape)
        print("\n")
        print(df.dtypes)
        print("\n")
        print("Duplicate rows:", df.duplicated().sum())
        print("\n")
        print(df.isna().mean())
        print("\n")
        print(df.describe())
    else:
        print("This is not a pandas dataframe.")



dfs = FileLoader(data_dir)

## After analysis of stated research questions, all the dataset and their database relations schema we will only need orders, order items, products, order reviews, category translations, closed deals, and marketing qualified leads datasets to verify our research questions.

##Preparing orders dataframe

orders = dfs["olist_orders_dataset"]

#IntroAnalysis(orders)

date_cols = [
    "order_purchase_timestamp",
    "order_approved_at",
    "order_delivered_carrier_date",
    "order_delivered_customer_date",
    "order_estimated_delivery_date",
]


orders[date_cols] = orders[date_cols].apply(pd.to_datetime, errors="coerce")
orders["order_status"] = orders["order_status"].astype("category")

IntroAnalysis(orders)

print(orders["order_status"].value_counts())

## Looking at the missing values results, they only apply to the date columns - which is normal, as some orders were cancelled. Date columns most likely will not be used therefore some of them being null is not a problem.

## Preparing order_items dataset

order_items = dfs["olist_order_items_dataset"]

#IntroAnalysis(order_items)

order_items["shipping_limit_date"] = order_items["shipping_limit_date"].apply(pd.to_datetime, errors="coerce")
order_items["total_item_value"] = order_items["price"] + order_items["freight_value"]

IntroAnalysis(order_items)

## No duplicates or missing rows. After minor column type changes, dataset is properly cleaned. To no import additional dataset, additional column is calculated.

## Preparing products dataset

products = dfs["olist_products_dataset"]

IntroAnalysis(products)

print(products[products["product_category_name"].isna()])

## Some product_ids are missing category_name (also missing % is the same for name length and description length). Later on, after joining tables, such rows will most likely be dropped as our analysis relies heavily on for e.g. category names.

## Preparing order reviews dataset

order_reviews = dfs["olist_order_reviews_dataset"]

#IntroAnalysis(order_reviews)

order_reviews[["review_creation_date", "review_answer_timestamp"]] = order_reviews[["review_creation_date", "review_answer_timestamp"]].apply(pd.to_datetime, errors="coerce")

IntroAnalysis(order_reviews)

## A lot of rows don't have any values in columns: comment_title or comment_message - this is not faulty data, as those fields were optional for the customer to fill in.

english_category_names = dfs["product_category_name_translation"]

IntroAnalysis(english_category_names)

## No missing values and transformation needed.

## Preparing closed marketing deals dataset - (Olist website is the one doing the marketing, getting sellers to post on their site)

closed_deals = dfs["olist_closed_deals_dataset"]

#IntroAnalysis(closed_deals)

closed_deals["won_date"] = closed_deals["won_date"].apply(pd.to_datetime, errors="coerce")

print(closed_deals["business_segment"].unique())
print("\n")
print(closed_deals["lead_type"].unique())
print("\n")
print(closed_deals["lead_behaviour_profile"].unique())

closed_deals = closed_deals.drop(columns=["has_company","has_gtin","average_stock","declared_product_catalog_size"])
closed_deals["lead_behaviour_profile"] = closed_deals["lead_behaviour_profile"].fillna("unspecified_behaviour")
closed_deals["business_segment"] = closed_deals["business_segment"].fillna("unspecified_business_segment")
closed_deals["lead_type"] = closed_deals["lead_type"].fillna("unspecified_lead_type")
closed_deals["business_type"] = closed_deals["business_type"].fillna("unspecified_business_profile")

IntroAnalysis(closed_deals)

## Four columns are dropped, as they aren't useful for the analysis and are mostly empty. Lead behaviour profile column may contain quite interesting data for further analysis although almost a quarter of it is unfilled - therefore missing values will be changed to 'unknown'. Missing values for columns business_segment, lead_type and business_type were filled the same way - however for thsoe columns only around 1.1% of rows is missing at most.

## Preparing the marketing qualified leads dataset (all sellers which are qualified to sell on the Olist website that started selling on Olist thanks to marketing leads)

marketing_leads = dfs["olist_marketing_qualified_leads_dataset"]

#IntroAnalysis(marketing_leads)

marketing_leads["first_contact_date"] = marketing_leads["first_contact_date"].apply(pd.to_datetime, errors="coerce")
marketing_leads["origin"] = marketing_leads["origin"].fillna("unknown")

IntroAnalysis(marketing_leads)

## Almost no transformation needed. Really small amount (0,75%) of rows has missing values in crucial for this dataset, 'origin' column, therefore missing values are filled with as 'unknown'.

# Now we will import cleaned datasets to the database, which will be used on the website to generate graphs and info.

DB_PATH = project_root / "olist.db"
def to_sqlite(df: pd.DataFrame, table_name: str, conn: sqlite3.Connection):
    df.to_sql(table_name, conn, if_exists="replace", index=False)

with sqlite3.connect(DB_PATH) as conn:
    to_sqlite(orders, "orders", conn)
    to_sqlite(order_items, "order_items", conn)
    to_sqlite(products, "products", conn)
    to_sqlite(order_reviews, "order_reviews", conn)
    to_sqlite(english_category_names, "category_translation", conn)
    to_sqlite(closed_deals, "closed_deals", conn)
    to_sqlite(marketing_leads, "marketing_leads", conn)

# Create indexes for columns on which we will join tables, to make the process quicker:

with sqlite3.connect(DB_PATH) as conn:
    cur = conn.cursor()
    cur.executescript("""
    CREATE INDEX IF NOT EXISTS idx_orders_order_id
        ON orders(order_id);

    CREATE INDEX IF NOT EXISTS idx_order_items_order_id
        ON order_items(order_id);

    CREATE INDEX IF NOT EXISTS idx_order_items_product_id
        ON order_items(product_id);

    CREATE INDEX IF NOT EXISTS idx_order_items_seller_id
        ON order_items(seller_id);

    CREATE INDEX IF NOT EXISTS idx_products_product_id
        ON products(product_id);

    CREATE INDEX IF NOT EXISTS idx_order_reviews_order_id
        ON order_reviews(order_id);

    CREATE INDEX IF NOT EXISTS idx_closed_deals_seller_id
        ON closed_deals(seller_id);

    CREATE INDEX IF NOT EXISTS idx_closed_deals_mql_id
        ON closed_deals(mql_id);

    CREATE INDEX IF NOT EXISTS idx_marketing_leads_mql_id
        ON marketing_leads(mql_id);
    """)
    conn.commit()

## Preparing database queries based on which graph will be shown.

## query 1 joins order_items (singled out items from each order) with products and product translations.

query_1 = """
DROP TABLE IF EXISTS item_product_base;
CREATE TABLE item_product_base AS

	SELECT DISTINCT
        oi.order_id,
        oi.order_item_id,
        oi.product_id,
        oi.seller_id,
        oi.shipping_limit_date,
        oi.price,
        oi.freight_value,
        oi.total_item_value,

        p.*,
        ct.product_category_name_english

    FROM order_items oi
    LEFT JOIN products p
    ON oi.product_id = p.product_id
    LEFT JOIN category_translation ct
    ON p.product_category_name = ct.product_category_name
	WHERE p.product_category_name is NOT NULL
"""

## query 2 is used to create a table with aggregated values, crucial for answering the first research question.

query_2 = """
CREATE TABLE category_revenue AS
SELECT DISTINCT
    product_category_name_english,
    COUNT(*) AS items_sold,
    COUNT(DISTINCT order_id) AS orders_count,
    SUM(total_item_value) AS revenue,
	AVG(total_item_value) AS avg_revenue
FROM item_product_base
WHERE product_category_name_english is not NULL
GROUP BY product_category_name_english
ORDER BY revenue DESC;
"""

## Query 3 is used to create a 'helper' table. In regards to the second research question, only single item orders will be analyzed as reviews are per order, not item.

query_3 = """
DROP TABLE IF EXISTS single_item_orders;

CREATE TABLE single_item_orders AS
SELECT
    order_id
FROM order_items
GROUP BY order_id
HAVING COUNT(*) = 1;
"""

## Query 4 is query used to create a table with only single product orders

query_4 = """
DROP TABLE IF EXISTS single_item_product_review;
CREATE TABLE single_item_product_review AS

SELECT DISTINCT
    oi.order_id,
    oi.order_item_id,
    oi.product_id,
    oi.seller_id,
    oi.shipping_limit_date,
    oi.price,
    oi.freight_value,
    oi.total_item_value,

    r.review_score,
    r.review_creation_date,
    r.review_answer_timestamp,

    p.*,
    ct.product_category_name_english

FROM single_item_orders sio
LEFT JOIN order_items oi
    ON sio.order_id = oi.order_id
LEFT JOIN order_reviews r
    ON r.order_id = oi.order_id
LEFT JOIN products p
    ON p.product_id = oi.product_id
LEFT JOIN category_translation ct
    ON p.product_category_name = ct.product_category_name
WHERE p.product_category_name is not NULL
"""

## Query 5 creates a table with aggregates to further analyze products in order to answer second research question.

query_5 = """
DROP TABLE IF EXISTS product_popularity_single_item;

CREATE TABLE product_popularity_single_item AS
SELECT DISTINCT
    product_category_name_english,

    COUNT(*) AS purchases_single_item,
    AVG(price) AS avg_price,
	AVG(total_item_value) AS avg_total_price,
    AVG(product_description_lenght) AS avg_desc_len,
    AVG(product_photos_qty) AS avg_photos_qty,
    AVG(product_name_lenght) AS avg_name_len,
    AVG(review_score) AS avg_review_score

FROM single_item_product_review
WHERE product_category_name_english is not NULL
GROUP BY product_category_name_english

"""

# Query 6 is used to measure seller's performance - we will only analyze seller who were found in the marketing dataset. (Left) Joining the item_product_base to closed_deals would give more rows, however crucial columns from the marketing dataset were empty for most of them.

query_6 = """
DROP TABLE IF EXISTS seller_performance;
CREATE TABLE seller_performance AS
SELECT DISTINCT
    ipb.seller_id,

    cd.business_segment,
    cd.business_type,
    cd.lead_type,
    cd.lead_behaviour_profile,
    ml.origin AS marketing_channel,

    COUNT(*) AS items_sold,
    COUNT(DISTINCT ipb.order_id) AS orders_count,
    COUNT(DISTINCT ipb.product_id) AS products_sold,

    SUM(ipb.price) AS revenue_price_only,
    SUM(ipb.total_item_value) AS total_revenue,

    AVG(ipb.price) AS avg_item_price


FROM closed_deals cd
LEFT JOIN item_product_base ipb 
    ON cd.seller_id = ipb.seller_id 
LEFT JOIN marketing_leads ml
    ON cd.mql_id = ml.mql_id

WHERE ipb.seller_id IS NOT NULL

GROUP BY
    ipb.seller_id
"""

scripts = [
    ("query 1 (item_product_base)", query_1),
    ("query 2 (category_revenue)", query_2),
    ("query 3 (single_item_orders)", query_3),
    ("query 4 (single_item_product_review)", query_4),
    ("query 5 (product_popularity_single_item)", query5),
    ("query 6 (seller_performance)", query_6)
]

with sqlite3.connect(DB_PATH) as conn:
    cur = conn.cursor()
    for label, sql in scripts:
        try:
            cur.executescript(sql)
            conn.commit()
            print(f"Executed: {label}")
        except Exception as e:
            print(f"Failed: {label}\n   {e}")


