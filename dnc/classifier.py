"""DNC: DT, RF, KNN and PAA-style DNN stacking based on the paper's stated steps."""
from pathlib import Path
import json
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from sklearn.base import clone
from sklearn.model_selection import train_test_split, StratifiedKFold, cross_val_predict
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.tree import DecisionTreeClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.neighbors import KNeighborsClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.metrics import (accuracy_score, precision_recall_fscore_support,
    classification_report, ConfusionMatrixDisplay)
from common.schema import FEATURES, COS_NAMES
from dnc.dataset import validate_dataset

def _make_base_models(seed=15):
    # C4.5 is not available in scikit-learn; entropy-based CART is a documented
    # approximation. RF settings and KNN k=3 follow the paper text.
    return {
        "DecisionTree": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("model", DecisionTreeClassifier(criterion="entropy", random_state=seed, class_weight="balanced"))
        ]),
        "RandomForest": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("model", RandomForestClassifier(n_estimators=120, max_depth=10, random_state=seed, n_jobs=1,
                                              class_weight="balanced_subsample"))
        ]),
        "KNN": Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
            ("model", KNeighborsClassifier(n_neighbors=3))
        ])
    }

def train_dnc(df, output_dir="results/dnc", model_dir="models/dnc", seed=15, meta_max_iter=150):
    validate_dataset(df)
    out, mods = Path(output_dir), Path(model_dir)
    out.mkdir(parents=True, exist_ok=True); mods.mkdir(parents=True, exist_ok=True)
    X = df[list(FEATURES)].apply(pd.to_numeric, errors="coerce")
    y = pd.to_numeric(df["cos_id"], errors="raise").astype(int).to_numpy()
    if set(np.unique(y)) != set(range(10)):
        raise ValueError("DNC training data must represent all ten cos_id classes 0..9")
    counts = np.bincount(y, minlength=10)
    if np.min(counts[counts > 0]) < 4:
        raise ValueError("At least four samples per represented class are needed for stratified stacking")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.25, random_state=seed, stratify=y
    )
    base_templates = _make_base_models(seed)
    fitted, report_rows, train_meta, test_meta = {}, [], [], []
    cv = StratifiedKFold(n_splits=3, shuffle=True, random_state=seed)
    for name, template in base_templates.items():
        # Out-of-fold probabilities form leakage-resistant PAA meta-training data.
        oof = cross_val_predict(clone(template), X_train, y_train, cv=cv, method="predict_proba", n_jobs=1)
        model = clone(template).fit(X_train, y_train)
        pred = model.predict(X_test)
        fitted[name] = model
        train_meta.append(oof)
        test_meta.append(model.predict_proba(X_test))
        p, r, f, _ = precision_recall_fscore_support(y_test, pred, average="weighted", zero_division=0)
        report_rows.append({"model":name, "accuracy":accuracy_score(y_test,pred),
                            "precision_weighted":p,"recall_weighted":r,"f1_weighted":f})
        _write_report(out, name, y_test, pred)
        joblib.dump({"model":model,"features":list(FEATURES),"classes":list(range(10))}, mods/f"{name.lower()}.joblib")
    meta_X_train = np.hstack(train_meta)
    meta_X_test = np.hstack(test_meta)
    meta = MLPClassifier(hidden_layer_sizes=(32,), activation="relu", solver="adam",
                         max_iter=meta_max_iter, early_stopping=False, random_state=seed)
    meta.fit(meta_X_train, y_train)
    meta_pred = meta.predict(meta_X_test)
    p,r,f,_ = precision_recall_fscore_support(y_test,meta_pred,average="weighted",zero_division=0)
    report_rows.append({"model":"PAA_DNN_meta", "accuracy":accuracy_score(y_test,meta_pred),
                        "precision_weighted":p,"recall_weighted":r,"f1_weighted":f})
    _write_report(out,"paa_dnn_meta",y_test,meta_pred)
    bundle={"base_models":fitted,"meta_model":meta,"features":list(FEATURES),
            "classes":list(range(10)),"paa_method":"OOF probability stacking + DNN meta-classifier"}
    joblib.dump(bundle,mods/"paa_dnn_meta.joblib")
    comparison=pd.DataFrame(report_rows).sort_values("accuracy",ascending=False)
    comparison.to_csv(out/"classifier_comparison.csv",index=False)
    (out/"class_mapping.json").write_text(json.dumps({str(i):COS_NAMES[i] for i in range(10)},indent=2),encoding="utf-8")
    return comparison, bundle

def _write_report(out,name,y_true,y_pred):
    labels=list(range(10))
    (out/f"{name.lower()}_report.txt").write_text(
        classification_report(y_true,y_pred,labels=labels,
            target_names=[f"{i}:{COS_NAMES[i]}" for i in labels],zero_division=0),encoding="utf-8")
    fig,ax=plt.subplots(figsize=(10,8))
    ConfusionMatrixDisplay.from_predictions(y_true,y_pred,labels=labels,
        display_labels=[str(i) for i in labels],xticks_rotation=0,ax=ax,colorbar=False)
    ax.set_title(f"{name} confusion matrix (synthetic or supplied dataset)")
    fig.tight_layout(); fig.savefig(out/f"{name.lower()}_confusion_matrix.png",dpi=130); plt.close(fig)

def predict_flow(model_path, features):
    bundle=joblib.load(model_path)
    row=pd.DataFrame([[features[k] for k in bundle["features"]]],columns=bundle["features"])
    if "base_models" in bundle:
        stacked=np.hstack([m.predict_proba(row) for m in bundle["base_models"].values()])
        probs=bundle["meta_model"].predict_proba(stacked)[0]
    else:
        probs=bundle["model"].predict_proba(row)[0]
    cid=int(np.argmax(probs))
    return {"cos_id":cid,"cos_name":COS_NAMES[cid],"confidence":float(probs[cid]),
            "probabilities":{str(i):float(probs[i]) for i in range(len(probs))}}
