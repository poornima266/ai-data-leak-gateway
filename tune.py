#automatically try different settings and keep the best

import pandas as pd
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.metrics import classification_report, confusion_matrix

# Load and split the SAME way as evaluate.py so the comparison is fair
data = pd.read_csv("training_data.csv")
X = data["text"]
y = data["label"]
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.3, stratify=y, random_state=42
)


pipe = Pipeline([
    ("tfidf", TfidfVectorizer()),
    ("clf", LogisticRegression(max_iter=1000)),
])

# The different settings ("knobs")
param_grid = {
    "tfidf__ngram_range": [(1, 1), (1, 2)],   # single words vs word pairs
    "tfidf__min_df": [1, 2],                   # keep rare words, or ignore them
    "clf__alpha": [0.1, 1, 10],                    # how strict the model is
}

# GridSearchCV tries every combination and keeps the best,
# judged by f1 using mini practice tests (cross validation) on the TRAIN pile only
search = GridSearchCV(pipe, param_grid, scoring="f1_macro", cv=5)
search.fit(X_train, y_train)

print("Best settings found:")
print(search.best_params_)
print()
print("Best practice-test F1 (on study pile):", round(search.best_score_, 3))
print()

# Now test the best model on the hidden test pile
best_model = search.best_estimator_
predictions = best_model.predict(X_test)

print("Tuned model report card on the test pile:")
print(classification_report(y_test, predictions))
print("Confusion matrix:")
labels = sorted(y.unique())
print(confusion_matrix(y_test, predictions, labels=labels))
print("Label order:", labels)