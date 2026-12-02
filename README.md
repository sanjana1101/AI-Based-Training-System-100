# AI-Based Training System — Advanced Learning Edition

A Flask + SQLite educational training platform for computer science students and IT professionals. The supplied home page design has been retained; the application behind it has been expanded into structured courses, progress tracking, assessments and a coding lab.

## Features

- **13 structured learning tracks**: Python, C, C++, Java, SQL, Data Structures & Algorithms, Web Development, DBMS, Operating Systems, Computer Networks, AI & Machine Learning, Linux/Git/Cloud, and Cybersecurity.
- **Three levels**: Beginner, Intermediate and Advanced. Each track has 12 lessons (4 per level), with objectives, concepts, examples, practical tasks and optional YouTube topic-search links for video explanations.
- **Subject-specific assessments**: 78 curated MCQs (6 per track), difficulty filtering, score calculation, answer explanations and saved results.
- **Coding lab**: 14 programming/problem-solving challenges across Python, C, C++, Java, SQL, DSA, JavaScript, DBMS, ML and security. Learners can save code drafts, reasoning notes, test cases and compare with reference solutions.
- **Accounts and data persistence**: registration/login with password hashing; SQLite saves assessment results, lesson completion and coding drafts.
- **Learning analytics**: course completion, quiz history, averages, and transparent rule-based recommendations based on scores and incomplete lessons.
- Responsive pages, navigation, README, `.gitignore`, and safe defaults for local development.

## Run locally (Windows / VS Code)

1. Install Python 3.10 or newer.
2. Extract this ZIP and open the extracted `AI-Based-Training-System-100` folder in VS Code.
3. Choose **Terminal → New Terminal**.
4. Run:
   ```bash
   python -m pip install -r requirements.txt
   python app.py
   ```
5. Open `http://127.0.0.1:5000` in Chrome. Keep the terminal running while using the site.
6. Register a new account, open **Training**, choose a course, complete lessons and mark them complete. Then take subject assessments and use the Coding Lab.

The SQLite database (`training.db`) is created automatically in the project folder on first run. It is intentionally excluded from Git via `.gitignore`.

## Important implementation notes

- The homepage template `templates/index.html` and the original stylesheet foundation were preserved from the provided project. The navigation and internal learning pages have been expanded.
- Video buttons open a YouTube search for the specific course and lesson, rather than embedding a fixed video that may become unavailable.
- Recommendations are a transparent **rule-based recommender**, not a trained AI model. The application is an advanced learning-system prototype; do not claim that a machine-learning model is trained unless you implement, evaluate and document one.
- The coding lab stores submitted drafts and shows reference solutions after a learner attempts a challenge. **It does not execute arbitrary submitted code on the Flask server.** This is intentional: running untrusted code needs a dedicated isolated sandbox/judge service. Do not enable arbitrary code execution on a public web server without container isolation, CPU/memory/time limits, network restrictions and security review.
- This is an educational prototype, not a production-ready commercial LMS. Before public deployment, configure a strong `SECRET_KEY` environment variable, enable HTTPS, add CSRF protection/rate limits, test database migrations/backups, and use a production WSGI server.

## Main project structure

```text
AI-Based-Training-System-100/
├── app.py
├── catalog_data.json
├── requirements.txt
├── README.md
├── .gitignore
├── templates/
│   ├── index.html
│   ├── base.html
│   ├── courses.html
│   ├── course_detail.html
│   ├── lesson.html
│   ├── assessments.html
│   ├── course_assessment.html
│   ├── assessment_result.html
│   ├── coding_lab.html
│   ├── coding_challenge.html
│   ├── dashboard.html
│   └── progress.html
└── static/
    ├── css/style.css
    └── js/script.js
```
