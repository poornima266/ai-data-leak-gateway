import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
import joblib

# Load the example sentences
data = pd.read_csv("training_data.csv")

# Build the model: turn text into numbers (TF-IDF), then classify (logistic regression)
model = Pipeline([
    ("tfidf", TfidfVectorizer()),
    ("clf", LogisticRegression(max_iter=1000)),
])

# Train it using examples in the csv file
model.fit(data["text"], data["label"])

joblib.dump(model, "classifier.joblib")
print("Trained and saved classifier.joblib")