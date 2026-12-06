"""
Resume-to-JD Fit Analyzer — Phases 1 to 5

PHASES
    1. Load the resume and the JD tracker
    2. Clean the text (regex + spaCy)
    3. TF-IDF + cosine similarity  -> a match score for every JD
    4. Matched / missing keywords  -> for every JD
    5. Keyword demand by role type + save every output
       (the dashboard itself is built in Power BI / Tableau)

SETUP (once)
    pip install pandas scikit-learn spacy 
    python -m spacy download en_core_web_sm

FOLDERS
    resume-analyzer/
        data/     resume.txt  +  job_descriptions_tracker.xlsx
        scripts/  this file (run it from in here)
        outputs/  every result is saved here (CSV files + dashboard_data.xlsx)

The tracker's sheet must be named "Job Descriptions" and its headers must be exactly:
    job_id, company, role_title, role_type, apply_link, date_saved, source, status, jd_text
"""

import os
import re
from collections import Counter, defaultdict

import numpy as np
import pandas as pd
import spacy
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# ---------------------------------------------------------------------------
# SETTINGS
# ---------------------------------------------------------------------------
RESUME_PATH = "../data/resume.txt"
JD_TRACKER_PATH = "../data/job_descriptions_tracker.xlsx"
SHEET_NAME = "Job Descriptions"
OUTPUT_DIR = "../outputs"

TRACKER_COLUMNS = ["job_id", "company", "role_title", "role_type",
                   "apply_link", "date_saved", "source", "status", "jd_text"]

NGRAM_RANGE = (1, 2)    # single words AND 2-word phrases (like "data visualization")
TOP_N_KEYWORDS = 10     # how many matched / missing keywords to list per JD
MIN_JD_COUNT = 2        # the dashboard table keeps keywords found in at least this many JDs

# Words spaCy's lemmatizer would damage ("pandas" -> "panda", "data" -> "datum"): keep as written
PROTECTED_TERMS = {"data", "pandas", "numpy", "scipy", "sklearn", "seaborn", "matplotlib"}

# Filler that appears in almost every JD but is not a skill. Edit freely.
DOMAIN_STOPWORDS = {
    "experience", "ability", "strong", "skill", "skills", "work", "working", "role", "candidate",
    "look", "looking", "prefer", "preferred", "require", "required", "plus", "excellent",
    "knowledge", "responsible", "responsibility", "team", "job", "position", "year", "years",
    "good", "include", "including", "relate", "related", "ensure", "across", "use", "new",
    "well", "highly", "desirable", "proven", "demonstrate", "etc", "able", "need", "like",
    "must", "also", "least", "minimum", "bachelor", "degree", "apply", "opportunity", "join",
    "company", "proficiency", "proficient", "familiarity", "exposure", "understanding",
    "communicate", "essential", "advantage", "expect", "expected",
    "write", "build", "create", "provide", "perform", "drive",
}

# British -> American spelling, so "visualisation" (JD) and "visualization" (resume) match
SPELLING_VARIANTS = {
    "analyse": "analyze", "analysed": "analyzed", "analysing": "analyzing",
    "visualisation": "visualization", "visualisations": "visualizations",
    "visualise": "visualize", "organisation": "organization", "organisations": "organizations",
    "prioritise": "prioritize", "optimisation": "optimization", "optimise": "optimize",
    "summarise": "summarize", "standardise": "standardize", "normalise": "normalize",
    "modelling": "modeling", "labelling": "labeling", "programme": "program", "centre": "center",
}

# Multi-word skills glued into ONE token (with "_"), so "power" or a lone "a" never show up
# as separate, meaningless keywords
TERM_NORMALIZATION = [
    (r"\ba\s*/\s*b\b(?:\s+(?:test(?:s|ing)?|experiment(?:s|ation)?))?", "ab_testing"),
    (r"\bpower\s*-?\s*bi\b", "power_bi"),
    (r"\bpower\s+query\b", "power_query"),
    (r"\bpower\s+pivot\b", "power_pivot"),
]

# Load the spaCy English model once. (parser + NER are not needed, so they are switched off.)
nlp = spacy.load("en_core_web_sm", disable=["parser", "ner"])


# ---------------------------------------------------------------------------
# PHASE 1 — Load the resume and the JD tracker
# ---------------------------------------------------------------------------
def load_resume(path: str) -> str:
    if not os.path.exists(path):
        raise FileNotFoundError(f"No resume found at {path}. Save your resume as plain text there first.")
    with open(path, "r", encoding="utf-8") as f:
        text = f.read().strip()
    if not text:
        raise ValueError("Resume file is empty.")
    return text


def load_job_descriptions(path: str) -> pd.DataFrame:
    df = pd.read_excel(path, sheet_name=SHEET_NAME)

    missing = [c for c in TRACKER_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"Tracker is missing column(s): {missing}. Columns found: {list(df.columns)}")

    # Rows with no JD text (e.g. job_ids you pre-filled) have nothing to match: skip them
    df["jd_text"] = df["jd_text"].fillna("").astype(str).str.strip()
    blank = int((df["jd_text"] == "").sum())
    df = df[df["jd_text"] != ""].reset_index(drop=True)
    print(f"Tracker: {blank} row(s) without jd_text skipped, {len(df)} usable.")

    # Catch JDs that were not pasted fully (this happened with JD004)
    for _, row in df.iterrows():
        if len(row["jd_text"].split()) < 60:
            print(f"WARNING: {row['job_id']} is under 60 words - was the full JD pasted?")
        if row["jd_text"][0].islower():
            print(f"WARNING: {row['job_id']} starts with a lowercase letter - the start may be cut off.")

    df["role_type"] = df["role_type"].astype(str).str.strip().str.upper()
    pri12nt("JDs per role type:", df["role_type"].value_counts().to_dict())
    return df


# ---------------------------------------------------------------------------
# PHASE 2 — Clean the text (regex + spaCy)
# ---------------------------------------------------------------------------
def regex_clean(text: str) -> str:
    """Remove noise and unify spellings, before spaCy sees the text."""
    text = str(text)
    text = re.sub(r"https?://\S+|www\.\S+", " ", text, flags=re.IGNORECASE)   # web links
    text = re.sub(r"\S+@\S+\.\S+", " ", text)                                 # emails
    text = re.sub(r"\+?\d[\d\s\-()]{7,}\d", " ", text)                        # phone numbers
    for pattern, replacement in TERM_NORMALIZATION:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)
    text = re.sub(
        r"\b[A-Za-z]+\b",
        lambda m: SPELLING_VARIANTS.get(m.group(0).lower(), m.group(0)),
        text,
    )
    return " ".join(text.split())


def _base_form(token) -> str:
    """One token's dictionary form (lemma), unless it must be kept exactly as written."""
    raw = token.text.lower()
    if raw in PROTECTED_TERMS or "_" in raw:    # "_" = a glued skill like power_bi
        return raw
    return token.lemma_.lower()


def preprocess_corpus(texts: list) -> list:

    """Clean a whole set of documents TOGETHER (index 0 = the resume, the rest = JDs).

    Why together: spaCy lemmatizes by context, so the same word can get different forms in
    different documents ("analytics" in the resume, "analytic" in a JD) and be wrongly counted
    as missing. So we lemmatize everything first, then force every word to ONE form: the one
    it got most often across all the documents."""

    docs = [nlp(regex_clean(t)) for t in texts]

    votes = defaultdict(Counter)
    for doc in docs:
        for token in doc:
            votes[token.text.lower()][_base_form(token)] += 1
    canonical = {raw: counter.most_common(1)[0][0] for raw, counter in votes.items()}

    cleaned = []
    for doc in docs:
        kept = []
        for token in doc:
            if token.is_stop or token.is_punct or token.is_space or token.like_num:
                continue
            raw = token.text.lower()
            word = canonical[raw]
            if {raw, word, token.lemma_.lower()} & DOMAIN_STOPWORDS:   # filler, in any form
                continue
            if len(word) < 2 or not word.replace("_", "").isalnum():
                continue
            kept.append(word)
        cleaned.append(" ".join(kept))
    return cleaned


# ---------------------------------------------------------------------------
# PHASE 3 — TF-IDF + cosine similarity
# ---------------------------------------------------------------------------
def compute_matches(resume_clean: str, jd_df: pd.DataFrame):
    """Row 0 of the TF-IDF matrix is the resume; rows 1..n are the JDs, in jd_df's order."""
    vectorizer = TfidfVectorizer(ngram_range=NGRAM_RANGE)
    tfidf_matrix = vectorizer.fit_transform([resume_clean] + jd_df["jd_clean"].tolist())

    scores = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:])[0]

    scored = jd_df.copy()
    scored["match_score"] = scores.round(4)
    return scored, vectorizer, tfidf_matrix


def run_sanity_checks(resume_text: str) -> None:
    """Prove the scoring behaves: identical text must score 1.0, unrelated text about 0."""
    resume_clean, unrelated = preprocess_corpus([
        resume_text,
        "Fresh mango pickle recipe: slice raw mangoes, add mustard seeds, red chilli "
        "powder and sesame oil, then sun dry the jar for three days.",
    ])
    vec = TfidfVectorizer(ngram_range=NGRAM_RANGE)
    m = vec.fit_transform([resume_clean, resume_clean, unrelated])
    same = cosine_similarity(m[0:1], m[1:2])[0][0]
    different = cosine_similarity(m[0:1], m[2:3])[0][0]
    print("\nSanity checks:")
    print(f"  identical text scores {same:.3f}  (expect 1.000) ... {'PASS' if abs(same - 1) < 1e-6 else 'FAIL'}")
    print(f"  unrelated text scores {different:.3f}  (expect ~0)    ... {'PASS' if different < 0.05 else 'FAIL'}")


# ---------------------------------------------------------------------------
# PHASE 4 — Matched / missing keywords (per JD)
# ---------------------------------------------------------------------------
def _top_terms(mask, weights, feature_names, top_n):
    idx = np.where(mask)[0]
    idx = idx[np.argsort(-weights[idx])][:top_n]   # heaviest TF-IDF weight first
    return [feature_names[i] for i in idx]


def extract_keyword_overlap(jd_df: pd.DataFrame, vectorizer, tfidf_matrix):
    """For each JD: its most important keywords that the resume HAS, and that it LACKS."""
    feature_names = vectorizer.get_feature_names_out()
    resume_weights = tfidf_matrix[0].toarray()[0]

    matched_lists, missing_lists = [], []
    for i in range(len(jd_df)):
        jd_weights = tfidf_matrix[i + 1].toarray()[0]
        in_jd = jd_weights > 0
        matched = in_jd & (resume_weights > 0)
        missing = in_jd & (resume_weights == 0)
        matched_lists.append(", ".join(_top_terms(matched, jd_weights, feature_names, TOP_N_KEYWORDS)))
        missing_lists.append(", ".join(_top_terms(missing, jd_weights, feature_names, TOP_N_KEYWORDS)))
    return matched_lists, missing_lists


# ---------------------------------------------------------------------------
# PHASE 5 — Dashboard data: keyword demand across ALL JDs, by role type
# ---------------------------------------------------------------------------
def build_keyword_demand(jd_df: pd.DataFrame, vectorizer, tfidf_matrix):

    """One row per (role_type, keyword): in how many JDs it appears, and whether the resume has it.
    'ALL' = every role type together."""

    feature_names = vectorizer.get_feature_names_out()
    resume_has = tfidf_matrix[0].toarray()[0] > 0
    present = tfidf_matrix[1:] > 0                      # True/False table: JD x keyword

    groups = {"ALL": np.ones(len(jd_df), dtype=bool)}
    for role in sorted(jd_df["role_type"].unique()):
        groups[role] = (jd_df["role_type"] == role).to_numpy()

    frames = []
    for role, mask in groups.items():
        n_in_role = int(mask.sum())
        counts = np.asarray(present[mask].sum(axis=0)).ravel()
        keep = counts >= MIN_JD_COUNT
        frames.append(pd.DataFrame({
            "role_type": role,
            "keyword": feature_names[keep],
            "n_words": [k.count(" ") + 1 for k in feature_names[keep]],
            "jd_count": counts[keep],
            "n_jds_in_role": n_in_role,
            "pct_of_role_jds": (100 * counts[keep] / n_in_role).round(1),
            "in_resume": resume_has[keep],
        }))
    demand = pd.concat(frames, ignore_index=True)
    return demand.sort_values(["role_type", "jd_count", "keyword"], ascending=[True, False, True]).reset_index(drop=True)


def save_outputs(tables: dict) -> None:

    """Every table is saved as its own CSV, and all of them together in one workbook
    (dashboard_data.xlsx) so Power BI / Tableau can load them in one go."""

    os.makedirs(OUTPUT_DIR, exist_ok=True)
    for name, table in tables.items():
        table.to_csv(os.path.join(OUTPUT_DIR, f"{name}.csv"), index=False)
    with pd.ExcelWriter(os.path.join(OUTPUT_DIR, "dashboard_data.xlsx"), engine="openpyxl") as writer:
        for name, table in tables.items():
            table.to_excel(writer, sheet_name=name, index=False)


# ---------------------------------------------------------------------------
# MAIN — run everything in order
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # Phase 1: load
    resume_text = load_resume(RESUME_PATH)
    jd_df = load_job_descriptions(JD_TRACKER_PATH)
    if jd_df.empty:
        raise SystemExit("No usable job descriptions yet - add rows with jd_text to the tracker first.")

    # Phase 2: clean (the resume goes first, then every JD)
    run_sanity_checks(resume_text)
    cleaned = preprocess_corpus([resume_text] + jd_df["jd_text"].tolist())
    resume_clean = cleaned[0]
    jd_df["jd_clean"] = cleaned[1:]

    # Phase 3: score
    scored, vectorizer, tfidf_matrix = compute_matches(resume_clean, jd_df)

    # Phase 4: matched / missing keywords per JD
    scored["matched_keywords"], scored["missing_keywords"] = extract_keyword_overlap(
        scored, vectorizer, tfidf_matrix
    )

    # Phase 5: keyword demand across all JDs, by role type
    demand = build_keyword_demand(scored, vectorizer, tfidf_matrix)
    gaps_all = demand[(demand["role_type"] == "ALL") & (~demand["in_resume"])].reset_index(drop=True)

    # The output tables
    results = scored.sort_values("match_score", ascending=False).reset_index(drop=True)
    results.insert(0, "rank", range(1, len(results) + 1))
    results = results[["rank", "job_id", "company", "role_title", "role_type", "match_score",
                       "matched_keywords", "missing_keywords", "apply_link", "status", "source", "date_saved"]]

    gaps_per_jd = scored[["job_id", "company", "role_title", "role_type", "matched_keywords", "missing_keywords"]]

    roles = sorted(scored["role_type"].unique())
    run_info = pd.DataFrame({
        "item": ["run_date", "jds_analyzed", "ngram_range", "min_jd_count_filter", *[f"jds_{r}" for r in roles]],
        "value": [pd.Timestamp.now().strftime("%Y-%m-%d %H:%M"), len(scored), str(NGRAM_RANGE), MIN_JD_COUNT,
                  *[int((scored["role_type"] == r).sum()) for r in roles]],
    })

    tables = {
        "match_results": results,                   # every JD ranked, with its matched / missing keywords
        "keyword_gaps_per_jd": gaps_per_jd,         # the same keywords, one row per JD, in tracker order
        "keyword_gaps_aggregate": gaps_all,         # keywords your resume lacks, counted across all JDs
        "keyword_demand_by_role": demand,           # every keyword by BA / DA / Other, with in_resume flag
        "run_info": run_info,                       # when this ran, how many JDs, settings used
    }
    save_outputs(tables)

    # What you see in the terminal
    feature_names = vectorizer.get_feature_names_out()
    resume_weights = tfidf_matrix[0].toarray()[0]
    print("\nYour resume's strongest keywords:")
    print("  " + \", ".join(_top_terms(resume_weights > 0, resume_weights, feature_names, 12)))

    print("\nTop matches:")
    print(results[["rank", "job_id", "company", "role_title", "role_type", "match_score"]].head(10).to_string(index=False))

    print("\nMost common MISSING keywords across all JDs:")
    print(gaps_all[["keyword", "jd_count", "pct_of_role_jds"]].head(15).to_string(index=False))

    print(f"\nSaved to {OUTPUT_DIR}/ :")
    for name, table in tables.items():
        print(f"  {name}.csv  ({len(table)} rows)")
    print("  dashboard_data.xlsx  (all of the above as sheets - use this one for Power BI / Tableau)")
