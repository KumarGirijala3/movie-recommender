import pandas as pd
from sqlalchemy import create_engine

# 🔴 CHANGE THIS PASSWORD
engine = create_engine("postgresql://postgres:Kumar%409398@localhost:5432/movies_db")

# ✅ Correct paths (because files are inside /data folder)
movies = pd.read_csv("data/movies.csv")
ratings = pd.read_csv("data/ratings.csv")

# ✅ Rename columns to match DB schema
movies = movies.rename(columns={
    "movieId": "movie_id"
})

ratings = ratings.rename(columns={
    "userId": "user_id",
    "movieId": "movie_id"
})

# ✅ Drop timestamp (not needed for now)
ratings = ratings.drop(columns=["timestamp"])

# ✅ Insert into PostgreSQL
movies.to_sql("movies", engine, if_exists="append", index=False)
ratings.to_sql("ratings", engine, if_exists="append", index=False)

print("✅ Data inserted successfully!")