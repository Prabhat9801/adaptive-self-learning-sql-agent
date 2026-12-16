"""Static vocabulary of the synthetic enterprise database used by DriftBench."""

TABLES = ["customers", "products", "orders", "employees"]

# (table, column) -> categorical values
CAT = {
    ("customers", "region"): ["North", "South", "East", "West", "Central"],
    ("customers", "segment"): ["Retail", "Corporate", "Government"],
    ("products", "category"): ["Electronics", "Furniture", "Clothing", "Grocery", "Toys", "Sports"],
    ("orders", "status"): ["shipped", "pending", "cancelled", "returned"],
    ("employees", "department"): ["Sales", "Engineering", "HR", "Finance", "Support"],
}

# (table, column) -> thresholds used in numeric filters
NUM = {
    ("customers", "signup_year"): [2016, 2018, 2020, 2022],
    ("products", "price"): [50, 100, 200, 300],
    ("orders", "quantity"): [2, 3, 5, 7],
    ("orders", "amount"): [100, 250, 500, 1000],
    ("employees", "salary"): [50000, 70000, 90000, 110000],
    ("employees", "hire_year"): [2008, 2012, 2016, 2020],
}

# numeric columns usable as aggregation metrics (table -> columns)
METRICS = {
    "orders": ["amount", "quantity"],
    "products": ["price"],
    "employees": ["salary"],
}

# natural-language phrase for a column
COL_NL = {
    "region": "region",
    "segment": "segment",
    "category": "category",
    "status": "status",
    "department": "department",
    "signup_year": "signup year",
    "price": "price",
    "quantity": "quantity",
    "amount": "order amount",
    "salary": "salary",
    "hire_year": "hire year",
}

TOPN_VALUES = [3, 5, 10]

# lower-case categorical value -> (table, column, canonical value)
VALUE_LOOKUP = {}
for (_t, _c), _vals in CAT.items():
    for _v in _vals:
        assert _v.lower() not in VALUE_LOOKUP, _v
        VALUE_LOOKUP[_v.lower()] = (_t, _c, _v)

# Lexicon mapping surface words to canonical concepts (stands in for a neural encoder).
LEX = {
    "total": "SUM", "combined": "SUM", "sum": "SUM",
    "average": "AVG", "mean": "AVG",
    "highest": "MAX", "maximum": "MAX", "largest": "MAX", "greatest": "MAX",
    "lowest": "MIN", "minimum": "MIN", "smallest": "MIN",
    "many": "COUNT", "count": "COUNT", "number": "COUNT",
    "above": "GT", "greater": "GT", "exceeds": "GT", "over": "GT",
    "per": "PER", "by": "PER", "each": "PER", "break": "PER",
    "top": "TOP",
}

STOP = {
    "how", "the", "of", "a", "an", "is", "are", "there", "what", "with", "whose", "where",
    "equals", "than", "find", "tell", "me", "give", "show", "list", "which", "have", "has",
    "for", "across", "among", "in", "to", "that", "down", "and", "number_of",
}

# Schema-grounded words used to build the structural fingerprint (query metadata) of a question.
SCHEMA_TERMS = set(TABLES) | {"product", "customer"} | {w for nl in COL_NL.values() for w in nl.split()}
AGG_CONCEPTS = {"SUM", "AVG", "MAX", "MIN"}
