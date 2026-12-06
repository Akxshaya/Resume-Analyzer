# Resume vs Job Description Analyzer

I was applying for Business Analyst and Data Analyst jobs and kept asking myself the same thing: does my resume actually match the jobs I'm applying to, and what is it missing? Guessing was slow and tiring, so I built a small tool to answer it with data.

The tool reads my resume and a spreadsheet of job descriptions. It gives every job a match score, lists the keywords each job asks for that my resume doesn't have, and feeds a dashboard that shows what the jobs I'm targeting ask for most.

**Live dashboard:** [TABLEAU LINK](https://public.tableau.com/app/profile/akshaya.sivanandhini/viz/ResumeAnalyzer/AnalyzingKeywordDemandandJobMatchScores)]

![Dashboard screenshot](dashboard/dashboard.png)

---

## The question

The main question was:

**For the 20 jobs on my shortlist, how well does my resume match each one, and which skills and keywords is it missing?**

I broke that into three smaller questions:

1. Which jobs should I tailor my resume for first?
2. Which skills do BA and DA jobs ask for most often, and which of those are missing from my resume?
3. Are the missing ones real skill gaps, or just words I never wrote down?

---

## What I did

1. **Collected the data by hand.** In October 2026 I copied 20 job descriptions into an Excel tracker, with the company, job title, a role type tag (BA, DA or Other) and the full job text. I tagged 5 jobs as BA, 7 as DA and 8 as Other.
2. **Cleaned the text.** I removed links, emails and phone numbers. I made British and American spellings match (analyse and analyze). I kept skills like "Power BI" and "A/B testing" together as one unit. Then I used spaCy to bring every word to its base form (dashboards becomes dashboard) and removed everyday filler words, plus a list of job-ad filler of my own like "experience", "strong" and "ability".
3. **Scored the match.** I turned the resume and each job into numbers using TF-IDF and compared them with cosine similarity.
4. **Found the gaps.** For every job, I listed the important keywords my resume has and the ones it lacks. Across all jobs, I counted how many jobs mention each keyword.
5. **Built a dashboard** in Tableau Public from the results.

---

## What I found

These numbers come from my 20 jobs in October 2026.

**1. My resume matches analyst roles best.** The top six matches were five jobs I tagged DA and one I tagged BA: TE Connectivity (Analyst, Data & Insights III), Jobgether (Business Analyst - I), Standard Chartered (Data Analyst, Risk & CFCC), Droisys (Data Analyst), Jobgether (Data & Analytics Engineer) and LLM Decode (Data Analyst).

**2. Jobs I tagged "Other" scored lowest.** These are engineering, support, quant and IT roles. Seven of those eight jobs landed in the bottom ten. The lowest was Genesys (Associate Support Analyst, 0.0104), then Amazon (Data Engineer, 0.0255).

**3. The scores look small, and that's normal.** They only range from about 0.01 to 0.08. A short resume and a long job ad are written very differently, so they never share that many words. The order is what matters, not the size of the number.

**4. The skills almost every job wants are ones I already have.** "Data" appears in 18 of the 20 jobs. SQL, Python, communication and business appear in 14 each. Excel appears in 10 and stakeholder in 9.

**5. My biggest gaps were these:**

| Keyword | Jobs that mention it (of 20) |
|---|---|
| visualization, reporting, analysis | 10 each (50%) |
| query, analytical | 9 each (45%) |
| data visualization, Tableau | 8 each (40%) |
| management | 7 (35%) |
| automation, cloud, data engineering, data quality, ETL | 6 each (30%) |

Tableau was missing from my resume when I ran this. The dashboard for this project is built in Tableau.

**6. Several gaps look like wording problems, not skill problems.** "Query", "reporting" and "data visualization" describe work I've already done with SQL and my Excel dashboard, but I never used those words. ETL, cloud and data engineering would be new skills for me.

**7. BA and DA jobs ask for different things.** [FILL IN: switch the dashboard's role_type dropdown to DA, then to BA, and write what you see. For example: "In the 7 DA jobs, the most common missing keywords were ___, ___ and ___. In the 5 BA jobs they were ___, ___ and ___."]

---

## What I'd do about it

1. **Tailor my resume for the closest matches first.** TE Connectivity, Jobgether (Business Analyst - I) and Standard Chartered are already close, so small edits go a long way.
2. **Add the missing words only where they're true.** For me that means "data analysis", "reporting", "data visualization", "SQL queries" and "Tableau". I won't add a keyword I can't talk about in an interview.
3. **Treat ETL, cloud and data engineering as things to learn, not words to add.** Only about 30% of my jobs ask for them. I'll learn them if I decide to go after those roles.
4. **Re-run the tool after every resume edit** and see whether the ranking moves. I'll keep the same set of jobs so the comparison is fair.
5. **Use the score to decide where to spend my effort, not whether to apply.** It measures overlapping words, not whether I'd be a good fit.

---

## How to read the dashboard

- **Most demanded keywords (top chart):** each bar is the number of jobs that mention that keyword. **Orange** means my resume has it. **Blue** means it's missing.
- **Role type dropdown:** pick **one** option at a time. "ALL" already contains every job, so selecting several at once would count jobs twice.
- **Match Score Ranking (bottom chart):** one bar per job, highest match at the top. The colour shows the role type (BA, DA or Other).

---

## How the scoring works

**TF-IDF** gives more weight to words that are special to one document and less weight to words that appear everywhere. "SQL" in a job says more than "the" does.

**Cosine similarity** then compares two documents using those weights. A score of 0 means they share nothing. A score of 1 means they're identical.

I use single words and two-word phrases, so "data visualization" counts as its own keyword.

Before I trust any score, the script runs two quick checks. My resume compared with itself must score exactly 1.0, and my resume compared with a made-up recipe must score about 0. Both pass every time.

---

## How to run it

I ran this in Google Colab, but it also runs as a normal Python script.

**Important:** this is tuned for Business Analyst and Data Analyst job ads. The filler word list, the spelling fixes and the glued skills (Power BI, A/B testing) near the top of the script were all chosen for those jobs. If you use it for another field, update those lists first, starting with `DOMAIN_STOPWORDS`, or the keyword results won't be accurate.

1. Install the libraries:
   ```
   pip install pandas numpy scikit-learn spacy openpyxl
   python -m spacy download en_core_web_sm
   ```
2. Put your resume as plain text in `data/resume.txt`.
3. Put your jobs in `data/job_descriptions_tracker.xlsx`. The sheet must be called `Job Descriptions`, and the column names must be exactly:
   `job_id, company, role_title, role_type, apply_link, date_saved, source, status, jd_text`
4. Open a terminal in the `scripts` folder and run:
   ```
   python resume_analyzer_starter.py
   ```
5. Your results appear in the `outputs` folder. For a dashboard, use `dashboard_data.xlsx`.

The files in `data/` are my own, with my personal details removed, so you can see the format.

---

## What's in this repo

```
resume-jd-fit-analyzer/
├── README.md
├── scripts/
│   └── resume_analyzer_starter.py     the whole pipeline
├── data/
│   ├── resume.txt                     my resume, personal details removed
│   └── job_descriptions_tracker.xlsx  my job tracker, personal details removed
├── outputs/                           results from my run
│   ├── match_results.csv              every job ranked, with matched and missing keywords
│   ├── keyword_gaps_per_jd.csv        the same keywords, one row per job
│   ├── keyword_gaps_aggregate.csv     keywords my resume lacks, counted across all jobs
│   ├── keyword_demand_by_role.csv     every keyword by BA / DA / Other
│   ├── run_info.csv                   when it ran and how many jobs
│   └── dashboard_data.xlsx            all of the above as sheets, for the dashboard
└── dashboard/
    └── dashboard.png
```

---

## Limitations

I'd rather list these honestly than pretend the tool is more than it is.

- **It's a small, hand-picked sample.** 20 jobs I chose myself, not a random slice of the job market. The percentages describe my shortlist, not "the market".
- **It's tuned for BA and DA jobs.** The filler words, spelling fixes and glued skills in the settings were chosen for these roles. For a different field, the lists need to be rewritten before the results mean anything.
- **The groups are tiny.** With 5 BA jobs and 7 DA jobs, one job moves a keyword by 14 to 20 percentage points. Read the BA and DA views as hints, not facts.
- **I tagged the role types myself.** "Other" is a catch-all bucket. If I had tagged the jobs differently, the groups would look different.
- **It counts words, it doesn't understand them.** "SQL required" and "SQL is a nice to have" look the same. It knows nothing about seniority, location, salary or whether I'd actually get an interview.
- **Similar words count as different words.** "Analytic" and "analytical", or "analysis" and "analyze", are separate keywords. Some "missing" words are partly just my choice of wording.
- **My filler word list is my own judgment.** After seeing my first results, I added a few generic words to it (for example "platform", "solve", "basic" and "complex"). A different list would give a slightly different missing list.
- **Scores shift a little when the set of jobs changes.** TF-IDF measures how rare a word is across all the documents, so adding jobs changes the numbers. Compare results only between runs that use the same jobs.
- **My resume has resume-only words.** Words from my project names show up as my "strongest keywords". They don't affect the gap list, but they do slightly lower every score.
- **It's a snapshot.** These are October 2026 job posts.
- **Library versions can change small details.** For example, spaCy can lemmatize a few words differently between versions.

---

## Edge cases

**Handled:**

- Rows in the tracker with no job text are skipped. I pre-filled job IDs before pasting the text, so this happens a lot.
- A blank role type becomes "OTHER", and "ba", " BA " and "Ba" all count as BA.
- If a column name is wrong, the script says which column is missing and which ones it found.
- A job text under 60 words, or one that starts with a lowercase letter, gets a warning, because the start is probably cut off. This caught one of my own jobs.
- Links, emails and phone numbers are stripped out of the resume and the jobs.
- British and American spellings are unified, and "PowerBI", "Power-BI" and "Power BI" count as the same thing. "A/B testing" survives as one keyword.
- spaCy sometimes lemmatizes the same word differently in different documents, which created false gaps (for example "analytics" in my resume and "analytic" in a job). I fixed this by giving every word one form across all the documents.
- A missing spaCy model, a missing resume file, or an empty tracker each give a clear error message.

**Not handled:**

- If the same job is pasted twice, it counts twice.
- Job ads that aren't in English, or that are only an image or a PDF.
- Synonyms. "Reporting" and "report" are separate words.
- A phrase counts as missing unless both words appear next to each other in my resume, even when I use each word separately.
- A very short resume or a very small set of jobs. The scores become unreliable.

---

## What I'd do next

- Collect 50 or more jobs, so the BA and DA groups are big enough to trust.
- Move the filler words and spelling fixes into a separate settings file, so the tool can be switched to another field without touching the code.
- Add a small synonym list, so "analytic" and "analytical" count as one.
- Score two or more versions of my resume against the same jobs and see which one wins.
- Add a simple Streamlit page where I can paste one new job ad and get its score right away.
- Try a method that understands meaning, not just matching words, and compare it with this one.

---

## A note on privacy

I removed my contact details, job links and application status from the files in this repo. The public dashboard shows only company names, job titles, match scores and keywords.

---

## Built with

Python, pandas, scikit-learn, spaCy, openpyxl, Google Colab and Tableau Public.

## About

Built by Akshaya. Feedback and questions are welcome: [Plinkedin.com/in/akshaya-sivanandhini]
