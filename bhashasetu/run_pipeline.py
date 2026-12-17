import subprocess, sys
backend = sys.argv[1] if len(sys.argv) > 1 else "glossary"
steps = [["01_collect.py", "--sample"], ["02_preprocess.py"], ["03_translate.py", "--backend", backend],
         ["04_evaluate.py"], ["05_analytics.py"]]
for s in steps:
    print(f"\n=== {s[0]} ===")
    subprocess.run([sys.executable, f"src/{s[0]}", *s[1:]], check=True)
print("\nDone. Launch dashboard:  streamlit run app.py")
