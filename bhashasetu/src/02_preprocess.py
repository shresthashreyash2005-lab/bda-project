"""Module 2 - Preprocessing with PySpark (falls back to pandas if Spark/Java unavailable)."""
import pandas as pd
from config import RAW, SENTENCES, OUT

def with_spark():
    from pyspark.sql import SparkSession, functions as F
    spark = SparkSession.builder.master("local[*]").appName("BhashaSetu").getOrCreate()
    df = spark.read.csv(str(RAW), header=True, multiLine=True, escape='"')
    df = df.withColumn("text", F.regexp_replace("text", r"\s+", " "))
    df = df.select("doc_id", "department", F.posexplode(
        F.split("text", r"(?<=[.!?])\s+(?=[A-Z\u0900-\u097F])")).alias("sent_id", "sentence"))
    df = df.withColumn("sentence", F.trim("sentence")).filter(F.length("sentence") > 15)
    df = df.dropDuplicates(["sentence"])
    out = df.toPandas()   # for millions of rows write parquet instead: df.write.parquet(...)
    spark.stop()
    return out

def with_pandas():
    from common import split_sentences
    df = pd.read_csv(RAW)
    rows = [(r.doc_id, r.department, i, s) for r in df.itertuples()
            for i, s in enumerate(split_sentences(r.text)) if len(s) > 15]
    out = pd.DataFrame(rows, columns=["doc_id", "department", "sent_id", "sentence"])
    return out.drop_duplicates("sentence")

if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    try:
        out = with_spark(); engine = "PySpark"
    except Exception as e:
        print("Spark unavailable (", type(e).__name__, ") -> using pandas"); out = with_pandas(); engine = "pandas"
    out.sort_values(["doc_id", "sent_id"]).to_csv(SENTENCES, index=False)
    print(f"[{engine}] {len(out)} unique sentences -> {SENTENCES}")
