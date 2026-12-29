# grading the classifier on examples it has never seen

import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.metrics import classification_report, confusion_matrix

#Load all the examples
data = pd.read_csv("training_data.csv")
X = data["text"]     # the messages
y = data["label"]    # the correct answer: confidential or safe

# Split into a STUDY pile (train) and a TEST pile (test)
#    test_size=0.3  -> hide 30% for testing
#    stratify=y     -> keep the same mix of confidential/safe in both piles
#    random_state=42-> split the same way every time, so results are repeatable
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.3, stratify=y, random_state=42
)

# Build the same kind of model as train_classifier.py
model = Pipeline([
    ("tfidf", TfidfVectorizer()),
    ("clf", LogisticRegression(max_iter=1000)),
])

# Train ONLY on the study pile
model.fit(X_train, y_train)

# Ask it to guess the test pile (never seen before)
predictions = model.predict(X_test)

# Print the report card
print("Test pile contents:")
print(y_test.value_counts())
print()
print("Report card (precision / recall / f1):")
print(classification_report(y_test, predictions))
print("Confusion matrix (rows = real answer, columns = model's guess):")
labels = sorted(y.unique())
print(confusion_matrix(y_test, predictions, labels=labels))
print("Label order:", labels)