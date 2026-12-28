"""Conservative normalization of explicitly named skills."""
import re

ALIASES = {"js": "javascript", "ts": "typescript", "postgres": "postgresql",
           "scikit learn": "scikit-learn", "sklearn": "scikit-learn",
           "node js": "node.js", "nodejs": "node.js", "reactjs": "react",
           "react.js": "react", "pytorch": "pytorch", "cpp": "c++",
           "c sharp": "c#", "dotnet": ".net"}

def normalize_skill(value: str) -> str:
    key = re.sub(r"\s+", " ", value.strip().casefold())
    return ALIASES.get(key, key)

def skill_set(values):
    return {normalize_skill(v) for v in values if isinstance(v, str) and v.strip()}

def mentioned_skills(text: str) -> list[str]:
    # Only known names explicitly appearing in the posting are extracted.
    names = ["Python","SQL","JavaScript","TypeScript","Java","C++","C#","Go","Rust",
             "React","Angular","Vue","FastAPI","Django","Flask","Node.js","PostgreSQL",
             "MySQL","MongoDB","Redis","Docker","Kubernetes","AWS","Azure","GCP",
             "Git","Linux","TensorFlow","PyTorch","scikit-learn","pandas","HTML","CSS",
             "Terraform","Spark","GraphQL","R","Excel","Tableau"]
    return [n for n in names if re.search(r"(?<![\w+#])"+re.escape(n)+r"(?![\w+#])", text, re.I)]
