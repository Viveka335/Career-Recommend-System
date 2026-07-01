import pandas as pd
import joblib
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import LabelEncoder
from sklearn.ensemble import RandomForestClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import accuracy_score
import os

# -----------------------------
# Load dataset
# -----------------------------
data = pd.read_csv("models/career_data.csv")

X = data[
    ["marks_10", "marks_12", "cgpa", "puzzle_percent", "placement_percent"]
]
y = data["career"]

# -----------------------------
# Encode labels
# -----------------------------
label_encoder = LabelEncoder()
y_encoded = label_encoder.fit_transform(y)

# -----------------------------
# Train-test split
# -----------------------------
X_train, X_test, y_train, y_test = train_test_split(
    X, y_encoded, test_size=0.2, random_state=42
)

# -----------------------------
# Train Random Forest
# -----------------------------
rf = RandomForestClassifier(
    n_estimators=200,
    random_state=42
)
rf.fit(X_train, y_train)

# -----------------------------
# Train Decision Tree
# -----------------------------
dt = DecisionTreeClassifier(
    max_depth=5,
    random_state=42
)
dt.fit(X_train, y_train)

# -----------------------------
# Accuracy
# -----------------------------
rf_acc = accuracy_score(y_test, rf.predict(X_test))
dt_acc = accuracy_score(y_test, dt.predict(X_test))

print("RF Accuracy:", rf_acc)
print("DT Accuracy:", dt_acc)

# -----------------------------
# Save models
# -----------------------------
os.makedirs("models", exist_ok=True)

joblib.dump(rf, "models/career_rf.joblib")
joblib.dump(dt, "models/career_dt.joblib")
joblib.dump(label_encoder, "models/career_label_encoder.joblib")

print("✅ Career models saved successfully")
