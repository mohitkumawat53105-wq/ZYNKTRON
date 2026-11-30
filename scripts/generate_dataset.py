"""
Script to generate balanced labeled prompt dataset for classification experiments.
Saves to data/evaluation/dataset.json.
"""

from __future__ import annotations

import json
from pathlib import Path

DATASET = [
    # ── CODING (20 samples) ──────────────────────────────────
    {"prompt": "Write a Python function to check if a binary tree is symmetric.", "category": "coding"},
    {"prompt": "How do I fix 'IndexError: list index out of range' in my Python code?", "category": "coding"},
    {"prompt": "Implement Dijkstra's shortest path algorithm in C++ with priority queue.", "category": "coding"},
    {"prompt": "Write a SQL query to find employees earning more than their managers.", "category": "coding"},
    {"prompt": "Explain how React useEffect cleanup function works with examples.", "category": "coding"},
    {"prompt": "Create a Dockerfile for a FastAPI application running on Python 3.11.", "category": "coding"},
    {"prompt": "def quicksort(arr): What is the worst-case time complexity of this code?", "category": "coding"},
    {"prompt": "Write a regular expression to validate international phone numbers.", "category": "coding"},
    {"prompt": "Refactor this JavaScript Promise chain using async/await syntax.", "category": "coding"},
    {"prompt": "How to resolve a Git merge conflict in VS Code?", "category": "coding"},
    {"prompt": "Implement a LRU cache with O(1) get and put operations in Java.", "category": "coding"},
    {"prompt": "Write a bash script to monitor CPU usage and alert if it exceeds 90%.", "category": "coding"},
    {"prompt": "What is the difference between TCP and UDP sockets in network programming?", "category": "coding"},
    {"prompt": "Build a REST API endpoint in Go using Gin framework to handle user registration.", "category": "coding"},
    {"prompt": "Write a Python script to scrape table data from a web page using BeautifulSoup.", "category": "coding"},
    {"prompt": "How to configure CORS middleware in FastAPI for local development?", "category": "coding"},
    {"prompt": "Explain memory leaks in Node.js and how to profile heap allocations.", "category": "coding"},
    {"prompt": "Write a TypeScript interface and generic function for paginated API responses.", "category": "coding"},
    {"prompt": "How to optimize an SQL query that has slow nested subqueries?", "category": "coding"},
    {"prompt": "Write a function in Rust that safely parses integers from string slices.", "category": "coding"},

    # ── MATHEMATICS (20 samples) ────────────────────────────
    {"prompt": "Solve the differential equation dy/dx + 2y = e^(-x).", "category": "math"},
    {"prompt": "What is the determinant of a 3x3 matrix with rows [1,2,3], [0,1,4], [5,6,0]?", "category": "math"},
    {"prompt": "Calculate the probability of drawing three aces in a row without replacement.", "category": "math"},
    {"prompt": "Compute the integral of x * e^(2x) dx using integration by parts.", "category": "math"},
    {"prompt": "Find the eigenvalues and eigenvectors of the matrix [[2, 1], [1, 2]].", "category": "math"},
    {"prompt": "What is Bayes' theorem and how is it used in conditional probability?", "category": "math"},
    {"prompt": "Calculate the volume of a sphere with radius r = 7 cm.", "category": "math"},
    {"prompt": "Solve the system of equations: 3x + 4y = 10 and 2x - y = 3.", "category": "math"},
    {"prompt": "What is the derivative of f(x) = ln(sin(x^2))?", "category": "math"},
    {"prompt": "Compute the sum of the infinite geometric series: 1/2 + 1/4 + 1/8 + ...", "category": "math"},
    {"prompt": "Find the limit as x approaches 0 of sin(3x) / x.", "category": "math"},
    {"prompt": "State and prove the Pythagorean theorem.", "category": "math"},
    {"prompt": "Calculate the standard deviation of the numbers: 4, 8, 6, 5, 3, 7.", "category": "math"},
    {"prompt": "How many permutations are there of the letters in the word 'MATHEMATICS'?", "category": "math"},
    {"prompt": "Solve for x in the exponential equation: 3^(2x - 1) = 27.", "category": "math"},
    {"prompt": "Compute 458 * 67 without a calculator.", "category": "math"},
    {"prompt": "What is the Taylor series expansion of cos(x) around x = 0?", "category": "math"},
    {"prompt": "Calculate the dot product and cross product of vectors u=(1,2,3) and v=(4,5,6).", "category": "math"},
    {"prompt": "Find the roots of the polynomial P(x) = x^3 - 6x^2 + 11x - 6.", "category": "math"},
    {"prompt": "Explain the Central Limit Theorem and its mathematical formulation.", "category": "math"},

    # ── SUMMARIZATION (20 samples) ──────────────────────────
    {"prompt": "Summarize the key events of the Apollo 11 moon landing mission in 4 bullet points.", "category": "summarization"},
    {"prompt": "Provide a brief TL;DR of the plot of Shakespeare's Hamlet.", "category": "summarization"},
    {"prompt": "Give me an executive summary of how quantum computing differs from classical computing.", "category": "summarization"},
    {"prompt": "Summarize the major economic causes of the 2008 global financial crisis.", "category": "summarization"},
    {"prompt": "In a nutshell, explain how mRNA vaccines work in the human body.", "category": "summarization"},
    {"prompt": "Condense this long article about climate change treaties into the top 3 takeaways.", "category": "summarization"},
    {"prompt": "Summarize the core philosophical teachings of Stoicism in two paragraphs.", "category": "summarization"},
    {"prompt": "Give a recap of the main plot points of World War I.", "category": "summarization"},
    {"prompt": "Provide a bullet-point summary of the Kyoto Protocol and its obligations.", "category": "summarization"},
    {"prompt": "Summarize how the human digestive system processes carbohydrates.", "category": "summarization"},
    {"prompt": "What are the key points of the General Data Protection Regulation (GDPR)?", "category": "summarization"},
    {"prompt": "Briefly summarize the history of the internet from ARPANET to modern web.", "category": "summarization"},
    {"prompt": "Give me the gist of Darwin's theory of natural selection.", "category": "summarization"},
    {"prompt": "Summarize the main differences between capitalism and democratic socialism.", "category": "summarization"},
    {"prompt": "Provide a short recap of the discovery of penicillin by Alexander Fleming.", "category": "summarization"},
    {"prompt": "In brief, summarize the plot and moral lesson of George Orwell's Animal Farm.", "category": "summarization"},
    {"prompt": "Summarize the five stages of grief described by Elisabeth Kübler-Ross.", "category": "summarization"},
    {"prompt": "Give me an executive summary of the renewable energy transition globally.", "category": "summarization"},
    {"prompt": "Summarize the principles of the Agile manifesto for software development.", "category": "summarization"},
    {"prompt": "Provide key takeaways from Daniel Kahneman's book 'Thinking, Fast and Slow'.", "category": "summarization"},

    # ── REASONING (20 samples) ──────────────────────────────
    {"prompt": "Compare and contrast centralized databases with distributed ledger blockchains.", "category": "reasoning"},
    {"prompt": "Analyze the trade-offs between speed and accuracy in deep learning models.", "category": "reasoning"},
    {"prompt": "What are the ethical implications of using facial recognition for public surveillance?", "category": "reasoning"},
    {"prompt": "Evaluate the pros and cons of remote work for tech companies.", "category": "reasoning"},
    {"prompt": "Why does hot water freeze faster than cold water under certain conditions (Mpemba effect)?", "category": "reasoning"},
    {"prompt": "Explain the difference between inductive and deductive reasoning with counterexamples.", "category": "reasoning"},
    {"prompt": "Evaluate whether nuclear energy should be classified as green sustainable energy.", "category": "reasoning"},
    {"prompt": "Compare the economic impacts of inflation vs deflation on consumer purchasing power.", "category": "reasoning"},
    {"prompt": "Analyze why some civilizations collapsed according to Jared Diamond's framework.", "category": "reasoning"},
    {"prompt": "What is the difference between correlation and causation? Give a real-world scenario.", "category": "reasoning"},
    {"prompt": "Critique the use of GDP as the sole metric for measuring national well-being.", "category": "reasoning"},
    {"prompt": "Evaluate the counterarguments to universal basic income (UBI).", "category": "reasoning"},
    {"prompt": "Explain step-by-step how a supply chain disruption leads to consumer price spikes.", "category": "reasoning"},
    {"prompt": "Why is the P vs NP problem considered one of the most important open questions in computer science?", "category": "reasoning"},
    {"prompt": "Compare and contrast utilitarianism and deontological ethics.", "category": "reasoning"},
    {"prompt": "Analyze the long-term consequences of space debris on low Earth orbit exploration.", "category": "reasoning"},
    {"prompt": "What are the trade-offs between relational databases and NoSQL document stores?", "category": "reasoning"},
    {"prompt": "Why do interest rate hikes typically reduce inflation?", "category": "reasoning"},
    {"prompt": "Assess the pros and cons of open-source vs proprietary AI foundation models.", "category": "reasoning"},
    {"prompt": "Evaluate the hypothesis that consciousness is an emergent property of complex systems.", "category": "reasoning"},

    # ── GENERAL (20 samples) ────────────────────────────────
    {"prompt": "What is the capital city of Australia?", "category": "general"},
    {"prompt": "Who painted the Girl with a Pearl Earring?", "category": "general"},
    {"prompt": "Tell me about the history of the Eiffel Tower in Paris.", "category": "general"},
    {"prompt": "What is the largest desert in the world?", "category": "general"},
    {"prompt": "Who was the first woman to win a Nobel Prize?", "category": "general"},
    {"prompt": "What is the boiling point of water in Fahrenheit?", "category": "general"},
    {"prompt": "How many continents are there on Earth?", "category": "general"},
    {"prompt": "Who wrote the novel 'Pride and Prejudice'?", "category": "general"},
    {"prompt": "What is the chemical symbol for gold on the periodic table?", "category": "general"},
    {"prompt": "Tell me about traditional Japanese tea ceremony etiquette.", "category": "general"},
    {"prompt": "Where are the ancient Pyramids of Giza located?", "category": "general"},
    {"prompt": "What is the distance between the Earth and the Moon on average?", "category": "general"},
    {"prompt": "Who directed the movie 'Inception'?", "category": "general"},
    {"prompt": "When was the United Nations established?", "category": "general"},
    {"prompt": "What are the seven wonders of the ancient world?", "category": "general"},
    {"prompt": "Tell me a recipe for authentic Italian carbonara.", "category": "general"},
    {"prompt": "What is the currency used in Switzerland?", "category": "general"},
    {"prompt": "Who composed the 'Four Seasons' violin concertos?", "category": "general"},
    {"prompt": "What is the fastest land animal on Earth?", "category": "general"},
    {"prompt": "Where do emperor penguins live in the wild?", "category": "general"},

    # ── UNKNOWN / AMBIGUOUS (20 samples) ────────────────────
    {"prompt": "asdf ghjk qwerty", "category": "unknown"},
    {"prompt": "???", "category": "unknown"},
    {"prompt": "ok then", "category": "unknown"},
    {"prompt": "1234567890", "category": "unknown"},
    {"prompt": "just checking", "category": "unknown"},
    {"prompt": "hmm", "category": "unknown"},
    {"prompt": "blah blah blah", "category": "unknown"},
    {"prompt": "...", "category": "unknown"},
    {"prompt": "test 1 2 3", "category": "unknown"},
    {"prompt": "xyz abc", "category": "unknown"},
    {"prompt": "hello hello hello hello", "category": "unknown"},
    {"prompt": "na na na na", "category": "unknown"},
    {"prompt": "100", "category": "unknown"},
    {"prompt": "hey", "category": "unknown"},
    {"prompt": "random string here", "category": "unknown"},
    {"prompt": "foobar", "category": "unknown"},
    {"prompt": "what", "category": "unknown"},
    {"prompt": "#!@*&", "category": "unknown"},
    {"prompt": "yes no maybe", "category": "unknown"},
    {"prompt": "lorem ipsum dolor sit", "category": "unknown"},
]

def save_dataset():
    out_dir = Path(__file__).resolve().parent.parent / "data" / "evaluation"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_dir / "dataset.json"

    with open(out_file, "w", encoding="utf-8") as f:
        json.dump(DATASET, f, indent=2)

    print(f"Generated balanced dataset with {len(DATASET)} samples at: {out_file}")

if __name__ == "__main__":
    save_dataset()
