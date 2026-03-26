import pandas as pd
import os
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.decomposition import TruncatedSVD
from sqlalchemy import create_engine

class MovieRecommender:
    def __init__(self, movies_path='data/movies.csv', ratings_path='data/ratings.csv'):
        """
        Loads data and pre-computes the similarity matrices and SVD predictions.
        Runs ONCE when the backend server starts.
        """
        print("Loading data and initializing models... 🚀")

        DATABASE_URL = os.getenv("DATABASE_URL")

        engine = create_engine(DATABASE_URL)

        self.movies = pd.read_sql("SELECT * FROM movies", engine)
        self.ratings = pd.read_sql("SELECT * FROM ratings", engine)

        self.movies = self.movies.rename(columns={
            "movie_id": "movieId"
        })

        self.ratings = self.ratings.rename(columns={
            "user_id": "userId",
            "movie_id": "movieId"
        })
        
        # Clean Data (Drop duplicates, fill NaNs)
        self.movies['genres'] = self.movies['genres'].fillna('')
        self.movies['genres'] = self.movies['genres'].str.replace('|', ' ', regex=False)
        self.movies['title'] = self.movies['title'].str.strip()
        self.movies = self.movies.drop_duplicates(subset='title').reset_index(drop=True)

        self.ratings = self.ratings.dropna(subset=['userId', 'movieId', 'rating'])
        self.ratings['userId'] = self.ratings['userId'].astype(int)
        self.ratings['movieId'] = self.ratings['movieId'].astype(int)
        self.ratings['rating'] = self.ratings['rating'].astype(float)
        
        # --- CONTENT-BASED PRE-COMPUTATION ---
        # Feature engineering based on your notebook: title + genres
        self.movies['combined'] = self.movies['title'] + " " + self.movies['genres']
        
        tfidf = TfidfVectorizer(stop_words='english')
        tfidf_matrix = tfidf.fit_transform(self.movies['combined'])
        self.tfidf_matrix = tfidf_matrix
        
        self.indices = pd.Series(self.movies.index, index=self.movies['title'])

        # --- COLLABORATIVE SVD PRE-COMPUTATION ---
        self.user_movie_matrix = self.ratings.pivot(
            index='userId',
            columns='movieId',
            values='rating'
        ).fillna(0)
        
        svd = TruncatedSVD(n_components=50, random_state=42)
        latent_matrix = svd.fit_transform(self.user_movie_matrix)
        reconstructed_matrix = np.dot(latent_matrix, svd.components_)
        
        self.pred_df = pd.DataFrame(
            reconstructed_matrix,
            index=self.user_movie_matrix.index,
            columns=self.user_movie_matrix.columns
        )
        print("Models initialized successfully! ✅")

    def hybrid_recommend(self, user_id, title, n=10):
        """
        Returns top N hybrid recommendations formatted for a web frontend.
        """
        # Safety check
        title_clean = title.lower().strip()

        movie_match = self.movies[
            self.movies['title'].str.lower().str.contains(title_clean, na=False)
        ]

        if movie_match.empty:
            return {"error": "Movie not found in database."}

        # Pick first match
        movie_row = movie_match.iloc[0]
        idx = movie_row.name

        input_genres = set(movie_row['genres'].split())

        if user_id not in self.user_movie_matrix.index:
            
            sim_scores = cosine_similarity(
                self.tfidf_matrix[idx],
                self.tfidf_matrix
            ).flatten()

            sim_scores = list(enumerate(sim_scores))

            sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)
            
            movie_indices = [i[0] for i in sim_scores[1:n+1]]
            
            fallback = self.movies.iloc[movie_indices][['movieId', 'title', 'genres']]
            
            return {
                "recommendations": fallback.to_dict('records'),
                "note": "Cold start user - using content-based recommendations"
            }

        # Get content similarity scores
        sim_scores = cosine_similarity(
            self.tfidf_matrix[idx],
            self.tfidf_matrix
        ).flatten()

        sim_scores = list(enumerate(sim_scores))
        sim_scores = sorted(sim_scores, key=lambda x: x[1], reverse=True)
        
        # Take top 50 similar movies
        sim_scores = sim_scores[1:50]

        hybrid_scores = []

        # Get watched movies for the user
        watched = self.user_movie_matrix.loc[user_id]

        user_pred = self.pred_df.loc[user_id]

        min_score = self.pred_df.min().min()
        max_score = self.pred_df.max().max()

        for movie_idx, content_score in sim_scores:

            movie_row_loop = self.movies.iloc[movie_idx]
            movie_id = movie_row_loop['movieId']

            movie_genres = set(movie_row_loop['genres'].split())

            # FILTER: skip if no common genre
            if len(input_genres & movie_genres) < 2:
                continue

            # Calculate popularity (number of ratings for this movie)
            movie_popularity = self.ratings['movieId'].value_counts().get(movie_id, 1)

            # Convert to smooth scale
            popularity_penalty = np.log1p(movie_popularity)

            # Skip if not in collaborative matrix
            if movie_id not in self.pred_df.columns:
                continue

            # Skip if user already watched it
            if movie_id in watched.index and watched[movie_id] != 0:
                continue

            # Get collaborative score and normalize it
            collab_score = user_pred[movie_id]

            normalized_collab = (collab_score - min_score) / (max_score - min_score + 1e-8)

            # Calculate final hybrid score (70% collab, 30% content)
            alpha = 0.8 if user_id in self.user_movie_matrix.index else 0.3
            genre_match_ratio = len(input_genres & movie_genres) / len(input_genres)

            base_score = (
                (alpha * normalized_collab) +
                ((1 - alpha) * content_score) +
                (0.3 * genre_match_ratio)
            )

            if genre_match_ratio < 0.5:
                base_score *= 0.8

            extra_genres = len(movie_genres - input_genres)

            if extra_genres >= 2:
                base_score *= 0.85

            # Apply penalty
            final_score = base_score / (1 + 0.1 * popularity_penalty)

            # Get movie details for the frontend
            movie_title = self.movies.iloc[movie_idx]['title']
            movie_genres = self.movies.iloc[movie_idx]['genres']

            hybrid_scores.append({
                "movieId": int(movie_id),
                "title": movie_title,
                "genres": movie_genres,
                "score": round(final_score, 4)
            })

        # Sort by highest final score
        hybrid_scores = sorted(hybrid_scores, key=lambda x: x['score'], reverse=True)

        # Fallback if no movies left after filtering
        if len(hybrid_scores) == 0:
            fallback = self.movies.sample(n)[['movieId', 'title', 'genres']].to_dict('records')
            return {"recommendations": fallback, "note": "Fallback to random movies"}

        return {"recommendations": hybrid_scores[:n]}

# Quick test if you run this file directly
if __name__ == "__main__":
    recommender = MovieRecommender()
    # Test user 1 looking at Toy Story
    results = recommender.hybrid_recommend(user_id=1, title="Toy Story (1995)", n=5)
    print(results)