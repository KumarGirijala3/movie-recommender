from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from recommender import MovieRecommender

# 1. Initialize the FastAPI application
app = FastAPI(title="Movie Recommender API")

# 2. Configure CORS (Cross-Origin Resource Sharing)
# This is CRITICAL. It allows your React app (running on a different port) 
# to securely request data from this FastAPI backend.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # For production, change "*" to your React app's local URL (like "http://localhost:3000")
    allow_methods=["*"],
    allow_headers=["*"],
)

# 3. Initialize your Machine Learning models ONCE at startup
print("Spinning up the server and loading ML models... ⏳")
# Make sure the paths match where your CSVs are actually stored!
recommender = MovieRecommender(movies_path='data/movies.csv', ratings_path='data/ratings.csv')

# 4. Create the API Endpoints (URLs)

@app.get("/")
def read_root():
    """A simple health check endpoint."""
    return {"message": "Welcome to the Movie Recommender API! The server is running smoothly. 🍿"}

@app.get("/recommend/{user_id}/{movie_title}")
async def fetch_recommendations(user_id: int, movie_title: str):
    """
    The main endpoint. React will call this URL to get movie suggestions.
    Example: http://localhost:8000/recommend/1/Toy%20Story%20(1995)
    """
    # Call the hybrid recommendation logic
    results = recommender.hybrid_recommend(user_id=user_id, title=movie_title, n=10)
    
    # If the movie isn't in the dataset, return a proper 404 Not Found error
    if "error" in results:
        raise HTTPException(status_code=404, detail=results["error"])
        
    # Return the successful JSON response!
    return results