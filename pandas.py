import pandas as pd
from sqlalchemy import create_engine

pd.set_option("display.width", 120)
pd.set_option("display.max_columns", None)


def show(title, df):
    print(f"\n=== {title} ===")
    print(df.to_string(index=False))


df_restaurants = pd.read_csv("data/restaurants.csv")
df_couriers = pd.read_csv("data/couriers.csv")
df_deliveries = pd.read_csv("data/deliveries.csv")

engine = create_engine("sqlite:///delivery.db")

df_restaurants.to_sql("restaurants", engine, if_exists="replace", index=False)
df_couriers.to_sql("couriers", engine, if_exists="replace", index=False)
df_deliveries.to_sql("deliveries", engine, if_exists="replace", index=False)

print("=== Q3: Jadvallardagi qatorlar soni ===")
for table in ["restaurants", "couriers", "deliveries"]:
    n = pd.read_sql(f"SELECT COUNT(*) AS n FROM {table}", engine)["n"][0]
    print(f"{table}: {n} ta qator")

df_couriers["phone"] = df_couriers["phone"].str.replace(r"[^\d+]", "", regex=True)

cuisine_uz = {
    "uzbek": "o'zbek",
    "japanese": "yapon",
    "italian": "italyan",
    "fastfood": "tezkor",
    "chinese": "xitoy",
    "turkish": "turk",
    "french": "fransuz",
    "mexican": "meksika",
}
df_restaurants["cuisine_uz"] = df_restaurants["cuisine"].map(cuisine_uz)

status_uz = {
    "delivered": "yetkazildi",
    "cancelled": "bekor",
    "returned": "qaytdi",
}
df_deliveries["status_uz"] = df_deliveries["status"].map(status_uz)


def speed_label(minutes):
    if minutes <= 25:
        return "tez"
    elif minutes <= 40:
        return "normal"
    return "sekin"


df_deliveries["speed_label"] = df_deliveries["delivery_minutes"].apply(speed_label)

df_restaurants.to_sql("restaurants", engine, if_exists="replace", index=False)
df_couriers.to_sql("couriers", engine, if_exists="replace", index=False)
df_deliveries.to_sql("deliveries", engine, if_exists="replace", index=False)

df_join = pd.read_sql(
    """
    SELECT d.delivery_id,
           r.name AS restaurant_name,
           c.full_name AS courier_name,
           d.order_total,
           d.delivery_minutes,
           d.status
    FROM deliveries d
    JOIN restaurants r ON d.restaurant_id = r.restaurant_id
    JOIN couriers c ON d.courier_id = c.courier_id
    """,
    engine,
)
show("Q8: JOIN natijasi (dastlabki 10 qator)", df_join.head(10))

city_income = pd.read_sql(
    """
    SELECT r.city, SUM(d.order_total) AS total_income
    FROM deliveries d
    JOIN restaurants r ON d.restaurant_id = r.restaurant_id
    WHERE d.status = 'delivered'
    GROUP BY r.city
    ORDER BY total_income DESC
    """,
    engine,
)
show("Q9: Shahar bo'yicha jami daromad", city_income)

cuisine_stats = pd.read_sql(
    """
    SELECT r.cuisine_uz AS cuisine,
           ROUND(AVG(d.order_total), 0) AS avg_order_total,
           ROUND(AVG(d.rating), 2) AS avg_rating
    FROM deliveries d
    JOIN restaurants r ON d.restaurant_id = r.restaurant_id
    GROUP BY r.cuisine_uz
    ORDER BY avg_order_total DESC
    """,
    engine,
)
show("Q10: Oshxona turi bo'yicha statistika", cuisine_stats)

top_couriers = pd.read_sql(
    """
    SELECT c.courier_id,
           c.full_name,
           COUNT(*) AS deliveries_count,
           SUM(d.order_total) AS total_sum
    FROM deliveries d
    JOIN couriers c ON d.courier_id = c.courier_id
    GROUP BY c.courier_id, c.full_name
    ORDER BY deliveries_count DESC, total_sum DESC
    LIMIT 5
    """,
    engine,
)
show("Q11: Eng band TOP 5 kuryer", top_couriers)

df_deliveries["delivery_date"] = pd.to_datetime(df_deliveries["delivery_date"])
df_deliveries["month"] = df_deliveries["delivery_date"].dt.to_period("M")

monthly_stats = (
    df_deliveries[df_deliveries["status"] == "delivered"]
    .groupby("month")
    .agg(total_income=("order_total", "sum"),
         deliveries_count=("delivery_id", "count"))
    .reset_index()
)
show("Q12: Oylik statistika", monthly_stats)

restaurant_stats = pd.read_sql(
    """
    SELECT r.name AS restaurant_name,
           COUNT(*) AS total_orders,
           ROUND(100.0 * SUM(CASE WHEN d.status = 'cancelled' THEN 1 ELSE 0 END)
                 / COUNT(*), 1) AS cancel_percent,
           ROUND(AVG(d.rating), 2) AS avg_rating
    FROM deliveries d
    JOIN restaurants r ON d.restaurant_id = r.restaurant_id
    GROUP BY r.restaurant_id, r.name
    ORDER BY total_orders DESC, restaurant_name
    """,
    engine,
)
show("Q13: Restoranlar statistikasi", restaurant_stats)

courier_speed = (
    df_deliveries[df_deliveries["status"] == "delivered"]
    .merge(df_couriers[["courier_id", "full_name"]], on="courier_id")
    .groupby("full_name")["delivery_minutes"]
    .mean()
    .round(1)
    .reset_index(name="avg_minutes")
)


def speed_category(minutes):
    if minutes < 30:
        return "chaqqon"
    elif minutes <= 40:
        return "o'rtacha"
    return "sekin"


courier_speed["speed_category"] = courier_speed["avg_minutes"].apply(speed_category)
courier_speed = courier_speed.sort_values("avg_minutes").reset_index(drop=True)
show("Q14: Kuryerlar tezligi", courier_speed)

problem_orders = pd.read_sql(
    """
    SELECT r.name AS restaurant_name,
           SUM(CASE WHEN d.status = 'cancelled' THEN 1 ELSE 0 END) AS cancelled,
           SUM(CASE WHEN d.status = 'returned' THEN 1 ELSE 0 END) AS returned,
           COUNT(*) AS problem_total
    FROM deliveries d
    JOIN restaurants r ON d.restaurant_id = r.restaurant_id
    WHERE d.status IN ('cancelled', 'returned')
    GROUP BY r.restaurant_id, r.name
    ORDER BY problem_total DESC, restaurant_name
    """,
    engine,
)
show("Q15: Muammoli buyurtmalar (restoranlar kesimida)", problem_orders)

top_customers = pd.read_sql(
    """
    SELECT customer_name,
           COUNT(*) AS orders_count,
           SUM(order_total) AS total_sum
    FROM deliveries
    WHERE status = 'delivered'
    GROUP BY customer_name
    ORDER BY orders_count DESC, total_sum DESC
    LIMIT 5
    """,
    engine,
)
show("Q16: Eng faol 5 mijoz", top_customers)
